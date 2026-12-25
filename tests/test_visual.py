import unittest
from pathlib import Path
from codearts_usage.telemetry import Reader
from codearts_usage.visual import sidebar,header,overview,LIGHT,DARK
class CanvasProbe:
    def __init__(self):self.regions={};self.commands=[]
    def hit(self,tag,rect):self.regions[tag]=rect
    def __getattr__(self,key):
        def cmd(*args,**kw):self.commands.append((key,args,kw))
        return cmd
class VisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo=Reader(Path(__file__).resolve().parent.parent/"examples"/"sessions").refresh()
    def test_navigation_hitboxes(self):
        for width,collapsed in ((209,False),(72,True)):
            p=CanvasProbe();sidebar(p,width,860,LIGHT,"overview",True,collapsed)
            self.assertEqual(len(p.regions),4)
            for x,y,w,h in p.regions.values():self.assertGreaterEqual(x,0);self.assertLessEqual(x+w,width);self.assertGreater(h,20)
    def test_control_layout(self):
        for width,height in ((1151,94),(908,94),(640,120),(480,120)):
            p=CanvasProbe();header(p,width,height,DARK,"overview","全部","DEMO",True,True)
            self.assertEqual(len(p.regions),6)
            rs=list(p.regions.values())
            for x,y,w,h in rs:
                self.assertGreaterEqual(x,0);self.assertLessEqual(x+w,width);self.assertLessEqual(y+h,height)
            for i,(x,y,w,h) in enumerate(rs):
                for X,Y,W,H in rs[i+1:]:
                    self.assertFalse(x<X+W and X<x+w and y<Y+H and Y<y+h)
    def test_overview_layout_and_demo(self):
        for theme in (LIGHT,DARK):
            for width in (1139,896,630,420):
                p=CanvasProbe();height=overview(p,width,theme,self.demo,self.demo.rows)
                self.assertGreater(height,500)
                rects=[a for k,a,_ in p.commands if k=="rr"]
                for x,y,w,h,*_ in rects:
                    self.assertGreaterEqual(x,-0.01);self.assertLessEqual(x+w,width+0.01);self.assertLessEqual(y+h,height+0.01)
                text=[a[2] for k,a,_ in p.commands if k=="text"]
                self.assertIn("TOKEN  OVERVIEW",text)
                self.assertTrue(any("缓存" in str(x) for x in text))
if __name__=="__main__":unittest.main()
