"""Usage Lens v3 - offline local monitor."""
from pathlib import Path
import argparse,json,tkinter as tk
from .telemetry import DEFAULT_ROOT,Reader,safe_snapshot
from .dashboard import Dashboard,configure_dpi

def main():
    p=argparse.ArgumentParser(description="Usage Lens / CodeArts local read-only telemetry")
    p.add_argument("--demo",action="store_true",help="use synthetic samples only")
    p.add_argument("--root",type=Path,help="override local session directory")
    p.add_argument("--snapshot",action="store_true",help="aggregate JSON only")
    p.add_argument("--benchmark",action="store_true",help="verify reader reuse")
    p.add_argument("--smoke-ui",action="store_true",help="test GUI pages/controls and exit")
    p.add_argument("--preview",action="store_true",help="render synthetic shared-layout previews (developer optional Pillow)")
    a=p.parse_args();base=Path(__file__).resolve().parent.parent
    if a.demo and a.root:p.error("--demo and --root cannot be used together")
    if a.preview:
        if not a.demo:p.error("--preview requires --demo (synthetic data only)")
        from .preview import render_demo_previews
        print(json.dumps(render_demo_previews(base)));return
    source=base/"examples"/"sessions" if a.demo else a.root or DEFAULT_ROOT
    reader=Reader(source)
    if a.snapshot:print(json.dumps(safe_snapshot(reader.refresh()),ensure_ascii=True));return
    if a.benchmark:
        first=reader.refresh();second=reader.refresh()
        print(json.dumps({"first_bytes":first.bytes_read,"second_bytes":second.bytes_read,"first_verified_bytes":first.verified_bytes,"second_verified_bytes":second.verified_bytes,"reused_files":second.reused_files,"same_rows":first.rows==second.rows,"rows":len(second.rows)}));return
    configure_dpi();root=tk.Tk()
    if a.smoke_ui:
        root.withdraw();app=Dashboard(root,reader,a.demo,auto=False);app.state=reader.refresh();app.render(force=True);root.update_idletasks()
        count=len(app.models.get_children());recent=len(app.recent.get_children())
        assert count>0 and recent>0
        app.select_page("models");assert app.selected=="models"
        app.toggle_theme();assert app.dark and len(app.models.get_children())==count
        app.select_page("recent");app.recent_search.set("NO_SUCH_LABEL")
        assert len(app.recent.get_children())==0
        app.recent_search.set("");assert len(app.recent.get_children())==recent
        app.select_page("diagnostics");app.select_page("overview");app.toggle_theme();assert not app.dark
        root.update_idletasks()
        assert app.main_canvas.find_all() and app.top.find_all() and app.side.find_all()
        app.focus_search();app.schedule_draw()
        app.close()
        assert app.closed and app.draw_job is None and app.focus_job is None
        print("UI_SMOKE_OK",count,recent,"theme/nav/search/draw/close ok")
    else:Dashboard(root,reader,a.demo);root.mainloop()
if __name__=="__main__":main()
