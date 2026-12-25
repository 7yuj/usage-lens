"""Shared vector layout: live Tk Canvas and optional synthetic Pillow preview."""
from dataclasses import dataclass
from .telemetry import metrics, daily_trend, model_groups
import math

@dataclass(frozen=True)
class Theme:
    bg:str; card:str; edge:str; shadow:str; ink:str; muted:str; blue:str; pale:str
    teal:str; teal_pale:str; purple:str; purple_pale:str; amber:str; amber_pale:str
    nav:str; nav_hi:str; nav_text:str; nav_muted:str; hero:str; hero_ring:str; grid:str

LIGHT=Theme("#F1F4FA","#FFFFFF","#E4EAF4","#E7ECF5","#172642","#74839B","#4167E8","#ECF1FF",
            "#0B9B8F","#E3F6F1","#8058D7","#F1ECFD","#B9781A","#FFF4DE",
            "#15223B","#253D66","#EFF5FF","#91A6C6","#203A79","#4164A4","#EBEFF6")
DARK=Theme("#111A29","#1B2940","#2D3E59","#0F1725","#EDF4FF","#A5B5CE","#82A4FF","#283D68",
           "#64DBBE","#1D494C","#B5A1FF","#3B315A","#FFD28B","#51432E",
           "#111B2D","#283F65","#F1F6FF","#92A7C5","#203C7B","#4565A6","#2D3C54")
NAV=[("overview","概览","用量总览"),("models","模型分组","模型分析"),("recent","请求记录","响应明细"),("diagnostics","诊断 / 隐私","数据诊断")]
SCOPES=[("全部","全部"),("今日","今日"),("近24小时","24h"),("近7天","7天")]
def fmt(n):return "—" if n is None else f"{n:,}"
def compact(n):
    if n is None:return "—"
    return f"{n/1e9:.2f}B" if n>=1e9 else f"{n/1e6:.2f}M" if n>=1e6 else f"{n/1e3:.1f}K" if n>=1e3 else str(n)
def metric(g,k):return fmt(g["values"][k])+(" *" if g["values"][k] is not None and g["counts"][k]<g["requests"] else "")
def hit_rate(g):return "—" if g["cache_rate"] is None else f"{g['cache_rate']:.1f}%"+(" *" if g["cache_rate_samples"]<g["requests"] else "")
def fit(value,w,size,min_size=13):
    return max(min_size,min(size,int(w/max(1,len(value)*.64))))
def card_metric(g,key,space):
    # Keep exact integer in model/request tables, abbreviate only if it cannot
    # physically fit on a tiny overview card (explicit approximately marker).
    value=metric(g,key);n=g["values"][key]
    if n is not None and len(value)*.64*13>space:
        return "≈"+compact(n)+(" *" if g["counts"][key]<g["requests"] else "")
    return value
def rounded(r,x,y,w,h,t,radius=15):
    r.rr(x,y+3,w,h,radius,t.shadow);r.rr(x,y,w,h,radius,t.card,t.edge)
def glyph(r,x,y,key,c,size=18):
    # Original abstract geometric symbols, not an external logo.
    s=size/18
    def pt(a,b):return (x+a*s,y+b*s)
    if key=="overview":
        for a,b in ((1,1),(10,1),(1,10),(10,10)):r.rr(x+a*s,y+b*s,6*s,6*s,1.5*s,c)
    elif key=="models":
        for a,b,h in ((2,11,6),(8,7,10),(14,2,15)):r.rr(x+a*s,y+b*s,3*s,h*s,1*s,c)
    elif key=="recent":
        for j in (3,9,15):r.circle(x+2*s,y+j*s,1.4*s,c);r.line([pt(6,j),pt(17,j)],c,1.8*s)
    elif key=="diagnostics":
        r.line([pt(9,1),pt(16,4),pt(15,12),pt(9,17),pt(3,12),pt(2,4),pt(9,1)],c,1.6*s)
        r.line([pt(6,9),pt(8,11),pt(12,6)],c,1.8*s)
    elif key in ("input","output"):
        up=key=="output";r.line([pt(9,3),pt(9,15)],c,1.9*s)
        if up:r.line([pt(4,8),pt(9,3),pt(14,8)],c,1.9*s)
        else:r.line([pt(4,10),pt(9,15),pt(14,10)],c,1.9*s)
    elif key=="reasoning":
        r.circle(x+9*s,y+9*s,6.5*s,None,c,1.6*s);r.line([pt(9,5),pt(9,9),pt(12,11)],c,1.7*s)
    elif key=="cache_read":
        r.arc(x+2*s,y+2*s,14*s,14*s,20,290,c,2*s);r.line([pt(13,2),pt(16,5),pt(12,6)],c,1.6*s)
    elif key=="cache_write":
        r.rr(x+2*s,y+3*s,14*s,12*s,2*s,None,c);r.line([pt(9,6),pt(9,12)],c,1.7*s);r.line([pt(6,9),pt(12,9)],c,1.7*s)
    else:
        r.circle(x+9*s,y+9*s,6.5*s,None,c,1.6*s);r.line([pt(5,9),pt(8,12),pt(13,6)],c,1.8*s)

def sidebar(r,w,h,t,page,demo,collapsed):
    r.rr(0,0,w,h,0,t.nav)
    cx=36 if collapsed else 39;cy=43
    r.circle(cx,cy,23,"#263D67")
    r.circle(cx,cy,14,None,"#83A8FF",1.4);r.circle(cx,cy,7,"#83D3F8")
    r.arc(cx-19,cy-19,38,38,-45,215,"#B6CBFF",1.4);r.circle(cx+16,cy-11,3,"#78E0D1")
    if not collapsed:
        r.text(72,34,"USAGE LENS",t.nav_text,15,True)
        r.text(72,55,"星澜 · 本地观测",t.nav_muted,11)
        r.text(21,108,"工作台",t.nav_muted,11,True)
    y=133
    for k,name,_ in NAV:
        active=k==page;tag="nav_"+k
        if active:r.rr(10,y,w-20,44,11,t.nav_hi,tag=tag);r.rr(10,y+8,3,28,2,"#8AADFF",tag=tag)
        else:r.rr(10,y,w-20,44,11,t.nav,tag=tag)
        glyph(r,24,y+13,k,"#A9C7FF" if active else t.nav_muted,18)
        if not collapsed:r.text(55,y+13,name,t.nav_text if active else t.nav_muted,14,active,tag=tag)
        r.hit(tag,(10,y,w-20,44));y+=53
    if not collapsed and h>460:
        r.rr(13,h-105,w-26,80,13,"#1C2E4D","#2A426B")
        r.circle(29,h-84,4,"#78E0D1" if not demo else "#F4C87A")
        r.text(42,h-91,"DEMO" if demo else "LOCAL ONLY",t.nav_text,11,True)
        r.text(24,h-67,"合成样例" if demo else "仅本地 · 无遥测",t.nav_muted,12)
        r.text(24,h-49,"v0.3.1 / 观测站",t.nav_muted,10)

def header(r,w,h,t,page,scope,stamp,demo,dark,busy=False):
    r.rr(0,0,w,h,0,t.bg)
    r.text(22,16,"星澜  /  "+next(n for k,n,_ in NAV if k==page),t.muted,11,True)
    r.text(22,34,next(n for k,_,n in NAV if k==page),t.ink,25,True)
    if w>=850:r.text(22,65,"本机日志 · 安全只读",t.muted,12)
    # Controls wrap to second row on narrow windows, keeping exact hit regions.
    y=24 if w>=820 else 78
    narrow=w<480
    sx=w-457 if w>=820 else 16 if narrow else 22
    scope_w=max(120,w-170) if narrow else 224
    step=(scope_w-8)/4;segment=step-2
    theme_w=56 if narrow else 65;refresh_w=62 if narrow else 76
    space=9 if narrow else 11
    r.rr(sx,y,scope_w,35,10,t.card,t.edge)
    for i,(key,name) in enumerate(SCOPES):
        xx=sx+3+i*step;tag="scope_"+key
        # Preserve original spacing at standard sizes.
        if not narrow:xx=sx+3+i*54;segment=52
        r.rr(xx,y+3,segment,29,8,t.pale if scope==key else t.card,tag=tag)
        r.text(xx+segment/2,y+17,name,t.blue if scope==key else t.muted,12,scope==key,"center",tag)
        r.hit(tag,(xx,y+3,segment,29))
    xx=sx+scope_w+space
    r.rr(xx,y,theme_w,35,10,t.card,t.edge,tag="theme");r.text(xx+theme_w/2,y+17,"浅色" if dark else "深色",t.ink,12,False,"center","theme");r.hit("theme",(xx,y,theme_w,35))
    xx+=theme_w+(9 if narrow else 10)
    r.rr(xx,y,refresh_w,35,10,t.blue,tag="refresh");r.text(xx+refresh_w/2,y+17,"读取中" if busy else "刷新", "#FFFFFF" if not dark else "#132443",12,True,"center","refresh");r.hit("refresh",(xx,y,refresh_w,35))
    if w>=820:
        r.circle(w-132,72,4,t.amber if demo else t.teal)
        r.text(w-121,65,"合成样例" if demo else "10 秒刷新",t.muted,10)
        r.text(w-18,65,stamp or "等待",t.muted,10,False,"ne")
    elif w>=480:
        r.text(w-18,21,"合成演示" if demo else "本地 · 实时",t.amber if demo else t.teal,11,True,"ne")

def tiny(r,x,y,w,h,t,title,key,g,accent,pale,kind=None):
    rounded(r,x,y,w,h,t,14)
    r.rr(x+13,y+14,31,31,9,pale);glyph(r,x+19,y+20,kind or key,accent,18)
    r.text(x+53,y+14,title,t.muted,11,True)
    if key=="usage_requests":
        value=fmt(g["usage_requests"]);coverage=f"{g['usage_requests']} / {g['requests']} 有统计字段"
    else:
        value=card_metric(g,key,w-64);coverage=f"{g['counts'][key]} / {g['requests']} 有字段" if g["counts"][key] else "日志未记录字段"
    r.text(x+53,y+29,value,t.ink,fit(value,w-64,23),True)
    r.text(x+14,y+h-21,coverage,t.muted,11)

def hero(r,x,y,w,h,t,g):
    r.rr(x,y+5,w,h,18,t.shadow);r.rr(x,y,w,h,18,t.hero)
    r.text(x+20,y+19,"TOKEN  OVERVIEW", "#AFC6FF",11,True)
    orbit=w>=405
    value=card_metric(g,"total",w-(145 if orbit else 45))
    if orbit:
        cx=x+w-91;cy=y+70
        r.circle(cx,cy,53,None,t.hero_ring,1.2);r.circle(cx,cy,39,None,"#6387CB",1.3)
        r.arc(cx-57,cy-57,114,114,-110,62,"#9CBDFF",2.8)
        r.arc(cx-30,cy-30,60,60,12,215,"#78D4F8",2)
        r.circle(cx,cy,15,"#719DFF");r.circle(cx,cy,7,"#D0EAFF")
        r.circle(cx+54,cy-17,4.2,"#97EADC");r.circle(cx-27,cy+21,3,"#B4CFFF")
    r.text(x+20,y+42,value,"#FFFFFF",fit(value,w-(145 if orbit else 45),35,17),True)
    r.text(x+20,y+86,f"记录总 Token · {g['counts']['total']}/{g['requests']} 条覆盖", "#BDD0F7",12)
    gap=10;chipw=min(166,(w-50-gap)/2)
    for i,(name,n) in enumerate((("响应记录",g["requests"]),("有响应会话",g["sessions"]))):
        xx=x+20+i*(chipw+gap);r.rr(xx,y+h-45,chipw,29,8,"#304C8E")
        r.text(xx+9,y+h-39,name,"#C8D9FC",10);r.text(xx+chipw-9,y+h-40,fmt(n),"#FFFFFF",12,True,"ne")

def cache(r,x,y,w,h,t,g):
    rounded(r,x,y,w,h,t,18)
    r.text(x+17,y+16,"缓存命中率",t.ink,15,True)
    r.text(x+17,y+42,"有效样本为分母",t.muted,11)
    ratio=g["cache_rate"];value=hit_rate(g)
    if w>=270:
        cx=x+w-65;cy=y+76;rad=40
        r.circle(cx,cy,rad,None,t.grid,10)
        if ratio is not None and ratio>0:r.arc(cx-rad,cy-rad,2*rad,2*rad,-90,-90+3.6*min(100,ratio),t.teal,10)
        r.text(cx,cy,"—" if ratio is None else f"{ratio:.1f}%",t.ink,14,True,"center")
        r.text(x+17,y+67,value,t.teal,fit(value,w-124,28),True)
    else:r.text(x+17,y+67,value,t.teal,26,True)
    r.text(x+17,y+h-43,f"{g['cache_rate_samples']} / {g['requests']} 条有效配对",t.muted,11)
    r.text(x+17,y+h-25,"* 缺失样本不计作零",t.muted,10)

def trend_chart(r,x,y,w,h,t,rows):
    rounded(r,x,y,w,h,t);r.text(x+16,y+15,"用量趋势",t.ink,15,True)
    r.text(x+16,y+36,"最近 12 个有记录日期",t.muted,11)
    r.circle(x+w-137,y+26,4,t.blue);r.text(x+w-128,y+20,"输入",t.muted,10)
    r.circle(x+w-74,y+26,4,t.purple);r.text(x+w-65,y+20,"输出",t.muted,10)
    items=daily_trend(rows)
    if not items:r.text(x+w/2,y+h/2,"当前范围暂无数据",t.muted,13,False,"center");return
    l=x+55;right=x+w-20;top=y+65;bottom=y+h-32;mx=max((i+o for _,i,o in items),default=0) or 1
    for j in range(5):
        yy=bottom-(bottom-top)*j/4;r.line([(l,yy),(right,yy)],t.grid,1);r.text(l-8,yy,compact(round(mx*j/4)),t.muted,10,False,"e")
    step=(right-l)/len(items);scale=(bottom-top)/mx
    for i,(day,inn,out) in enumerate(items):
        cx=l+step*(i+.5);bar=min(step*.54,38);hi=inn*scale;ho=out*scale
        if hi>0:r.rr(cx-bar/2,bottom-hi,bar,max(1,hi),min(5,hi/2),t.blue)
        if ho>0:r.rr(cx-bar/2,bottom-hi-ho,bar,max(1,ho),min(5,ho/2),t.purple)
        if len(items)<=7 or i%2==0:r.text(cx,bottom+11,day[5:],t.muted,9,False,"n")

def model_chart(r,x,y,w,h,t,rows):
    rounded(r,x,y,w,h,t);r.text(x+16,y+15,"模型分布",t.ink,15,True);r.text(x+16,y+36,"日志模型标签 · 按总量排序",t.muted,11)
    groups=model_groups(rows)[:4]
    if not groups:r.text(x+w/2,y+h/2,"当前范围暂无模型",t.muted,13,False,"center");return
    colors=[t.blue,t.teal,t.purple,t.amber];mx=max((a["values"]["total"] or 0 for _,_,a in groups),default=0)
    gap=min(46,max(32,(h-66)/len(groups)))
    for i,(p,m,g) in enumerate(groups):
        yy=y+62+i*gap;n=g["values"]["total"];chars=max(9,min(23,int((w-100)/7)));name=m[:chars]+("…" if len(m)>chars else "")
        r.text(x+16,yy,name,t.ink,12,True);r.text(x+w-16,yy,compact(n),t.muted,11,False,"ne")
        track=w-32;r.rr(x+16,yy+20,track,8,4,t.grid)
        if n is not None and mx:r.rr(x+16,yy+20,max(1,track*n/mx),8,4,colors[i])

def overview(r,w,t,s,rows):
    g=metrics(rows);m=20;gap=14;avail=max(200,w-2*m);y=10
    if avail>=740:
        left=round(avail*.60);hero(r,m,y,left,160,t,g);cache(r,m+left+gap,y,avail-left-gap,160,t,g);y+=174
    else:
        hero(r,m,y,avail,150,t,g);y+=164;cache(r,m,y,avail,150,t,g);y+=164
    specs=[("输入 Token","input",t.blue,t.pale),("输出 Token","output",t.purple,t.purple_pale),
           ("推理 Token","reasoning",t.purple,t.purple_pale),("缓存命中 Token","cache_read",t.teal,t.teal_pale),
           ("缓存创建 Token","cache_write",t.amber,t.amber_pale),("含用量记录","usage_requests",t.blue,t.pale)]
    cols=3 if avail>=690 else 2 if avail>=430 else 1;cw=(avail-(cols-1)*gap)/cols
    for i,(name,k,a,pale) in enumerate(specs):tiny(r,m+(i%cols)*(cw+gap),y+(i//cols)*94,cw,82,t,name,k,g,a,pale)
    y+=math.ceil(len(specs)/cols)*94
    if avail>=740:
        left=round(avail*.60);trend_chart(r,m,y,left,244,t,rows);model_chart(r,m+left+gap,y,avail-left-gap,244,t,rows);y+=258
    else:
        trend_chart(r,m,y,avail,240,t,rows);y+=254;model_chart(r,m,y,avail,244,t,rows);y+=258
    # Compact diagnostic band, not a new tab or intrusive pop-up.
    rounded(r,m,y,avail,56,t,13)
    values=[("来源文件",s.files if s.root_exists else "未找到"),("去重",s.duplicates),("解析载荷",compact(s.bytes_read)+"B"),("异常",s.malformed+s.incomplete+s.oversized+s.unreadable)]
    for j,(name,n) in enumerate(values):
        xx=m+14+(avail-24)*j/4;r.text(xx,y+10,name,t.muted,10);r.text(xx,y+27,str(n),t.ink,14,True)
    return y+74
