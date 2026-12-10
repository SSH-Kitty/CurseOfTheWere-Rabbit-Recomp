"""Exports every item in the garden as a transparent PNG cutout, once per season (daytime colours).
Usage: python3 export_cutouts.py <out_dir>"""
import re, subprocess, sys, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import allotment as A
import garden as G

OUT = pathlib.Path(sys.argv[1])
SEASONS = ("spring", "summer", "autumn", "winter")
SCALE = 2  # 3840x2160 canvas, so cutouts are sharp

# the shared gradients (glow, pumpkin shading...) and the season pieces the items need
DEFS = re.search(r"<defs>.*?</defs>", A.sky(""), re.S).group(0)
A.winter_overlays(); A.spring_overlays()

def at(x, y, s, inner):
    return f'<g transform="translate({x} {y}) scale({s})">{inner}</g>'

ITEMS = {  # name: (seasons, fragment)
    "farmhouse":        (SEASONS, A.farmhouse(40, 714) + '<g opacity="{snowA}">' + A.SNOW_PARTS["farmhouse"] + A.SNOW_PARTS["barn"] + "</g>"),
    "shed":             (SEASONS, A.shed2(150, 712)),
    "greenhouse":       (SEASONS, A.greenhouse2(830, 708) + '<g opacity="{snowA}">' + A.SNOW_PARTS["greenhouse"] + "</g>"),
    "apple-tree":       (SEASONS, A.apple_tree_small(960, 900, 1.8)),
    "pumpkin-giant":    (("summer", "autumn", "winter"), A.pumpkin2(960, 900, 1.6)),
    "pumpkin-small":    (("summer", "autumn", "winter"), A.pumpkin2(960, 900, 1.0, 7, True)),
    "pumpkin-patch":    (SEASONS, A.pumpkin_patch(960, 900, 1.0, small=(250, 22, .55))),
    "pumpkin-leaf":     (SEASONS, at(960, 900, 2.5, A.pleaf(1, "lf3"))),
    "sweetcorn":        (SEASONS, at(960, 1000, 2, A.sweetcorn(0, 0, 260))),
    "bean-canes":       (SEASONS, A.beans2(960, 900, 280)),
    "cabbage":          (SEASONS, at(960, 900, 3, G.cabbage(1))),
    "lettuce":          (SEASONS, at(960, 900, 3, A.lettuce(1))),
    "potato-plant":     (SEASONS, at(960, 900, 3, A.potato(1))),
    "onion":            (SEASONS, at(960, 900, 3, A.onion(1))),
    "beetroot":         (SEASONS, at(960, 900, 3, A.beetroot(1))),
    "strawberry":       (SEASONS, at(960, 900, 3, A.strawberry(1))),
    "carrot":           (SEASONS, at(960, 900, 3, G.carrot_top(1))),
    "leek":             (SEASONS, at(960, 900, 3, G.leek(1))),
    "bed-onions":       (SEASONS, A.plot(500, 1400, 900, 50, A.onion, 34, .9, 2)),
    "bed-lettuce":      (SEASONS, A.plot(500, 1400, 900, 56, A.lettuce, 58, 1.0, 4, 1.2)),
    "bed-potatoes":     (SEASONS, A.plot(500, 1400, 900, 46, A.potato, 64, .85, 1)),
    "bed-beetroot":     (SEASONS, A.plot(500, 1400, 900, 50, A.beetroot, 40, .9, 3)),
    "bed-strawberries": (SEASONS, A.plot(700, 1200, 900, 30, A.strawberry, 40, 1, 5, 1.5)),
    "hollyhock":        (SEASONS, at(960, 900, 2, G.hollyhock(0, 0, 240))),
    "lavender":         (SEASONS, at(960, 900, 3, G.lavender(0, 0))),
    "daisies":          (SEASONS, at(960, 900, 3, G.daisies(-60, 60, 0, 9, 4))),
    "daffodil":         (("spring",), at(960, 900, 4, A.DAFFODIL())),
    "tulip-red":        (("spring",), at(960, 900, 4, A.TULIP("{tul1}"))),
    "tulip-pink":       (("spring",), at(960, 900, 4, A.TULIP("{tul2}"))),
    "tulip-orange":     (("spring",), at(960, 900, 4, A.TULIP("{tul3}"))),
    "tulip-white":      (("spring",), at(960, 900, 4, A.TULIP("{tul4}"))),
    "tulip-purple":     (("spring",), at(960, 900, 4, A.TULIP("{tul5}"))),
    "lantern":          (SEASONS, at(960, 700, 2, G.lantern(0, 0))),
    "watering-can":     (SEASONS, at(960, 900, 3, G.can_(0, 0))),
    "snowman":          (("winter",), at(960, 900, 2.5, A.SNOWMAN.replace('translate(850 968)', 'translate(0 0)'))),
    "cloud":            (SEASONS, A.cloud2(960, 500, 2)),
}

def render(name, season, frag, tmp):
    p = {**A.pal("day", season), **A.WX["clear"], **A.wx_colours("day", "cloudy")}
    body = G.fill_static(frag.replace("PID", A.PID), "day", p)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="{1920 * SCALE}" height="{1080 * SCALE}">{DEFS.replace("PID", A.PID)}{body}</svg>'
    src = tmp / f"{name}.svg"; src.write_text(svg)
    dst = OUT / season / f"{name}.png"; dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsvg-convert", str(src), "-o", str(dst)], check=True)
    subprocess.run(["magick", str(dst), "-trim", "+repage", "-bordercolor", "none", "-border", "8", str(dst)], check=True)
    return dst

with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td); n = 0
    for name, (seasons, frag) in ITEMS.items():
        for se in seasons:
            render(name, se, frag, tmp); n += 1
    # the four logos, large
    logos = pathlib.Path(__file__).parent.parent / "logos" / "tod"
    (OUT / "logo").mkdir(parents=True, exist_ok=True)
    for t in ("dawn", "day", "dusk", "night"):
        subprocess.run(["rsvg-convert", "-w", "1024", str(logos / f"logo-{t}.svg"), "-o", str(OUT / "logo" / f"logo-{t}.png")], check=True); n += 1
print("exported", n)
