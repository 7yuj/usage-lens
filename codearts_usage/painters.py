"""Vector renderer adapters. Pillow is optional and used only for synthetic previews."""
from functools import lru_cache
import os
from pathlib import Path

class TkPainter:
    def __init__(self,canvas,scale=1.0):
        self.c=canvas;self.s=scale;self.regions={}
    def p(self,v):return v*self.s
    def rr(self,x,y,w,h,radius,fill,stroke=None,tag=None):
        if w<=0 or h<=0:return
        x1,y1,x2,y2=map(self.p,(x,y,x+w,y+h));r=self.p(max(0,min(radius,w/2,h/2)))
        kw={"fill":fill or "","outline":stroke or "","width":max(1,self.s),"tags":(tag,) if tag else ()}
        if r<1:self.c.create_rectangle(x1,y1,x2,y2,**kw);return
        self.c.create_polygon(x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1,
                              smooth=True,splinesteps=24,**kw)
    def circle(self,x,y,r,fill,stroke=None,width=1,tag=None):
        self.c.create_oval(*map(self.p,(x-r,y-r,x+r,y+r)),fill=fill or "",outline=stroke or "",width=max(1,self.p(width)),tags=(tag,) if tag else ())
    def arc(self,x,y,w,h,start,end,color,width=1):
        self.c.create_arc(*map(self.p,(x,y,x+w,y+h)),start=-start,extent=-(end-start),style="arc",outline=color,width=max(1,self.p(width)))
    def line(self,pts,color,width=1):
        self.c.create_line(*[self.p(v) for p in pts for v in p],fill=color,width=max(1,self.p(width)),capstyle="round",joinstyle="round")
    def text(self,x,y,t,color,size=12,bold=False,anchor="nw",tag=None):
        self.c.create_text(self.p(x),self.p(y),text=str(t),fill=color,anchor=anchor,font=("Microsoft YaHei UI",-max(8,round(self.p(size))),"bold" if bold else "normal"),tags=(tag,) if tag else ())
    def hit(self,tag,rect):self.regions[tag]=(tuple(self.p(x) for x in rect))

class PillowPainter:
    """A device-independent render mirror, not a screen capture. No personal logs."""
    def __init__(self,image,origin=(0,0),scale=2):
        from PIL import ImageDraw
        self.image=image;self.draw=ImageDraw.Draw(image);self.ox,self.oy=origin;self.s=scale;self.regions={}
    def xy(self,x,y):return (round((x+self.ox)*self.s),round((y+self.oy)*self.s))
    @staticmethod
    @lru_cache(maxsize=100)
    def font(size,bold):
        from PIL import ImageFont
        fonts=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for name in (("msyhbd.ttc","msyh.ttc","segoeuib.ttf") if bold else ("msyh.ttc","segoeui.ttf","msyhbd.ttc")):
            path=fonts/name
            if path.is_file():
                try:return ImageFont.truetype(str(path),size)
                except OSError:pass
        return ImageFont.truetype("DejaVuSans.ttf",size)
    def rr(self,x,y,w,h,radius,fill,stroke=None,tag=None):
        if w<=0 or h<=0:return
        b=(*self.xy(x,y),*self.xy(x+w,y+h))
        self.draw.rounded_rectangle(b,radius=round(max(0,min(radius,w/2,h/2))*self.s),fill=fill,outline=stroke,width=max(1,round(self.s)))
    def circle(self,x,y,r,fill,stroke=None,width=1,tag=None):
        self.draw.ellipse((*self.xy(x-r,y-r),*self.xy(x+r,y+r)),fill=fill,outline=stroke,width=max(1,round(width*self.s)))
    def arc(self,x,y,w,h,start,end,color,width=1):
        self.draw.arc((*self.xy(x,y),*self.xy(x+w,y+h)),start=start,end=end,fill=color,width=max(1,round(width*self.s)))
    def line(self,pts,color,width=1):
        self.draw.line([self.xy(*p) for p in pts],fill=color,width=max(1,round(width*self.s)),joint="curve")
    def text(self,x,y,t,color,size=12,bold=False,anchor="nw",tag=None):
        mapping={"nw":"lt","w":"lm","e":"rm","ne":"rt","n":"mt","center":"mm","s":"mb","sw":"lb","se":"rb"}
        f=self.font(max(8,round(size*self.s)),bold)
        self.draw.text(self.xy(x,y),str(t),fill=color,font=f,anchor=mapping.get(anchor,"lt"))
    def hit(self,tag,rect):self.regions[tag]=rect
