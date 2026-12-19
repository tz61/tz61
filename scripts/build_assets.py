#!/usr/bin/env python3
"""Generate the HUD-style SVG assets for the GitHub profile README.

Run from anywhere: python3 scripts/build_assets.py
Needs Pillow and the Noto Sans CJK Bold font (only for the pixel name glyphs).
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "assets"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

C = dict(
    bg="#05060A", teal="#10272A", teal2="#163538", maroon="#3A0C13", mustard="#2B270B",
    mint="#5FE3C8", glyph="#A9B7B4", red="#E8202A", yellow="#E2C04A", blue="#1F3FD4",
    line="#7F8E8C", dim="#4A5856", text="#C9D2D0",
)
MONO = "ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,monospace"
SANS = "'Segoe UI','Helvetica Neue',Arial,'Noto Sans CJK SC','PingFang SC','Microsoft YaHei',sans-serif"


def sc_font(size):
    for i in range(10):
        try:
            f = ImageFont.truetype(FONT, size, index=i)
        except OSError:
            break
        if f.getname()[0] == "Noto Sans CJK SC":
            return f
    return ImageFont.truetype(FONT, size)


def pixel_glyph(ch, n=24):
    """Rasterise one character to an n x n on/off grid."""
    scale = 8
    img = Image.new("L", (n * scale, n * scale), 0)
    d = ImageDraw.Draw(img)
    f = sc_font(int(n * scale * 0.92))
    x0, y0, x1, y1 = d.textbbox((0, 0), ch, font=f)
    d.text(((n * scale - (x1 - x0)) / 2 - x0, (n * scale - (y1 - y0)) / 2 - y0), ch, fill=255, font=f)
    small = img.resize((n, n), Image.BOX)
    return [[small.getpixel((x, y)) > 92 for x in range(n)] for y in range(n)]


def grid_path(grid, x, y, cell, fill=0.78):
    s = cell * fill
    parts = []
    for r, row in enumerate(grid):
        for c, on in enumerate(row):
            if on:
                parts.append(f"M{x + c * cell:.1f} {y + r * cell:.1f}h{s:.1f}v{s:.1f}h-{s:.1f}z")
    return "".join(parts)


def dashes(x, y, w, color, flip=False):
    """The yellow 'loading bar' strip from the reference: short ticks then a long bar."""
    segs = [(0, 6), (10, 3), (17, 14), (35, 6), (45, w - 45)]
    if flip:
        segs = [(w - a - b, b) for a, b in segs]
    return "".join(f'<rect x="{x + a}" y="{y}" width="{b}" height="4" fill="{color}"/>' for a, b in segs)


def bracket(x, y, w, h, color, op=0.7, k=14):
    return (f'<path d="M{x} {y + k}V{y}H{x + k} M{x + w - k} {y}H{x + w}V{y + k} '
            f'M{x + w} {y + h - k}V{y + h}H{x + w - k} M{x + k} {y + h}H{x}V{y + h - k}" '
            f'fill="none" stroke="{color}" stroke-opacity="{op}" stroke-width="1.4"/>')


def spaced(s):
    return " ".join(s)


def write(name, svg):
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"{name}: {len(svg.encode())/1024:.1f} KB")


# ------------------------------------------------------------------ banner
MONO_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


def pixel_text(text, rows=16):
    """Rasterise a short Latin string to a dot grid `rows` tall."""
    scale = 10
    f = ImageFont.truetype(MONO_FONT, rows * scale)
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    x0, y0, x1, y1 = tmp.textbbox((0, 0), text, font=f)
    w = (x1 - x0) // scale + 2
    img = Image.new("L", (w * scale, rows * scale), 0)
    ImageDraw.Draw(img).text((-x0 + scale, -y0), text, fill=255, font=f)
    small = img.resize((w, rows), Image.BOX)
    return [[small.getpixel((x, y)) > 100 for x in range(w)] for y in range(rows)]


# side-view walk cycle on a 34 x 46 grid. Each pose: near leg, far leg, near arm, far arm
# as (knee/elbow, foot/hand). Far limbs are drawn dimmer to read as depth.
POSES = [
    (((20, 34), (23, 43)), ((15, 34), (12, 42)), ((15, 19), (13, 24)), ((19, 19), (22, 23))),
    (((18, 35), (17, 43)), ((21, 32), (18, 38)), ((17, 19), (16, 25)), ((18, 19), (19, 24))),
    (((15, 34), (12, 42)), ((20, 34), (23, 43)), ((19, 19), (22, 23)), ((15, 19), (13, 24))),
    (((21, 32), (18, 38)), ((18, 35), (17, 43)), ((18, 19), (19, 24)), ((17, 19), (16, 25))),
]


def _grid(draw_fn, w=34, h=46, k=8):
    img = Image.new("L", (w * k, h * k), 0)
    draw_fn(ImageDraw.Draw(img), lambda x, y: (x * k + k / 2, y * k + k / 2), k)
    small = img.resize((w, h), Image.BOX)
    return [[small.getpixel((x, y)) > 90 for x in range(w)] for y in range(h)]


def pose_grid(near_leg, far_leg, near_arm, far_arm):
    neck, pelvis, shoulder = (17, 11), (17, 26), (17, 13)

    def limb(d, P, k, root, seg, foot=False):
        (j, e) = seg
        d.line([P(*root), P(*j)], fill=255, width=int(2.2 * k))
        d.line([P(*j), P(*e)], fill=255, width=int(2.0 * k))
        if foot:
            d.line([P(e[0] - 1, e[1]), P(e[0] + 2.5, e[1])], fill=255, width=int(1.6 * k))

    def far(d, P, k):
        limb(d, P, k, pelvis, far_leg, True)
        limb(d, P, k, shoulder, far_arm)

    def near(d, P, k):
        d.ellipse([*P(13.8, 1.6), *P(20.2, 8.2)], fill=255)
        d.line([P(17, 9), P(*pelvis)], fill=255, width=int(3.4 * k))
        limb(d, P, k, pelvis, near_leg, True)
        limb(d, P, k, shoulder, near_arm)

    joints = [pelvis, near_leg[0], far_leg[0], near_arm[0]]
    return _grid(far), _grid(near), joints


def banner():
    """Banner with an ~8 s boot sequence, then a steady loop with constant jitter and glitches."""
    import math
    import random
    rnd = random.Random(61)
    W, H = 1000, 340
    BOOT = 8.0          # authoring timeline (seconds)
    SPEED = 3.0         # playback speed-up of the boot sequence
    Y, R, M, G = C["yellow"], C["red"], C["mint"], C["glyph"]

    def pct(t):
        return f"{100 * t / BOOT:.2f}%"

    def flick(name, t_on, t_off=None, final=1):
        """opacity: 0 before t_on, a short flicker, then `final`; optional hard off at t_off."""
        k = [f"0%,{pct(t_on - 0.001)}{{opacity:0}}", f"{pct(t_on)}{{opacity:1}}", f"{pct(t_on + .06)}{{opacity:.2}}",
             f"{pct(t_on + .12)}{{opacity:1}}", f"{pct(t_on + .2)}{{opacity:.4}}", f"{pct(t_on + .26)}"]
        k[-1] += f"{{opacity:{final}}}"
        if t_off is not None:
            k.append(f"{pct(t_off - .001)}{{opacity:{final}}}")
            k.append(f"{pct(t_off)},100%{{opacity:0}}")
        else:
            k.append(f"100%{{opacity:{final}}}")
        return f"@keyframes {name}{{{''.join(k)}}}"

    css = []
    css.append(f".mono{{font-family:{MONO}}} .sans{{font-family:{SANS}}}")
    css.append(".fb{transform-box:fill-box}")
    B = f"{BOOT / SPEED:.3f}s"
    L = f"{BOOT / SPEED:.3f}s infinite"   # loops start once the boot sequence has finished

    # ---------- boot keyframes
    css.append(flick("kDots", .1, final=1))
    css.append(f"@keyframes kDraw{{0%,{pct(.6)}{{stroke-dashoffset:1}}{pct(1.5)},100%{{stroke-dashoffset:0}}}}")
    css.append(f"@keyframes kDraw2{{0%,{pct(1.0)}{{stroke-dashoffset:1}}{pct(1.8)},100%{{stroke-dashoffset:0}}}}")
    css.append(f"@keyframes kBar{{0%,{pct(.8)}{{transform:scaleX(0)}}{pct(1.4)},100%{{transform:scaleX(1)}}}}")
    css.append(flick("kText1", .7))
    css.append(f"@keyframes kNotch{{0%{{opacity:0;transform:translateX(0)}}{pct(.2)}{{opacity:1;transform:translateX(0)}}"
               f"{pct(.9)}{{transform:translateX(-120px)}}{pct(1.5)}{{transform:translateX(90px)}}{pct(2.1)}{{opacity:1;transform:translateX(0)}}"
               f"{pct(2.4)},100%{{opacity:0;transform:translateX(0)}}}}")
    css.append(f"@keyframes kNotchFill{{0%,{pct(.7)}{{fill:{Y}}}{pct(.71)},{pct(1.2)}{{fill:{R}}}{pct(1.21)},{pct(1.7)}{{fill:{C['blue']}}}{pct(1.71)},100%{{fill:{Y}}}}}")
    # walker: yellow fragments, red flash, then mint
    css.append(flick("kWalk", 2.6))
    css.append(f"@keyframes kNear{{0%,{pct(5.4)}{{fill:{Y}}}{pct(5.41)},{pct(6.2)}{{fill:{R}}}{pct(6.21)},100%{{fill:{M}}}}}")
    css.append(f"@keyframes kFar{{0%,{pct(5.4)}{{fill:#8C7A2A}}{pct(5.41)},{pct(6.2)}{{fill:#7A1218}}{pct(6.21)},100%{{fill:#2C8C7C}}}}")
    css.append(flick("kGhost", 6.5))
    # title bands assemble from shifted yellow strips
    css.append(f"@keyframes kTitleFill{{0%,{pct(5.4)}{{fill:{Y}}}{pct(5.41)},{pct(6.2)}{{fill:#F3E7A0}}{pct(6.21)},{pct(6.7)}{{fill:{M}}}{pct(6.71)},100%{{fill:{G}}}}}")
    # text reveals: a background-coloured cover slides away in steps
    css.append(f"@keyframes kType1{{0%,{pct(4.2)}{{transform:translateX(0)}}{pct(5.0)},100%{{transform:translateX(600px)}}}}")
    css.append(f"@keyframes kType2{{0%,{pct(4.7)}{{transform:translateX(0)}}{pct(5.3)},100%{{transform:translateX(600px)}}}}")
    # policy bar: white bar, blue fill sweeps, then hand over to the steady yellow loader
    css.append(flick("kPolBox", 3.0))
    css.append(flick("kWhite", 3.2, 7.0))
    css.append(f"@keyframes kBlue{{0%,{pct(3.4)}{{transform:scaleX(0);opacity:1}}{pct(4.6)},{pct(6.99)}{{transform:scaleX(1);opacity:1}}{pct(7.0)},100%{{transform:scaleX(1);opacity:0}}}}")
    css.append(flick("kYellowLoad", 7.0))
    # big red flash, smear and noise
    css.append(f"@keyframes kRed{{0%,{pct(5.4)}{{opacity:0}}{pct(5.45)}{{opacity:.6}}{pct(5.7)}{{opacity:.35}}{pct(5.8)}{{opacity:.65}}{pct(6.2)}{{opacity:.45}}{pct(6.3)},100%{{opacity:0}}}}")
    css.append(f"@keyframes kSmear{{0%,{pct(5.9)}{{opacity:0;transform:scaleX(1)}}{pct(6.0)}{{opacity:.6;transform:scaleX(1.25)}}"
               f"{pct(6.4)}{{opacity:.45;transform:scaleX(1.12)}}{pct(6.9)}{{opacity:.2;transform:scaleX(1.04)}}{pct(7.2)},100%{{opacity:0;transform:scaleX(1)}}}}")
    css.append(f"@keyframes kPanel{{0%,{pct(6.4)}{{opacity:0}}{pct(6.45)}{{opacity:.7}}{pct(6.55)}{{opacity:.1}}{pct(6.7)}{{opacity:.9}}"
               f"{pct(6.8)}{{opacity:.3}}{pct(7.0)}{{opacity:1}}{pct(7.1)}{{opacity:.6}}{pct(7.3)},100%{{opacity:1}}}}")
    css.append(f"@keyframes kNoise{{0%,{pct(6.4)}{{opacity:0}}{pct(6.5)}{{opacity:.8}}{pct(7.0)}{{opacity:.5}}{pct(7.4)},100%{{opacity:0}}}}")
    css.append(f"@keyframes kMaroon{{0%,{pct(5.4)}{{opacity:0}}{pct(5.45)},{pct(6.2)}{{opacity:1;fill:{R}}}{pct(6.3)},{pct(6.7)}{{opacity:0}}{pct(6.8)},100%{{opacity:.7;fill:{C['maroon']}}}}}")
    css.append(flick("kScope", 6.8))
    css.append(flick("kLive", 7.6))
    # boot glitch bars
    css.append(f"@keyframes kBars1{{0%,{pct(2.4)}{{opacity:0}}{pct(2.45)},{pct(2.75)}{{opacity:1}}{pct(2.8)},{pct(5.45)}{{opacity:0}}{pct(5.5)},{pct(5.75)}{{opacity:1}}{pct(5.8)},100%{{opacity:0}}}}")
    css.append(f"@keyframes kBars2{{0%,{pct(4.9)}{{opacity:0}}{pct(4.95)},{pct(5.2)}{{opacity:1}}{pct(5.25)},{pct(6.0)}{{opacity:0}}{pct(6.05)},{pct(6.25)}{{opacity:1}}{pct(6.3)},100%{{opacity:0}}}}")

    # ---------- steady-state loops (start after boot)
    css.append("@keyframes f0{0%,24.9%{opacity:1}25%,100%{opacity:0}}@keyframes f1{0%,24.9%,50%,100%{opacity:0}25%,49.9%{opacity:1}}"
               "@keyframes f2{0%,49.9%,75%,100%{opacity:0}50%,74.9%{opacity:1}}@keyframes f3{0%,74.9%{opacity:0}75%,100%{opacity:1}}")
    css.append("@keyframes jit{0%,81%,89%,100%{transform:translate(0,0)}82%{transform:translate(-8px,0)}83%{transform:translate(10px,1px)}"
               "84%{transform:translate(-3px,-1px)}86%{transform:translate(6px,0)}88%{transform:translate(-2px,0)}}")
    css.append("@keyframes on{0%,81%,89%,100%{opacity:0}82%,88%{opacity:1}}")
    css.append(f"@keyframes tint{{0%,40%,46%,100%{{fill:{G}}}41%,45%{{fill:{R}}}}}")
    css.append("@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}")
    css.append("@keyframes scope{to{transform:translateX(-160px)}}")
    css.append("@keyframes load{0%{transform:scaleX(0)}70%,100%{transform:scaleX(1)}}")
    css.append(f"@keyframes scan{{0%{{transform:translateY(-30px)}}100%{{transform:translateY({H + 30}px)}}}}")
    # constant micro-jitter, three incommensurate periods so it never looks regular
    for name, per in (("mjA", 7), ("mjB", 11), ("mjC", 13)):
        frames = []
        for i in range(per + 1):
            dx = rnd.choice([0, 0, 0, 1, -1, 1.5, -1.5, 0.5])
            dy = rnd.choice([0, 0, 0, 0.5, -0.5])
            frames.append(f"{100 * i / per:.1f}%{{transform:translate({dx}px,{dy}px)}}")
        css.append(f"@keyframes {name}{{{''.join(frames)}}}")
    # persistent chromatic aberration flicker
    css.append("@keyframes ca{0%{opacity:.35}13%{opacity:.18}27%{opacity:.42}41%{opacity:.22}55%{opacity:.5}69%{opacity:.2}83%{opacity:.38}100%{opacity:.35}}")
    # frequent slice glitches: a strip jumps sideways for a few frames
    for name, (a1, a2, d) in {"slA": (12, 15, 11), "slB": (63, 66, -14), "slC": (37, 39, 7)}.items():
        css.append(f"@keyframes {name}{{0%,{a1 - .1}%,{a2 + .1}%,100%{{opacity:0;transform:translateX(0)}}"
                   f"{a1}%{{opacity:1;transform:translateX({d}px)}}{(a1 + a2) / 2}%{{opacity:1;transform:translateX({-d / 2}px)}}{a2}%{{opacity:1;transform:translateX({d / 3}px)}}}}")
    css.append("@keyframes flk{0%,93%,100%{opacity:1}94%{opacity:.55}95%{opacity:1}97%{opacity:.7}}")

    # ---------- class bindings
    css.append(f".bDots{{animation:kDots {B} linear forwards}}")
    css.append(f".bDraw{{stroke-dasharray:1;stroke-dashoffset:0;animation:kDraw {B} linear forwards}}")
    css.append(f".bDraw2{{stroke-dasharray:1;stroke-dashoffset:0;animation:kDraw2 {B} linear forwards}}")
    css.append(f".bBar{{transform-origin:left;animation:kBar {B} steps(1) forwards}}.bBarS{{transform-origin:left;animation:kBar {B} linear forwards}}")
    css.append(f".bText1{{animation:kText1 {B} steps(1) forwards}}")
    css.append(f".bNotch{{animation:kNotch {B} steps(12) forwards}}.bNotchFill{{animation:kNotchFill {B} steps(1) forwards}}")
    css.append(f".bWalk{{animation:kWalk {B} steps(1) forwards}}.bGhost{{animation:kGhost {B} steps(1) forwards}}")
    css.append(f".near{{animation:kNear {B} steps(1) forwards}}.far{{animation:kFar {B} steps(1) forwards}}")
    css.append(f".tfill{{animation:kTitleFill {B} steps(1) forwards, tint 7s steps(1) {L}}}")
    css.append(f".bType1{{animation:kType1 {B} steps(18) forwards}}.bType2{{animation:kType2 {B} steps(14) forwards}}")
    css.append(f".bPolBox{{animation:kPolBox {B} steps(1) forwards}}.bWhite{{animation:kWhite {B} steps(1) forwards}}")
    css.append(f".bBlue{{transform-origin:left;animation:kBlue {B} steps(12) forwards}}.bYellowLoad{{animation:kYellowLoad {B} steps(1) forwards}}")
    css.append(f".bRed{{animation:kRed {B} steps(1) forwards}}.bSmear{{transform-origin:center;animation:kSmear {B} steps(8) forwards}}")
    css.append(f".bPanel{{animation:kPanel {B} steps(1) forwards}}.bNoise{{animation:kNoise {B} steps(6) forwards}}")
    css.append(f".bMaroon{{animation:kMaroon {B} steps(1) forwards}}.bScope{{animation:kScope {B} steps(1) forwards}}.bLive{{animation:kLive {B} steps(1) forwards}}")
    css.append(f".bBars1{{animation:kBars1 {B} steps(1) forwards}}.bBars2{{animation:kBars2 {B} steps(1) forwards}}")
    css.append(f".w0{{animation:f0 2s steps(1) infinite}}.w1{{animation:f1 2s steps(1) infinite}}.w2{{animation:f2 2s steps(1) infinite}}.w3{{animation:f3 2s steps(1) infinite}}")
    css.append(f".jit{{animation:jit 7s steps(1) {L}}}.gl{{opacity:0;animation:on 7s steps(1) {L}}}")
    css.append(".blink{animation:blink 1s steps(1) infinite}.scope{animation:scope 3.2s linear infinite}")
    css.append(f".load{{transform-origin:left;animation:load 4s steps(14) {L}}}.scan{{animation:scan 5s linear infinite}}")
    css.append(".mjA{animation:mjA .7s steps(1) infinite}.mjB{animation:mjB 1.1s steps(1) infinite}.mjC{animation:mjC 1.3s steps(1) infinite}")
    css.append(f".ca{{opacity:0;animation:ca .9s steps(1) {L}}}")
    css.append(f".slA{{opacity:0;animation:slA 1.7s steps(1) {L}}}.slB{{opacity:0;animation:slB 2.9s steps(1) {L}}}.slC{{opacity:0;animation:slC 4.3s steps(1) {L}}}")
    css.append(".flk{animation:flk 3.7s steps(1) infinite}")
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}.w1,.w2,.w3,.gl,.ca,.slA,.slB,.slC,.boot-only{opacity:0!important}.bWhite,.bBlue{opacity:0}}")

    p = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">')
    p.append('<title id="t">SYSTEM 0 — perceptive, compliant whole-body control</title>')
    p.append('<desc id="d">A dark HUD panel that boots up over about eight seconds: wireframe lines draw in, the SYSTEM 0 title assembles from yellow fragments, flashes red and settles; a dot-matrix humanoid walks on the left and a joint-signal scope scrolls below. The boot takes under three seconds; afterwards it keeps jittering and glitching.</desc>')
    p.append("<style>\n" + "\n".join(css) + "\n</style>")
    p.append('<defs><pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse">'
             f'<rect x="6" y="6" width="1.6" height="1.6" fill="{M}" opacity=".12"/></pattern>'
             '<pattern id="noise" width="40" height="12" patternUnits="userSpaceOnUse">'
             + "".join(f'<rect x="{rnd.randrange(0, 40)}" y="{rnd.randrange(0, 12)}" width="{rnd.choice([4, 6, 10, 16])}" height="1.5" fill="{rnd.choice([M, M, Y, R])}" opacity=".55"/>' for _ in range(9))
             + '</pattern>'
             f'<clipPath id="scopeclip"><rect x="352" y="248" width="560" height="52"/></clipPath></defs>')
    p.append(f'<rect width="{W}" height="{H}" rx="14" fill="{C["bg"]}"/>')
    p.append(f'<rect class="bDots" width="{W}" height="{H}" rx="14" fill="url(#dots)"/>')

    # ---- left stage
    stage = "M48 40H300L324 64V300H72L48 276Z"
    p.append(f'<g class="mjB"><path class="bPanel" d="{stage}" fill="{C["teal"]}" opacity=".9"/>')
    p.append(f'<rect class="bMaroon" x="250" y="40" width="50" height="260" fill="{C["maroon"]}" opacity=".7"/>')
    p.append(f'<path class="bNoise boot-only" d="{stage}" fill="url(#noise)" opacity="0"/>')
    p.append(f'<path class="bDraw" pathLength="1" d="{stage}" fill="none" stroke="{M}" stroke-opacity=".35"/>')
    p.append('<g class="bText1">' + ''.join(f'<rect x="{x}" y="283" width="10" height="3" fill="{R}" opacity=".7"/>' for x in range(84, 300, 22)) + '</g>')
    p.append(f'<text x="62" y="62" class="mono bText1" font-size="10.5" fill="{M}" letter-spacing="1.5">REF ⟶ TRACK</text></g>')

    cell = 4.9
    ox, oy = 128, 58
    walk = []
    for i, pose in enumerate(POSES):
        far, near, joints = pose_grid(*pose)
        marks = "".join(f'<rect x="{ox + jx * cell - 1:.1f}" y="{oy + jy * cell - 1:.1f}" width="{cell * 1.2:.1f}" height="{cell * 1.2:.1f}" fill="{R}"/>' for jx, jy in joints)
        walk.append(f'<g class="w{i}"><g class="bGhost"><path d="{grid_path(near, ox - 16, oy, cell, 0.8)}" fill="{C["teal2"]}"/></g>'
                    f'<path class="far" d="{grid_path(far, ox, oy, cell, 0.8)}" fill="#2C8C7C"/>'
                    f'<path class="near" d="{grid_path(near, ox, oy, cell, 0.8)}" fill="{M}"/>{marks}</g>')
    p.append(f'<g class="mjA"><g class="jit"><g class="bWalk">{"".join(walk)}</g></g></g>')

    # ---- title: assembled from horizontal bands
    title = pixel_text("SYSTEM 0", rows=15)
    tcell, tx, ty = 6.1, 362, 52
    tw = len(title[0]) * tcell
    full = grid_path(title, tx, ty, tcell, 0.78)
    css_bands = []
    bands_svg = []
    for k, r0 in enumerate(range(0, 15, 3)):
        sub = [row if r0 <= r < r0 + 3 else [False] * len(row) for r, row in enumerate(title)]
        d = grid_path(sub, tx, ty, tcell, 0.78)
        t_on = 2.8 + 0.28 * k + rnd.uniform(0, .15)
        off = rnd.choice([-46, -28, 30, 52, -60])
        name = f"kBand{k}"
        css_bands.append(f"@keyframes {name}{{0%,{pct(t_on - .001)}{{opacity:0;transform:translateX({off}px)}}"
                         f"{pct(t_on)}{{opacity:1;transform:translateX({off}px)}}{pct(t_on + .15)}{{opacity:.3;transform:translateX({-off / 2}px)}}"
                         f"{pct(t_on + .3)}{{opacity:1;transform:translateX({off / 4}px)}}{pct(min(t_on + 1.1, 5.2))}{{opacity:1;transform:translateX({-off / 10}px)}}"
                         f"{pct(5.25)},100%{{opacity:1;transform:translateX(0)}}}}.bBand{k}{{animation:{name} {B} steps(1) forwards}}")
        bands_svg.append(f'<g class="bBand{k}"><path class="tfill" d="{d}" fill="{G}"/></g>')
        if k in (1, 3, 4):
            sl = {1: "slA", 3: "slB", 4: "slC"}[k]
            bands_svg.append(f'<path class="{sl}" d="{d}" fill="{rnd.choice([M, R])}" opacity="0"/>')
    p[3] = p[3].replace("</style>", "\n".join(css_bands) + "\n</style>")
    p.append(f'<g class="bText1"><g class="bBar">{dashes(362, 30, 150, Y)}</g>'
             f'<text x="524" y="35" class="mono flk" font-size="10.5" fill="#8FA09D" letter-spacing="1">BOOT SEQ 0x00</text></g>')
    p.append(f'<rect class="bRed boot-only" x="330" y="44" width="{tw + 70:.0f}" height="112" fill="{R}" opacity="0"/>')
    p.append(f'<g class="mjC"><g class="jit">{"".join(bands_svg)}</g></g>')
    # persistent chromatic aberration + big-glitch copies
    p.append(f'<g class="ca"><path d="{full}" fill="{R}" transform="translate(-2 0)"/><path d="{full}" fill="{M}" transform="translate(2 1)"/></g>')
    p.append(f'<g class="gl"><path d="{full}" fill="{R}" opacity=".85" transform="translate(-7 0)"/>'
             f'<path d="{full}" fill="{M}" opacity=".7" transform="translate(6 2)"/></g>')
    # smear copies during the red flash
    p.append(f'<g class="boot-only"><path class="bSmear fb" d="{full}" fill="{M}" opacity="0"/>'
             f'<path class="bSmear fb" d="{full}" fill="{R}" opacity="0" transform="translate(0 3)"/></g>')

    # text lines with a sliding cover
    p.append(f'<g class="mjB"><text x="364" y="172" class="mono" font-size="15" font-weight="700" letter-spacing="5.2" fill="{M}">PERCEPTIVE · COMPLIANT · WHOLE-BODY</text>'
             '</g>')
    p.append(f'<rect class="bType1" x="352" y="152" width="600" height="28" fill="{C["bg"]}"/>')

    # policy bar
    p.append(f'<g class="bPolBox"><text x="364" y="198" class="mono" font-size="10.5" fill="#8FA09D">policy</text>'
             f'<rect x="410" y="189" width="200" height="10" fill="none" stroke="{C["line"]}" stroke-opacity=".7"/></g>')
    p.append(f'<rect class="bWhite boot-only" x="412" y="191" width="196" height="6" fill="#EDE7DA" opacity="0"/>')
    p.append(f'<rect class="bBlue boot-only fb" x="412" y="191" width="196" height="6" fill="{C["blue"]}" opacity="0"/>')
    p.append(f'<g class="bYellowLoad"><rect class="load fb" x="412" y="191" width="196" height="6" fill="{Y}"/>'
             f'<g fill="{C["bg"]}">' + ''.join(f'<rect x="{412 + 14 * i - 2}" y="190" width="2" height="8"/>' for i in range(1, 14)) + '</g></g>')

    # scope
    p.append(f'<g class="bScope"><rect x="352" y="244" width="560" height="60" fill="#081113" stroke="{C["line"]}" stroke-opacity=".5"/></g>')
    p.append(f'<g class="bDraw2" style="stroke-dasharray:none">{bracket(346, 238, 572, 72, M, .55, 10)}</g>'.replace('<path ', '<path class="bDraw2" pathLength="1" ', 1).replace('class="bDraw2" style="stroke-dasharray:none"', ''))

    def wave(amp, per, phase, yc):
        return " ".join(f"{352 + x},{yc + amp * math.sin(2 * math.pi * x / per + phase) + 0.35 * amp * math.sin(2 * math.pi * x / (per / 3) + phase):.1f}" for x in range(0, 900, 4))
    p.append('<g class="bScope"><g clip-path="url(#scopeclip)"><g class="scope">'
             f'<polyline points="{wave(10, 160, 0, 266)}" fill="none" stroke="{M}" stroke-width="1.6"/>'
             f'<polyline points="{wave(7, 80, 1.3, 276)}" fill="none" stroke="{Y}" stroke-width="1.3" opacity=".9"/>'
             f'<polyline points="{wave(5, 160 / 3, 2.1, 290)}" fill="none" stroke="{R}" stroke-width="1.2" opacity=".9"/>'
             '</g></g></g>')

    # corner furniture, live light
    p.append(f'<path class="bDraw" pathLength="1" d="M940 40H960V70" fill="none" stroke="{C["line"]}" stroke-opacity=".7"/>'
             f'<path class="bDraw" pathLength="1" d="M940 300H960V270" fill="none" stroke="{C["line"]}" stroke-opacity=".7"/>')
    p.append(f'<g class="bLive"><circle class="blink" cx="948" cy="56" r="3.4" fill="{R}"/>'
             f'<text x="938" y="60" class="mono" font-size="10" fill="{R}" text-anchor="end">LIVE</text></g>')
    p.append(f'<path class="bDraw" pathLength="1" d="M60 318H940" stroke="{C["dim"]}" stroke-dasharray="2 9" fill="none" style="stroke-dasharray:none"/>'.replace(' class="bDraw" pathLength="1"', '').replace(' style="stroke-dasharray:none"', ' class="bDots"'))

    # boot loader notch
    p.append(f'<g class="bNotch boot-only"><path class="bNotchFill" d="M486 14h28v4h-4v6h-20v-6h-4z" fill="{Y}"/>'
             f'<rect x="470" y="18" width="10" height="4" fill="{Y}"/><rect x="520" y="18" width="10" height="4" fill="{Y}"/></g>')

    # glitch bars: boot flashes and the periodic big glitch
    bars = (f'<rect x="330" y="118" width="420" height="18" fill="{C["blue"]}"/><rect x="740" y="118" width="16" height="18" fill="#EDE7DA"/>'
            f'<rect x="60" y="150" width="140" height="14" fill="{Y}"/><rect x="40" y="156" width="36" height="8" fill="{R}"/>'
            f'<rect x="700" y="62" width="120" height="10" fill="{Y}"/><rect x="520" y="300" width="150" height="8" fill="{M}"/>')
    p.append(f'<g class="gl">{bars}</g>')
    p.append(f'<g class="bBars1 boot-only" opacity="0">{bars}</g>')
    p.append(f'<g class="bBars2 boot-only" opacity="0"><rect x="360" y="96" width="300" height="10" fill="#EDE7DA"/>'
             f'<rect x="420" y="136" width="200" height="8" fill="{R}"/><rect x="440" y="146" width="160" height="6" fill="{M}"/>'
             f'<rect x="110" y="90" width="60" height="12" fill="{Y}"/><rect x="230" y="220" width="40" height="12" fill="{Y}"/></g>')
    p.append(f'<rect class="scan" x="0" y="0" width="{W}" height="2" fill="{M}" opacity=".07"/>')
    p.append("</svg>")
    write("hud-banner.svg", "\n".join(p))


# ------------------------------------------------------------------ section header
def header(name, idx, title, sub, sub_color="#8FA09D", sub_bold=False):
    W, H = 1000, 54
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">',
         f"<style>.mono{{font-family:{MONO}}}@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}.b{{animation:blink 1.1s steps(1) infinite}}"
         "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>",
         f'<rect x="0" y="8" width="{W}" height="38" rx="6" fill="{C["bg"]}"/>',
         f'<rect x="0" y="8" width="6" height="38" fill="{C["red"]}"/>',
         f'<text x="22" y="33" class="mono" font-size="15" font-weight="700" fill="{C["red"]}">{idx}</text>',
         f'<text x="52" y="33" class="mono" font-size="15" font-weight="700" letter-spacing="6" fill="{C["mint"]}">{title}</text>',
         f'<text x="{W - 150}" y="32" class="mono" font-size="{12 if sub_bold else 11}" font-weight="{700 if sub_bold else 400}" letter-spacing="{1.5 if sub_bold else 0}" fill="{sub_color}" text-anchor="end">{sub}</text>',
         dashes(W - 140, 25, 110, C["yellow"], flip=True),
         f'<rect class="b" x="{W - 22}" y="23" width="7" height="8" fill="{C["red"]}"/>',
         "</svg>"]
    write(name, "\n".join(p))


# ------------------------------------------------------------------ about card
def about():
    W = 1000
    rows = [
        ("NAME", [[("Tony ", C["text"], True), ("(Tongning)", C["mint"], False), (" Zhang", C["text"], True)]]),
        ("EDU", [[("M.S. in Robotics", C["text"], True), (" @ Georgia Tech", C["text"], False)]]),
        ("FOCUS", [[("Perceptive & Compliant WBT ", C["text"], True), ("(System 0)", C["mint"], False)],
                   [("Whole-Body Manipulation", C["text"], True), ("  ·  ", C["dim"], False), ("Multi-Agent HOI", C["text"], True)]]),
        ("CREW", [[("Cooking in ", C["text"], False), ("GT RoboRambler", C["text"], True), (" (ARCC / RoboMaster North America)", "#8FA09D", False)],
                  [("Prev. ", C["text"], False), ("ZJUI Meta", C["text"], True), (" (RMU / RoboMaster University Series)", "#8FA09D", False)]]),
        ("PREV", [[("UIUC CompE '26", C["text"], True), ("  ·  ", C["dim"], False), ("ZJU ECE", C["text"], True)]]),
    ]
    lh, top = 26, 40
    nlines = sum(len(r[1]) for r in rows)
    H = top + nlines * lh + (len(rows) - 1) * 10 + 26
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">',
         "<title id=\"t\">About: Tony (Tongning) Zhang. M.S. in Robotics at Georgia Tech. Focus: perceptive and compliant whole-body tracking (System 0), "
         "whole-body manipulation, multi-agent human-object interaction. Teams: GT RoboRambler (ARCC / RoboMaster North America), "
         "previously ZJUI Meta (RMU / RoboMaster University Series). Previously UIUC Computer Engineering '26 and ZJU ECE.</title>",
         f"<style>.mono{{font-family:{MONO}}}.sans{{font-family:{SANS}}}"
         "</style>",
         f'<rect width="{W}" height="{H}" rx="12" fill="{C["bg"]}"/>',
         f'<rect x="150" y="16" width="{W - 300}" height="{H - 32}" fill="{C["teal"]}" opacity=".35"/>',
         bracket(14, 12, W - 28, H - 24, C["line"], .8),
         f'<rect x="{W - 120}" y="22" width="80" height="4" fill="{C["yellow"]}"/><rect x="{W - 134}" y="22" width="8" height="4" fill="{C["yellow"]}"/>',
         ]
    y = top
    for i, (label, lines) in enumerate(rows):
        p.append('<g>')
        p.append(f'<rect x="40" y="{y - 14}" width="8" height="8" fill="{C["red"]}"/>')
        p.append(f'<text x="58" y="{y - 6}" class="mono" font-size="13" font-weight="700" letter-spacing="2" fill="{C["mint"]}">{label}</text>')
        for line in lines:
            spans = "".join(f'<tspan fill="{col}" font-weight="{700 if b else 400}">{txt.replace("&", "&amp;")}</tspan>' for txt, col, b in line)
            p.append(f'<text x="150" y="{y - 5}" class="sans" font-size="16" xml:space="preserve">{spans}</text>')
            y += lh
        p.append("</g>")
        y += 10
    p.append(f'<path d="M150 {H - 22}H{W - 150}" stroke="{C["dim"]}" stroke-dasharray="2 8"/>')
    p.append("</svg>")
    write("hud-about.svg", "\n".join(p))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    banner()
    about()
    header("hud-about-h.svg", "01", "ABOUT ME", "M.S. ROBOTICS — GEORGIA TECH", C["red"], True)
    header("hud-stack.svg", "02", "TECH STACK", "learning / software / silicon")
    header("hud-stats.svg", "03", "ACTIVITY", "github.com/tz61")
