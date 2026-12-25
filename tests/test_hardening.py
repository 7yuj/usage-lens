"""Regressions for release audit findings; synthetic logs only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from unittest.mock import patch
import json, os, unittest
import codearts_usage.telemetry as T
from codearts_usage.visual import header,card_metric,LIGHT
from codearts_usage.telemetry import Reader,metrics,safe_snapshot,parse_record,merge,select_rows,safe_label,FileChanged

def raw(id,total=1,ts="2026-01-01T10:00:00+08:00",**more):
    row={"id":id,"role":"Assistant","timestamp":ts,"token_usage":{"total_tokens":total},"synthetic":False,**more}
    return json.dumps(row,ensure_ascii=False,separators=(",",":")).encode("utf-8")+b"\n"
def rec(id,usage,ts="2026-01-01T10:00:00+08:00",**extra):
    return parse_record(raw(id,ts=ts,token_usage=usage,**extra),"fixture").request

class AuditTests(unittest.TestCase):
    def test_middle_rewrite_with_append(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"source.jsonl"
            original=b"".join(raw(f"r{i:03}",111,content={"SinglePart":{"Text":{"text":"fictional"*15}}}) for i in range(120))
            p.write_bytes(original);reader=Reader(Path(tmp));first=reader.refresh()
            self.assertEqual(metrics(first.rows)["values"]["total"],120*111)
            lines=original.splitlines(keepends=True)
            lines[60]=lines[60].replace(b'"total_tokens":111',b'"total_tokens":999')
            self.assertEqual(len(b"".join(lines)),len(original))
            p.write_bytes(b"".join(lines)+raw("append",5))
            out=reader.refresh()
            self.assertEqual(metrics(out.rows)["values"]["total"],120*111-111+999+5)
            self.assertEqual(out.incremental_files,0)
            self.assertEqual(out.verified_bytes,len(original))

    def test_append_verified_and_parsed_only_tail(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"source.jsonl";prefix=raw("first",1)
            p.write_bytes(prefix);r=Reader(Path(tmp));r.refresh()
            tail=raw("second",2)
            with p.open("ab") as f:f.write(tail)
            s=r.refresh();self.assertEqual(s.verified_bytes,len(prefix));self.assertEqual(s.bytes_read,len(tail))
            self.assertEqual(s.incremental_files,1);self.assertEqual(len(s.rows),2)
            again=r.refresh();self.assertEqual((again.bytes_read,again.verified_bytes,again.reused_files),(0,0,1))

    def test_partial_utf8_recovery(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"source.jsonl"
            payload=raw("partial",23,content={"SinglePart":{"Text":{"text":"合成中文"}}})
            cut=payload.index("合".encode("utf-8"))+1
            p.write_bytes(payload[:cut]);r=Reader(Path(tmp));first=r.refresh()
            self.assertEqual(first.incomplete,1);self.assertEqual(len(first.rows),0)
            with p.open("ab") as f:f.write(payload[cut:])
            second=r.refresh();self.assertEqual(second.incomplete,0);self.assertEqual(metrics(second.rows)["values"]["total"],23)

    def test_malformed_oversize_lines(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"source.jsonl"
            p.write_bytes(b'{"bad":'+b"x"*200+b"}\n"+b"{invalid}\n"+b'{"id":"ok","role":"Assistant","token_usage":{"total_tokens":7}}\n'+b"x"*200)
            with patch.object(T,"MAX_LINE",120):
                r=Reader(Path(tmp));s=r.refresh()
                self.assertEqual((s.oversized,s.malformed,s.incomplete,len(s.rows)),(1,1,1,1))
                with p.open("ab") as f:f.write(b"\n")
                s=r.refresh();self.assertEqual((s.oversized,s.incomplete,len(s.rows)),(2,0,1))

    def test_log_rotation_replaces_old_records(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"active.jsonl";p.write_bytes(raw("old",1));r=Reader(Path(tmp));r.refresh()
            replacement=Path(tmp)/"replacement.tmp";replacement.write_bytes(raw("new",100)+raw("extra",20))
            replacement.replace(p);s=r.refresh()
            self.assertEqual({x.identity for x in s.rows},{"new","extra"})
            self.assertEqual(metrics(s.rows)["values"]["total"],120)

    def test_preserved_metadata_forced_rescan(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"log.jsonl";p.write_bytes(raw("a",1));st=p.stat()
            r=Reader(Path(tmp));r.refresh()
            p.write_bytes(raw("a",9));os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
            if p.stat().st_mtime_ns==st.st_mtime_ns:
                self.assertEqual(metrics(r.refresh().rows)["values"]["total"],1)
            self.assertEqual(metrics(r.refresh(force=True).rows)["values"]["total"],9)

    def test_unstable_source_preserves_good_snapshot(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"log.jsonl";p.write_bytes(raw("a",1));r=Reader(Path(tmp));r.refresh()
            p.write_bytes(raw("b",99)+raw("c",7))
            with patch.object(r,"_read",side_effect=FileChanged("synthetic race")):
                s=r.refresh()
                self.assertEqual((s.unstable_files,s.unreadable),(1,1));self.assertEqual(metrics(s.rows)["values"]["total"],1)
            self.assertEqual(metrics(r.refresh().rows)["values"]["total"],106)

    def test_unreadable_retained_with_warning(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"log.jsonl";p.write_bytes(raw("a",1));r=Reader(Path(tmp));r.refresh()
            with p.open("ab") as f:f.write(raw("b",2))
            with patch.object(r,"_read",side_effect=PermissionError("fake-private-path")):
                s=r.refresh();self.assertEqual(s.unreadable,1)
                self.assertEqual(len(s.rows),1);self.assertNotIn("fake-private-path",json.dumps(safe_snapshot(s)))
            self.assertEqual(len(r.refresh().rows),2)

    def test_revision_timestamp_precedes_completeness(self):
        old=rec("same",{"total_tokens":100,"prompt_tokens":90,"completion_tokens":10},"2026-01-01T10:00:00+08:00",content={})
        new=rec("same",{"total_tokens":120},"2026-01-01T10:01:00+08:00",content={})
        m,c=merge(old,new);self.assertTrue(c);self.assertEqual(m.counts(),{"total":120})
        m2,c2=merge(new,old);self.assertTrue(c2);self.assertEqual(m2.counts(),{"total":120})

    def test_complementary_vs_conflicting_duplicate(self):
        a=rec("same",{"prompt_tokens":100,"cached_tokens":60},content={})
        b=rec("same",{"completion_tokens":20,"total_tokens":120})
        m,c=merge(a,b);self.assertFalse(c);self.assertEqual(m.counts()["cache_read"],60);self.assertEqual(m.counts()["total"],120)
        conflict=rec("same",{"prompt_tokens":110,"total_tokens":130},content={})
        mixed,c=merge(a,conflict);self.assertTrue(c);self.assertNotIn("cache_read",mixed.counts())

    def test_future_and_timezone_boundaries(self):
        rows=(rec("earlier",{"total_tokens":1},"2026-01-01T15:59:59Z"),
              rec("local-today",{"total_tokens":1},"2026-01-01T16:00:00Z"),
              rec("future",{"total_tokens":1},"2026-01-02T13:00:00+08:00"))
        now=datetime.fromisoformat("2026-01-02T12:00:00+08:00")
        self.assertEqual({r.identity for r in select_rows(rows,"今日",now)},{"local-today"})
        self.assertEqual({r.identity for r in select_rows(rows,"近24小时",now)},{"earlier","local-today"})

    def test_invalid_numbers_missing_and_cache_subset(self):
        req=rec("n",{"prompt_tokens":True,"completion_tokens":-2,"total_tokens":10**18,
                     "reasoning_tokens":1.5,"cached_tokens":0,"cache_write_tokens":float("nan")})
        self.assertEqual(req.counts(),{"cache_read":0})
        others=(rec("valid",{"prompt_tokens":100,"cached_tokens":80}),
                rec("invalid",{"prompt_tokens":50,"cached_tokens":60}),rec("missing",{"prompt_tokens":50}))
        g=metrics((req,*others));self.assertEqual(g["cache_rate"],80.0)
        self.assertEqual(g["cache_rate_samples"],1);self.assertEqual(g["values"]["cache_read"],140)
        self.assertIsNone(g["values"]["reasoning"])

    def test_redact_private_model_labels(self):
        for x in ("sample@example.invalid","https://example.invalid/private","C:/Users/name/private","192.0.2.10:9000","sk-abc","ghp_example","hf_example","model/../secret"):
            self.assertEqual(safe_label(x),"未知")
        self.assertEqual(safe_label("provider/model-3.1"),"provider/model-3.1")
        self.assertEqual(safe_label("model:preview"),"model:preview")

    def test_symlink_outside_root_not_read(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/"inside";root.mkdir();outside=Path(tmp)/"external.jsonl"
            outside.write_bytes(raw("outside",999))
            try:(root/"linked.jsonl").symlink_to(outside)
            except (OSError,NotImplementedError):self.skipTest("Symlink creation unavailable on this Windows host")
            self.assertEqual(len(Reader(root).refresh().rows),0)

    def test_narrow_controls(self):
        class Probe:
            def __init__(self):self.regions={}
            def hit(self,tag,rect):self.regions[tag]=rect
            def __getattr__(self,key):return lambda *a,**kw:None
        for width in (315,350,425,480,820,1151):
            p=Probe();h=94 if width>=820 else 120
            header(p,width,h,LIGHT,"overview","全部","DEMO",True,False)
            self.assertEqual(len(p.regions),6)
            for x,y,w,h1 in p.regions.values():
                self.assertGreaterEqual(x,0);self.assertLessEqual(x+w,width);self.assertLessEqual(y+h1,h)

    def test_large_overview_numbers_compact(self):
        g=metrics(tuple(rec(str(i),{"total_tokens":10**17}) for i in range(10)))
        self.assertTrue(card_metric(g,"total",75).startswith("≈"))
        self.assertEqual(g["values"]["total"],10**18)

if __name__=="__main__":unittest.main()
