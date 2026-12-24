"""Hillside Allotment v2: the chosen garden, redrawn with more detail.
One shed on the left, greenhouse in the middle with apple trees on the hill behind, vegetable plots on the right,
proper ribbed pumpkins, daisies/lavender/hollyhocks from the cottage garden, a detailed Milky Way at night."""
import math, random, subprocess, pathlib, json, base64, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import garden as G
from garden import W, H, sway, hills, lantern, fireflies, blowing, grass, daisies, lavender, hollyhock, can_

OUT = pathlib.Path(__file__).parent
PID = "al"

G.DAY.update(smoke="#efefed", barn="#9c6c42", barnD="#6e4a2c", hfar="#9fc6b4", field1="#b9d68a", field2="#d8d88f", field3="#9cc576", hedgeD="#4f8a45", beet="#b8304f", corn="#7cb84f", cornL="#a3cf6a",
             tassel="#e8cf7a", straw="#f2d36b", potF="#ffffff", onion="#e9dca8", gravel="#d9ccad", gravel2="#bfae8a", curtain="#e8a0a8",
             potT="#c9673f", potT2="#a9522f", cob="#f2cf55", tomato="#e2483c", bfly1="#f2b632", bfly2="#ffffff", pumpL="#ffb256", vein="#b6dd8f",
             pfl="#f6c330")
for t, extra in {"day": dict(dayA=1, smokeA=0), "dawn": dict(dayA=.6, smokeA=1), "dusk": dict(dayA=.25, smokeA=1), "night": dict(dayA=0, smokeA=1)}.items():
    G.LIGHTS[t].update(extra)
G.DAY.update(blos1="#ffffff", blos2="#ffe4ee", blos3="#f9c9db", daff="#fff1a8", daffC="#f2a93a", tul1="#e8434f", tul2="#f27aa6", tul3="#f6a23a", tul4="#ffffff", tul5="#b46be0", sprStem="#6fae4a", sprLeaf="#7fbe58", snow="#ffffff", snowS="#d3dfee", ice="#e6f3ff", coal="#2a2a30", carrotN="#ef7b2e")
SUMMER_L = {t: dict(snowA=0, leafA=1, ffA=1, bflyA=G.LIGHTS[t]["dayA"]) for t in ("dawn", "day", "dusk", "night")}
WINTER_DAY = dict(grass1="#eaf0f7", grass2="#ffffff", grass3="#b4c6b6", path="#dfe5ec", path2="#c9d1db", gravel="#d3dbe5", gravel2="#b3bfcd",
    h1="#e6edf5", h2="#d9e3ee", h3="#ccd7e4", hfar="#bfcbdb", field1="#f2f5fa", field2="#e2e9f2", field3="#d3dde9", hedge="#5f7a6a", hedgeD="#5a7465", hedge2="#53705f",
    lf1="#f4f7fb", lf2="#9db6a6", lf3="#6d8d7a", lf4="#55725e", cab1="#e6eee8", cab2="#a7c0af", cab3="#7c9c88", carrotTop="#8aa892", stem="#788d6c", vein="#dfe9e2",
    corn="#b8a26a", cornL="#cbb784", tassel="#d8c89f", cob="#e2d5a6", daisy="#ffffff", daisyC="#ffffff", lav="#b3bed2", holly="#e8eef5", holly2="#ffffff",
    pfl="#e8eef5", rose="#c0303c", bean="#c0303c", sunP="#e8eef5", tomato="#b63a33", shadow="#4e5d80", beet="#9a3048", potF="#ffffff")
WINTER_L = {
    "day":   dict(sky1="#7aa4cf", sky2="#a6c4e1", sky3="#d4e3f0", sky4="#edf3f8", cloud="#ffffff", cloudS="#c6d4e5", cloudA=1, sunC="#fffbea", sunH="#fff4d8", haze="#ffffff"),
    "dawn":  dict(sky1="#374c84", sky2="#9a9ac6", sky3="#efc0bf", sky4="#fae0cb", cloud="#f6dfe0", cloudS="#c9a9bb"),
    "dusk":  dict(sky1="#1d2451", sky2="#544e8c", sky3="#c789a0", sky4="#efb389", cloud="#e9a8a0", cloudS="#9a6684"),
    "night": dict(cloudA=.3),
}
for t in WINTER_L: WINTER_L[t].update(snowA=1, leafA=0, ffA=0, bflyA=0, smokeA=1, autumnA=0)
for t in SUMMER_L: SUMMER_L[t].update(autumnA=0)
SPRING_DAY = dict(grass1="#8fd06a", grass2="#a4dd7c", grass3="#6db64e", h1="#bde099", h2="#a2d17e", h3="#88c268", hfar="#a8cfb6",
    field1="#b9e08a", field2="#efe05a", field3="#9fd36e", hedge="#5ea54c", hedgeD="#58a046", hedge2="#4c9040",
    lf1="#bce78e", lf2="#93d266", lf3="#71b34e", lf4="#579c40", corn="#8fcf62", cornL="#b2df7c", tassel="#b2df7c", cob="#b2df7c",
    apple="#f7c6d6", vein="#d9f2b4", stem="#6fae4a")
SPRING_L = {
    "day":   dict(sky1="#56aee6", sky2="#94d0f1", sky3="#d9f0f4", sky4="#f3f6dc"),
    "dawn":  dict(sky1="#3a5c96", sky2="#a39ccd", sky3="#f6c3bb", sky4="#fde3bf"),
    "dusk":  dict(sky1="#252a5e", sky2="#6a5596", sky3="#e98f92", sky4="#ffc58a"),
    "night": dict(),
}
for t in SPRING_L: SPRING_L[t].update(snowA=0, leafA=1, ffA=.6, bflyA=G.LIGHTS[t]["dayA"], autumnA=0, springA=1, pumpA=0)
AUTUMN_DAY = dict(grass1="#a9b768", grass2="#bac579", grass3="#8b9a50", h1="#cdb46c", h2="#bba15b", h3="#a68c4a", hfar="#b7b48c",
    field1="#dcab4c", field2="#c98c3c", field3="#a9b062", hedge="#8c6a2f", hedgeD="#7c5a2b", hedge2="#6f4f25",
    lf1="#f4b63c", lf2="#e27c2c", lf3="#bb562b", lf4="#823c25", vein="#f6d68c", stem="#8b8a4b", corn="#c9a95b", cornL="#d9c17b", tassel="#e1ca8b", cob="#f2c54a",
    cab1="#a8cf88", cab2="#83b866", cab3="#62984c", bfly1="#e08a2a")
AUTUMN_L = {
    "day":   dict(sky1="#5a9bd3", sky2="#98c5e8", sky3="#d9e9ef", sky4="#f6e8cc", haze="#ffe0b0"),
    "dawn":  dict(sky1="#33508a", sky2="#a08cba", sky3="#f3b29a", sky4="#ffd08a"),
    "dusk":  dict(sky1="#221f52", sky2="#6a3f80", sky3="#e0706a", sky4="#ffa652"),
    "night": dict(),
}
for t in AUTUMN_L: AUTUMN_L[t].update(snowA=0, leafA=1, ffA=.5, bflyA=G.LIGHTS[t]["dayA"] * .4, autumnA=1)
for L in (SUMMER_L, WINTER_L, AUTUMN_L):
    for t in L: L[t].setdefault("springA", 0); L[t].setdefault("pumpA", 1)

def pal(t, season="summer"):
    base = dict(G.DAY)
    if season == "winter": base.update(WINTER_DAY)
    if season == "autumn": base.update(AUTUMN_DAY)
    if season == "spring": base.update(SPRING_DAY)
    p = {k: G.shade(v, t) for k, v in base.items()}
    p.update(G.LIGHTS[t]); p.update({"summer": SUMMER_L, "winter": WINTER_L, "autumn": AUTUMN_L, "spring": SPRING_L}[season][t])
    return p
palette = pal

R = random.Random(11)

# ---------------------------------------------------------------- sky
def milky_way_png():
    """The soft parts of the Milky Way, pre-rendered once to a small PNG (blur in the live page would be slow)."""
    w, h = 960, 540
    r = random.Random(4)
    blobs = []
    for i in range(70):  # clumpy glow along the band
        x = r.uniform(-50, w + 50); y = r.gauss(0, 26); rx = r.uniform(40, 120); ry = r.uniform(14, 40)
        col = r.choice(["#c9c4ff", "#b7b0f0", "#e6c6ff", "#ffd9c2"]); op = r.uniform(.05, .16)
        blobs.append(f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="{rx:.0f}" ry="{ry:.0f}" fill="{col}" opacity="{op:.2f}"/>')
    lane = "M-40 4 C 120 -14, 260 22, 420 2 S 700 -18, 1000 8"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<defs><filter id="b1" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="22"/></filter>
<filter id="b2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>
<filter id="b3" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/></filter></defs>
<g transform="translate(0 210) rotate(-13 480 0)">
 <ellipse cx="480" cy="0" rx="640" ry="95" fill="#8f86d8" opacity=".22" filter="url(#b1)"/>
 <ellipse cx="480" cy="0" rx="560" ry="48" fill="#cfc8ff" opacity=".22" filter="url(#b1)"/>
 <ellipse cx="640" cy="2" rx="170" ry="62" fill="#ffd6b5" opacity=".28" filter="url(#b1)"/>
 <ellipse cx="660" cy="0" rx="90" ry="30" fill="#fff0dc" opacity=".3" filter="url(#b2)"/>
 <ellipse cx="250" cy="-26" rx="90" ry="34" fill="#e88fc9" opacity=".16" filter="url(#b1)"/>
 <ellipse cx="820" cy="30" rx="70" ry="28" fill="#7fb0ff" opacity=".18" filter="url(#b1)"/>
 <g filter="url(#b2)">{"".join(blobs)}</g>
 <path d="{lane}" stroke="#0a0620" stroke-width="22" fill="none" opacity=".6" filter="url(#b2)"/>
 <path d="M300 -6 C 380 10, 470 -12, 560 4" stroke="#0a0620" stroke-width="10" fill="none" opacity=".55" filter="url(#b3)"/>
 <path d="M600 6 C 660 -8, 720 16, 800 0" stroke="#0a0620" stroke-width="12" fill="none" opacity=".5" filter="url(#b3)"/>
</g></svg>'''
    (OUT / "milky.svg").write_text(svg)
    subprocess.run(["rsvg-convert", str(OUT / "milky.svg"), "-o", str(OUT / "milky.png")], check=True)
    subprocess.run(["magick", str(OUT / "milky.png"), "-strip", "PNG32:" + str(OUT / "milky.png")], check=True)
    return "data:image/png;base64," + base64.b64encode((OUT / "milky.png").read_bytes()).decode()

def sky(milky_uri):
    r = random.Random(77)
    field = []
    for i in range(620):  # all-sky stars, some above the picture for tall windows
        x, y = (r.uniform(0, W), r.uniform(0, 620) ** 1.04 * .93) if i < 420 else (r.uniform(-300, W + 300), r.uniform(-1500, 0))
        field.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r.choice([.6, .8, 1, 1, 1.3, 1.7])}" fill="#ffffff" opacity="{r.uniform(.25, .9):.2f}"/>')
    band = []
    ang = math.radians(-13)
    for _ in range(900):  # dense small stars in the band
        u = r.uniform(-120, W + 120); v = r.gauss(0, 55)
        x = 960 + (u - 960) * math.cos(ang) - v * math.sin(ang); y = 420 + (u - 960) * math.sin(ang) + v * math.cos(ang)
        if 0 < x < W and 0 < y < 640:
            band.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r.choice([.5, .6, .7, .9, 1.1])}" fill="{r.choice(["#ffffff", "#ffffff", "#dcd8ff", "#ffe9cf"])}" opacity="{r.uniform(.3, .85):.2f}"/>')
    bright = []
    for i in range(16):
        x, y = r.uniform(60, W - 60), r.uniform(20, 520); c = r.choice(["#ffffff", "#cfe0ff", "#ffe2b0", "#ffd0e8"]); s = r.uniform(5, 10)
        bright.append(f'<g transform="translate({x:.0f} {y:.0f})"><g class="tw" style="--dl:-{r.uniform(0, 4):.1f}s"><path d="M0 -{s:.0f} L1.2 -1.2 L{s:.0f} 0 L1.2 1.2 L0 {s:.0f} L-1.2 1.2 L-{s:.0f} 0 L-1.2 -1.2 Z" fill="{c}"/><circle r="1.8" fill="#fff"/></g></g>')
    return f"""
<defs>
 <linearGradient id="{PID}sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{{sky1}}"/><stop offset=".42" stop-color="{{sky2}}"/><stop offset=".6" stop-color="{{sky3}}"/><stop offset=".68" stop-color="{{sky4}}"/></linearGradient>
 <linearGradient id="{PID}nsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#05030f"/><stop offset=".42" stop-color="#150e33"/><stop offset=".56" stop-color="#2a2457"/><stop offset=".66" stop-color="#6d4f8a"/></linearGradient>
 <radialGradient id="{PID}glow"><stop offset="0" stop-color="#ffd27a" stop-opacity=".75"/><stop offset=".45" stop-color="#ffb84a" stop-opacity=".22"/><stop offset="1" stop-color="#ffb84a" stop-opacity="0"/></radialGradient>
 <radialGradient id="{PID}sunh"><stop offset="0" stop-color="{{sunH}}" stop-opacity=".85"/><stop offset=".35" stop-color="{{sunH}}" stop-opacity=".25"/><stop offset="1" stop-color="{{sunH}}" stop-opacity="0"/></radialGradient>
 <radialGradient id="{PID}pshade" cx="40%" cy="35%" r="70%"><stop offset=".45" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#3a1400" stop-opacity=".45"/></radialGradient>
 <radialGradient id="{PID}phl" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
 <linearGradient id="{PID}haze" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{{sky4}}" stop-opacity="0"/><stop offset="1" stop-color="{{sky4}}" stop-opacity=".55"/></linearGradient>
 <linearGradient id="{PID}lf" x1="0" x2="{W * .2:.0f}" y1="0" y2="0" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#000" stop-opacity=".85"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>
 <linearGradient id="{PID}tf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".6"/><stop offset=".12" stop-color="#000" stop-opacity="0"/></linearGradient>
 <radialGradient id="{PID}vig" cx="55%" cy="45%" r="80%"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".55"/></radialGradient>
</defs>
<rect x="-400" y="-1600" width="{W + 800}" height="1601" fill="{{sky1}}"/><rect x="-400" width="{W + 800}" height="{H}" fill="url(#{PID}sky)"/>
<g opacity="{{nightA}}"><rect x="-400" y="-1600" width="{W + 800}" height="1601" fill="#05030f"/><rect x="-400" width="{W + 800}" height="{H}" fill="url(#{PID}nsky)"/><image href="{milky_uri}" x="0" y="0" width="{W}" height="1080" preserveAspectRatio="none"/>{"".join(band)}
 <g class="shoot"><path d="M0 0 L-180 -70" stroke="url(#{PID}phl)" stroke-width="3"/><path d="M0 0 L-180 -70" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity=".9"/></g></g>
<g opacity="{{starA}}">{"".join(field)}{"".join(bright)}</g>
<g transform-token="{{sunT}}" opacity="{{sunA}}"><circle r="300" fill="url(#{PID}sunh)"/><circle r="66" fill="{{sunC}}"/><circle r="52" fill="#ffffff" opacity=".25"/></g>"""

def cloud2(x, y, s):
    return (f'<g transform="translate({x} {y}) scale({s})"><g class="drift" style="--dl:-{R.uniform(0, 200):.0f}s" opacity="{{cloudA}}">'
            '<ellipse cx="0" cy="12" rx="130" ry="26" fill="{cloudS}"/>'
            '<circle cx="-70" cy="-4" r="38" fill="{cloud}"/><circle cx="-24" cy="-30" r="54" fill="{cloud}"/><circle cx="36" cy="-40" r="62" fill="{cloud}"/><circle cx="92" cy="-8" r="40" fill="{cloud}"/>'
            '<ellipse cx="0" cy="6" rx="128" ry="30" fill="{cloud}"/>'
            '<ellipse cx="10" cy="24" rx="110" ry="10" fill="{cloudS}" opacity=".7"/></g></g>')

def birds():
    out = []
    for i, (x, y) in enumerate([(300, 260), (340, 240), (372, 270), (1100, 180)]):
        out.append(f'<g transform="translate({x} {y})"><g class="bird" style="--dl:-{i * 7}s"><path d="M-12 0 Q-6 -8 0 0 Q6 -8 12 0" stroke="{{felt}}" stroke-width="2.6" fill="none" class="wing" style="--dl:-{i * .3:.1f}s"/></g></g>')
    return '<g opacity="{dayA}">' + "".join(out) + "</g>"

# ---------------------------------------------------------------- landscape
def patchwork():
    """Fields and hedgerows on the far hill."""
    r = random.Random(9); out = []
    for i in range(14):
        x0 = -60 + i * 150 + r.uniform(-20, 20); w = r.uniform(130, 190)
        y0 = G.hill_y(520, [34, 16], 61, x0 + w / 2) + 6
        col = r.choice(["field1", "field2", "field3", "field1"])
        out.append(f'<path d="M{x0:.0f} {y0 + 10:.0f} L{x0 + w:.0f} {y0 + 4:.0f} L{x0 + w + 30:.0f} {y0 + 70:.0f} L{x0 - 20:.0f} {y0 + 76:.0f} Z" fill="{{{col}}}" opacity=".85"/>')
        if col == "field2":
            out.append("".join(f'<path d="M{x0 + k * 18:.0f} {y0 + 12:.0f} L{x0 + k * 21 - 10:.0f} {y0 + 72:.0f}" stroke="{{hedgeD}}" stroke-width="1.5" opacity=".25"/>' for k in range(int(w / 18))))
    hedge = "".join(f'<circle cx="{x:.0f}" cy="{G.hill_y(520, [34, 16], 61, x) + 4:.0f}" r="{r.uniform(7, 12):.0f}" fill="{{hedgeD}}"/>' for x in range(-20, 1960, 14))
    trees = "".join(f'<g transform="translate({x} {G.hill_y(520, [34, 16], 61, x):.0f})"><rect x="-2" y="-14" width="4" height="14" fill="{{bark}}"/><circle cy="-22" r="{r.uniform(12, 18):.0f}" fill="{{hedgeD}}"/></g>' for x in r.sample(range(40, 1900, 30), 14))
    return "".join(out) + hedge + trees

def apple_tree_small(x, y, s):
    can = ('<circle cx="0" cy="-120" r="62" fill="{lf3}"/><circle cx="-48" cy="-96" r="44" fill="{lf4}"/><circle cx="50" cy="-98" r="46" fill="{lf4}"/>'
           '<circle cx="-22" cy="-146" r="44" fill="{lf2}"/><circle cx="28" cy="-150" r="40" fill="{lf2}"/><circle cx="4" cy="-168" r="30" fill="{lf1}"/>')
    r = random.Random(x)
    can += "".join(f'<circle cx="{r.uniform(-70, 70):.0f}" cy="{r.uniform(-175, -80):.0f}" r="6" fill="{{apple}}"/>' for _ in range(12))
    can += '<g opacity="{springA}">' + "".join(f'<circle cx="{r.uniform(-80, 80):.0f}" cy="{r.uniform(-190, -70):.0f}" r="{r.uniform(3.5, 6.5):.1f}" fill="{{{r.choice(["blos1", "blos2", "blos3"])}}}"/>' for _ in range(46)) + '</g>'
    can += ('<g opacity="{snowA}"><path d="M-26 -186 Q4 -206 30 -186 Q14 -180 4 -184 Q-10 -178 -26 -186 Z" fill="{snow}"/><path d="M-64 -150 Q-24 -196 14 -162 Q-10 -158 -26 -164 Q-44 -150 -64 -150 Z" fill="{snow}"/>'
            '<path d="M-8 -166 Q 30 -198 66 -150 Q 44 -156 30 -152 Q 14 -162 -8 -166 Z" fill="{snow}"/><path d="M-96 -100 Q-70 -130 -40 -112 Q-60 -108 -96 -100 Z M40 -110 Q74 -134 98 -100 Q70 -106 40 -110 Z" fill="{snow}"/></g>')
    trunk = '<path d="M-10 0 C -8 -40 -14 -70 -4 -96 L 6 -96 C 14 -70 8 -40 12 0 Z" fill="{bark}"/>'
    return f'<g transform="translate({x} {y}) scale({s})"><ellipse cx="0" cy="2" rx="60" ry="9" fill="{{shadow}}" opacity=".22"/>{trunk}{sway(can, 0, 0, 1.4, 6.2, "sws")}</g>'

def shed2(x, y):
    planks = "".join(f'<path d="M{px} -160 V0" stroke="{{woodD}}" stroke-width="2.2" opacity=".45"/>' for px in range(12, 250, 17))
    knots = "".join(f'<ellipse cx="{kx}" cy="{ky}" rx="3" ry="2" fill="{{woodD}}" opacity=".5"/>' for kx, ky in [(40, -40), (90, -130), (205, -30), (230, -110)])
    tools = ('<g transform="translate(262 0) rotate(8)"><rect x="-3" y="-150" width="6" height="150" fill="{wood2}"/><path d="M-14 0 V-34 H14 V0 M-4 0 V-34 M4 0 V-34" stroke="{metal}" stroke-width="4" fill="none"/></g>'
             '<g transform="translate(286 0) rotate(5)"><rect x="-3" y="-140" width="6" height="140" fill="{wood2}"/><path d="M-14 -4 Q0 14 14 -4 V-36 H-14 Z" fill="{metal}"/></g>')
    bench = ('<rect x="-120" y="-48" width="96" height="10" fill="{wood2}"/><rect x="-116" y="-38" width="8" height="38" fill="{woodD}"/><rect x="-36" y="-38" width="8" height="38" fill="{woodD}"/>'
             + "".join(f'<g transform="translate({px} -48)"><path d="M-12 0 L-9 -22 H9 L12 0 Z" fill="{{potT}}"/><rect x="-11" y="-26" width="22" height="6" fill="{{potT2}}"/>{sway(f"<circle cy=\"-10\" r=\"11\" fill=\"{{{c}}}\"/><circle cx=\"-7\" cy=\"-4\" r=\"7\" fill=\"{{lf2}}\"/>", 0, -26, 3, 3.4)}</g>' for px, c in [(-100, "rose"), (-72, "lav"), (-44, "pfl")]))
    box = "".join(sway(f'<circle r="11" fill="{{{c}}}"/><circle cx="-6" cy="6" r="6" fill="{{lf2}}"/>', 34 + i * 18, -72, 2.5, 3.5) for i, c in enumerate(["rose", "holly", "pfl", "lav", "rose"]))
    return (f'<g transform="translate({x} {y})"><ellipse cx="120" cy="4" rx="190" ry="16" fill="{{shadow}}" opacity=".25"/>{bench}'
            f'<rect x="0" y="-160" width="250" height="160" fill="{{wood}}"/>{planks}{knots}'
            f'<path d="M-18 -156 L125 -238 L268 -156 Z" fill="{{felt}}"/><path d="M-18 -156 L125 -238 L268 -156" stroke="{{roof}}" stroke-width="6" fill="none"/>'
            f'<path d="M-18 -156 H268" stroke="{{metal}}" stroke-width="5"/><path d="M262 -156 V-10" stroke="{{metal}}" stroke-width="4"/>'
            f'<rect x="150" y="-128" width="66" height="128" fill="{{door}}"/><path d="M156 -120 L210 -70 M156 -70 L210 -20" stroke="{{woodD}}" stroke-width="3" opacity=".5"/><circle cx="206" cy="-64" r="4" fill="{{metal}}"/>'
            f'<rect x="24" y="-124" width="88" height="58" fill="{{win}}"/><path d="M24 -124 h22 v58 h-22 Z M90 -124 h22 v58 h-22 Z" fill="{{curtain}}"/><path d="M68 -124 V-66 M24 -95 H112" stroke="{{frame}}" stroke-width="4"/>'
            f'<rect x="20" y="-128" width="96" height="66" fill="none" stroke="{{frame}}" stroke-width="5"/>'
            f'<circle cx="68" cy="-95" r="90" fill="url(#{PID}glow)" opacity="{{lightA}}"/>'
            f'<rect x="20" y="-66" width="96" height="16" fill="{{woodD}}"/>{box}{tools}'
            f'{lantern_hook(236, -150)}</g>')


def farmhouse(x, y):
    """Two-storey stone farmhouse with a slate roof, chimneys with smoke, sash windows, a porch and a barn."""
    r = random.Random(21)
    def sash(wx, wy, ww=50, wh=62, box=False):
        out = (f'<rect x="{wx - 4}" y="{wy - 4}" width="{ww + 8}" height="{wh + 8}" fill="{{frame}}"/><rect x="{wx}" y="{wy}" width="{ww}" height="{wh}" fill="{{win}}"/>'
               f'<path d="M{wx + ww / 2} {wy} V{wy + wh} M{wx} {wy + wh / 2} H{wx + ww} M{wx} {wy + wh / 4} H{wx + ww} M{wx} {wy + wh * .75} H{wx + ww}" stroke="{{frame}}" stroke-width="2.5"/>'
               f'<rect x="{wx - 8}" y="{wy + wh + 2}" width="{ww + 16}" height="7" fill="{{stone2}}"/>'
               f'<circle cx="{wx + ww / 2}" cy="{wy + wh / 2}" r="{ww * 1.5:.0f}" fill="url(#{PID}glow)" opacity="{{lightA}}"/>')
        if box:
            out += f'<rect x="{wx - 6}" y="{wy + wh + 8}" width="{ww + 12}" height="13" fill="{{wood2}}"/>' + "".join(sway(f'<circle r="8" fill="{{{c}}}"/><circle cx="-5" cy="5" r="5" fill="{{lf2}}"/>', wx + 4 + i * 12, wy + wh + 8, 3, 3.3) for i, c in enumerate(["rose", "pfl", "holly", "rose", "lav"]))
        return out
    stones = "".join(f'<rect x="{r.uniform(8, 286):.0f}" y="{r.uniform(-214, -10):.0f}" width="{r.uniform(14, 28):.0f}" height="{r.uniform(7, 12):.0f}" rx="3" fill="{{stone2}}" opacity=".28"/>' for _ in range(46))
    quoins = "".join(f'<rect x="{qx}" y="{-24 - k * 24}" width="{22 if k % 2 else 32}" height="20" fill="{{stone}}"/>' for k in range(9) for qx in (0, 300 - (22 if k % 2 else 32)))
    slate = "".join(f'<path d="M{-12 + k * 3} {-226 - k * 14} H{312 - k * 3}" stroke="{{slate2}}" stroke-width="2" opacity=".6"/>' for k in range(1, 6))
    def chim(cx, smoke=False):
        out = (f'<rect x="{cx - 20}" y="-330" width="40" height="70" fill="{{brick}}"/><rect x="{cx - 24}" y="-336" width="48" height="10" fill="{{stone2}}"/>'
               f'<rect x="{cx - 14}" y="-352" width="11" height="18" fill="{{potT}}"/><rect x="{cx + 3}" y="-350" width="11" height="16" fill="{{potT}}"/>')
        if smoke:  # soft puffs that rise, grow, drift with the wind and fade; the static transform is only for still renders
            n = 7
            out += f'<g transform="translate({cx + 8} -352)" opacity="{{smokeA}}">' + "".join(
                f'<circle class="smoke" style="--dl:-{k * 8 / n:.2f}s" r="{12 + (k % 3) * 2}" fill="url(#{PID}smk)" '
                f'transform="translate({k * k * 1.4:.0f} {-k * 22}) scale({.5 + k * .3:.2f})" opacity="{max(0, .7 - k * .1):.2f}"/>' for k in range(n)) + "</g>"
        return out
    barn_planks = "".join(f'<path d="M{px} -150 V0" stroke="{{woodD}}" stroke-width="2" opacity=".45"/>' for px in range(306, 470, 16))
    barn = (f'<rect x="300" y="-150" width="170" height="150" fill="{{barn}}"/>{barn_planks}'
            f'<path d="M292 -146 L300 -196 L470 -196 L480 -146 Z" fill="{{felt}}"/><path d="M292 -146 H480" stroke="{{roof}}" stroke-width="5"/>'
            f'<rect x="336" y="-118" width="100" height="118" fill="{{barnD}}"/><path d="M336 -118 L386 -59 L336 0 M436 -118 L386 -59 L436 0 M386 -118 V0" stroke="{{wood}}" stroke-width="6" fill="none"/><rect x="336" y="-118" width="100" height="118" fill="none" stroke="{{wood}}" stroke-width="6"/>'
            f'<g transform="translate(420 -196)"><path d="M0 0 V-34" stroke="{{felt}}" stroke-width="3"/><g class="sws" style="--a:6;--d:5s"><path d="M-14 -34 H14 M0 -34 l-8 -10 h10 l6 -6 l4 8 Z" stroke="{{felt}}" stroke-width="3" fill="{{felt}}"/></g></g>')
    porch = ('<path d="M118 -112 H182 L192 -96 H108 Z" fill="{slate}"/><path d="M114 -96 V-90 M186 -96 V-90" stroke="{woodD}" stroke-width="4"/>'
             '<rect x="128" y="-90" width="44" height="90" fill="{door}"/><path d="M128 -90 a22 22 0 0 1 44 0 Z" fill="{win}"/><rect x="134" y="-60" width="32" height="20" fill="{door}" stroke="{woodD}" stroke-width="2" opacity=".6"/>'
             '<circle cx="164" cy="-44" r="3.5" fill="{ribbon2}"/><rect x="122" y="-4" width="56" height="6" fill="{stone2}"/>')
    def bez(a, b, c, d, t):
        u = 1 - t
        return (u**3 * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t**3 * d[0], u**3 * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t**3 * d[1])
    def vine(segs, width, leafy=1.0, bloom="rose", seed=0):
        rv = random.Random(seed); pts = []
        for a, b, c, d in segs:
            pts += [bez(a, b, c, d, k / 24) for k in range(25)]
        d_ = "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts)
        stem = f'<path d="{d_}" stroke="{{bark}}" stroke-width="{width}" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="{d_}" stroke="{{woodD}}" stroke-width="{width * .4:.1f}" fill="none" opacity=".5" stroke-linecap="round"/>'
        groups, cur = [], []
        for i in range(1, len(pts) - 1):
            if rv.random() > .9 * leafy: continue
            (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]
            ang = math.degrees(math.atan2(y1 - y0, x1 - x0)) + rv.choice([-70, 70]) + rv.uniform(-20, 20)
            sc = rv.uniform(.65, 1.15); tok = rv.choice(["lf2", "lf3", "lf3", "lf4", "lf1"])
            cur.append(f'<path d="M0 0 q 7 -6 4 -15 q -2 -4 -4 -2 q -2 -2 -4 2 q -3 9 4 15 Z" transform="translate({pts[i][0]:.1f} {pts[i][1]:.1f}) rotate({ang + 90:.0f}) scale({sc:.2f})" fill="{{{tok}}}"/>')
            if bloom and rv.random() < .14:
                bx, by = pts[i][0] + rv.uniform(-6, 6), pts[i][1] + rv.uniform(-6, 6)
                cur.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="5.2" fill="{{{bloom}}}"/><circle cx="{bx - 1.5:.1f}" cy="{by - 1.5:.1f}" r="2.2" fill="{{holly2}}"/>')
            if len(cur) >= 14:
                groups.append(cur); cur = []
        if cur: groups.append(cur)
        return stem + "".join(f'<g class="sw" style="--a:.7;--d:{4 + k * .3:.1f}s;--dl:-{k * .5:.1f}s">{"".join(g)}</g>' for k, g in enumerate(groups))
    def wisteria(x0, x1, yy, seed):
        rv = random.Random(seed); out = []
        for k in range(int((x1 - x0) / 22)):
            hx = x0 + k * 22 + rv.uniform(-5, 5); n = rv.randint(4, 7)
            cluster = "".join(f'<ellipse cx="{rv.uniform(-2, 2):.1f}" cy="{6 + j * 6}" rx="{5.5 - j * .55:.1f}" ry="4" fill="{{{"lav" if j % 2 else "holly2"}}}"/>' for j in range(n))
            out.append(f'<g transform="translate({hx:.0f} {yy})"><g class="lsw" style="--a:3">{cluster}</g></g>')
        return "".join(out)
    roses = (vine([((6, 4), (-6, -60), (26, -100), (10, -150)), ((10, -150), (-2, -190), (24, -214), (60, -212)), ((60, -212), (100, -210), (130, -222), (160, -214))], 7, 1.2, "rose", 1)
             + vine([((14, -96), (40, -104), (60, -130), (84, -120))], 4, 1.0, "rose", 2)
             + vine([((24, -170), (40, -178), (50, -196), (78, -196))], 3.5, 1.0, None, 3)
             + vine([((296, 2), (306, -60), (284, -110), (298, -160)), ((298, -160), (306, -186), (290, -206), (262, -214))], 6, 1.1, "holly", 4)
             + vine([((116, -2), (104, -40), (122, -70), (110, -104))], 4, .9, "rose", 5)
             + wisteria(40, 170, -214, 6))
    churns = "".join(f'<g transform="translate({cx} 0)"><path d="M-12 0 V-32 Q-12 -40 -6 -42 V-50 H6 V-42 Q12 -40 12 -32 V0 Z" fill="{{metal}}"/><rect x="-8" y="-54" width="16" height="5" fill="{{felt}}"/></g>' for cx in (486, 512))
    bales = ('<g transform="translate(560 0)"><rect x="-40" y="-36" width="80" height="36" rx="8" fill="{straw}"/><path d="M-26 -36 V0 M26 -36 V0" stroke="{tassel}" stroke-width="3"/></g>'
             '<g transform="translate(540 -34)"><rect x="-36" y="-30" width="72" height="30" rx="7" fill="{straw}"/><path d="M-22 -30 V0 M22 -30 V0" stroke="{tassel}" stroke-width="3"/></g>')
    return (f'<g transform="translate({x} {y})"><ellipse cx="260" cy="6" rx="320" ry="20" fill="{{shadow}}" opacity=".25"/>'
            f'<defs><radialGradient id="{PID}smk"><stop offset="0" stop-color="{{smoke}}" stop-opacity=".85"/><stop offset=".6" stop-color="{{smoke}}" stop-opacity=".45"/><stop offset="1" stop-color="{{smoke}}" stop-opacity="0"/></radialGradient></defs>{chim(46)}{chim(254, True)}{barn}'
            f'<rect x="0" y="-222" width="300" height="222" fill="{{render}}"/>{stones}{quoins}'
            f'<path d="M-16 -218 L30 -296 L270 -296 L316 -218 Z" fill="{{slate}}"/>{slate}<path d="M-16 -218 H316" stroke="{{roof}}" stroke-width="5"/><path d="M30 -296 H270" stroke="{{slate2}}" stroke-width="5"/>'
            f'{sash(30, -192)}{sash(125, -192)}{sash(220, -192)}{sash(34, -104, 54, 66, True)}{sash(212, -104, 54, 66, True)}{porch}{roses}'
            f'{lantern_hook(178, -104)}{churns}{bales}</g>')

def lantern_hook(x, y):
    return (f'<g transform="translate({x} {y})"><path d="M0 0 h24" stroke="{{woodD}}" stroke-width="5"/><g transform="translate(22 2)"><g class="lsw"><path d="M0 0 V10" stroke="{{metal}}" stroke-width="2"/>'
            f'<rect x="-10" y="10" width="20" height="28" rx="4" fill="{{lamp}}"/><rect x="-13" y="7" width="26" height="6" rx="2" fill="{{felt}}"/><rect x="-13" y="36" width="26" height="5" rx="2" fill="{{felt}}"/></g>'
            f'<circle cy="24" r="170" fill="url(#{PID}glow)" opacity="{{lightA}}"/></g></g>')

def greenhouse2(x, y, w=300, h=180):
    base = f'<rect x="-6" y="-34" width="{w + 12}" height="34" fill="{{brick}}"/>' + "".join(f'<path d="M-6 {-34 + k * 11} H{w + 6}" stroke="{{mortar}}" stroke-width="1.5" opacity=".5"/>' for k in range(1, 3))
    plants = "".join(sway(f'<path d="M0 0 V-{hh}" stroke="{{stem}}" stroke-width="4"/>' + "".join(f'<ellipse cx="{(-1) ** k * 10}" cy="-{20 + k * 18}" rx="12" ry="8" fill="{{lf2}}"/>' for k in range(hh // 20)) + "".join(f'<circle cx="{(-1) ** k * 7}" cy="-{30 + k * 22}" r="6" fill="{{tomato}}"/>' for k in range(hh // 28)), px, -34, 1.2, 5)
                     for px, hh in zip(range(28, w, 40), [110, 130, 100, 124, 116, 128, 104]))
    bars = "".join(f'<path d="M{bx} -34 V-{h}" stroke="{{frame}}" stroke-width="5"/>' for bx in range(0, w + 1, w // 6))
    refl = "".join(f'<path d="M{bx + 8} -{h - 10} L{bx + 30} -{h - 60}" stroke="#ffffff" stroke-width="6" opacity=".35"/>' for bx in range(0, w, w // 3))
    door = f'<rect x="{w / 2 - 24}" y="-{h - 30}" width="48" height="{h - 64}" fill="{{glass}}" opacity=".5"/><path d="M{w / 2 - 24} -34 V-{h - 30} H{w / 2 + 24} V-34" stroke="{{frame}}" stroke-width="5" fill="none"/>'
    pots = "".join(f'<g transform="translate({px} 0)"><path d="M-12 0 L-9 -22 H9 L12 0 Z" fill="{{potT}}"/>{sway("<circle cy=\"-6\" r=\"12\" fill=\"{lf3}\"/><circle cx=\"5\" cy=\"-12\" r=\"4\" fill=\"{tomato}\"/>", 0, -22, 2, 3.6)}</g>' for px in (-40, -14, w + 24, w + 50))
    return (f'<g transform="translate({x} {y})"><ellipse cx="{w / 2}" cy="4" rx="{w * .7:.0f}" ry="16" fill="{{shadow}}" opacity=".22"/>'
            f'<rect x="0" y="-{h}" width="{w}" height="{h}" fill="{{glass}}" opacity=".5"/>{plants}{base}'
            f'<path d="M-12 -{h} L{w / 2} -{h + 76} L{w + 12} -{h} Z" fill="{{glass}}" opacity=".55"/>{bars}{door}{refl}'
            f'<path d="M-12 -{h} L{w / 2} -{h + 76} L{w + 12} -{h} M0 -{h} H{w} M0 -{h // 2 + 20} H{w} M{w / 2} -{h + 76} V-{h}" stroke="{{frame}}" stroke-width="6" fill="none"/>'
            f'<circle cx="{w / 2}" cy="-{h // 2}" r="{w * .6:.0f}" fill="url(#{PID}glow)" opacity="calc({{lightA}} * .55)"/>{pots}</g>')

# ---------------------------------------------------------------- crops
def pumpkin2(x, y, s=1, n=9, flip=False):
    Wp, Hp = 170, 118
    bnd = [Wp * math.sin(-math.pi / 2 + math.pi * i / n) for i in range(n + 1)]
    ribs = []
    order = sorted(range(n), key=lambda i: -abs(i - (n - 1) / 2))  # outer first
    for i in order:
        L, Rr = bnd[i], bnd[i + 1]; c = abs(i - (n - 1) / 2) / ((n - 1) / 2)
        tok = "pump1" if c < .3 else "pump2" if c < .7 else "pump3"
        top, bot = -Hp * 2 + 16, 0
        d = (f"M{L * .22:.1f} {top + 10 * (1 - c):.1f} C {L * .9:.1f} {top - 6:.1f}, {L * 1.06:.1f} {-Hp * .5:.1f}, {L * .86:.1f} {-Hp * .22:.1f} "
             f"C {L * .7:.1f} {bot - 2:.1f}, {L * .35:.1f} {bot + 4:.1f}, {L * .2:.1f} {bot + 2:.1f} L {Rr * .2:.1f} {bot + 2:.1f} "
             f"C {Rr * .35:.1f} {bot + 4:.1f}, {Rr * .7:.1f} {bot - 2:.1f}, {Rr * .86:.1f} {-Hp * .22:.1f} C {Rr * 1.06:.1f} {-Hp * .5:.1f}, {Rr * .9:.1f} {top - 6:.1f}, {Rr * .22:.1f} {top + 10 * (1 - c):.1f} Z")
        ribs.append((d, tok, (L + Rr) / 2))
    body = "".join(f'<path d="{d}" fill="{{{tok}}}" stroke="{{pump3}}" stroke-width="2.5" stroke-opacity=".55"/>' for d, tok, _ in ribs)
    hl = "".join(f'<path d="M{cx * .5:.1f} {-Hp * 1.55:.1f} Q {cx * .95:.1f} {-Hp * .9:.1f} {cx * .7:.1f} {-Hp * .3:.1f}" stroke="{{pumpL}}" stroke-width="7" stroke-linecap="round" fill="none" opacity=".5"/>' for _, tok, cx in ribs if tok != "pump3")
    clip = f'<clipPath id="{PID}pc{x}">' + "".join(f'<path d="{d}"/>' for d, _, _ in ribs) + "</clipPath>"
    shade = f'<g clip-path="url(#{PID}pc{x})"><rect x="-{Wp + 20}" y="-{Hp * 2 + 30}" width="{2 * Wp + 40}" height="{Hp * 2 + 40}" fill="url(#{PID}pshade)"/><ellipse cx="-50" cy="-{Hp * 1.45:.0f}" rx="44" ry="26" fill="url(#{PID}phl)"/></g>'
    crown = f'<ellipse cx="0" cy="{-Hp * 2 + 22:.0f}" rx="{Wp * .22:.0f}" ry="12" fill="{{pump3}}"/>'
    stem = (f'<path d="M-10 {-Hp * 2 + 22:.0f} C -12 {-Hp * 2 - 10:.0f}, 4 {-Hp * 2 - 34:.0f}, 26 {-Hp * 2 - 44:.0f} L 34 {-Hp * 2 - 32:.0f} C 16 {-Hp * 2 - 22:.0f}, 10 {-Hp * 2 - 2:.0f}, 12 {-Hp * 2 + 22:.0f} Z" fill="{{pumpS}}"/>'
            f'<path d="M-2 {-Hp * 2 + 16:.0f} C -2 {-Hp * 2 - 8:.0f}, 10 {-Hp * 2 - 24:.0f}, 26 {-Hp * 2 - 36:.0f}" stroke="{{vein}}" stroke-width="2" fill="none" opacity=".6"/>'
            f'<path d="M30 {-Hp * 2 - 38:.0f} q 30 -10 30 14 q 0 18 -18 12 q -10 -6 0 -12" stroke="{{lf3}}" stroke-width="3" fill="none"/>')
    sx = -s if flip else s
    return (f'<g transform="translate({x} {y}) scale({sx} {s})"><ellipse cx="0" cy="6" rx="{Wp * 1.1:.0f}" ry="22" fill="{{shadow}}" opacity=".32"/><defs>{clip}</defs>'
            f'{body}{hl}{shade}<path d="M{-Wp * .62:.0f} {-Hp * 1.62:.0f} C {-Wp * .4:.0f} {-Hp * 2.08:.0f}, {Wp * .4:.0f} {-Hp * 2.08:.0f}, {Wp * .62:.0f} {-Hp * 1.62:.0f} Q {Wp * .4:.0f} {-Hp * 1.7:.0f} {Wp * .22:.0f} {-Hp * 1.58:.0f} Q 0 {-Hp * 1.72:.0f} {-Wp * .25:.0f} {-Hp * 1.6:.0f} Q {-Wp * .45:.0f} {-Hp * 1.7:.0f} {-Wp * .62:.0f} {-Hp * 1.62:.0f} Z" fill="{{snow}}" opacity="{{snowA}}"/>{crown}{stem}</g>')

def pleaf(s=1, tok="lf3"):
    pts = []
    for k in range(0, 181, 6):
        a = math.radians(k - 180); rr = 60 * (1 + .22 * math.cos(math.radians(k) * 5)) * (0.75 + .25 * math.sin(math.radians(k)))
        pts.append((rr * math.cos(a), rr * math.sin(a) * .9))
    d = "M0 0 " + " ".join(f"L{px:.1f} {py:.1f}" for px, py in pts) + " Z"
    veins = "".join(f'<path d="M0 0 L{50 * math.cos(math.radians(a)):.1f} {45 * math.sin(math.radians(a)):.1f}" stroke="{{vein}}" stroke-width="2.4" opacity=".7"/>' for a in (-160, -125, -90, -55, -20))
    return f'<g transform="scale({s})"><path d="M0 0 V24" stroke="{{lf3}}" stroke-width="5"/><path d="{d}" fill="{{{tok}}}"/>{veins}</g>'

def pumpkin_patch(x, y, big=1.0, small=None):
    r = random.Random(x)
    vines = (f'<path d="M{x - 260} {y - 10} C {x - 180} {y - 60}, {x - 90} {y + 10}, {x} {y - 20} S {x + 180} {y - 50}, {x + 280} {y - 6}" stroke="{{lf3}}" stroke-width="6" fill="none"/>'
             f'<path d="M{x - 120} {y - 30} c -20 -30 10 -50 20 -30 c 6 14 -14 16 -10 4" stroke="{{lf2}}" stroke-width="3" fill="none"/>')
    back = "".join(sway(pleaf(r.uniform(.7, 1.05), r.choice(["lf3", "lf2", "lf4"])), x + dx, y + dy, 3, 3.9) for dx, dy in [(-250, -40), (-170, -70), (190, -70), (260, -36), (-60, -110), (90, -112)])
    flowers = "".join(sway('<path d="M0 0 V-16" stroke="{lf3}" stroke-width="3"/><path d="M0 -16 l-10 -14 l6 2 l4 -8 l4 8 l6 -2 Z" fill="{pfl}"/>', x + dx, y + dy, 4, 3) for dx, dy in [(-210, -26), (230, -20), (-40, -90)])
    front = "".join(sway(pleaf(r.uniform(.8, 1.1), r.choice(["lf2", "lf3"])), x + dx, y + dy, 3, 4.2) for dx, dy in [(-200, 18), (180, 22), (40, 34)])
    smalls = pumpkin2(x + small[0], y + small[1], small[2], 7, True) if small else ""
    return vines + back + flowers + '<g opacity="{pumpA}">' + smalls + pumpkin2(x, y, big) + '</g>' + front

def sweetcorn(x, y, h=230):
    r = random.Random(x)
    leaves = "".join(f'<path d="M0 -{h * t:.0f} q {d * 40} -10 {d * 70} {r.uniform(10, 40):.0f}" stroke="{{cornL}}" stroke-width="8" stroke-linecap="round" fill="none"/>' for t, d in zip([.2, .35, .5, .62, .74], [1, -1, 1, -1, 1]))
    cob = f'<g transform="translate(6 -{h * .5:.0f}) rotate(18)"><ellipse rx="9" ry="22" fill="{{cob}}"/><path d="M-9 0 q -6 -20 6 -30 M9 0 q6 -20 -6 -30" stroke="{{corn}}" stroke-width="4" fill="none"/></g>'
    tassel = f'<path d="M0 -{h} l-10 -26 M0 -{h} l0 -30 M0 -{h} l10 -26 M0 -{h} l-18 -14 M0 -{h} l18 -14" stroke="{{tassel}}" stroke-width="3" stroke-linecap="round"/>'
    return sway(f'<path d="M0 0 V-{h}" stroke="{{corn}}" stroke-width="7"/>{leaves}{cob}{tassel}', x, y, 2.8, 3.6)

def beetroot(s=1):
    return f'<g transform="scale({s})"><ellipse cx="0" cy="2" rx="12" ry="9" fill="{{beet}}"/><path d="M0 -2 q-16 -20 -24 -36 M0 -2 q2 -24 0 -42 M0 -2 q14 -20 22 -34" stroke="{{beet}}" stroke-width="3" fill="none"/><ellipse cx="-24" cy="-40" rx="9" ry="14" transform="rotate(-30 -24 -40)" fill="{{lf2}}"/><ellipse cx="0" cy="-46" rx="9" ry="15" fill="{{lf3}}"/><ellipse cx="22" cy="-38" rx="9" ry="14" transform="rotate(30 22 -38)" fill="{{lf2}}"/></g>'

def lettuce(s=1):
    return f'<g transform="scale({s})"><ellipse cx="0" cy="0" rx="26" ry="8" fill="{{shadow}}" opacity=".25"/>' + "".join(f'<circle cx="{px}" cy="{py}" r="{rr}" fill="{{{c}}}"/>' for px, py, rr, c in [(-16, -10, 13, "cab3"), (16, -10, 13, "cab3"), (-8, -18, 14, "cab2"), (8, -18, 14, "cab2"), (0, -14, 12, "cab1"), (0, -24, 9, "cab1")]) + "</g>"

def potato(s=1):
    return f'<g transform="scale({s})">' + "".join(f'<circle cx="{px}" cy="{py}" r="{rr}" fill="{{{c}}}"/>' for px, py, rr, c in [(-18, -16, 16, "lf4"), (18, -16, 16, "lf4"), (0, -26, 20, "lf3"), (-8, -36, 12, "lf2"), (10, -38, 11, "lf2")]) + "".join(f'<circle cx="{px}" cy="{py}" r="3.5" fill="{{potF}}"/>' for px, py in [(-6, -46), (12, -48), (2, -50)]) + "</g>"

def onion(s=1):
    return f'<g transform="scale({s})"><ellipse cx="0" cy="-6" rx="11" ry="10" fill="{{onion}}"/><path d="M-2 -14 q-6 -26 -12 -40 M0 -14 q0 -30 2 -46 M2 -14 q8 -24 14 -36" stroke="{{lf2}}" stroke-width="4" stroke-linecap="round" fill="none"/></g>'

def strawberry(s=1):
    return f'<g transform="scale({s})"><circle cx="-10" cy="-8" r="11" fill="{{lf3}}"/><circle cx="10" cy="-8" r="11" fill="{{lf2}}"/><circle cx="0" cy="-16" r="11" fill="{{lf3}}"/><path d="M-4 -2 q4 10 8 0 Z" fill="{{tomato}}"/><circle cx="12" cy="0" r="5" fill="{{tomato}}"/></g>'

def plot(x0, x1, y, h, fn, step, scale, seed, amp=2.2):
    r = random.Random(seed)
    soil = (f'<path d="M{x0} {y - h} H{x1} L{x1 + 12} {y} H{x0 - 12} Z" fill="{{soil}}"/>'
            + "".join(f'<path d="M{x0 + 6} {y - h + k * h / 4:.0f} H{x1 - 6}" stroke="{{soil2}}" stroke-width="2" opacity=".6"/>' for k in range(1, 4))
            + f'<path d="M{x0} {y - h} H{x1} L{x1 + 12} {y} H{x0 - 12} Z" fill="{{snow}}" opacity="calc({{snowA}} * .92)"/>'
            + f'<path d="M{x0 - 12} {y} H{x1 + 12}" stroke="{{wood}}" stroke-width="10"/><path d="M{x0 - 12} {y + 5} H{x1 + 12}" stroke="{{woodD}}" stroke-width="2" opacity=".6"/>'
            + f'<path d="M{x0 - 13} {y - 4} H{x1 + 13}" stroke="{{snow}}" stroke-width="5" stroke-linecap="round" opacity="{{snowA}}"/>')
    plants = "".join(sway(fn(scale * r.uniform(.9, 1.08)), px + r.uniform(-4, 4), y - h * .35 - r.uniform(0, 6), amp, 3.4 + r.uniform(0, .8)) for px in range(int(x0 + step / 2), int(x1 - 8), step))
    return soil + plants

def beans2(x, y, h=250):
    r = random.Random(int(x))
    canes = f'<path d="M-56 0 L0 -{h} L56 0 M-24 0 L0 -{h} L24 0" stroke="{{cane}}" stroke-width="5" fill="none"/><path d="M-6 -{h - 6} l12 -6" stroke="{{felt}}" stroke-width="3"/>'
    leaves = "".join(f'<path d="M{px:.0f} {py:.0f} q 10 -14 22 -4 q -8 14 -22 4 Z" transform="rotate({r.uniform(-60, 60):.0f} {px:.0f} {py:.0f})" fill="{{{r.choice(["lf2", "lf3", "lf1"])}}}"/>'
                     for px, py in [(r.uniform(-48, 48) * (1 - t), -t * h) for t in [r.uniform(.04, .94) for _ in range(60)]])
    pods = "".join(f'<path d="M{px:.0f} {py:.0f} q 3 16 -2 30" stroke="{{lf3}}" stroke-width="4" stroke-linecap="round" fill="none"/>' for px, py in [(r.uniform(-40, 40) * (1 - t), -t * h) for t in [r.uniform(.2, .8) for _ in range(10)]])
    flowers = "".join(f'<circle cx="{r.uniform(-38, 38) * (1 - t):.0f}" cy="{-t * h:.0f}" r="4.5" fill="{{bean}}"/>' for t in [r.uniform(.1, .9) for _ in range(16)])
    return f'<ellipse cx="{x}" cy="{y + 4}" rx="74" ry="10" fill="{{shadow}}" opacity=".25"/>' + sway(canes + leaves + pods + flowers, x, y, 1.3, 5.4)

def butterflies():
    out = []
    for i, (x, y) in enumerate([(380, 900), (1500, 820), (760, 760)]):
        out.append(f'<g transform="translate({x} {y})"><g class="bfly" style="--dl:-{i * 4}s"><g class="flap" style="--dl:-{i * .2:.1f}s"><path d="M0 0 q-14 -16 -18 -4 q 2 10 18 4 Z M0 0 q14 -16 18 -4 q -2 10 -18 4 Z" fill="{{bfly{1 + i % 2}}}"/><path d="M0 0 q-10 10 -12 2 Z M0 0 q10 10 12 2 Z" fill="{{bfly{1 + i % 2}}}" opacity=".8"/></g></g></g>')
    return '<g opacity="{bflyA}">' + "".join(out) + "</g>"

def wire_fence(y, x0, x1):
    posts = "".join(f'<rect x="{x}" y="{G.hill_y(y, [6, 3], 70, x) - 46:.0f}" width="8" height="48" fill="{{post}}"/>' for x in range(x0, x1, 120))
    return posts + "".join(f'<path d="M{x0} {y - k} Q{(x0 + x1) / 2} {y - k + 6} {x1} {y - k}" stroke="{{metal}}" stroke-width="1.6" opacity=".7"/>' for k in (16, 32))

def winter_overlays():
    """Snow on roofs, sills, chimneys and the greenhouse, icicles, a snowman and falling snow. Only visible in winter (snowA)."""
    r = random.Random(31)
    ic = lambda x0, x1, y: "".join(f'<path d="M{x - 3} {y} L{x} {y + r.uniform(8, 20):.0f} L{x + 3} {y} Z" fill="{{ice}}"/>' for x in range(int(x0), int(x1), 14))
    roofs = (
        # farmhouse roof, chimney caps, porch, sills
        '<path d="M24 496 L70 418 L310 418 L356 496 Q326 482 300 488 Q262 470 226 484 Q186 466 150 482 Q112 468 76 484 Q48 476 24 496 Z" fill="{snow}"/>'
        '<path d="M24 496 Q 190 486 356 496" stroke="{snowS}" stroke-width="3" fill="none"/>' + ic(30, 350, 496)
        + '<ellipse cx="86" cy="378" rx="30" ry="8" fill="{snow}"/><ellipse cx="294" cy="378" rx="30" ry="8" fill="{snow}"/>'
        '<ellipse cx="190" cy="603" rx="40" ry="6" fill="{snow}"/>'
        + "".join(f'<rect x="{x}" y="582" width="66" height="6" rx="3" fill="{{snow}}"/>' for x in (62, 157, 252))
        + '@@BARN@@<path d="M332 568 L340 518 L510 518 L520 568 Q490 552 462 560 Q426 546 392 560 Q362 550 332 568 Z" fill="{snow}"/>' + ic(336, 516, 568)
        + '@@GH@@<path d="M818 528 L980 452 L1142 528 L1130 532 L980 464 L830 532 Z" fill="{snow}"/><rect x="824" y="670" width="312" height="8" rx="4" fill="{snow}"/>'
        + '@@FENCE@@' + "".join(f'<ellipse cx="{x + 4}" cy="{G.hill_y(712, [6, 3], 70, x) - 47:.0f}" rx="8" ry="4" fill="{{snow}}"/>' for x in range(1180, 1920, 120))
    )
    global SNOW_PARTS, SNOWMAN
    _fh, _rest = roofs.split("@@BARN@@"); _barn, _rest = _rest.split("@@GH@@"); _gh, _fence = _rest.split("@@FENCE@@")
    SNOW_PARTS = dict(farmhouse=_fh, barn=_barn, greenhouse=_gh, fence=_fence)
    roofs = _fh + _barn + _gh + _fence
    drifts = "".join(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{{snow}}"/>' for x, y, rx, ry in
                     [(140, 1072, 220, 26), (520, 1078, 260, 22), (1300, 1076, 300, 24), (1760, 1070, 220, 28), (420, 728, 200, 14), (1520, 722, 260, 12)])
    snowman = ('<g transform="translate(850 968)"><ellipse cx="0" cy="4" rx="60" ry="10" fill="{shadow}" opacity=".25"/>'
               '<circle cy="-38" r="44" fill="{snow}"/><circle cy="-106" r="32" fill="{snow}"/><circle cy="-158" r="24" fill="{snow}"/>'
               '<path d="M-40 -48 A44 44 0 0 0 30 -8" stroke="{snowS}" stroke-width="6" fill="none" opacity=".7"/>'
               '<circle cx="-8" cy="-164" r="3.2" fill="{coal}"/><circle cx="8" cy="-164" r="3.2" fill="{coal}"/><path d="M0 -156 l22 4 l-22 4 Z" fill="{carrotN}"/>'
               + "".join(f'<circle cx="0" cy="{-120 + k * 14}" r="3.5" fill="{{coal}}"/>' for k in range(3))
               + '<path d="M-26 -136 Q0 -126 26 -136 L24 -128 Q0 -118 -24 -128 Z" fill="{cloth1}"/><path d="M14 -130 l10 30 l-12 2 l-6 -28 Z" fill="{cloth1}"/>'
               '<rect x="-20" y="-196" width="40" height="28" rx="3" fill="{felt}"/><rect x="-30" y="-172" width="60" height="7" rx="3" fill="{felt}"/>'
               '<path d="M-30 -108 L-74 -136 M-60 -127 l-8 -14 M30 -108 L72 -138 M58 -128 l10 -12" stroke="{bark}" stroke-width="5" stroke-linecap="round"/></g>')
    flakes = "".join(f'<g transform="translate({r.uniform(-100, W + 100):.0f} 0)"><circle class="fall" style="--d:{r.uniform(9, 18):.1f}s;--dl:-{r.uniform(0, 18):.1f}s;--sx:{r.uniform(-40, 60):.0f}px" r="{r.choice([1.6, 2, 2.4, 3, 3.6])}" transform="translate(0 {r.uniform(0, 1080):.0f})" fill="#ffffff" opacity="{r.uniform(.6, .95):.2f}"/></g>' for _ in range(160))
    SNOWMAN = snowman
    return f'<g opacity="{{snowA}}">{roofs}{drifts}{snowman}</g>', f'<g class="snowfall" opacity="{{snowFallA}}">{flakes}</g>'

def autumn_overlays():
    """Fallen leaves on the grass and paths, and a steady fall of leaves in the wind. Only in autumn (autumnA)."""
    r = random.Random(41)
    cols = ["lf1", "lf2", "lf3", "lf4", "apple"]
    litter = "".join(f'<ellipse cx="{r.uniform(0, W):.0f}" cy="{y:.0f}" rx="{r.uniform(4, 9) * (y / 900):.1f}" ry="{r.uniform(2, 4) * (y / 900):.1f}" transform="rotate({r.uniform(-40, 40):.0f} 0 0)" fill="{{{r.choice(cols)}}}" opacity=".9"/>'
                     for y in [r.uniform(720, 1075) for _ in range(260)])
    litter = "".join(f'<ellipse cx="{r.uniform(0, W):.0f}" cy="{y:.0f}" rx="{r.uniform(4, 9) * (y / 900):.1f}" ry="{r.uniform(2, 4) * (y / 900):.1f}" fill="{{{r.choice(cols)}}}" opacity=".9"/>' for y in [r.uniform(720, 1075) for _ in range(260)])
    piles = "".join(f'<g transform="translate({x} {y})">' + "".join(f'<ellipse cx="{r.uniform(-50, 50):.0f}" cy="{r.uniform(-14, 4):.0f}" rx="{r.uniform(8, 14):.0f}" ry="{r.uniform(4, 7):.0f}" fill="{{{r.choice(cols)}}}"/>' for _ in range(40)) + "</g>"
                    for x, y in [(120, 1060), (1860, 1050), (470, 740), (1160, 740)])
    falling = "".join(f'<g transform="translate(0 {r.uniform(300, 980):.0f})"><g class="blow" style="--d:{r.uniform(10, 20):.1f}s;--dl:-{r.uniform(0, 20):.1f}s"><path d="M0 0 q10 -12 22 0 q-10 12 -22 0 Z" fill="{{{r.choice(cols)}}}" transform="scale({r.uniform(.7, 1.3):.2f})"/></g></g>' for _ in range(34))
    return f'<g opacity="{{autumnA}}">{litter}{piles}</g>', f'<g class="leaffall" opacity="{{autumnA}}">{falling}</g>'

# ---------------------------------------------------------------- weather
# Weather values are CSS variables set by the page (data-weather), not part of the season/time palettes.
WX = {
    "clear":  dict(wxSkyA=0, wxCloudA=0, wxDimA=0, rainA=0, stormA=0, snowFallA=0, windA=0),
    "cloudy": dict(wxSkyA=.45, wxCloudA=.85, wxDimA=.12, rainA=0, stormA=0, snowFallA=0, windA=0),
    "rain":   dict(wxSkyA=.6, wxCloudA=1, wxDimA=.22, rainA=.75, stormA=0, snowFallA=0, windA=0),
    "storm":  dict(wxSkyA=.75, wxCloudA=1, wxDimA=.34, rainA=1, stormA=1, snowFallA=0, windA=.4),
    "snow":   dict(wxSkyA=.5, wxCloudA=.9, wxDimA=.08, rainA=0, stormA=0, snowFallA=1, windA=0),
    "windy":  dict(wxSkyA=.18, wxCloudA=.65, wxDimA=.04, rainA=0, stormA=0, snowFallA=0, windA=1),
}
WXCOL = {  # per time of day: overcast sky, cloud, cloud shade, ground dim
    "dawn":  dict(wxSky="#8c86a0", wxCloud="#a29db3", wxCloudS="#7e7891", wxDim="#2a2438"),
    "day":   dict(wxSky="#98a2ae", wxCloud="#a9b3bf", wxCloudS="#848f9c", wxDim="#26303c"),
    "dusk":  dict(wxSky="#5f5875", wxCloud="#77708c", wxCloudS="#575069", wxDim="#1e1830"),
    "night": dict(wxSky="#15131f", wxCloud="#2b2939", wxCloudS="#1d1b29", wxDim="#06050c"),
}
def _mix(c, k, to="#0c0e16"):
    a, b = G.hx(c), G.hx(to); return G.toh([x * (1 - k) + y * k for x, y in zip(a, b)])
def wx_colours(t, weather):
    c = dict(WXCOL[t])
    if weather == "storm": c = {k: _mix(v, .42) for k, v in c.items()}
    if weather == "snow": c = {k: (_mix(v, .35, "#ffffff") if k != "wxDim" else v) for k, v in c.items()}
    return c

def bolt_points(x0, y0, x1, y1, disp, rr, depth=6):
    pts = [(x0, y0), (x1, y1)]
    for _ in range(depth):
        nxt = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            mx, my = (ax + bx) / 2 + rr.uniform(-disp, disp), (ay + by) / 2 + rr.uniform(-disp * .25, disp * .25)
            nxt += [(mx, my), (bx, by)]
        pts = nxt; disp *= .55
    return pts

def bolt(x0, x1, ground, seed):
    """A forked lightning bolt: jagged main channel to the horizon, thinner side branches, layered glow."""
    rr = random.Random(seed)
    main = bolt_points(x0, -20, x1, ground, 90, rr)
    paths = [(main, 1.0)]
    for _ in range(4):
        i = rr.randint(len(main) // 6, len(main) * 3 // 4); bx, by = main[i]
        ex = bx + rr.choice([-1, 1]) * rr.uniform(60, 180); ey = by + rr.uniform(80, 220)
        br = bolt_points(bx, by, ex, min(ey, ground - 10), 40, rr, 5); paths.append((br, .45))
        if rr.random() < .5:
            j = rr.randint(len(br) // 4, len(br) * 3 // 4); cx_, cy_ = br[j]
            paths.append((bolt_points(cx_, cy_, cx_ + rr.uniform(-80, 80), cy_ + rr.uniform(40, 110), 20, rr, 4), .25))
    out = []
    for pts, w in paths:
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        out.append(f'<path d="{d}" stroke="#7f9cff" stroke-width="{22 * w:.1f}" stroke-opacity=".12" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
                   f'<path d="{d}" stroke="#c9d8ff" stroke-width="{7 * w:.1f}" stroke-opacity=".45" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
                   f'<path d="{d}" stroke="#ffffff" stroke-width="{max(1.2, 2.6 * w):.1f}" fill="none" stroke-linejoin="round" stroke-linecap="round"/>')
    return "".join(out), (x0 + x1) / 2

def bolts():
    """Three bolts in different places with their own timing; each lights the clouds around it."""
    sky, flashes = [], []
    for i, (x0, x1, seed) in enumerate([(1250, 1180, 3), (520, 610, 8), (1660, 1720, 13)]):
        shape, cx = bolt(x0, x1, 560, seed)
        dur, dl = [13, 17, 23][i], [-2, -9, -15][i]
        st = ' opacity="1"' if i == 0 else ' opacity="0"'   # still renders show the first bolt only
        sky.append(f'<g class="bolt" style="--d:{dur}s;--dl:{dl}s"{st}>{shape}</g>')
        fo = ' opacity=".55"' if i == 0 else ' opacity="0"'
        flashes.append(f'<ellipse class="skyflash" style="--d:{dur}s;--dl:{dl}s" cx="{cx:.0f}" cy="200" rx="700" ry="420" fill="url(#{PID}bflash)"{fo}/>')
    return "".join(sky), "".join(flashes)

def weather_layers():
    r = random.Random(57)
    bolt_sky, bolt_flash = bolts()
    bolts_sky = f'<defs><radialGradient id="{PID}bflash"><stop offset="0" stop-color="#e8eeff" stop-opacity=".9"/><stop offset=".5" stop-color="#b9c8ff" stop-opacity=".35"/><stop offset="1" stop-color="#b9c8ff" stop-opacity="0"/></radialGradient></defs><g opacity="{{stormA}}">{bolt_flash}{bolt_sky}</g>'
    def wcloud(x, y, s):
        return (f'<g transform="translate({x} {y}) scale({s})"><g class="wdrift" style="--dl:-{r.uniform(0, 120):.0f}s">'
                '<ellipse cx="0" cy="18" rx="190" ry="40" fill="{wxCloudS}"/><circle cx="-110" cy="0" r="58" fill="{wxCloud}"/><circle cx="-40" cy="-40" r="82" fill="{wxCloud}"/>'
                '<circle cx="50" cy="-52" r="92" fill="{wxCloud}"/><circle cx="140" cy="-6" r="62" fill="{wxCloud}"/><ellipse cx="0" cy="10" rx="200" ry="46" fill="{wxCloud}"/>'
                '<ellipse cx="0" cy="40" rx="170" ry="16" fill="{wxCloudS}" opacity=".8"/></g></g>')
    sky = (f'<rect x="-400" y="-1600" width="{W + 800}" height="{H + 1600}" fill="{{wxSky}}" opacity="{{wxSkyA}}"/>'
           f'<g opacity="{{wxCloudA}}">' + "".join(wcloud(x, y, s) for x, y, s in [(120, 120, 1.3), (520, 70, 1.6), (980, 140, 1.4), (1400, 60, 1.7), (1820, 150, 1.3), (760, 260, 1.0), (1600, 300, .9), (260, 300, .9)]) + "</g>"
           + bolts_sky)
    drops = "".join(f'<g transform="translate({r.uniform(-300, W + 300):.0f} 0)"><path class="raindrop" style="--d:{r.uniform(.55, .95):.2f}s;--dl:-{r.uniform(0, 1):.2f}s" d="M0 0 l-7 26" transform="translate(0 {r.uniform(0, 1080):.0f})" stroke="#b4c4d8" stroke-width="{r.choice([1.6, 2, 2.4])}" stroke-linecap="round" opacity="{r.uniform(.45, .85):.2f}"/></g>' for _ in range(150))
    heavy = "".join(f'<g transform="translate({r.uniform(-300, W + 300):.0f} 0)"><path class="raindrop" style="--d:{r.uniform(.45, .75):.2f}s;--dl:-{r.uniform(0, 1):.2f}s" d="M0 0 l-12 34" transform="translate(0 {r.uniform(0, 1080):.0f})" stroke="#a9bcd3" stroke-width="2.2" stroke-linecap="round" opacity="{r.uniform(.4, .8):.2f}"/></g>' for _ in range(90))
    def gust(seed):
        rg = random.Random(seed); out = []
        for k in range(3):  # three short tapered streaks, slightly offset, like a cartoon gust
            y = k * 14 + rg.uniform(-3, 3); x = k * 26 + rg.uniform(-8, 8); L = rg.uniform(90, 150)
            d = f"M{x:.0f} {y:.0f} q{L * .5:.0f} {-8 - k * 2} {L:.0f} {rg.uniform(-4, 6):.0f}"
            out.append(f'<path d="{d}" stroke="url(#{PID}gustg)" stroke-width="9" stroke-linecap="round" fill="none" opacity=".18"/>'
                       f'<path d="{d}" stroke="url(#{PID}gustg)" stroke-width="2.6" stroke-linecap="round" fill="none" opacity=".75"/>')
        leaf = rg.choice(["lf1", "lf2", "lf3"])
        out.append(f'<path d="M150 4 q8 -9 17 0 q-8 9 -17 0 Z" fill="{{{leaf}}}" opacity="{{leafA}}"/><circle cx="96" cy="22" r="3" fill="#ffffff" opacity="{{snowA}}"/>')
        return "".join(out)
    # not drawn any more (gusts were removed), but still made: it draws from the random stream, so the rest of the
    # garden stays exactly as approved
    _gusts = (f'<defs><linearGradient id="{PID}gustg" x1="0" x2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0"/><stop offset=".45" stop-color="#ffffff" stop-opacity=".9"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient></defs>'
             + "".join(f'<g transform="translate(0 {r.uniform(300, 960):.0f})"><g class="gustline" style="--d:{r.uniform(2.6, 4.4):.1f}s;--dl:-{r.uniform(0, 5):.1f}s">{gust(k)}</g></g>' for k in range(9)))
    ground = (f'<rect x="-400" y="-1600" width="{W + 800}" height="{H + 1600}" fill="{{wxDim}}" opacity="{{wxDimA}}"/>'
              f'<g class="rainfall" opacity="{{rainA}}">{drops}</g><g class="rainfall" opacity="{{stormA}}">{heavy}</g>'
              f'<g opacity="{{stormA}}">' + "".join(f'<rect class="flash" style="--d:{d}s;--dl:{dl}s" x="-400" y="-1600" width="{W + 800}" height="{H + 1600}" fill="#dfe7ff" opacity="0"/>' for d, dl in ((13, -2), (17, -9), (23, -15))) + '</g>')
    return sky, ground

def spring_overlays():
    """Daffodils and tulips along the front and by the house, with petals blowing. Only in spring (springA)."""
    r = random.Random(61); out = []
    def daffodil():
        return ('<path d="M0 0 V-38" stroke="{sprStem}" stroke-width="3"/><path d="M-2 0 q-8 -20 -4 -34" stroke="{sprLeaf}" stroke-width="3" fill="none"/>'
                '<g transform="translate(0 -40)">' + "".join(f'<ellipse cx="0" cy="-6" rx="4" ry="7" transform="rotate({a})" fill="{{daff}}"/>' for a in range(0, 360, 60)) +
                '<circle r="4.5" fill="{daffC}"/></g>')
    def tulip(c):
        return (f'<path d="M0 0 V-34" stroke="{{sprStem}}" stroke-width="3"/><ellipse cx="-7" cy="-10" rx="4" ry="12" transform="rotate(-20 -7 -10)" fill="{{sprLeaf}}"/>'
                f'<path d="M-7 -34 Q-7 -50 0 -48 Q7 -50 7 -34 Q0 -30 -7 -34 Z" fill="{c}"/><path d="M0 -48 L0 -36" stroke="#00000022" stroke-width="2"/>')
    global DAFFODIL, TULIP
    DAFFODIL, TULIP = daffodil, tulip
    spots = [(x, 1046 + r.uniform(-6, 8)) for x in range(20, 1920, 34)] + [(x, 726 + r.uniform(-4, 4)) for x in range(20, 520, 26)] + [(x, 870 + r.uniform(-4, 4)) for x in range(840, 900, 20)]
    for x, y in spots:
        if 880 < x < 1120 and y > 1000: continue   # keep the path clear
        if 140 < x < 245 and y < 760: continue     # nothing in front of the farmhouse door
        out.append(sway(daffodil() if r.random() < .5 else tulip(r.choice(["{tul1}", "{tul2}", "{tul3}", "{tul4}", "{tul5}"])), x + r.uniform(-8, 8), y, 3, 3.4))
    petals = "".join(f'<g transform="translate(0 {r.uniform(300, 950):.0f})"><g class="blow" style="--d:{r.uniform(12, 22):.1f}s;--dl:-{r.uniform(0, 20):.1f}s"><ellipse rx="4" ry="2.6" fill="{{{r.choice(["blos1", "blos2", "blos3"])}}}"/></g></g>' for _ in range(26))
    return f'<g opacity="{{springA}}">{"".join(out)}</g>', f'<g class="petalfall" opacity="{{springA}}">{petals}</g>'

# ---------------------------------------------------------------- scene
def scene(milky):
    b = [sky(milky)]
    b += [cloud2(x, y, s) for x, y, s in [(260, 160, 1), (820, 100, .7), (1380, 300, .85), (1650, 150, .6)]]
    wx_sky, wx_ground = weather_layers()
    b += [birds(), wx_sky]
    b += [hills(470, [30, 14], 60, "hfar"), f'<rect width="{W}" height="{H}" fill="url(#{PID}haze)" opacity=".7"/>', hills(520, [34, 16], 61, "h1"), patchwork()]
    b += [hills(590, [26, 12], 62, "h2")]
    b += [apple_tree_small(x, G.hill_y(590, [26, 12], 62, x) + 26, s) for x, s in [(720, .62), (840, .72), (1010, .66), (1150, .78), (1260, .6)]]
    b += [hills(660, [16, 8], 63, "h3")]
    b += ['<path d="M0 700 Q 960 660 1920 706 V1080 H0 Z" fill="{grass1}"/>']
    b += ["".join(f'<path d="M{i * 260 - 320} {H} L{i * 260 - 40} 690 L{i * 260 + 80} 690 L{i * 260 - 100} {H} Z" fill="{{grass2}}" opacity=".35"/>' for i in range(10))]
    b += [wire_fence(712, 1180, 1920)]
    b += [f'<g class="house-farm">{farmhouse(40, 714)}</g>', f'<g class="house-shed">{shed2(150, 712)}</g>', greenhouse2(830, 708)]
    b += ['<g class="house-shed">' + "".join(hollyhock(x, 716, 200 + (x * 7) % 60) for x in (60, 96, 132)) + '</g>']
    b += [sweetcorn(x, 760, 210 + (x * 13) % 40) for x in range(1210, 1900, 46)]
    # path from the greenhouse down
    b += ['<path d="M905 1080 C 940 900 960 800 968 712 L1012 712 C 1020 800 1050 900 1105 1080 Z" fill="{gravel}"/>',
          "".join(f'<circle cx="{960 + (y - 712) * .18 * ((i % 5) - 2) / 2:.0f}" cy="{y}" r="{2 + (y - 700) / 160:.1f}" fill="{{gravel2}}"/>' for i, y in enumerate(range(720, 1080, 9)))]
    b += [beans2(560, 760, 240), beans2(690, 764, 250)]
    b += [plot(1200, 1880, 850, 46, potato, 64, .85, 1), plot(90, 820, 860, 50, onion, 34, .9, 2), plot(1230, 1900, 930, 50, beetroot, 40, .9, 3)]
    b += [plot(60, 800, 980, 56, lettuce, 58, 1.0, 4, 1.2)]
    b += [pumpkin_patch(1460, 1030, 1.0, small=(250, 22, .55)), plot(1690, 1920, 1060, 30, strawberry, 40, 1, 5, 1.5)]
    b += [pumpkin_patch(640, 1052, .62)]
    b += [lantern(1050, 712), can_(1860, 1010)]
    b += [lavender(x, 1040) for x in (60, 150, 240, 330)]
    b += [daisies(0, 1920, 1050, 60, 4), grass(0, 1920, 1078, 90, 5)]
    snow_static, snow_fall = winter_overlays()
    leaf_static, leaf_fall = autumn_overlays()
    spring_static, spring_fall = spring_overlays()
    b += [leaf_static, spring_static, snow_static, leaf_fall, spring_fall, wx_ground, butterflies(), f'<g opacity="{{leafA}}">{blowing()}</g>', f'<g opacity="{{ffA}}">{fireflies(150, 1850, 640, 1020, 28, 3)}</g>', snow_fall, f'<rect x="-400" y="-1600" width="{W + 400}" height="{H + 1600}" fill="url(#{PID}lf)" opacity=".42"/>']
    return "".join(b).replace("PID", PID)

if __name__ == "__main__":
    milky = milky_way_png()
    body = scene(milky)
    for season in ("spring", "summer", "autumn", "winter"):
        for t in ("dawn", "day", "dusk", "night"):
            svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><style>.house-shed{{display:none}}</style>{G.fill_static(body, t, {**pal(t, season), **WX["clear"], **wx_colours(t, "cloudy")})}</svg>'
            name = {"summer": f"al-{t}", "winter": f"al-w-{t}", "autumn": f"al-a-{t}", "spring": f"al-s-{t}"}[season]
            (OUT / f"{name}.svg").write_text(svg)
            subprocess.run(["rsvg-convert", str(OUT / f"{name}.svg"), "-o", str(OUT / f"{name}.png")], check=True)
    def wxpal(t, season, weather):
        p = pal(t, season); p.update(WX[weather]); p.update(wx_colours(t, weather)); return p
    G_fill = lambda t, p: f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><style>.house-shed{{display:none}}</style>{G.fill_static(body, t, p)}</svg>'
    for name, (t, se, wxn) in {"wx-summer-rain-day": ("day", "summer", "rain"), "wx-summer-storm-dusk": ("dusk", "summer", "storm"), "wx-summer-storm-night": ("night", "summer", "storm"),
                              "wx-autumn-rain-day": ("day", "autumn", "rain"), "wx-autumn-windy-day": ("day", "autumn", "windy"), "wx-winter-snow-day": ("day", "winter", "snow"),
                              "wx-winter-cloudy-dawn": ("dawn", "winter", "cloudy"), "wx-winter-windy-dusk": ("dusk", "winter", "windy")}.items():
        (OUT / f"{name}.svg").write_text(G_fill(t, wxpal(t, se, wxn)))
        subprocess.run(["rsvg-convert", "-w", "960", str(OUT / f"{name}.svg"), "-o", str(OUT / f"{name}.png")], check=True)
    css = [".scene { " + " ".join(f"--{k}:{v};" for k, v in WX["clear"].items()) + " --wind:1; --windS:1; }"]
    for wxn, vals in WX.items():
        css.append(f'.scene[data-weather="{wxn}"] {{ ' + " ".join(f"--{k}:{v};" for k, v in vals.items()) + " }")
    for t in WXCOL:
        css.append(f'.scene[data-time="{t}"] {{ ' + " ".join(f"--{k}:{v};" for k, v in wx_colours(t, "cloudy").items()) + " }")
        for wxn in ("storm", "snow"):
            css.append(f'.scene[data-weather="{wxn}"][data-time="{t}"] {{ ' + " ".join(f"--{k}:{v};" for k, v in wx_colours(t, wxn).items()) + " }")
    (OUT / "wx.css").write_text("\n".join(css))
    # palette json must not carry weather keys (the weather CSS sets them)
    (OUT / "al-live.svg").write_text(G.to_live(body))
    (OUT / "al-pal.json").write_text(json.dumps({se: {t: pal(t, se) for t in ("dawn", "day", "dusk", "night")} for se in ("spring", "summer", "autumn", "winter")}))
    print("ok", len(body))
