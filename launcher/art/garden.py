"""Five animated British back-garden backgrounds, each with dawn / day / dusk / night colour sets.

Shapes take colour tokens written as {name}. For the live HTML they become CSS variables (style="fill:var(--name)"),
so the time of day changes by swapping variables; for checking, still PNGs are rendered with the tokens filled in.
Night sky = the 'Cheese Moon C' sky (violet gradient, Milky Way, stars) without Earth or cheese."""
import math, random, re, subprocess, pathlib, colorsys

W, H = 1920, 1080
OUT = pathlib.Path(__file__).parent

# ---------------------------------------------------------------- palettes
DAY = dict(
    h1="#a9cf8c", h2="#86b96b", h3="#6ea657", hedge="#3f7a3a", hedge2="#336a31",
    grass1="#7dbb5c", grass2="#8cc768", grass3="#5c9e45", path="#d8c9a6", path2="#c4b48e",
    soil="#7a5236", soil2="#5f3f29", wood="#a5774b", wood2="#8a6039", woodD="#6b4a2c", post="#7a5634",
    brick="#b4674a", brick2="#9a553b", mortar="#d9b9a0", slate="#5e6b7d", slate2="#4d5869", render="#e7dcc7",
    roof="#4f5560", felt="#3d4148", frame="#f2f0ea", glass="#cfe8ef", win="#5f7792", door="#3f6b52", door2="#7c3b31",
    bark="#7a5638", lf1="#8fca5e", lf2="#66a948", lf3="#4c8a3a", lf4="#3a7231", apple="#d6453a",
    cab1="#9fcf83", cab2="#7db862", cab3="#5d9a4a", carrotTop="#6fb24c", carrot="#ee7a31",
    pump1="#f08a2c", pump2="#e0731e", pump3="#c95f14", pumpS="#5f7f2e", marrow1="#5d9a3d", marrow2="#a8d27a",
    sunP="#f6c935", sunC="#6b3f1e", stem="#5a9a3e", cane="#c8a36a", bean="#e0473a", holly="#e57aa8", holly2="#f3a6c6",
    lav="#9a7fd1", rose="#e34f5d", daisy="#ffffff", daisyC="#f2c230",
    stone="#c9c3b6", stone2="#a8a194", butt="#3d5c3f", metal="#9aa7b1", can="#4f8f6a", cloth1="#e7505a", cloth2="#f3f1ea",
    cloth3="#5a8fd6", cloth4="#f2c94c", ribbon="#3d7fd6", ribbon2="#c9a23a", bunt1="#d64b3a", bunt2="#f4c44c", bunt3="#4f8fd0",
    shadow="#2a3a22", lamp="#e9dcc0", gnome="#d64b3a",
)
LIGHTS = {  # not scaled by the night shading: lit windows, lanterns, sky, sun
    "day":   dict(win="#5f7792", lamp="#e9dcc0", lightA=0, starA=0, nightA=0, sunA=1, cloudA=.95, cloud="#ffffff", cloudS="#c9dced",
                  sky1="#3f97d6", sky2="#78c0ec", sky3="#c4e8f5", sky4="#f2f2d8", sunC="#fff3b0", sunH="#fff0b0",
                  sunT="translate(1500px, 230px)", haze="#ffffff", hazeA=.0),
    "dawn":  dict(win="#f0c98a", lamp="#ffe2a0", lightA=.3, starA=.18, nightA=0, sunA=1, cloudA=.9, cloud="#ffd9cf", cloudS="#d9a4b0",
                  sky1="#2d4f8a", sky2="#8f8cc2", sky3="#f2b2a6", sky4="#ffd9a2", sunC="#ffd27a", sunH="#ffb57a",
                  sunT="translate(380px, 470px)", haze="#ffb7a0", hazeA=.16),
    "dusk":  dict(win="#ffcf70", lamp="#ffd27a", lightA=.75, starA=.35, nightA=0, sunA=1, cloudA=.85, cloud="#f6a98d", cloudS="#a3607a",
                  sky1="#1f2456", sky2="#5d4a8a", sky3="#df7f7c", sky4="#ffb66a", sunC="#ffb45a", sunH="#ff8a4a",
                  sunT="translate(1600px, 470px)", haze="#ff9a6a", hazeA=.2),
    "night": dict(win="#ffd27a", lamp="#ffd27a", lightA=1, starA=1, nightA=1, sunA=0, cloudA=.25, cloud="#3a3060", cloudS="#241c44",
                  sky1="#05030f", sky2="#150e33", sky3="#2a2457", sky4="#6d4f8a", sunC="#ffd27a", sunH="#ffd27a",
                  sunT="translate(1580px, 900px)", haze="#2a1f4a", hazeA=.0),
}
SHADE = {  # multiply + mix toward a colour, per time
    "day": ((1, 1, 1), "#ffffff", 0),
    "dawn": ((1.0, .86, .84), "#ffb3a0", .08),
    "dusk": ((.9, .68, .62), "#7a3a5a", .12),
    "night": ((.42, .42, .62), "#2a2457", .26),
}

def hx(c): return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
def toh(t): return "#" + "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in t)
def shade(c, t):
    m, mixc, k = SHADE[t]
    r = [a * b for a, b in zip(hx(c), m)]
    return toh([a * (1 - k) + b * k for a, b in zip(r, hx(mixc))])

def palette(t):
    p = {k: shade(v, t) for k, v in DAY.items()}
    p.update(LIGHTS[t])
    return p

# ---------------------------------------------------------------- helpers
R = random.Random(1)
def sway(inner, x, y, amp=3, dur=4.2, cls="sw"):
    dl = -(x / 520) - R.uniform(0, .6)
    return f'<g transform="translate({x:.0f} {y:.0f})"><g class="{cls}" style="--a:{amp};--d:{dur:.2f}s;--dl:{dl:.2f}s">{inner}</g></g>'

def hills(base, amps, seed, tok, step=32):
    r = random.Random(seed)
    waves = [(a, r.uniform(.0015, .004) * (i + 1), r.uniform(0, 6.28)) for i, a in enumerate(amps)]
    pts = [(x, base + sum(a * math.sin(x * f + p) for a, f, p in waves)) for x in range(-step, W + 2 * step, step)]
    d = f"M{pts[0][0]} {pts[0][1]:.1f}" + "".join(f" Q{x0} {y0:.1f} {(x0 + x1) / 2:.1f} {(y0 + y1) / 2:.1f}" for (x0, y0), (x1, y1) in zip(pts, pts[1:]))
    return f'<path d="{d} L{W + 2 * step} {H} L{-step} {H} Z" fill="{{{tok}}}"/>'

def sky(pid):
    stars = []
    r = random.Random(77)
    for i in range(330):
        x, y, s = r.uniform(0, W), r.uniform(0, 640) ** 1.05 * .9, r.choice([.8, 1, 1, 1.3, 1.6, 2.1])
        tw = ' class="tw" style="--dl:-%.1fs"' % r.uniform(0, 4) if i % 9 == 0 else ""
        stars.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{s}" fill="#ffffff" opacity="{r.uniform(.35, .95):.2f}"{tw}/>')
    return f"""
<defs>
 <linearGradient id="{pid}sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{{sky1}}"/><stop offset=".42" stop-color="{{sky2}}"/><stop offset=".62" stop-color="{{sky3}}"/><stop offset=".72" stop-color="{{sky4}}"/></linearGradient>
 <linearGradient id="{pid}nsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#05030f"/><stop offset=".45" stop-color="#150e33"/><stop offset=".6" stop-color="#2a2457"/><stop offset=".7" stop-color="#6d4f8a"/></linearGradient>
 <radialGradient id="{pid}milk"><stop offset="0" stop-color="#d8dcff"/><stop offset="1" stop-color="#d8dcff" stop-opacity="0"/></radialGradient>
 <radialGradient id="{pid}glow"><stop offset="0" stop-color="#ffd27a" stop-opacity=".75"/><stop offset=".45" stop-color="#ffb84a" stop-opacity=".22"/><stop offset="1" stop-color="#ffb84a" stop-opacity="0"/></radialGradient>
 <radialGradient id="{pid}sunh"><stop offset="0" stop-color="{{sunH}}" stop-opacity=".8"/><stop offset=".4" stop-color="{{sunH}}" stop-opacity=".2"/><stop offset="1" stop-color="{{sunH}}" stop-opacity="0"/></radialGradient>
 <linearGradient id="{pid}lf" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".85"/><stop offset=".2" stop-color="#000" stop-opacity="0"/></linearGradient>
 <linearGradient id="{pid}tf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".6"/><stop offset=".12" stop-color="#000" stop-opacity="0"/></linearGradient>
 <radialGradient id="{pid}vig" cx="55%" cy="45%" r="80%"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".55"/></radialGradient>
 <filter id="{pid}blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="40"/></filter>
</defs>
<rect width="{W}" height="{H}" fill="url(#{pid}sky)"/>
<g opacity="{{nightA}}"><rect width="{W}" height="{H}" fill="url(#{pid}nsky)"/><ellipse cx="900" cy="300" rx="1100" ry="120" transform="rotate(-14 900 300)" fill="url(#{pid}milk)" opacity=".45" filter="url(#{pid}blur)"/></g>
<g opacity="{{starA}}">{"".join(stars)}</g>
<g transform-token="{{sunT}}" opacity="{{sunA}}"><circle r="260" fill="url(#{pid}sunh)"/><circle r="70" fill="{{sunC}}"/></g>"""

def cloud(x, y, s):
    return (f'<g transform="translate({x} {y}) scale({s})"><g class="drift" style="--dl:-{R.uniform(0, 160):.0f}s" opacity="{{cloudA}}">'
            '<ellipse cx="0" cy="0" rx="110" ry="34" fill="{cloud}"/><circle cx="-40" cy="-18" r="40" fill="{cloud}"/><circle cx="22" cy="-34" r="52" fill="{cloud}"/><circle cx="72" cy="-8" r="34" fill="{cloud}"/>'
            '<ellipse cx="0" cy="18" rx="104" ry="14" fill="{cloudS}" opacity=".55"/></g></g>')

def terrace(y, x0, x1, hw=150, hh=170, seed=3):
    r = random.Random(seed); out = []; x = x0
    while x < x1:
        top = y - hh
        out.append(f'<rect x="{x}" y="{top}" width="{hw}" height="{hh}" fill="{{brick}}"/>')
        out.append(f'<path d="M{x - 4} {top + 2} L{x + 18} {top - 46} L{x + hw - 18} {top - 46} L{x + hw + 4} {top + 2} Z" fill="{{slate}}"/>')
        out.append(f'<rect x="{x + hw - 34}" y="{top - 78}" width="26" height="44" fill="{{brick2}}"/><rect x="{x + hw - 31}" y="{top - 88}" width="8" height="12" fill="{{post}}"/><rect x="{x + hw - 19}" y="{top - 86}" width="8" height="10" fill="{{post}}"/>')
        # back extension + windows
        out.append(f'<rect x="{x + 10}" y="{top + 70}" width="{hw * .48:.0f}" height="{hh - 70}" fill="{{brick2}}"/><path d="M{x + 8} {top + 72} L{x + 10 + hw * .24:.0f} {top + 52} L{x + 12 + hw * .48:.0f} {top + 72} Z" fill="{{slate2}}"/>')
        for wx, wy, ww, wh in [(x + hw * .58, top + 22, hw * .28, 40), (x + hw * .12, top + 18, hw * .26, 36), (x + hw * .18, top + 96, hw * .2, 34)]:
            lit = r.random() < .6
            out.append(f'<rect x="{wx:.0f}" y="{wy:.0f}" width="{ww:.0f}" height="{wh}" fill="{{{"win" if lit else "slate2"}}}"/><path d="M{wx + ww / 2:.0f} {wy} V{wy + wh} M{wx:.0f} {wy + wh / 2:.0f} H{wx + ww:.0f}" stroke="{{frame}}" stroke-width="3"/>')
            if lit: out.append(f'<circle cx="{wx + ww / 2:.0f}" cy="{wy + wh / 2:.0f}" r="{ww * 1.1:.0f}" fill="url(#PIDglow)" opacity="{{lightA}}"/>')
        x += hw
    return "".join(out)

def fence(y, x0, x1, h=110):
    boards = "".join(f'<rect x="{x}" y="{y - h + (6 if (x // 34) % 2 else 0)}" width="31" height="{h}" fill="{{wood}}"/>' for x in range(x0, x1, 34))
    rails = f'<rect x="{x0}" y="{y - h + 22}" width="{x1 - x0}" height="9" fill="{{woodD}}" opacity=".55"/><rect x="{x0}" y="{y - 30}" width="{x1 - x0}" height="9" fill="{{woodD}}" opacity=".55"/>'
    posts = "".join(f'<rect x="{x}" y="{y - h - 10}" width="16" height="{h + 10}" fill="{{post}}"/>' for x in range(x0, x1, 238))
    return boards + rails + posts

def wall(y, x0, x1, h=180):
    lines = "".join(f"M{x0} {yy}H{x1}" for yy in range(y - h + 22, y, 22))
    verts = "".join(f"M{xx} {yy}V{yy + 22}" for i, yy in enumerate(range(y - h, y, 22)) for xx in range(x0 + (0 if i % 2 else 26), x1, 52))
    cap = f'<rect x="{x0 - 6}" y="{y - h - 14}" width="{x1 - x0 + 12}" height="16" fill="{{stone2}}"/>'
    return f'<rect x="{x0}" y="{y - h}" width="{x1 - x0}" height="{h}" fill="{{brick}}"/><path d="{lines}{verts}" stroke="{{mortar}}" stroke-width="2.4" opacity=".55"/>{cap}'

def tree(x, y, s=1, apples=True):
    can = (f'<circle cx="0" cy="-250" r="120" fill="{{lf3}}"/><circle cx="-95" cy="-200" r="92" fill="{{lf3}}"/><circle cx="95" cy="-205" r="96" fill="{{lf4}}"/>'
           f'<circle cx="-40" cy="-300" r="90" fill="{{lf2}}"/><circle cx="55" cy="-310" r="80" fill="{{lf2}}"/><circle cx="-110" cy="-260" r="60" fill="{{lf2}}"/>'
           f'<circle cx="10" cy="-340" r="60" fill="{{lf1}}"/><circle cx="-70" cy="-330" r="40" fill="{{lf1}}"/>')
    if apples:
        r = random.Random(int(x))
        can += "".join(f'<circle cx="{r.uniform(-140, 140):.0f}" cy="{r.uniform(-360, -170):.0f}" r="9" fill="{{apple}}"/>' for _ in range(14))
    trunk = f'<path d="M-24 0 C -18 -80 -30 -150 -8 -210 L 14 -210 C 30 -150 20 -80 26 0 Z" fill="{{bark}}"/><path d="M0 -160 C 30 -190 50 -200 70 -230" stroke="{{bark}}" stroke-width="16" fill="none" stroke-linecap="round"/>'
    return f'<g transform="translate({x} {y}) scale({s})"><ellipse cx="0" cy="4" rx="130" ry="18" fill="{{shadow}}" opacity=".25"/>{trunk}{sway(can, 0, 0, 1.2, 6.5, "sws")}</g>'

def shed(x, y, s=1):
    planks = "".join(f'<path d="M{px} -150 V0" stroke="{{woodD}}" stroke-width="2" opacity=".5"/>' for px in range(10, 220, 20))
    return (f'<g transform="translate({x} {y}) scale({s})"><ellipse cx="110" cy="4" rx="140" ry="14" fill="{{shadow}}" opacity=".25"/>'
            f'<rect x="0" y="-150" width="220" height="150" fill="{{wood}}"/>{planks}<path d="M-16 -146 L110 -222 L236 -146 Z" fill="{{felt}}"/>'
            f'<rect x="130" y="-120" width="62" height="120" fill="{{door}}"/><circle cx="182" cy="-60" r="4" fill="{{metal}}"/>'
            f'<rect x="24" y="-116" width="72" height="52" fill="{{win}}"/><path d="M60 -116 V-64 M24 -90 H96" stroke="{{frame}}" stroke-width="4"/>'
            f'<circle cx="60" cy="-90" r="70" fill="url(#PIDglow)" opacity="{{lightA}}"/>'
            f'<rect x="18" y="-60" width="84" height="14" fill="{{woodD}}"/>' + "".join(sway(f'<circle r="14" fill="{{{c}}}"/>', 30 + i * 22, -64, 2, 3.6) for i, c in enumerate(["rose", "holly", "lav", "rose"])) + "</g>")

def greenhouse(x, y, w=260, h=170):
    bars = "".join(f'<path d="M{bx} 0 V-{h}" stroke="{{frame}}" stroke-width="4"/>' for bx in range(0, w + 1, w // 6))
    plants = "".join(sway(f'<path d="M0 0 V-60" stroke="{{stem}}" stroke-width="4"/><circle cx="-10" cy="-40" r="12" fill="{{lf2}}"/><circle cx="10" cy="-55" r="12" fill="{{lf2}}"/><circle cx="6" cy="-30" r="7" fill="{{apple}}"/>', px, -10, 1.5, 5)
                     for px in range(30, w, 46))
    return (f'<g transform="translate({x} {y})"><rect x="0" y="-{h}" width="{w}" height="{h}" fill="{{glass}}" opacity=".55"/>{plants}'
            f'<path d="M-10 -{h} L{w / 2} -{h + 70} L{w + 10} -{h}" fill="{{glass}}" opacity=".6"/>{bars}'
            f'<path d="M-10 -{h} L{w / 2} -{h + 70} L{w + 10} -{h} M0 -{h} H{w} M0 -{h // 2} H{w}" stroke="{{frame}}" stroke-width="5" fill="none"/>'
            f'<circle cx="{w / 2}" cy="-{h // 2}" r="{w * .6:.0f}" fill="url(#PIDglow)" opacity="calc({{lightA}} * .6)"/></g>')

def bed(x, y, w, h=60):
    return (f'<rect x="{x}" y="{y - h}" width="{w}" height="{h}" fill="{{soil}}"/><rect x="{x}" y="{y - h}" width="{w}" height="10" fill="{{soil2}}"/>'
            f'<rect x="{x - 8}" y="{y - 24}" width="{w + 16}" height="30" rx="3" fill="{{wood}}"/><path d="M{x - 8} {y - 9} H{x + w + 8}" stroke="{{woodD}}" stroke-width="2" opacity=".5"/>')

def cabbage(s=1):
    return (f'<g transform="scale({s})"><ellipse cx="0" cy="-2" rx="34" ry="12" fill="{{shadow}}" opacity=".3"/><circle cx="-18" cy="-20" r="20" fill="{{cab3}}"/><circle cx="18" cy="-20" r="20" fill="{{cab3}}"/>'
            f'<circle cx="0" cy="-26" r="24" fill="{{cab2}}"/><circle cx="0" cy="-30" r="14" fill="{{cab1}}"/><path d="M0 -44 V-14 M-12 -36 Q0 -28 12 -36" stroke="{{cab1}}" stroke-width="2" fill="none"/></g>')

def carrot_top(s=1):
    return f'<g transform="scale({s})"><path d="M0 0 q-14 -34 -24 -42 M0 0 q-2 -44 2 -56 M0 0 q14 -34 24 -42 M0 0 q-6 -30 -14 -50 M0 0 q8 -30 14 -50" stroke="{{carrotTop}}" stroke-width="5" stroke-linecap="round" fill="none"/><path d="M-7 2 L7 2 L0 16 Z" fill="{{carrot}}"/></g>'

def leek(s=1):
    return f'<g transform="scale({s})"><rect x="-5" y="-30" width="10" height="30" fill="{{cab1}}"/><path d="M0 -28 q-24 -30 -30 -60 M0 -28 q20 -34 26 -64 M0 -30 q-2 -40 4 -70" stroke="{{lf3}}" stroke-width="8" stroke-linecap="round" fill="none"/></g>'

def bean_canes(x, y, h=260):
    canes = f'<path d="M-50 0 L0 -{h} L50 0 M-20 0 L0 -{h} L20 0" stroke="{{cane}}" stroke-width="5" fill="none"/>'
    r = random.Random(int(x))
    leaves = "".join(f'<ellipse cx="{r.uniform(-40, 40) * (1 - t):.0f}" cy="{-t * h:.0f}" rx="14" ry="9" transform="rotate({r.uniform(-50, 50):.0f} {r.uniform(-40, 40) * (1 - t):.0f} {-t * h:.0f})" fill="{{{r.choice(["lf2", "lf3", "lf1"])}}}"/>'
                     for t in [r.uniform(.05, .95) for _ in range(46)])
    flowers = "".join(f'<circle cx="{r.uniform(-36, 36) * (1 - t):.0f}" cy="{-t * h:.0f}" r="5" fill="{{bean}}"/>' for t in [r.uniform(.1, .9) for _ in range(14)])
    return f'<ellipse cx="{x}" cy="{y + 4}" rx="70" ry="10" fill="{{shadow}}" opacity=".25"/>' + sway(canes + leaves + flowers, x, y, 1.4, 5.2)

def sunflower(x, y, h=300, s=1):
    petals = "".join(f'<ellipse cx="0" cy="-22" rx="9" ry="20" transform="rotate({a})" fill="{{sunP}}"/>' for a in range(0, 360, 24))
    head = f'<g transform="translate(0 -{h}) rotate(-12)">{petals}<circle r="18" fill="{{sunC}}"/></g>'
    leaves = f'<path d="M0 -{h * .4:.0f} q-40 -6 -56 -30 q34 -6 56 22 M0 -{h * .65:.0f} q40 -8 56 -32 q-34 -4 -56 24" fill="{{lf2}}"/>'
    return sway(f'<g transform="scale({s})"><path d="M0 0 Q 8 -{h / 2} 0 -{h}" stroke="{{stem}}" stroke-width="8" fill="none"/>{leaves}{head}</g>', x, y, 2.4, 4.6)

def hollyhock(x, y, h=240):
    r = random.Random(int(x * 3))
    blooms = "".join(f'<circle cx="{r.uniform(-8, 8):.0f}" cy="{-h * t:.0f}" r="{12 - t * 5:.0f}" fill="{{{r.choice(["holly", "holly2"])}}}"/>' for t in [i / 12 + .35 for i in range(8)])
    return sway(f'<path d="M0 0 V-{h}" stroke="{{stem}}" stroke-width="6"/><ellipse cx="-16" cy="-40" rx="20" ry="11" fill="{{lf2}}"/><ellipse cx="16" cy="-70" rx="20" ry="11" fill="{{lf3}}"/>{blooms}', x, y, 2.2, 4.4)

def lavender(x, y, n=7):
    stems = "".join(f'<path d="M0 0 L{i * 6 - n * 3} -{50 + (i % 3) * 10}" stroke="{{lf3}}" stroke-width="3"/><ellipse cx="{i * 6 - n * 3}" cy="-{56 + (i % 3) * 10}" rx="4" ry="12" fill="{{lav}}"/>' for i in range(n))
    return sway(stems, x, y, 3, 3.4)

def daisies(x0, x1, y, n, seed):
    r = random.Random(seed)
    return "".join(sway(f'<path d="M0 0 V-{hh:.0f}" stroke="{{stem}}" stroke-width="2.5"/><g transform="translate(0 -{hh:.0f})">' + "".join(f'<ellipse cx="0" cy="-6" rx="3" ry="6" transform="rotate({a})" fill="{{daisy}}"/>' for a in range(0, 360, 45)) + '<circle r="3.4" fill="{daisyC}"/></g>',
                        r.uniform(x0, x1), y + r.uniform(-6, 6), 4, 3.2) for hh in [r.uniform(20, 46) for _ in range(n)])

def pumpkin(x, y, s=1, rosette=False):
    body = (f'<ellipse cx="0" cy="4" rx="150" ry="22" fill="{{shadow}}" opacity=".3"/>'
            f'<ellipse cx="-78" cy="-70" rx="62" ry="72" fill="{{pump3}}"/><ellipse cx="78" cy="-70" rx="62" ry="72" fill="{{pump3}}"/>'
            f'<ellipse cx="-44" cy="-76" rx="64" ry="80" fill="{{pump2}}"/><ellipse cx="44" cy="-76" rx="64" ry="80" fill="{{pump2}}"/>'
            f'<ellipse cx="0" cy="-80" rx="58" ry="84" fill="{{pump1}}"/><ellipse cx="-20" cy="-118" rx="20" ry="28" fill="#ffffff" opacity=".16"/>'
            f'<path d="M-4 -158 q4 -30 18 -38 l8 8 q-12 8 -12 32 Z" fill="{{pumpS}}"/>')
    vine = (f'<path d="M14 -150 q60 -30 100 10 q20 20 60 6" stroke="{{lf3}}" stroke-width="6" fill="none"/>')
    leaves = (sway(f'<path d="M0 0 q-50 -10 -60 -50 q30 -40 70 -14 q30 -36 56 0 q-4 44 -66 64 Z" fill="{{lf3}}"/><path d="M0 0 l-30 -40 M0 0 l30 -40" stroke="{{lf2}}" stroke-width="3"/>', 170, -8, 2.5, 3.8)
              + sway(f'<path d="M0 0 q-50 -10 -60 -50 q30 -40 70 -14 q30 -36 56 0 q-4 44 -66 64 Z" fill="{{lf2}}"/>', -180, -4, 2.5, 4.1))
    ros = ""
    if rosette:
        ros = (f'<g transform="translate(40 -60)"><path d="M-10 10 L-22 60 L-10 52 L0 64 L4 14 Z M10 10 L22 60 L10 52 L0 64 L-4 14 Z" fill="{{ribbon}}"/>'
               + "".join(f'<circle cx="{24 * math.cos(a * math.pi / 6):.1f}" cy="{24 * math.sin(a * math.pi / 6):.1f}" r="9" fill="{{ribbon}}"/>' for a in range(12))
               + f'<circle r="18" fill="{{ribbon2}}"/><text y="6" text-anchor="middle" font-family="Fredoka, sans-serif" font-weight="700" font-size="17" fill="#ffffff">1st</text></g>')
    return f'<g transform="translate({x} {y}) scale({s})">{vine}{leaves}{body}{ros}</g>'

def marrow(x, y, s=1, rot=-6):
    stripes = "".join(f'<path d="M{-110 + i * 30} -40 q15 30 0 60" stroke="{{marrow2}}" stroke-width="6" fill="none" opacity=".7"/>' for i in range(8))
    return (f'<g transform="translate({x} {y}) scale({s}) rotate({rot})"><ellipse cx="0" cy="6" rx="140" ry="18" fill="{{shadow}}" opacity=".3"/>'
            f'<ellipse cx="0" cy="-30" rx="132" ry="44" fill="{{marrow1}}"/>{stripes}<ellipse cx="-30" cy="-50" rx="60" ry="10" fill="#ffffff" opacity=".15"/>'
            f'<path d="M126 -36 l26 -10 l4 10 l-24 8 Z" fill="{{pumpS}}"/></g>')

def washing(x0, x1, y):
    line = f'<path d="M{x0} {y} Q{(x0 + x1) / 2} {y + 40} {x1} {y}" stroke="{{metal}}" stroke-width="2.5" fill="none"/><rect x="{x0 - 5}" y="{y - 8}" width="10" height="{620 - y + 8}" fill="{{post}}"/><rect x="{x1 - 5}" y="{y - 8}" width="10" height="{620 - y + 8}" fill="{{post}}"/>'
    items = []
    n = 6
    for i in range(n):
        t = (i + .7) / (n + .4); x = x0 + (x1 - x0) * t; yy = y + 40 * 4 * t * (1 - t) * .5 + 2
        c = ["cloth1", "cloth2", "cloth3", "cloth4", "cloth2", "cloth1"][i]
        shape = ('<path d="M-30 0 H30 L38 18 L26 22 L24 70 H-24 L-26 22 L-38 18 Z" fill="{%s}"/>' % c if i % 3 == 0 else
                 '<path d="M-14 0 H14 V50 Q14 62 2 62 H-6 V44 H-14 Z" fill="{%s}"/>' % c if i % 3 == 1 else
                 '<rect x="-34" y="0" width="68" height="56" fill="{%s}"/><path d="M-34 14 H34" stroke="{cloth3}" stroke-width="4" opacity=".6"/>' % c)
        items.append(f'<g transform="translate({x:.0f} {yy:.0f})"><g class="flut" style="--dl:-{i * .37:.2f}s">{shape}<rect x="-4" y="-4" width="8" height="10" fill="{{wood2}}"/></g></g>')
    return line + "".join(items)

def lantern(x, y, post=True):
    p = f'<rect x="-4" y="0" width="8" height="120" fill="{{woodD}}"/><path d="M-4 4 h34" stroke="{{woodD}}" stroke-width="6"/>' if post else ""
    hx_ = 30 if post else 0
    return (f'<g transform="translate({x} {y})">{p}<g transform="translate({hx_} 6)"><g class="lsw"><path d="M0 0 V12" stroke="{{metal}}" stroke-width="2"/><rect x="-12" y="12" width="24" height="34" rx="5" fill="{{lamp}}"/>'
            f'<rect x="-15" y="8" width="30" height="7" rx="2" fill="{{felt}}"/><rect x="-15" y="44" width="30" height="6" rx="2" fill="{{felt}}"/></g>'
            f'<circle cy="30" r="200" fill="url(#PIDglow)" opacity="{{lightA}}"/></g></g>')

def birdbath(x, y):
    return f'<g transform="translate({x} {y})"><ellipse cx="0" cy="4" rx="50" ry="9" fill="{{shadow}}" opacity=".25"/><path d="M-14 0 L-8 -70 H8 L14 0 Z" fill="{{stone}}"/><ellipse cx="0" cy="-74" rx="52" ry="12" fill="{{stone2}}"/><ellipse cx="0" cy="-78" rx="44" ry="8" fill="{{glass}}"/></g>'

def wheelbarrow(x, y):
    return (f'<g transform="translate({x} {y})"><ellipse cx="0" cy="4" rx="80" ry="10" fill="{{shadow}}" opacity=".25"/><circle cx="-48" cy="-22" r="22" fill="{{felt}}"/><circle cx="-48" cy="-22" r="8" fill="{{metal}}"/>'
            f'<path d="M-70 -40 L60 -40 L40 -6 L-46 -6 Z" fill="{{can}}"/><path d="M40 -30 L110 -12 M30 -6 L40 0" stroke="{{woodD}}" stroke-width="7" stroke-linecap="round"/>'
            f'<circle cx="-30" cy="-46" r="14" fill="{{soil}}"/><circle cx="0" cy="-48" r="16" fill="{{soil2}}"/></g>')

def can_(x, y):
    return f'<g transform="translate({x} {y})"><path d="M-22 0 V-40 H22 V0 Z" fill="{{can}}"/><path d="M22 -30 L52 -56" stroke="{{can}}" stroke-width="8" stroke-linecap="round"/><path d="M-22 -40 Q0 -70 22 -40" stroke="{{can}}" stroke-width="5" fill="none"/></g>'

def water_butt(x, y):
    return f'<g transform="translate({x} {y})"><rect x="-36" y="-110" width="72" height="110" rx="10" fill="{{butt}}"/><rect x="-40" y="-116" width="80" height="12" rx="4" fill="{{felt}}"/><path d="M-36 -40 H36 M-36 -80 H36" stroke="{{felt}}" stroke-width="3" opacity=".5"/></g>'

def grass(x0, x1, y, n, seed, tok="grass3"):
    r = random.Random(seed)
    return "".join(sway(f'<path d="M0 0 q-6 -{hh * .6:.0f} -12 -{hh:.0f} M0 0 q2 -{hh * .7:.0f} 4 -{hh * 1.1:.0f} M0 0 q8 -{hh * .5:.0f} 14 -{hh * .9:.0f}" stroke="{{{tok}}}" stroke-width="4" stroke-linecap="round" fill="none"/>', r.uniform(x0, x1), y + r.uniform(-8, 8), 6, 2.8)
                   for hh in [r.uniform(18, 40) for _ in range(n)])

def lawn(y):
    stripes = "".join(f'<path d="M{i * 240 - 320} {H} L{i * 240 - 60} {y} L{i * 240 + 60} {y} L{i * 240 - 120} {H} Z" fill="{{grass2}}" opacity=".5"/>' for i in range(10))
    return hills(y, [10, 5], 99, "grass1") + stripes

def blowing():
    out = []
    r = random.Random(5)
    for i in range(9):
        y = r.uniform(380, 900)
        out.append(f'<g transform="translate(0 {y:.0f})"><g class="blow" style="--d:{r.uniform(11, 19):.1f}s;--dl:-{r.uniform(0, 18):.1f}s"><path d="M0 0 q10 -12 22 0 q-10 12 -22 0 Z" fill="{{{r.choice(["lf1", "lf2", "apple" if i == 3 else "lf3"])}}}"/></g></g>')
    return "".join(out)

def fireflies(x0, x1, y0, y1, n, seed):
    r = random.Random(seed)
    return f'<g opacity="{{lightA}}">' + "".join(f'<g transform="translate({r.uniform(x0, x1):.0f} {r.uniform(y0, y1):.0f})"><g class="ff" style="--dl:-{r.uniform(0, 6):.1f}s"><circle r="10" fill="url(#PIDglow)"/><circle r="2.6" fill="#fff6c0"/></g></g>' for _ in range(n)) + "</g>"

def bunting(x0, x1, y):
    cols = ["bunt1", "bunt2", "bunt3"]
    flags = []
    for i in range(18):
        t = i / 17; x = x0 + (x1 - x0) * t; yy = y + 70 * 4 * t * (1 - t)
        flags.append(f'<g transform="translate({x:.0f} {yy:.0f})"><g class="flut" style="--dl:-{i * .2:.1f}s"><path d="M-14 0 L14 0 L0 30 Z" fill="{{{cols[i % 3]}}}"/></g></g>')
    return f'<path d="M{x0} {y} Q{(x0 + x1) / 2} {y + 140} {x1} {y}" stroke="{{metal}}" stroke-width="2" fill="none"/>' + "".join(flags)

def blend(pid):
    return (f'<rect width="{W}" height="{H}" fill="url(#{pid}lf)" opacity=".42"/><rect width="{W}" height="{H}" fill="url(#{pid}tf)" opacity=".5"/>'
            f'<rect width="{W}" height="{H}" fill="url(#{pid}vig)" opacity=".7"/>')

def veg_bed(x, y, w, kind, seed):
    r = random.Random(seed); s = bed(x, y, w)
    step = {"cab": 64, "car": 30, "leek": 40, "let": 50}[kind]
    for i, px in enumerate(range(x + step // 2, x + w - 10, step)):
        f = {"cab": lambda: cabbage(.9), "car": lambda: carrot_top(.9), "leek": lambda: leek(.8), "let": lambda: cabbage(.65)}[kind]
        s += sway(f(), px, y - 30 - r.uniform(0, 8), 2.5 if kind != "cab" else 1.2, 3.6)
    return s

# ---------------------------------------------------------------- the five gardens
def g1():  # Terrace back garden
    b = [hills(560, [20, 10], 11, "h1"), terrace(560, -20, 1960, 150, 180, 3), fence(640, -20, 1960), lawn(640)]
    b += [tree(230, 700, 1.05), shed(420, 690), washing(1180, 1760, 470)]
    b += [bean_canes(840, 690), sunflower(1640, 640, 320), sunflower(1720, 640, 280), sunflower(1800, 645, 340), hollyhock(1080, 640, 230), hollyhock(1120, 645, 260)]
    b += [veg_bed(660, 820, 380, "cab", 1), veg_bed(1100, 820, 300, "car", 2), pumpkin(1500, 860, 1.05), marrow(1120, 975, .8, 8)]
    b += [veg_bed(300, 1000, 420, "let", 3), lantern(640, 640), can_(1780, 900), daisies(0, 1920, 1040, 40, 4), grass(0, 1920, 1078, 70, 5)]
    return b

def g2():  # Show veg plot (giant vegetable competition prep)
    b = [hills(540, [40, 18], 21, "h1"), hills(600, [30, 14], 22, "h2"), f'<rect x="-20" y="560" width="1960" height="90" fill="{{hedge}}"/>',
         "".join(f'<circle cx="{x}" cy="{560 + (x * 7) % 24}" r="{40 + (x * 13) % 20}" fill="{{hedge2}}"/>' for x in range(0, 1960, 70)), lawn(640)]
    b += [greenhouse(1480, 700, 300, 180), shed(220, 700, .95), bunting(120, 1100, 600)]
    b += [veg_bed(160, 800, 520, "car", 6), veg_bed(760, 800, 420, "leek", 7), veg_bed(1240, 800, 220, "cab", 8)]
    b += [bean_canes(700, 700, 250), bean_canes(1240, 700, 230)]
    b += [pumpkin(980, 950, 1.2, rosette=True), pumpkin(1500, 940, .85), marrow(470, 1000, 1.05, -4)]
    b += [wheelbarrow(1780, 900), lantern(1430, 700), water_butt(140, 940), daisies(0, 1920, 1050, 30, 9), grass(0, 1920, 1078, 70, 10)]
    return b

def g3():  # Cottage garden
    b = [hills(520, [44, 20], 31, "h1"), hills(600, [30, 12], 32, "h2"),
         f'<g transform="translate(1700 560)"><rect x="-20" y="-120" width="40" height="120" fill="{{stone}}"/><path d="M-26 -120 L0 -230 L26 -120 Z" fill="{{slate}}"/></g>',
         f'<rect x="-20" y="610" width="1960" height="14" fill="{{frame}}"/>' + "".join(f'<path d="M{x} 660 V600 l8 -12 l8 12 V660 Z" fill="{{frame}}"/>' for x in range(0, 1960, 34)), lawn(650)]
    # cottage wall with roses on the left
    b += [f'<rect x="-20" y="300" width="300" height="420" fill="{{render}}"/><path d="M-30 306 L130 200 L300 306 Z" fill="{{slate}}"/><rect x="60" y="400" width="120" height="110" fill="{{win}}"/><path d="M120 400 V510 M60 455 H180" stroke="{{frame}}" stroke-width="6"/>'
          f'<circle cx="120" cy="455" r="150" fill="url(#PIDglow)" opacity="{{lightA}}"/><rect x="190" y="560" width="70" height="160" fill="{{door2}}"/>',
          "".join(sway(f'<circle r="16" fill="{{lf3}}"/><circle cx="6" cy="-4" r="7" fill="{{rose}}"/>', x, y, 2, 4) for x, y in [(30, 560), (70, 600), (20, 640), (250, 520), (270, 580), (240, 640), (40, 520), (280, 690)])]
    b += [tree(1580, 720, 1.1), birdbath(1180, 830)]
    b += [f'<path d="M640 1080 C 700 900 820 820 960 690 L1010 690 C 900 820 860 920 900 1080 Z" fill="{{path}}"/>']
    b += [hollyhock(x, 700, 220 + (x * 7) % 60) for x in range(360, 620, 40)] + [lavender(x, 760) for x in range(340, 640, 60)]
    b += [sunflower(1350, 700, 300), sunflower(1420, 705, 260), hollyhock(1100, 690, 240)]
    b += [pumpkin(1500, 960, 1.0), cabbage_patch(1080, 1000), daisies(300, 1920, 1050, 40, 11), grass(0, 1920, 1078, 70, 12), lantern(990, 690, post=True)]
    return b

def cabbage_patch(x, y):
    return "".join(sway(cabbage(.8), x + i * 70, y + (i % 2) * 18, 1.2, 3.8) for i in range(4))

def g4():  # Walled kitchen garden
    b = [hills(470, [30, 14], 41, "h1"), tree(300, 560, .9, False), tree(1650, 560, .85, False), wall(700, -20, 1960, 220)]
    b += [f'<g transform="translate(960 700)"><path d="M-70 0 V-150 A70 70 0 0 1 70 -150 V0 Z" fill="{{door}}"/><path d="M-70 -150 A70 70 0 0 1 70 -150" stroke="{{stone2}}" stroke-width="10" fill="none"/>'
          f'<path d="M-40 0 V-140 M0 0 V-160 M40 0 V-140" stroke="{{woodD}}" stroke-width="3" opacity=".6"/><circle cx="40" cy="-70" r="5" fill="{{metal}}"/></g>']
    # espalier on the wall
    b += [sway(f'<path d="M0 0 V-180 M0 -50 H-120 M0 -50 H120 M0 -100 H-110 M0 -100 H110 M0 -150 H-90 M0 -150 H90" stroke="{{bark}}" stroke-width="8" fill="none"/>' + "".join(f'<circle cx="{x}" cy="{yy}" r="9" fill="{{lf2}}"/>' for x in range(-110, 120, 22) for yy in (-56, -106, -156) if abs(x) < 120 - (yy + 50) * -.2) + "".join(f'<circle cx="{x}" cy="{yy + 10}" r="7" fill="{{apple}}"/>' for x, yy in [(-80, -56), (60, -106), (-30, -156), (90, -56)]), 420, 700, .6, 6)]
    b += [greenhouse(1300, 760, 360, 200), lawn(720)]
    b += [f'<rect x="0" y="720" width="1920" height="360" fill="{{path}}" opacity=".0"/>', f'<path d="M880 1080 L930 720 L990 720 L1040 1080 Z" fill="{{path}}"/>']
    b += [veg_bed(120, 840, 700, "cab", 13), veg_bed(1090, 840, 640, "leek", 14), veg_bed(120, 990, 700, "car", 15)]
    b += [pumpkin(1380, 1010, 1.15), marrow(1700, 1040, .75, 10), wheelbarrow(1820, 820), water_butt(1240, 760), lantern(860, 720), grass(0, 1920, 1078, 60, 16)]
    return b

def g5():  # Allotment on a hillside
    b = [hills(500, [50, 24], 51, "h1"), hills(580, [40, 18], 52, "h2"), hills(660, [24, 12], 53, "h3")]
    b += [shed(1500, 670, .7), shed(180, 690, .8), water_butt(1720, 670), greenhouse(820, 670, 200, 130)]
    b += [f'<path d="M0 760 Q960 700 1920 770 V1080 H0 Z" fill="{{grass1}}"/>', f'<path d="M900 1080 Q960 880 1000 700 L1040 700 Q1010 880 1060 1080 Z" fill="{{path}}"/>']
    b += [bean_canes(520, 720, 230), bean_canes(620, 722, 240), bean_canes(1300, 720, 220)]
    b += [veg_bed(80, 860, 760, "car", 17), veg_bed(1120, 860, 700, "cab", 18), veg_bed(140, 1010, 640, "leek", 19)]
    # scarecrow
    b += [sway(f'<path d="M0 0 V-200 M-70 -150 H70" stroke="{{woodD}}" stroke-width="10"/><path d="M-50 -160 H50 L40 -80 H-40 Z" fill="{{cloth3}}"/><circle cy="-200" r="26" fill="{{lamp}}"/><path d="M-36 -214 H36 L20 -234 H-20 Z" fill="{{felt}}"/><path d="M-50 -150 l-30 30 M50 -150 l30 30" stroke="{{sunP}}" stroke-width="4"/>', 1600, 830, .8, 5)]
    b += [pumpkin(1300, 1010, 1.25, rosette=False), pumpkin(1620, 1040, .7), marrow(560, 1040, .9, -6), lantern(1060, 700), can_(1840, 1000), grass(0, 1920, 1078, 70, 20)]
    return b

GARDENS = [("g1", "Terrace Back Garden", g1), ("g2", "Show Veg Plot", g2), ("g3", "Cottage Garden", g3), ("g4", "Walled Kitchen Garden", g4), ("g5", "Hillside Allotment", g5)]

def build(pid, fn):
    r_clouds = "".join(cloud(x, y, s) for x, y, s in [(300, 170, 1), (900, 110, .7), (1500, 380, .8), (1200, 250, .5)])
    body = sky(pid) + r_clouds + "".join(fn()) + blowing() + fireflies(200, 1800, 650, 1000, 22, 3) + blend(pid)
    return body.replace("PID", pid)

TOK = re.compile(r'\{(\w+)\}')
def fill_static(body, t, p=None):
    p = p or palette(t)
    body = re.sub(r'transform-token="\{(\w+)\}"', lambda m: f'transform="{p[m.group(1)].replace("px", "").replace(", ", " ")}"', body)
    body = re.sub(r'opacity="calc\(\{(\w+)\} \* ([\d.]+)\)"', lambda m: f'opacity="{float(p[m.group(1)]) * float(m.group(2)):.2f}"', body)
    return TOK.sub(lambda m: str(p[m.group(1)]), body)

def to_live(body):
    """tokens -> CSS variables (presentation attributes can't take var(), so they move into style)."""
    def fix(m):
        tag = m.group(0)
        props = []
        def grab(mm):
            attr, tok = mm.group(1), mm.group(2)
            css = {"fill": "fill", "stroke": "stroke", "stop-color": "stop-color", "opacity": "opacity", "transform-token": "transform"}[attr]
            props.append(f"{css}:var(--{tok})")
            return ""
        tag = re.sub(r' (fill|stroke|stop-color|opacity|transform-token)="\{(\w+)\}"', grab, tag)
        tag = re.sub(r' opacity="calc\(\{(\w+)\} \* ([\d.]+)\)"', lambda mm: (props.append(f"opacity:calc(var(--{mm.group(1)}) * {mm.group(2)})"), "")[1], tag)
        if not props: return tag
        if ' style="' in tag:
            return tag.replace(' style="', ' style="' + ";".join(props) + ";", 1)
        return re.sub(r'(/?>)$', lambda e: f' style="{";".join(props)}"{e.group(1)}', tag)
    return re.sub(r'<[^!][^>]*>', fix, body)

if __name__ == "__main__":
    import json
    live = {}
    for pid, name, fn in GARDENS:
        body = build(pid, fn)
        live[pid] = to_live(body)
        for t in ("dawn", "day", "dusk", "night"):
            svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{fill_static(body, t)}</svg>'
            (OUT / f"{pid}-{t}.svg").write_text(svg)
            subprocess.run(["rsvg-convert", "-w", "960", str(OUT / f"{pid}-{t}.svg"), "-o", str(OUT / f"{pid}-{t}.png")], check=True)
    (OUT / "live.json").write_text(json.dumps(live))
    (OUT / "palettes.json").write_text(json.dumps({t: palette(t) for t in ("dawn", "day", "dusk", "night")}))
    print("ok")

def hill_y(base, amps, seed, x):
    r = random.Random(seed)
    waves = [(a, r.uniform(.0015, .004) * (i + 1), r.uniform(0, 6.28)) for i, a in enumerate(amps)]
    return base + sum(a * math.sin(x * f + p) for a, f, p in waves)
