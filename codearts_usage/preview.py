"""Render exact shared overview drawing commands with synthetic data, never Desktop capture."""
from pathlib import Path
from .telemetry import Reader
from .visual import LIGHT,DARK,sidebar,header,overview
from .painters import PillowPainter

def render_demo_previews(base=None):
    from PIL import Image
    base=Path(base) if base else Path(__file__).resolve().parent.parent
    snap=Reader(base/"examples"/"sessions").refresh()
    assert snap.root_exists and snap.rows
    outputs=[]
    for name,t,w,h,dark in (("preview-light.png",LIGHT,1360,860,False),("preview-dark.png",DARK,1360,860,True),("preview-compact.png",LIGHT,980,860,False)):
        scale=2;img=Image.new("RGB",(w*scale,h*scale),t.bg)
        collapsed=w<1040;sw=72 if collapsed else 209;body=w-sw;hh=94 if body>=820 else 120
        sidebar(PillowPainter(img,(0,0),scale),sw,h,t,"overview",True,collapsed)
        header(PillowPainter(img,(sw,0),scale),body,hh,t,"overview","全部","DEMO",True,dark)
        content=overview(PillowPainter(img,(sw,hh),scale),body-12,t,snap,snap.rows)
        img=img.resize((w,h),Image.Resampling.LANCZOS)
        path=base/"docs"/name
        # This is a deterministic derived preview, and contains only fixture data.
        img.save(path,optimize=True)
        outputs.append((name,w,h,content))
    return outputs
