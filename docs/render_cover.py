"""Generate the original Usage Lens cover (SVG plus PNG), no network or user data.

Optional developer dependency: Pillow. Runtime UI does not use this tool.
The PNG has baked text; SVG uses local system-font fallbacks, no bundled fonts.
"""
from pathlib import Path
import math
import os
from xml.sax.saxutils import escape
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W,H,S=1600,620,2
BASE=Path(__file__).resolve().parent
out=BASE
ink="#F4F8FF";muted="#B3C6E8";blue="#8BB9FF";mint="#79E2D0";violet="#B5ACFF"
font_dir=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
def font(size,bold=False,cjk=False):
    choices=(
        ["msyhbd.ttc","msyh.ttc","simsun.ttc"] if cjk and bold else
        ["msyh.ttc","simsun.ttc"] if cjk else
        ["segoeuib.ttf","msyhbd.ttc","arialbd.ttf"] if bold else ["segoeui.ttf","msyh.ttc","arial.ttf"])
    for n in choices:
        p=font_dir/n
        if p.is_file():
            try:return ImageFont.truetype(str(p),round(size*S))
            except OSError:pass
    for n in ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf","Arial.ttf"):
        try:return ImageFont.truetype(n,round(size*S))
        except OSError:pass
    return ImageFont.load_default()

def rgb(s):
    return tuple(int(s[i:i+2],16) for i in (1,3,5))

def mix(a,b,t):
    return tuple(round(x*(1-t)+y*t) for x,y in zip(a,b))

im=Image.new("RGB",(W*S,H*S))
base=ImageDraw.Draw(im)
a,b=rgb("#091329"),rgb("#192F63")
for x in range(W*S):
    base.line((x,0,x,H*S),fill=mix(a,b,x/(W*S-1)))
glow=Image.new("RGBA",im.size)
gd=ImageDraw.Draw(glow)
gd.ellipse((840*S,-20*S,1580*S,700*S),fill=(54,105,230,65))
gd.ellipse((1150*S,140*S,1495*S,495*S),fill=(65,143,220,50))
glow=glow.filter(ImageFilter.GaussianBlur(86*S))
im=Image.alpha_composite(im.convert("RGBA"),glow).convert("RGB")
draw=ImageDraw.Draw(im,"RGBA")
svg=[
'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="620" viewBox="0 0 1600 620" role="img" aria-labelledby="title desc">',
'<title id="title">Usage Lens · 星澜</title><desc id="desc">Original orbital lens cover for a read-only offline CodeArts usage dashboard. No real usage data.</desc>',
'<defs><linearGradient id="bg" x1="0" x2="1"><stop stop-color="#091329"/><stop offset="1" stop-color="#192F63"/></linearGradient><radialGradient id="halo"><stop stop-color="#3772c9" stop-opacity=".45"/><stop offset="1" stop-color="#3772c9" stop-opacity="0"/></radialGradient></defs>',
'<rect width="1600" height="620" fill="url(#bg)"/><ellipse cx="1230" cy="310" rx="480" ry="350" fill="url(#halo)"/>']
def pos(x,y):return round(x*S),round(y*S)
def rgba(c,alpha=255):return (*rgb(c),alpha) if isinstance(c,str) else c
def line(points,c,width=1,alpha=255):
    p=[pos(x,y) for x,y in points]
    draw.line(p,fill=rgba(c,alpha),width=max(1,round(width*S)),joint="curve")
    pp=" ".join(f"{x:.2f},{y:.2f}" for x,y in points)
    svg.append(f'<polyline points="{pp}" fill="none" stroke="{c}" stroke-width="{width}" stroke-opacity="{alpha/255:.3f}" stroke-linecap="round" stroke-linejoin="round"/>')
def rounded(x,y,w,h,r,fill,outline=None,alpha=255):
    box=(*pos(x,y),*pos(x+w,y+h))
    draw.rounded_rectangle(box,radius=round(r*S),fill=rgba(fill,alpha) if fill else None,outline=rgba(outline) if outline else None,width=max(1,S))
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill or "none"}" fill-opacity="{alpha/255:.3f}"'+(f' stroke="{outline}"' if outline else "")+'/>')
def circle(x,y,r,fill=None,stroke=None,width=1,alpha=255):
    draw.ellipse((*pos(x-r,y-r),*pos(x+r,y+r)),fill=rgba(fill,alpha) if fill else None,outline=rgba(stroke,alpha) if stroke else None,width=max(1,round(width*S)))
    svg.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill or "none"}" stroke="{stroke or "none"}" stroke-width="{width}" opacity="{alpha/255:.3f}"/>')
def orbit(cx,cy,rx,ry,rot,start,end,c,width=1,alpha=255):
    theta=math.radians(rot);points=[]
    for i in range(max(16,int(abs(end-start)/1.5))+1):
        ang=math.radians(start+(end-start)*i/max(16,int(abs(end-start)/1.5)))
        x,y=rx*math.cos(ang),ry*math.sin(ang)
        points.append((cx+x*math.cos(theta)-y*math.sin(theta),cy+x*math.sin(theta)+y*math.cos(theta)))
    line(points,c,width,alpha)
def text(x,y,value,size,c,bold=False,cjk=False):
    draw.text(pos(x,y),value,font=font(size,bold,cjk),fill=rgba(c),anchor="lt")
    family="Microsoft YaHei, PingFang SC, Noto Sans CJK SC, Segoe UI, sans-serif" if cjk else "Segoe UI, Arial, sans-serif"
    svg.append(f'<text x="{x}" y="{y+size*.80:.2f}" font-family="{family}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{c}">{escape(value)}</text>')
def chip(x,y,w,title,accent=blue):
    rounded(x,y,w,42,14,"#203963","#35568D")
    circle(x+21,y+21,4,accent)
    text(x+34,y+12,title,16,ink,True,True)

# Architectural grid, calibration ticks and generous negative space.
for x in range(920,1600,53):
    line([(x,42),(x,578)],"#7694D0",1,15)
for y in range(60,600,53):
    line([(915,y),(1544,y)],"#7694D0",1,15)
line([(86,52),(1512,52)],"#5979B1",1,95)
line([(86,568),(1512,568)],"#5979B1",1,95)
# Brand/typography left.
rounded(85,78,287,41,14,"#1B3059","#345A98")
circle(106,98,5,mint)
text(120,89,"LOCAL-FIRST   /   CODEARTS",17,muted,True)
text(83,148,"Usage Lens",106,ink,True)
text(89,270,"星澜 · 码道本地用量观测站",42,blue,True,True)
text(91,352,"用量有据，数据留在本机。",35,ink,False,True)
text(92,405,"Read-only. Offline. Your data stays yours.",25,muted)
chip(87,483,176,"本地只读",mint)
chip(278,483,171,"无联网",blue)
chip(464,483,199,"MIT LICENSE",violet)
# Orbital lens: the mark is a drawn original, no external logo.
cx,cy=1240,306
circle(cx,cy,194,None,"#7B9FE8",1.2,85)
circle(cx,cy,165,None,"#91B7F5",1.3,125)
circle(cx,cy,130,None,"#75A6F2",1.4,170)
circle(cx,cy,102,None,"#456BAA",2,200)
orbit(cx,cy,186,186,0,-130,-18,blue,4,250)
orbit(cx,cy,186,186,0,32,122,mint,3,245)
orbit(cx,cy,147,147,0,150,243,violet,3,245)
orbit(cx,cy,147,147,0,-47,32,"#B2D5FF",2.4,245)
orbit(cx,cy,213,95,-28,0,360,"#91B7F5",1.5,130)
orbit(cx,cy,213,95,-28,-70,59,"#C0D8FF",3.2,245)
# Original inner lens, optical aperture and reflection.
circle(cx,cy,79,"#213E77","#5D8DDE",2)
circle(cx,cy,62,"#304F90","#83B7FF",2)
circle(cx,cy,43,"#79ADFF")
circle(cx,cy,28,"#B9E3FF")
circle(cx-8,cy-7,12,"#EAF7FF")
orbit(cx,cy,89,89,0,12,290,"#8FDFF4",2.2,240)
orbit(cx,cy,115,115,0,224,329,mint,2.2,235)
# Nodes and restrained reticle ticks.
for x,y,r,c in [(1388,194,7,mint),(1088,393,5.5,blue),(1330,476,4.5,violet),(1104,187,3.5,"#E1F0FF")]:
    circle(x,y,r+8,None,c,1,80);circle(x,y,r,c)
for ang in range(0,360,30):
    rad=math.radians(ang)
    line([(cx+201*math.cos(rad),cy+201*math.sin(rad)),(cx+209*math.cos(rad),cy+209*math.sin(rad))],"#9CBAF0",1,140)
# Compact decorative labels, no actual token amounts.
rounded(988,83,128,35,10,"#1A325D","#3D619F")
circle(1005,100,3.5,blue);text(1017,93,"TOKEN",14,ink,True)
line([(1058,118),(1088,151),(1120,164)],"#6C94D9",1,160)
rounded(1430,440,111,35,10,"#1A325D","#3D619F")
circle(1446,457,3.5,mint);text(1458,450,"CACHE",14,ink,True)
line([(1430,458),(1404,458),(1385,432)],"#6C94D9",1,160)
text(89,584,"USAGE LENS   /   INDEPENDENT LOCAL TELEMETRY DASHBOARD",13,muted,True)
text(1328,584,"OFFLINE DESIGN",13,muted,True)
svg.append("</svg>")
(out/"cover.svg").write_text("\n".join(svg)+"\n",encoding="utf-8")
im.resize((W,H),Image.Resampling.LANCZOS).save(out/"cover.png",optimize=True)
print("COVER_OK",W,H)
