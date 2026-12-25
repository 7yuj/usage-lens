"""Read-only incremental JSONL reader; no network or persistent cache."""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from collections import defaultdict
from itertools import chain
import json, os, re, stat, time

DEFAULT_ROOT=Path.home()/".codearts"/"kernel"/"sessions"
MAX_LINE=32*1024*1024
RECHECK_SECONDS=300
_HASH_CHUNK=1024*1024
ALIASES={"input":("prompt_tokens","input_tokens"),"output":("completion_tokens","output_tokens"),
 "total":("total_tokens",),"reasoning":("reasoning_tokens",),
 "cache_read":("cached_tokens","cache_read_input_tokens","cache_read_tokens"),
 "cache_write":("cache_creation_input_tokens","cache_creation_tokens","cache_write_input_tokens","cache_write_tokens"),
 "points":("points_used",),"context":("context_used_tokens",),"window":("context_window_tokens",)}
_LABEL=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/+-]{0,79}$")
_SECRET=re.compile(r"^(sk[-_]|pk[-_]|gh[pousr]_|github_pat_|AIza|eyJ|AKIA|ASIA|xox[baprs]-|hf_|Bearer)",re.I)
_PATH=re.compile(r"^[A-Za-z]:[/\\]")
_IP=re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}(?:[/:]|$)")
_COMPACT={"compaction","compacted","context_compaction","contextcompaction","context_compacted","contextcompressed","context_compressed","compression_completed"}
def safe_label(x):
    # Client model labels are allowed, arbitrary URLs, credentials and paths are not.
    if not isinstance(x,str) or not _LABEL.fullmatch(x) or _SECRET.match(x):return "未知"
    if "://" in x or _PATH.match(x) or _IP.match(x) or any(p in (".","..") for p in x.split("/")):return "未知"
    if len(x)>32 and x.isalnum() and any(c.isdigit() for c in x):return "未知"
    return x
def number(x):return x if type(x) is int and 0<=x<10**18 else None
def parse_time(x):
    if not isinstance(x,str) or len(x)>50:return None
    try:return datetime.fromisoformat(x.replace("Z","+00:00")).astimezone()
    except (ValueError,OverflowError,OSError):return None
def marker(x):return isinstance(x,str) and x.lower().replace("-","_") in _COMPACT
def compact_marker(r):
    # Explicit tags only; never inspect Text, ToolCall, ToolResult payloads.
    if any(marker(r.get(k)) for k in ("type","event","kind","finish_reason")):return True
    c=r.get("content")
    if not isinstance(c,dict):return False
    if any(marker(k) for k in c):return True
    p=c.get("MultiPart");p=p if isinstance(p,list) else [c.get("SinglePart")]
    return any(isinstance(x,dict) and (any(marker(k) for k in x) or marker(x.get("type")) or marker(x.get("kind"))) for x in p)
@dataclass(frozen=True,slots=True)
class Request:
    session:str
    identity:str
    timestamp:datetime|None
    provider:str
    model:str
    values:tuple[tuple[str,int],...]
    synthetic:bool|None
    priority:int
    def counts(self):return dict(self.values)
@dataclass(frozen=True,slots=True)
class Parsed:
    request:Request|None=None
    compact:tuple[str,str]|None=None
    no_id:bool=False
def parse_record(raw:bytes,session:str):
    """Parse into allowlisted metadata. No body text persists beyond this call."""
    r=json.loads(raw.decode("utf-8-sig"))
    if not isinstance(r,dict):return Parsed()
    i=r.get("id");i=i if isinstance(i,str) and 0<len(i)<=256 else None
    compact=(session,i) if i is not None and compact_marker(r) else None
    if r.get("role")!="Assistant":return Parsed(compact=compact)
    if i is None:return Parsed(compact=compact,no_id=True)
    tokens=r.get("token_usage");tokens=tokens if isinstance(tokens,dict) else {}
    values=[]
    for k,aliases in ALIASES.items():
        for a in aliases:
            n=number(tokens.get(a))
            if n is not None:values.append((k,n));break
    model=r.get("model_ref");model=model if isinstance(model,dict) else {}
    syn=r.get("synthetic")
    return Parsed(Request(session,i,parse_time(r.get("timestamp")),safe_label(model.get("provider_id")),
                          safe_label(model.get("model_id")),tuple(values),syn if type(syn) is bool else None,
                          2 if "content" in r or model else 1),compact)
def sort_time(r):
    try:return r.timestamp.timestamp() if r.timestamp else float("-inf")
    except (OSError,ValueError,OverflowError):return float("-inf")
def merge(a,b):
    # Timestamp first for revisions; complete transcript wins identical-version ties.
    score=lambda x:(sort_time(x),x.priority,len(x.values))
    f,s=(b,a) if score(b)>=score(a) else (a,b)
    x,y=f.counts(),s.counts()
    conflict=any(x[k]!=y[k] for k in x.keys()&y.keys())
    same_version=(f.timestamp==s.timestamp or f.timestamp is None or s.timestamp is None)
    # Only complementary same-version fields may be filled. Never invent a mixed
    # usage record when numeric fields conflict or an actual revision is newer.
    if same_version and not conflict:y.update(x);values=y
    else:values=x
    return Request(f.session,f.identity,f.timestamp or s.timestamp,f.provider if f.provider!="未知" else s.provider,
                   f.model if f.model!="未知" else s.model,tuple(sorted(values.items())),
                   f.synthetic if f.synthetic is not None else s.synthetic,f.priority),conflict

@dataclass(slots=True)
class FileState:
    signature:tuple[int,int,int,int]
    offset:int=0
    prefix_digest:bytes=b""
    parsed:list[Parsed]=field(default_factory=list)
    provisional:Parsed|None=None
    lines:int=0
    malformed:int=0
    oversized:int=0
    partial:bool=False
    partial_invalid:bool=False
    last_full:float=0.0
@dataclass(frozen=True,slots=True)
class Snapshot:
    rows:tuple[Request,...]=()
    files:int=0
    reused_files:int=0
    bytes_read:int=0                 # bytes parsed (not including prefix verification)
    verified_bytes:int=0             # raw prefix input streamed to SHA256, not parsed
    incremental_files:int=0
    lines:int=0
    duplicates:int=0
    conflicts:int=0
    malformed:int=0
    oversized:int=0
    incomplete:int=0
    unreadable:int=0
    unstable_files:int=0
    no_id:int=0
    sessions_with_files:int=0
    compactions:int=0
    root_exists:bool=True
class FileChanged(OSError):
    pass
def _sig(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
def _prefix_hash(stream,length):
    """Check every consumed byte; no digest or bytes leave this reader."""
    h=sha256();stream.seek(0);remaining=length
    while remaining:
        block=stream.read(min(remaining,_HASH_CHUNK))
        if not block:raise FileChanged("prefix shortened")
        h.update(block);remaining-=len(block)
    return h

class Reader:
    """One worker owns the reader; unchanged files reuse cached metadata in RAM."""
    def __init__(self,root=DEFAULT_ROOT,recheck_seconds=RECHECK_SECONDS):
        self.root=Path(root);self.recheck_seconds=recheck_seconds;self.states={};self.last=None

    def _read(self,path,session,old,now,force):
        with path.open("rb") as f:
            sig=_sig(os.fstat(f.fileno()));limit=sig[2];verified=0
            candidate=old is not None and not force and sig[:2]==old.signature[:2] and limit>old.signature[2] and old.offset<=limit
            if candidate:
                digest=_prefix_hash(f,old.offset);verified=old.offset
                incremental=digest.digest()==old.prefix_digest
            else:incremental=False
            if incremental:
                s=FileState(sig,old.offset,old.prefix_digest,list(old.parsed),lines=old.lines,
                            malformed=old.malformed,oversized=old.oversized,last_full=old.last_full)
            else:
                s=FileState(sig,last_full=now);digest=sha256()
            start=s.offset;f.seek(start)
            while f.tell()<limit:
                pos=f.tell();raw=f.readline(min(MAX_LINE+1,limit-pos))
                if not raw:raise FileChanged("log shortened during read")
                tentative=digest.copy();tentative.update(raw)
                end=raw.endswith(b"\n");oversized=len(raw)>MAX_LINE
                if oversized and not end:
                    while f.tell()<limit:
                        tail=f.readline(min(65536,limit-f.tell()))
                        if not tail:raise FileChanged("oversize record shortened")
                        tentative.update(tail)
                        if tail.endswith(b"\n"):end=True;break
                if not end:
                    s.partial=True
                    if oversized:s.partial_invalid=True
                    elif raw.strip():
                        try:s.provisional=parse_record(raw,session)
                        except (ValueError,UnicodeError,RecursionError):s.partial_invalid=True
                    break
                digest=tentative
                s.lines+=1;s.offset=f.tell()
                if oversized:s.oversized+=1;continue
                if not raw.strip():continue
                try:p=parse_record(raw,session)
                except (ValueError,UnicodeError,RecursionError):s.malformed+=1;continue
                if p.request is not None or p.compact is not None or p.no_id:s.parsed.append(p)
            read=max(0,f.tell()-start);s.prefix_digest=digest.digest()
            after=_sig(os.fstat(f.fileno()))
            try:on_disk=_sig(path.stat())
            except OSError as error:raise FileChanged("log unavailable during read") from error
            for actual in (after,on_disk):
                # Allow normal concurrent growth; next poll checks the committed prefix.
                # Rotation, truncation, or same-size rewrite during reading invalidates it.
                if actual[:2]!=sig[:2] or actual[2]<limit or (actual[2]==limit and actual[3]!=sig[3]):
                    raise FileChanged("log changed during read")
            return s,read,verified,incremental

    def refresh(self,force=False):
        if not self.root.is_dir():
            self.states.clear();self.last=Snapshot(root_exists=False);return self.last
        now=time.monotonic();base=self.root.resolve();paths=set()
        reused=read=verified=delta=errors=unstable=0;changed=False
        try:candidates=sorted(self.root.rglob("*.jsonl"))
        except OSError:candidates=list(self.states);errors+=1
        for c in candidates:
            path=None
            try:
                path=c.resolve()
                if not path.is_relative_to(base) or path in paths:continue
                paths.add(path)
                st=path.stat()
                if not stat.S_ISREG(st.st_mode):paths.discard(path);continue
                sig=_sig(st);old=self.states.get(path)
                full=force or old is None or now-old.last_full>=self.recheck_seconds
                if old is not None and old.signature==sig and not full:reused+=1;continue
                state,n,v,incremental=self._read(path,str(path.parent.relative_to(base)),old,now,full)
                self.states[path]=state;read+=n;verified+=v;delta+=int(incremental);changed=True
            except FileChanged:
                unstable+=1;errors+=1
            except FileNotFoundError:
                if path is not None:paths.discard(path)
            except (OSError,RuntimeError):
                errors+=1
        for stale in set(self.states)-paths:
            del self.states[stale];changed=True
        if not changed and self.last is not None and self.last.root_exists:
            self.last=replace(self.last,files=len(paths),reused_files=reused,bytes_read=read,verified_bytes=verified,
                              incremental_files=delta,unreadable=errors,unstable_files=unstable)
            return self.last
        merged={};events=set();duplicates=conflicts=no_id=0
        for s in self.states.values():
            for p in chain(s.parsed,(s.provisional,) if s.provisional else ()):
                no_id+=int(p.no_id)
                if p.compact:events.add(p.compact)
                if p.request is None:continue
                r=p.request;k=(r.session,r.identity)
                if k in merged:
                    duplicates+=1;r,conf=merge(merged[k],r);conflicts+=int(conf)
                merged[k]=r
        rows=tuple(sorted((x for x in merged.values() if x.synthetic is not True),key=sort_time,reverse=True))
        self.last=Snapshot(rows=rows,files=len(paths),reused_files=reused,bytes_read=read,verified_bytes=verified,
            incremental_files=delta,lines=sum(s.lines+int(s.partial) for s in self.states.values()),
            duplicates=duplicates,conflicts=conflicts,
            malformed=sum(s.malformed for s in self.states.values()),oversized=sum(s.oversized for s in self.states.values()),
            incomplete=sum(s.partial_invalid for s in self.states.values()),unreadable=errors,unstable_files=unstable,no_id=no_id,
            sessions_with_files=len({p.parent for p in self.states}),compactions=len(events))
        return self.last

def select_rows(rows,scope,now=None):
    if scope=="全部":return rows
    local=now is None
    now=now or datetime.now().astimezone()
    if now.tzinfo is None:now=now.astimezone()
    now_utc=now.astimezone(timezone.utc)
    if scope=="今日":
        # Civil-day comparison uses local timezone conversion for actual records,
        # avoiding fixed-offset midnight drift during DST changes.
        return tuple(r for r in rows if r.timestamp and r.timestamp.astimezone(timezone.utc)<=now_utc
                     and (r.timestamp.astimezone().date() if local else r.timestamp.astimezone(now.tzinfo).date())==now.date())
    start=now_utc-timedelta(hours=24 if scope=="近24小时" else 168)
    return tuple(r for r in rows if r.timestamp and start<=r.timestamp.astimezone(timezone.utc)<=now_utc)

def metrics(rows):
    count=dict.fromkeys(ALIASES,0);total=dict.fromkeys(ALIASES,0);num=den=paired=used=0
    for r in rows:
        u=r.counts();used+=bool(u)
        for k,n in u.items():count[k]+=1;total[k]+=n
        if "input" in u and "cache_read" in u and u["cache_read"]<=u["input"]:paired+=1;num+=u["cache_read"];den+=u["input"]
    return {"requests":len(rows),"usage_requests":used,"sessions":len({r.session for r in rows}),"counts":count,
            "values":{k:total[k] if count[k] else None for k in count},"cache_rate":100*num/den if den else None,
            "cache_rate_samples":paired}
def model_groups(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r.provider,r.model)].append(r)
    return sorted(((p,m,metrics(tuple(v))) for (p,m),v in groups.items()),key=lambda x:x[2]["values"]["total"] or 0,reverse=True)
def daily_trend(rows):
    groups=defaultdict(lambda:[0,0])
    for r in rows:
        if not r.timestamp:continue
        d=r.timestamp.date().isoformat();u=r.counts()
        if "input" not in u and "output" not in u:continue
        groups[d][0]+=u.get("input",0);groups[d][1]+=u.get("output",0)
    return [(d,*groups[d]) for d in sorted(groups)[-12:]]
def safe_snapshot(s):
    return {"root_exists":s.root_exists,"files":s.files,"reused_files":s.reused_files,
            "bytes_read":s.bytes_read,"verified_bytes":s.verified_bytes,"incremental_files":s.incremental_files,
            "lines":s.lines,"duplicates":s.duplicates,"malformed":s.malformed,"oversized":s.oversized,
            "incomplete":s.incomplete,"unreadable":s.unreadable,"unstable_files":s.unstable_files,
            "conflicts":s.conflicts,"no_id":s.no_id,"compactions":s.compactions,**metrics(s.rows),
            "models":[{"provider":p,"model":m,**g} for p,m,g in model_groups(s.rows)]}
