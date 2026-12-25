from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
import json,unittest
from codearts_usage.telemetry import Reader,metrics,safe_snapshot,parse_record,merge,select_rows
def record(n,usage,model=True,synthetic=False,**kw):
    r={"id":n,"role":"Assistant","timestamp":"2026-01-15T14:30:00+08:00","synthetic":synthetic,"token_usage":usage,**kw}
    if model:r["model_ref"]={"provider_id":"fixture","model_id":"fixture-alpha"}
    return r
def line(r):return json.dumps(r,ensure_ascii=True).encode("ascii")+b"\n"
class TestReader(unittest.TestCase):
    def test_duplicates_and_privacy(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"fictional";p.mkdir()
            u={"prompt_tokens":100,"completion_tokens":20,"total_tokens":120,"reasoning_tokens":5,"cached_tokens":80}
            (p/"full.jsonl").write_bytes(line(record("a",u,content={"SinglePart":{"Text":{"text":"HIDDEN_BODY"}}}))+line(record("b",{"prompt_tokens":20,"completion_tokens":0,"total_tokens":20}))+line(record("c",None,synthetic=True)))
            (p/"index.jsonl").write_bytes(line(record("a",u,False,offset=0,len=2))+line(record("b",{"prompt_tokens":20,"completion_tokens":0,"total_tokens":20},False))+line(record("c",None,False,True))+b"{bad")
            r=Reader(Path(tmp));s=r.refresh();g=metrics(s.rows)
            self.assertEqual((len(s.rows),s.duplicates,s.incomplete),(2,3,1))
            self.assertEqual(g["values"]["total"],140);self.assertEqual(g["cache_rate"],80)
            self.assertEqual(g["cache_rate_samples"],1);self.assertIsNone(g["values"]["cache_write"])
            self.assertEqual(g["values"]["reasoning"],5);self.assertEqual(g["counts"]["reasoning"],1)
            out=json.dumps(safe_snapshot(s));self.assertNotIn("HIDDEN_BODY",out);self.assertNotIn("fictional",out);self.assertIn("fixture-alpha",out)
            again=r.refresh();self.assertEqual(again.rows,s.rows);self.assertEqual(again.bytes_read,0);self.assertEqual(again.reused_files,2)
    def test_append_partial_recovery(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"file.jsonl";p.write_bytes(line(record("a",{"total_tokens":100}))+b'{"id":"')
            r=Reader(Path(tmp));first=r.refresh()
            self.assertEqual(first.incomplete,1);self.assertEqual(len(first.rows),1)
            with p.open("ab") as f:f.write(b'b","role":"Assistant","token_usage":{"total_tokens":20}}\n')
            latest=r.refresh()
            self.assertEqual((len(latest.rows),latest.incomplete,latest.incremental_files),(2,0,1))
            self.assertLess(latest.bytes_read,p.stat().st_size)
    def test_valid_tail_then_newline(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"a.jsonl";p.write_bytes(line(record("a",{"total_tokens":2})).rstrip())
            r=Reader(Path(tmp));self.assertEqual(len(r.refresh().rows),1)
            with p.open("ab") as f:f.write(b"\n")
            s=r.refresh();self.assertEqual(len(s.rows),1);self.assertEqual(s.duplicates,0)
    def test_rewrite_truncate_delete(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"a.jsonl";p.write_bytes(line(record("a",{"total_tokens":1})))
            r=Reader(Path(tmp));r.refresh()
            p.write_bytes(line(record("a",{"total_tokens":2})));s=r.refresh(force=True)
            self.assertEqual(metrics(s.rows)["values"]["total"],2)
            p.write_bytes(b"");self.assertEqual(len(r.refresh().rows),0)
            p.write_bytes(line(record("b",{"total_tokens":4})));self.assertEqual(len(r.refresh().rows),1)
            p.unlink();self.assertEqual(len(r.refresh().rows),0)
    def test_same_id_different_sessions(self):
        with TemporaryDirectory() as tmp:
            for x in ("s1","s2"):
                p=Path(tmp)/x;p.mkdir();(p/"a.jsonl").write_bytes(line(record("same",{"total_tokens":1})))
            s=Reader(Path(tmp)).refresh();self.assertEqual(len(s.rows),2);self.assertEqual(metrics(s.rows)["sessions"],2)
    def test_merge_priority_and_explicit_markers(self):
        a=parse_record(line(record("a",{"total_tokens":100},False,offset=3,len=7)),"S").request
        b=parse_record(line(record("a",{"total_tokens":101})),"S").request
        c,conf=merge(a,b);self.assertTrue(conf);self.assertEqual(c.counts()["total"],101);self.assertEqual(c.model,"fixture-alpha")
        d=parse_record(b'{"id":"c","event":"context_compacted"}',"S");self.assertIsNotNone(d.compact)
        e=parse_record(line(record("e",{},content={"SinglePart":{"Text":{"text":"compaction"}}})),"S");self.assertIsNone(e.compact)
    def test_zero_invalid_subset_and_filter(self):
        a=parse_record(line(record("a",{"prompt_tokens":0,"cached_tokens":0})),"A").request
        b=parse_record(line(record("b",{"prompt_tokens":10,"cached_tokens":15})),"B").request
        g=metrics((a,b));self.assertEqual(g["sessions"],2);self.assertIsNone(g["cache_rate"]);self.assertEqual(g["cache_rate_samples"],1);self.assertIsNone(g["values"]["reasoning"])
        secret=parse_record(b'{"id":"z","role":"Assistant","model_ref":{"model_id":"sk-fake-private-key"}}',"s")
        self.assertEqual(secret.request.model,"未知")
        now=datetime.fromisoformat("2026-01-15T15:00:00+08:00")
        self.assertEqual(len(select_rows((a,b),"近24小时",now)),2)
        self.assertEqual(len(select_rows((a,b),"近24小时",datetime.fromisoformat("2026-01-17T15:00:00+08:00"))),0)
    def test_missing_root(self):
        with TemporaryDirectory() as tmp:self.assertFalse(Reader(Path(tmp)/"not-present").refresh().root_exists)
if __name__=="__main__":unittest.main()
