"""Renders one still image per season and time of day (clear weather), used to cover the garden while it changes.
Extra sky above the picture (viewBox from y=-360) so the image also covers windows narrower than 16:9."""
import subprocess, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import allotment as A, garden as G
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
body = A.scene(A.milky_way_png())
for se in ("spring", "summer", "autumn", "winter"):
    for t in ("dawn", "day", "dusk", "night"):
        p = {**A.pal(t, se), **A.WX["clear"], **A.wx_colours(t, "cloudy")}
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -360 1920 1440" width="1920" height="1440">'
               f'<style>.house-shed{{display:none}}</style>{G.fill_static(body, t, p)}</svg>')
        src = out / f"{se}-{t}.svg"; src.write_text(svg)
        subprocess.run(["rsvg-convert", str(src), "-o", str(out / f"{se}-{t}.png")], check=True)
        subprocess.run(["magick", str(out / f"{se}-{t}.png"), "-quality", "84", str(out / f"{se}-{t}.webp")], check=True)
        src.unlink(); (out / f"{se}-{t}.png").unlink()
print("ok")
