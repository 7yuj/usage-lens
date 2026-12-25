"""Live desktop UI for Usage Lens v3; runtime requires only Tkinter."""
from datetime import datetime
import ctypes,sys,queue,threading,tkinter as tk
from tkinter import ttk
from .telemetry import Snapshot,metrics,model_groups,select_rows
from .visual import LIGHT,DARK,NAV,SCOPES,overview,sidebar,header,metric,hit_rate,fmt
from .painters import TkPainter

def configure_dpi():
    if sys.platform=="win32":
        try:ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except (AttributeError,OSError):
            try:ctypes.windll.user32.SetProcessDPIAware()
            except (AttributeError,OSError):pass

class Dashboard:
    def __init__(self,root,reader,demo=False,auto=True):
        self.root=root;self.reader=reader;self.demo=demo;self.dark=False;self.theme=LIGHT
        self.state=Snapshot();self.selected="overview";self.scope="全部";self.stamp=""
        self.q=queue.Queue();self.busy=False;self.aliases={};self.draw_pending=False;self.prev_rows=None
        self.closed=False;self.draw_job=None;self.tick_job=None;self.poll_job=None;self.focus_job=None
        self.model_search=tk.StringVar();self.recent_search=tk.StringVar()
        self.scale=max(1,min(2,float(root.tk.call("tk","scaling"))/1.333))
        root.title("Usage Lens · 星澜"+(" · 合成演示" if demo else " · CodeArts 本地监控"))
        sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        width=min(round(1380*self.scale),max(800,sw-44));height=min(round(850*self.scale),max(600,sh-95))
        root.geometry(f"{width}x{height}");root.minsize(min(round(880*self.scale),sw-44),min(round(620*self.scale),sh-95))
        self.side=tk.Canvas(root,highlightthickness=0,bg=self.theme.nav,takefocus=True,borderwidth=0);self.side.pack(side="left",fill="y")
        self.body=tk.Frame(root,bg=self.theme.bg);self.body.pack(side="left",fill="both",expand=True)
        self.top=tk.Canvas(self.body,highlightthickness=0,bg=self.theme.bg,takefocus=True,borderwidth=0);self.top.pack(fill="x")
        self.host=tk.Frame(self.body,bg=self.theme.bg);self.host.pack(fill="both",expand=True)
        self.side.bind("<Button-1>",lambda e:self.click(e,self.side_regions))
        self.top.bind("<Button-1>",lambda e:self.click(e,self.top_regions))
        self.side.bind("<Motion>",lambda e:self.hover(e,self.side_regions,self.side));self.top.bind("<Motion>",lambda e:self.hover(e,self.top_regions,self.top))
        self.side_regions={};self.top_regions={};self.pages={}
        self.style();self.build_pages()
        self.model_search.trace_add("write",lambda *_:self.populate_models())
        self.recent_search.trace_add("write",lambda *_:self.populate_recent())
        root.bind("<Configure>",self.resized)
        self.body.bind("<Configure>",lambda _:self.schedule_draw())
        self.main_canvas.bind("<Configure>",lambda _:self.schedule_draw())
        root.bind("<Control-r>",lambda _:self.refresh(force=True))
        root.bind("<Control-t>",lambda _:self.toggle_theme())
        for i,(key,_,_) in enumerate(NAV,1):root.bind(f"<Control-Key-{i}>",lambda _,k=key:self.select_page(k))
        root.bind("<Control-f>",lambda _:self.focus_search())
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.schedule_draw()
        if auto:
            self.refresh();self.poll_job=root.after(160,self.poll);self.tick_job=root.after(10000,self.tick)

    def px(self,n):return round(n*self.scale)
    def font(self,size,bold=False):return ("Microsoft YaHei UI",-max(9,self.px(size)),"bold" if bold else "normal")
    def style(self):
        t=self.theme;self.root.configure(bg=t.bg);self.side.configure(bg=t.nav);self.body.config(bg=t.bg);self.top.config(bg=t.bg);self.host.config(bg=t.bg)
        style=ttk.Style(self.root);style.theme_use("clam")
        style.configure("Lens.Treeview",background=t.card,fieldbackground=t.card,foreground=t.ink,font=self.font(12),rowheight=self.px(35),borderwidth=0)
        style.configure("Lens.Treeview.Heading",background=t.pale,foreground=t.blue,font=self.font(11,True),relief="flat",padding=(7,8))
        style.map("Lens.Treeview",background=[("selected",t.pale)],foreground=[("selected",t.ink)])
        for name in ("Vertical.TScrollbar","Horizontal.TScrollbar"):
            style.configure(name,troughcolor=t.bg,background=t.edge,borderwidth=0,arrowcolor=t.muted)

    def panel(self,p,bg=None):return tk.Frame(p,bg=bg or self.theme.bg)
    def text(self,p,s,color=None,size=12,bold=False,bg=None,**kw):
        return tk.Label(p,text=s,fg=color or self.theme.ink,bg=bg or self.theme.card,font=self.font(size,bold),**kw)

    def build_pages(self):
        # These widgets belong only to this app. Theme switching rebuilds its pages.
        for p in self.pages.values():p.destroy()
        self.pages={};t=self.theme
        p=self.panel(self.host);self.pages["overview"]=p
        self.main_canvas=tk.Canvas(p,bg=t.bg,highlightthickness=0,borderwidth=0)
        sc=ttk.Scrollbar(p,command=self.main_canvas.yview);sc.pack(side="right",fill="y")
        self.main_canvas.config(yscrollcommand=sc.set);self.main_canvas.pack(side="left",fill="both",expand=True)
        self.main_canvas.bind("<MouseWheel>",lambda e:self.main_canvas.yview_scroll(-int(e.delta/120),"units"))
        self.main_canvas.bind("<Configure>",lambda _:self.schedule_draw())
        self.models,self.model_entry,self.model_summary=self.table_page("models","模型分组","当前范围 · 日志模型标签并非真实路由",self.model_search,
            [("model","模型标签",175),("provider","供应方",106),("count","响应",63),("total","总 Token",108),("input","输入",100),("output","输出",88),("reason","推理",88),("read","命中缓存",98),("write","创建缓存",96),("rate","命中率",80)])
        self.recent,self.recent_entry,self.recent_summary=self.table_page("recent","响应明细","当前时间筛选 · 最近 200 条非合成助手记录",self.recent_search,
            [("time","时间",126),("session","会话",60),("model","模型标签",170),("input","输入",96),("output","输出",86),("reason","推理",90),("read","命中缓存",100),("write","创建缓存",100),("total","总 Token",108)])
        diag=self.panel(self.host);self.pages["diagnostics"]=diag
        box=self.panel(diag,t.card);box.pack(fill="both",expand=True,padx=self.px(20),pady=(self.px(8),self.px(18)))
        self.text(box,"  数据诊断 · 本机只读",t.blue,17,True).pack(anchor="w",padx=self.px(14),pady=(self.px(12),0))
        self.diagnostics=tk.Text(box,wrap="word",font=self.font(13),bg=t.card,fg=t.ink,relief="flat",padx=self.px(18),pady=self.px(12),spacing3=self.px(5),insertbackground=t.ink)
        scrollbar=ttk.Scrollbar(box,command=self.diagnostics.yview);scrollbar.pack(side="right",fill="y")
        self.diagnostics.config(yscrollcommand=scrollbar.set,state="disabled");self.diagnostics.pack(fill="both",expand=True)
        self.pages[self.selected].pack(fill="both",expand=True)
        self.prev_rows=None

    def table_page(self,key,title,subtitle,variable,columns):
        t=self.theme;p=self.panel(self.host);self.pages[key]=p
        top=self.panel(p,t.card);top.pack(fill="x",padx=self.px(20),pady=(self.px(8),self.px(12)))
        self.text(top,title,t.ink,18,True).pack(anchor="w",padx=self.px(15),pady=(self.px(12),0))
        self.text(top,subtitle,t.muted,12).pack(anchor="w",padx=self.px(15),pady=(2,self.px(4)))
        bar=self.panel(top,t.card);bar.pack(fill="x",padx=self.px(15),pady=(self.px(3),self.px(12)))
        summary=self.text(bar,"等待统计",t.blue,13,True);summary.pack(side="left")
        self.text(bar,"筛选模型   ",t.muted,11).pack(side="left",padx=(self.px(19),0))
        entry=tk.Entry(bar,textvariable=variable,bg=t.pale,fg=t.ink,insertbackground=t.ink,relief="flat",font=self.font(12),width=23)
        entry.pack(side="left",ipady=self.px(5))
        table=self.panel(p,t.card);table.pack(fill="both",expand=True,padx=self.px(20),pady=(0,self.px(16)))
        tree=ttk.Treeview(table,columns=[c[0] for c in columns],show="headings",style="Lens.Treeview")
        sy=ttk.Scrollbar(table,command=tree.yview);sx=ttk.Scrollbar(table,orient="horizontal",command=tree.xview)
        tree.config(yscrollcommand=sy.set,xscrollcommand=sx.set)
        tree.grid(row=0,column=0,sticky="nsew");sy.grid(row=0,column=1,sticky="ns");sx.grid(row=1,column=0,sticky="ew")
        table.rowconfigure(0,weight=1);table.columnconfigure(0,weight=1)
        for k,n,w in columns:
            tree.heading(k,text=n)
            tree.column(k,width=self.px(w),minwidth=self.px(55),stretch=k in ("provider","model"),anchor="w" if k in ("provider","model","time","session") else "e")
        tree.tag_configure("alt",background=t.bg);return tree,entry,summary

    def resized(self,event):
        if event.widget is self.root:self.schedule_draw()

    def schedule_draw(self):
        if self.closed or self.draw_pending:return
        self.draw_pending=True;self.draw_job=self.root.after_idle(self.draw)

    def draw(self):
        self.draw_pending=False;self.draw_job=None
        if self.closed:return
        t=self.theme;scale=self.scale
        root_w=max(200,self.root.winfo_width())/scale;root_h=max(100,self.root.winfo_height())/scale
        collapsed=root_w<1040;side_w=72 if collapsed else 209
        self.side.config(width=self.px(side_w));body_w=max(350,self.body.winfo_width()/scale)
        hh=94 if body_w>=820 else 120
        self.top.config(height=self.px(hh));self.side.delete("all");self.top.delete("all")
        side_p=TkPainter(self.side,scale);sidebar(side_p,side_w,root_h,t,self.selected,self.demo,collapsed);self.side_regions=side_p.regions
        header_p=TkPainter(self.top,scale);header(header_p,body_w,hh,t,self.selected,self.scope,self.stamp,self.demo,self.dark,self.busy);self.top_regions=header_p.regions
        if self.selected=="overview":
            c=self.main_canvas;start=c.yview()[0] if c.yview() else 0;c.delete("all")
            painter=TkPainter(c,scale);w=max(315,c.winfo_width()/scale)
            h=overview(painter,w,t,self.state,self.rows());c.config(scrollregion=(0,0,self.px(w),self.px(h)));c.yview_moveto(start)

    @staticmethod
    def hit(event,regions):
        for tag,(x,y,w,h) in regions.items():
            if x<=event.x<=x+w and y<=event.y<=y+h:return tag
        return None
    def hover(self,event,regions,canvas):canvas.configure(cursor="hand2" if self.hit(event,regions) else "")
    def click(self,event,regions):
        tag=self.hit(event,regions)
        if not tag:return
        if tag.startswith("nav_"):self.select_page(tag[4:])
        elif tag.startswith("scope_"):self.scope=tag[6:];self.render(force=True)
        elif tag=="theme":self.toggle_theme()
        elif tag=="refresh":self.refresh(force=True)

    def select_page(self,page):
        if page not in self.pages:return
        if self.selected in self.pages:self.pages[self.selected].pack_forget()
        self.selected=page;self.pages[page].pack(fill="both",expand=True);self.schedule_draw()

    def focus_search(self):
        if self.selected not in ("models","recent"):self.select_page("recent")
        entry=self.model_entry if self.selected=="models" else self.recent_entry
        if self.focus_job is not None:self.root.after_cancel(self.focus_job)
        def focus():
            self.focus_job=None
            if not self.closed and entry.winfo_exists():entry.focus_set()
        self.focus_job=self.root.after_idle(focus)

    def toggle_theme(self):
        self.dark=not self.dark;self.theme=DARK if self.dark else LIGHT
        self.style();self.build_pages();self.render(force=True)

    def rows(self):return select_rows(self.state.rows,self.scope)
    def refresh(self,force=False):
        if self.closed or self.busy:return
        self.busy=True;self.schedule_draw()
        def work():
            try:self.q.put(self.reader.refresh(force=force))
            except Exception as e:self.q.put(type(e).__name__)
        threading.Thread(target=work,daemon=True).start()

    def tick(self):
        self.tick_job=None
        if not self.closed:self.refresh();self.tick_job=self.root.after(10000,self.tick)

    def poll(self):
        self.poll_job=None
        if self.closed:return
        try:
            x=self.q.get_nowait();self.busy=False
            if isinstance(x,Snapshot):
                self.state=x;self.stamp=datetime.now().strftime("%H:%M:%S");self.render()
            else:self.stamp="读取异常";self.schedule_draw()
        except queue.Empty:pass
        self.poll_job=self.root.after(160,self.poll)

    def close(self):
        if self.closed:return
        self.closed=True
        for attr in ("draw_job","tick_job","poll_job","focus_job"):
            ident=getattr(self,attr)
            if ident is not None:
                try:self.root.after_cancel(ident)
                except tk.TclError:pass
            setattr(self,attr,None)
        self.root.destroy()

    def populate_models(self):
        if not hasattr(self,"models"):return
        rows=self.rows();groups=model_groups(rows);needle=self.model_search.get().strip().casefold()
        if needle:groups=[z for z in groups if needle in z[0].casefold() or needle in z[1].casefold()]
        self.models.delete(*self.models.get_children());self.model_summary.config(text=f"{len(groups)} 个模型分组")
        for i,(p,m,g) in enumerate(groups):
            self.models.insert("","end",values=(m,p,fmt(g["requests"]),metric(g,"total"),metric(g,"input"),metric(g,"output"),metric(g,"reasoning"),metric(g,"cache_read"),metric(g,"cache_write"),hit_rate(g)),tags=("alt",) if i%2 else ())

    def populate_recent(self):
        if not hasattr(self,"recent"):return
        rows=self.rows();needle=self.recent_search.get().strip().casefold()
        if needle:rows=tuple(r for r in rows if needle in r.model.casefold())
        self.recent.delete(*self.recent.get_children());self.recent_summary.config(text=f"显示 {min(200,len(rows))} / {len(rows)} 条")
        for r in sorted(self.state.rows,key=lambda x:x.session):
            if r.session not in self.aliases:self.aliases[r.session]=f"#{len(self.aliases)+1:02}"
        for i,r in enumerate(rows[:200]):
            u=r.counts();get=lambda k:fmt(u.get(k))
            self.recent.insert("","end",values=(r.timestamp.strftime("%m-%d %H:%M:%S") if r.timestamp else "—",self.aliases[r.session],r.model,get("input"),get("output"),get("reasoning"),get("cache_read"),get("cache_write"),get("total")),tags=("alt",) if i%2 else ())

    def render(self,force=False):
        rows=self.rows();s=self.state;g=metrics(rows)
        if force or self.prev_rows!=rows:
            self.populate_models();self.populate_recent();self.prev_rows=rows
        ctx=next((r.counts() for r in rows if "context" in r.counts()),None)
        context=fmt(ctx["context"])+(" / "+fmt(ctx["window"]) if "window" in ctx else "") if ctx else "未记录明确已占用上下文"
        points=metric(g,"points") if g["counts"]["points"] else "未记录明确消耗积分"
        comp=f"{s.compactions} 条显式标记（全部日志）" if s.compactions else "未发现可识别压缩事件；不能判断实际是否压缩"
        source="合成演示数据；所有数据均为虚构。" if self.demo else "新版码道 ~/.codearts/kernel/sessions；仅读取本机 JSONL。"
        if not s.root_exists:source+=" 源目录不存在，当前无数据。"
        desc=("源状态\n"+source+"\n"
              f"文件 {s.files} / 本轮复用 {s.reused_files} / 增量尾读 {s.incremental_files} / 解析载荷 {s.bytes_read:,} 字节。\n"
              f"已提交前缀校验读取 {s.verified_bytes:,} 字节；不稳定文件 {s.unstable_files}；异常时保留可用缓存。\n"
              f"重复 {s.duplicates} / 冲突 {s.conflicts} / 缺 ID {s.no_id} / 异常 {s.malformed+s.incomplete+s.oversized+s.unreadable}。\n\n"
              "统计口径\n横线代表缺失，0 是实际零，* 表示只有部分记录含有字段。总 Token 直接取日志原值，不能额外加推理和缓存命中。"
              "\n本机样本总量=输入+输出，推理包含于输出，cached_tokens 在输入内。缓存率只由有效字段配对计算。"
              "\n响应数为未标记合成的助手记录，不等于官方计费次数。模型名仅是日志标签，不证明后端路由。\n\n"
              f"积分：{points}。\n上下文：{context}。max_tokens 的含义未证实。\n压缩：{comp}。\n\n"
              "隐私\n只保留必要模型标签、时间、数字用量和内存去重 ID。不会输出或保存对话正文、提示词、工具输入输出、凭据。"
              "\n无网络、上传、遥测、写码道和手动压缩。关闭即停止监控。\n\n快捷键  Ctrl+1~4 切换页面，Ctrl+R 刷新，Ctrl+T 主题，Ctrl+F 模型筛选。")
        self.diagnostics.config(state="normal");self.diagnostics.delete("1.0","end");self.diagnostics.insert("1.0",desc);self.diagnostics.config(state="disabled")
        self.schedule_draw()
