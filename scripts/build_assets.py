#!/usr/bin/env python3
"""Generate the HUD-style SVG assets for the GitHub profile README.

Run from anywhere: python3 scripts/build_assets.py
Needs Pillow and the Noto Sans CJK Bold font (only for the pixel name glyphs).
"""
import math
import re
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


# Side-view humanoid robot on a 34 x 46 grid, bent-knee walk in four frames.
# Each pose: near leg (knee, ankle), far leg, near arm (elbow, hand), far arm, foot lift (near, far).
ROBOT_POSES = [
    (((21, 31), (19.5, 39)), ((15, 31.5), (12.5, 39)), ((15.5, 17.5), (16.5, 21.5)), ((19.5, 17.5), (21.5, 21)), (0, 0)),
    (((19.5, 31.5), (17.5, 39.5)), ((21, 29.5), (19.5, 36)), ((17, 18), (18, 22)), ((18, 18), (19, 22)), (0, -3)),
    (((15, 31.5), (12.5, 39)), ((21, 31), (19.5, 39)), ((19.5, 17.5), (21.5, 21)), ((15.5, 17.5), (16.5, 21.5)), (0, 0)),
    (((21, 29.5), (19.5, 36)), ((19.5, 31.5), (17.5, 39.5)), ((18, 18), (19, 22)), ((17, 18), (18, 22)), (-3, 0)),
]


def _grid(draw_fn, w=34, h=46, k=8):
    img = Image.new("L", (w * k, h * k), 0)
    draw_fn(ImageDraw.Draw(img), lambda x, y: (x * k + k / 2, y * k + k / 2), k)
    small = img.resize((w, h), Image.BOX)
    return [[small.getpixel((x, y)) > 100 for x in range(w)] for y in range(h)]


def robot_grid(near_leg, far_leg, near_arm, far_arm, lift):
    """Return (far limbs, armour shell, near limbs, visor) grids plus joint positions."""
    hip, shoulder = (17.5, 24), (17.2, 12)

    def disc(d, P, k, c, r):
        x, y = P(*c)
        d.ellipse([x - r * k, y - r * k, x + r * k, y + r * k], fill=255)

    def leg(d, P, k, seg):
        knee, ankle = seg
        d.line([P(*hip), P(*knee)], fill=255, width=int(3.0 * k))      # thigh
        d.line([P(*knee), P(*ankle)], fill=255, width=int(2.4 * k))    # shin
        disc(d, P, k, knee, 1.8)
        x, y = ankle
        d.rectangle([*P(x - 1.6, y + 0.4), *P(x + 3.6, y + 1.7)], fill=255)  # flat foot plate

    def arm(d, P, k, seg):
        elbow, hand = seg
        d.line([P(*shoulder), P(*elbow)], fill=255, width=int(2.3 * k))
        d.line([P(*elbow), P(*hand)], fill=255, width=int(2.0 * k))
        disc(d, P, k, elbow, 1.3)
        d.rectangle([*P(hand[0] - 0.9, hand[1] - 0.4), *P(hand[0] + 1.1, hand[1] + 1.6)], fill=255)

    def far(d, P, k):
        leg(d, P, k, far_leg)
        arm(d, P, k, far_arm)

    def armour(d, P, k):
        d.rounded_rectangle([*P(15.2, 1.8), *P(20.8, 7.2)], radius=k, fill=255)   # head
        d.rectangle([*P(17.0, 7.2), *P(18.4, 9.4)], fill=255)                     # neck
        d.polygon([P(13.4, 9.6), P(21.6, 9.6), P(21.0, 19.6), P(14.4, 19.6)], fill=255)  # chest
        d.rectangle([*P(11.8, 11), *P(13.4, 17.2)], fill=255)                     # backpack
        d.rectangle([*P(15.4, 19.6), *P(19.8, 21.6)], fill=255)                   # waist
        d.rectangle([*P(14.6, 21.6), *P(20.6, 25)], fill=255)                     # pelvis
        d.line([P(13.6, 15.2), P(21.2, 15.2)], fill=0, width=int(0.8 * k))        # panel seam
        d.line([P(15.6, 19.6), P(19.6, 19.6)], fill=0, width=int(0.7 * k))

    def near(d, P, k):
        leg(d, P, k, near_leg)
        arm(d, P, k, near_arm)
        disc(d, P, k, hip, 2.0)
        disc(d, P, k, shoulder, 1.9)

    def visor(d, P, k):
        d.rectangle([*P(18.2, 3.6), *P(20.9, 5.0)], fill=255)

    joints = [hip, near_leg[0], far_leg[0], shoulder]
    return _grid(far), _grid(armour), _grid(near), _grid(visor), joints


def terrain_cols(n, rnd):
    """Integer surface heights (in cells) for a seamlessly repeating strip of n columns."""
    h, cols = 1, []
    feats = {6: [2, 2, 1], 15: [3, 3, 3, 3, 2], 27: [1, 2], 36: [2, 3, 3, 2, 1], 47: [1, 1, 2]}
    i = 0
    while i < n:
        if i in feats:
            cols.extend(feats[i])
            i += len(feats[i])
        else:
            cols.append(rnd.choice([0, 0, 0, 1]))
            i += 1
    return cols[:n]


def streak_filter(boot):
    """Row-tearing + horizontal smear, like a damaged video signal.

    Horizontal-stripe noise pushes some pixel rows sideways (feDisplacementMap) and a wide
    horizontal blur drags trails out of everything. SMIL animates the noise seed so the tearing
    never stops, and boosts the strength during the boot flash and the periodic big glitch.
    """
    b = f"{boot:.3f}s"
    return (
        '<filter id="hx" x="-4%" y="-3%" width="108%" height="106%" color-interpolation-filters="sRGB">'
        '<feTurbulence type="fractalNoise" baseFrequency="0.0025 0.5" numOctaves="1" seed="2" result="n">'
        '<animate attributeName="seed" values="2;9;4;15;7;11;3;13;6;10" dur="0.9s" calcMode="discrete" repeatCount="indefinite"/>'
        '</feTurbulence>'
        '<feComponentTransfer in="n" result="nr">'
        '<feFuncR type="discrete" tableValues="0.5 0.5 0.5 0.34 0.5 0.5 0.5 0.5 0.68 0.5 0.5 0.5"/>'
        '<feFuncG type="table" tableValues="0.5 0.5"/><feFuncA type="table" tableValues="1 1"/>'
        '</feComponentTransfer>'
        '<feDisplacementMap in="SourceGraphic" in2="nr" scale="0" xChannelSelector="R" yChannelSelector="G" result="d">'
        f'<animate attributeName="scale" begin="0s" dur="{b}" calcMode="discrete" values="30;0;45;0;60;90;70;40;0" keyTimes="0;.12;.3;.34;.66;.72;.8;.9;.97"/>'
        f'<animate attributeName="scale" begin="{b}" dur="7s" repeatCount="indefinite" calcMode="discrete" values="0;30;0;80;46;0" keyTimes="0;.35;.38;.82;.86;.89"/>'
        '</feDisplacementMap>'
        '<feGaussianBlur in="d" stdDeviation="0.01 0" result="smear">'
        f'<animate attributeName="stdDeviation" begin="0s" dur="{b}" calcMode="discrete" values="10 0;0.01 0;18 0;24 0;0.01 0" keyTimes="0;.3;.66;.8;.93"/>'
        f'<animate attributeName="stdDeviation" begin="{b}" dur="7s" repeatCount="indefinite" calcMode="discrete" values="0.01 0;14 0;0.01 0;22 0;0.01 0" keyTimes="0;.35;.38;.82;.89"/>'
        '</feGaussianBlur>'
        '<feComponentTransfer in="smear" result="smearA"><feFuncA type="linear" slope="0.6"/></feComponentTransfer>'
        '<feGaussianBlur in="d" stdDeviation="0.7 0.15" result="soft"/>'
        '<feMerge><feMergeNode in="smearA"/><feMergeNode in="soft"/></feMerge>'
        '</filter>'
    )


def banner():
    """Banner with an ~8 s boot sequence, then a steady loop with constant jitter and glitches."""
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
    css.append(f"@keyframes kMid{{0%,{pct(5.4)}{{fill:#B89A35}}{pct(5.41)},{pct(6.2)}{{fill:#A0161E}}{pct(6.21)},100%{{fill:#3A9E8E}}}}")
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
    for name in ("mjA", "mjB", "mjC"):
        frames = ["0%,34.9%,38.1%,81.9%,89.1%,100%{transform:translate(0,0)}"]
        for t in (35, 35.8, 36.6, 37.4, 82, 83, 84, 85, 86, 87, 88):
            dx = rnd.choice([1, -1, 2, -2, 1.5, -1.5, 3])
            dy = rnd.choice([0, 0, 0.5, -0.5])
            frames.append(f"{t}%{{transform:translate({dx}px,{dy}px)}}")
        css.append(f"@keyframes {name}{{{''.join(frames)}}}")
    # persistent chromatic aberration flicker
    css.append("@keyframes ca{0%,34.9%,38.1%,81.9%,89.1%,100%{opacity:0}35%{opacity:.45}36.5%{opacity:.25}82%{opacity:.55}84%{opacity:.3}86%{opacity:.5}}")
    # frequent slice glitches: a strip jumps sideways for a few frames
    for name, (a1, a2, d) in {"slA": (35, 37.5, 11), "slB": (83, 86, -14), "slC": (86, 88.5, 7)}.items():
        css.append(f"@keyframes {name}{{0%,{a1 - .1}%,{a2 + .1}%,100%{{opacity:0;transform:translateX(0)}}"
                   f"{a1}%{{opacity:1;transform:translateX({d}px)}}{(a1 + a2) / 2}%{{opacity:1;transform:translateX({-d / 2}px)}}{a2}%{{opacity:1;transform:translateX({d / 3}px)}}}}")
    css.append("@keyframes flk{0%,93%,100%{opacity:1}94%{opacity:.55}95%{opacity:1}97%{opacity:.7}}")

    # ---------- class bindings
    css.append(f".bDots{{animation:kDots {B} linear forwards}}")
    # the streak filter is only attached while it is visibly doing something: WebKit renders any
    # filtered subtree at 1x, which would blur the whole banner on hi-dpi screens if left on
    def sw(on, off):  # opacity keyframes: `on` value inside the burst windows, `off` outside
        return (f"0%,{pct(.95)}{{opacity:{on}}}{pct(.96)},{pct(2.39)}{{opacity:{off}}}{pct(2.4)},{pct(2.75)}{{opacity:{on}}}"
                f"{pct(2.76)},{pct(5.25)}{{opacity:{off}}}{pct(5.3)},{pct(7.75)}{{opacity:{on}}}{pct(7.76)},100%{{opacity:{off}}}")
    def lp(on, off):
        return f"0%,34.9%,38.1%,81.9%,89.1%,100%{{opacity:{off}}}35%,38%{{opacity:{on}}}82%,89%{{opacity:{on}}}"
    css.append(f"@keyframes cleanBoot{{{sw(0, 1)}}}@keyframes cleanLoop{{{lp(0, 1)}}}"
               f"@keyframes tornBoot{{{sw(1, 0)}}}@keyframes tornLoop{{{lp(1, 0)}}}"
               f".clean{{animation:cleanBoot {B} steps(1) forwards, cleanLoop 7s steps(1) {L}}}"
               f".torn{{opacity:0;animation:tornBoot {B} steps(1) forwards, tornLoop 7s steps(1) {L}}}"
               "@media (prefers-reduced-motion:reduce){.clean{opacity:1!important}.torn{opacity:0!important}}")
    css.append(f".bDraw{{stroke-dasharray:1;stroke-dashoffset:0;animation:kDraw {B} linear forwards}}")
    css.append(f".bDraw2{{stroke-dasharray:1;stroke-dashoffset:0;animation:kDraw2 {B} linear forwards}}")
    css.append(f".bBar{{transform-origin:left;animation:kBar {B} steps(1) forwards}}.bBarS{{transform-origin:left;animation:kBar {B} linear forwards}}")
    css.append(f".bText1{{animation:kText1 {B} steps(1) forwards}}")
    css.append(f".bNotch{{animation:kNotch {B} steps(12) forwards}}.bNotchFill{{animation:kNotchFill {B} steps(1) forwards}}")
    css.append(f".bWalk{{animation:kWalk {B} steps(1) forwards}}.bGhost{{animation:kGhost {B} steps(1) forwards}}")
    css.append(f".near{{animation:kNear {B} steps(1) forwards}}.far{{animation:kFar {B} steps(1) forwards}}.mid{{animation:kMid {B} steps(1) forwards}}")
    css.append("@keyframes refh{0%{opacity:.55}17%{opacity:.32}33%{opacity:.62}50%{opacity:.25}67%{opacity:.5}83%{opacity:.38}100%{opacity:.55}}.refh{animation:refh .6s steps(1) infinite}")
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
    css.append(f".mjA{{animation:mjA 7s steps(1) {L}}}.mjB{{animation:mjB 7s steps(1) {L}}}.mjC{{animation:mjC 7s steps(1) {L}}}")
    css.append(f".ca{{opacity:0;animation:ca 7s steps(1) {L}}}")
    css.append(f".slA{{opacity:0;animation:slA 7s steps(1) {L}}}.slB{{opacity:0;animation:slB 7s steps(1) {L}}}.slC{{opacity:0;animation:slC 7s steps(1) {L}}}")
    css.append(".flk{animation:flk 3.7s steps(1) infinite}")
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}.w1,.w2,.w3,.gl,.ca,.slA,.slB,.slC,.boot-only{opacity:0!important}.bWhite,.bBlue{opacity:0}}")

    p = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">')
    p.append('<title id="t">TZ61 — perceptive, compliant whole-body control</title>')
    p.append('<desc id="d">A dark HUD panel that boots up over about eight seconds: wireframe lines draw in, the TZ61 title assembles from yellow fragments, flashes red and settles; a dot-matrix humanoid walks on the left and a joint-signal scope scrolls below. The boot takes under three seconds; afterwards it keeps jittering and glitching.</desc>')
    p.append("<style>\n" + "\n".join(css) + "\n</style>")
    p.append('<defs><pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse">'
             f'<rect x="6" y="6" width="1.6" height="1.6" fill="{M}" opacity=".12"/></pattern>'
             '<pattern id="noise" width="40" height="12" patternUnits="userSpaceOnUse">'
             + "".join(f'<rect x="{rnd.randrange(0, 40)}" y="{rnd.randrange(0, 12)}" width="{rnd.choice([4, 6, 10, 16])}" height="1.5" fill="{rnd.choice([M, M, Y, R])}" opacity=".55"/>' for _ in range(9))
             + '</pattern>'
             f'<clipPath id="scopeclip"><rect x="352" y="248" width="560" height="52"/></clipPath>'
             + streak_filter(BOOT / SPEED) + '</defs>')
    p.append(f'<rect width="{W}" height="{H}" rx="14" fill="{C["bg"]}"/>')
    scene_start = len(p) + 1
    p.append(f'<g class="hxf"><rect width="{W}" height="{H}" fill="none"/>')
    p.append(f'<rect class="bDots" width="{W}" height="{H}" rx="14" fill="url(#dots)"/>')

    # ---- left stage
    stage = "M48 40H300L324 64V300H72L48 276Z"
    p.append(f'<g class="mjB"><path class="bPanel" d="{stage}" fill="{C["teal"]}" opacity=".9"/>')
    p.append(f'<rect class="bMaroon" x="250" y="40" width="50" height="260" fill="{C["maroon"]}" opacity=".7"/>')
    p.append(f'<path class="bNoise boot-only" d="{stage}" fill="url(#noise)" opacity="0"/>')
    p.append(f'<path class="bDraw" pathLength="1" d="{stage}" fill="none" stroke="{M}" stroke-opacity=".35"/>')
    p.append('</g>')

    cell = 4.9
    ox, oy = 118, 50
    floor = oy + 41.4 * cell                      # y of the ground surface under the feet
    # --- terrain: far ridge (slow) and near ground (pixel-stepped, scrolls with the gait)
    P_N = 56
    cols = terrain_cols(P_N, rnd)
    near_cells = []
    for rep in range(3):
        for i, hc in enumerate(cols):
            x = 48 + (rep * P_N + i) * cell
            top = floor - hc * cell
            nrows = int((300 - top) / cell) + 1
            for rr in range(nrows):
                near_cells.append((x, top + rr * cell, rr))
    surf = "".join(f"M{x:.1f} {y:.1f}h{cell * .8:.1f}v{cell * .8:.1f}h-{cell * .8:.1f}z" for x, y, rr in near_cells if rr == 0)
    body = "".join(f"M{x:.1f} {y:.1f}h{cell * .8:.1f}v{cell * .8:.1f}h-{cell * .8:.1f}z" for x, y, rr in near_cells if 0 < rr < 3)
    deep = "".join(f"M{x:.1f} {y:.1f}h{cell * .8:.1f}v{cell * .8:.1f}h-{cell * .8:.1f}z" for x, y, rr in near_cells if rr >= 3 and (int(x) + int(y)) % 3)
    ridge = []
    for rep in range(3):
        for i in range(40):
            hgt = 5 + round(3 * math.sin(i / 40 * 2 * math.pi) + 1.5 * math.sin(i / 40 * 6 * math.pi + 1))
            x = 48 + (rep * 40 + i) * 7
            for rr in range(hgt):
                y = floor - 16 - rr * 7
                if rr == hgt - 1 or (i + rr) % 2 == 0:
                    ridge.append(f"M{x} {y:.1f}h4v4h-4z")
    css.append(f"@keyframes tScroll{{to{{transform:translateX(-{P_N * cell:.1f}px)}}}}@keyframes rScroll{{to{{transform:translateX(-280px)}}}}"
               f".tScroll{{animation:tScroll 7s steps({P_N}) infinite}}.rScroll{{animation:rScroll 20s steps(40) infinite}}")
    css.append("@keyframes scanBeam{0%,100%{opacity:.18}20%{opacity:.32}40%{opacity:.12}60%{opacity:.3}80%{opacity:.2}}"
               ".beam{animation:scanBeam 1.3s steps(1) infinite}")
    p.append('<defs><clipPath id="stageclip"><path d="M48 40H300L324 64V300H72L48 276Z"/></clipPath></defs>')
    p.append(f'<g class="bWalk"><g clip-path="url(#stageclip)">'
             f'<g class="rScroll"><path d="{"".join(ridge)}" fill="{C["teal2"]}" opacity=".9"/></g>'
             f'<g class="tScroll"><path d="{deep}" fill="#123236"/><path d="{body}" fill="#1E5A57"/><path d="{surf}" fill="{M}" opacity=".75"/></g>'
             '</g></g>')
    HOLO = "#8C9EFF"
    p.append('<defs><filter id="holo" x="-20%" y="-10%" width="140%" height="120%"><feGaussianBlur stdDeviation="1.1 0.5"/></filter></defs>')
    css.append("@keyframes drift{0%,100%{transform:translate(0,0)}25%{transform:translate(2px,0)}50%{transform:translate(-1px,0)}75%{transform:translate(3px,0)}}"
               ".drift{animation:drift .45s steps(1) infinite}")
    walk = []
    grids = [robot_grid(*pose) for pose in ROBOT_POSES]
    union = lambda *gs: [[any(g[r][c] for g in gs) for c in range(len(gs[0][0]))] for r in range(len(gs[0]))]
    ghosts = []
    for i, (far, shell, near, visor, joints) in enumerate(grids):
        nf, ns, nn, _, _ = grids[(i + 1) % 4]          # reference = next pose, slightly ahead
        ref = [row if r % 2 == 0 else [False] * len(row) for r, row in enumerate(union(nf, ns, nn))]
        ghosts.append(f'<g class="w{i}"><g class="bGhost"><g class="drift"><path class="refh" filter="url(#holo)" '
                      f'd="{grid_path(ref, ox + 15, oy, cell, 0.9)}" fill="{HOLO}"/></g></g></g>')
        marks = "".join(f'<rect x="{ox + jx * cell - 1:.1f}" y="{oy + jy * cell - 1:.1f}" width="{cell * 1.1:.1f}" height="{cell * 1.1:.1f}" fill="{R}"/>' for jx, jy in joints)
        bob = -cell if i in (1, 3) else 0
        walk.append(f'<g class="w{i}"><g transform="translate(0 {bob:.1f})">'
                    f'<path class="far" d="{grid_path(far, ox, oy, cell, 0.8)}" fill="#2C8C7C"/>'
                    f'<path class="mid" d="{grid_path(shell, ox, oy, cell, 0.8)}" fill="#3A9E8E"/>'
                    f'<path class="near" d="{grid_path(near, ox, oy, cell, 0.8)}" fill="{M}"/>'
                    f'<path d="{grid_path(visor, ox, oy, cell, 0.8)}" fill="{R}"/>{marks}</g></g>')
    # terrain height under the stance feet for each of the 56 scroll steps -> vertical ride
    c0 = int(round((ox + 15 * cell - 48) / cell))
    c1 = int(round((ox + 20 * cell - 48) / cell))
    ride = []
    for k in range(P_N):
        hmax = max(cols[(c + k) % P_N] for c in range(c0, c1 + 1))
        ride.append(f"{100 * k / P_N:.3f}%{{transform:translateY({-hmax * cell:.1f}px)}}")
    ride.append(f"100%{{transform:translateY({-max(cols[c % P_N] for c in range(c0, c1 + 1)) * cell:.1f}px)}}")
    css.append(f"@keyframes ride{{{''.join(ride)}}}.ride{{animation:ride 7s steps(1) infinite}}")
    # perception beam: from the visor down to the ground ahead
    hx, hy = ox + 21.6 * cell, oy + 4.4 * cell
    beam = (f'<path class="beam" d="M{hx:.1f} {hy:.1f}L318 {floor - 6:.1f}L318 {floor + 4:.1f}L{hx + 40:.1f} {floor + 4:.1f}Z" fill="{Y}" opacity=".2"/>'
             f'<path d="M{hx:.1f} {hy:.1f}L{hx + 40:.1f} {floor:.1f}" stroke="{R}" stroke-width="1" stroke-dasharray="2 3" opacity=".8"/>')
    p.append(f'<g class="mjA"><g class="jit"><g class="bWalk">{"".join(ghosts)}'
             f'<g class="ride">{beam}{"".join(walk)}</g></g></g></g>')

    # ---- title: assembled from horizontal bands
    title = pixel_text("TZ61", rows=15)
    tcell, tx, ty = 7.0, 362, 46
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
    p.append(f'<g class="bText1"><g class="bBar">{dashes(362, 30, 150, Y)}</g>'
             '</g>')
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
    p.append('</g>')
    # the whole scene is emitted twice: a clean copy shown normally and a torn (filtered) copy that
    # is only made visible during the boot flash and the glitch bursts (plain opacity animation)
    scene = "\n".join(p[scene_start:-1])
    defs = "".join(re.findall(r"<defs>.*?</defs>", scene, flags=re.S))
    scene = re.sub(r"<defs>.*?</defs>", "", scene, flags=re.S)
    p = p[:scene_start - 1] + [f"<defs>{defs[6:-7].replace('</defs><defs>', '')}</defs>",
                               f'<g class="clean">{scene}</g>', f'<g class="torn" filter="url(#hx)">{scene}</g>']
    p.append(f'<rect class="scan" x="0" y="0" width="{W}" height="2" fill="{M}" opacity=".07"/>')
    p.append("</svg>")
    p[3] = "<style>\n" + "\n".join(css + css_bands) + "\n</style>"
    write("hud-banner.svg", "\n".join(p))



# Timeline shared with the banner: boot lasts BOOT_S, then a 7 s glitch cycle with a small burst
# at 35-38 % and a big one at 82-89 %. The section SVGs power on and flare in step with it.
BOOT_S = 8.0 / 3.0
POWER_ON = 6.4 / 3.0          # banner panels light up here


def glow_filter(fid, base=2.2, alpha=1.3):
    """Blur-only halo. It is applied to a *copy* of the glowing elements, never to the originals,
    so WebKit's 1x rasterisation of filtered content only affects the (already soft) halo.
    Radius and strength ease in and out around the banner's glitch bursts (no hard jumps)."""
    b = f"{BOOT_S:.3f}s"
    ease = lambda n: ";".join([".42 0 .58 1"] * n)
    on = POWER_ON / BOOT_S
    boot_kt = f"0;{on:.3f};{on + .07:.3f};1"
    loop_kt = "0;.31;.36;.42;.77;.84;.93;1"
    sd = lambda *k: ";".join(f"{base * x:.2f}" for x in k)
    sl = lambda *k: ";".join(f"{alpha * x:.2f}" for x in k)
    return (
        f'<filter id="{fid}" x="-10%" y="-80%" width="120%" height="260%" color-interpolation-filters="sRGB">'
        f'<feGaussianBlur in="SourceGraphic" stdDeviation="{base}">'
        f'<animate attributeName="stdDeviation" begin="0s" dur="{b}" calcMode="spline" keySplines="{ease(3)}" '
        f'values="{sd(1, 1, 2.4, 1)}" keyTimes="{boot_kt}"/>'
        f'<animate attributeName="stdDeviation" begin="{b}" dur="7s" repeatCount="indefinite" calcMode="spline" keySplines="{ease(7)}" '
        f'values="{sd(1, 1, 1.7, 1, 1, 2.4, 1, 1)}" keyTimes="{loop_kt}"/>'
        '</feGaussianBlur>'
        f'<feComponentTransfer><feFuncA type="linear" slope="{alpha}">'
        f'<animate attributeName="slope" begin="0s" dur="{b}" calcMode="spline" keySplines="{ease(3)}" '
        f'values="{sl(1, 1, 1.5, 1)}" keyTimes="{boot_kt}"/>'
        f'<animate attributeName="slope" begin="{b}" dur="7s" repeatCount="indefinite" calcMode="spline" keySplines="{ease(7)}" '
        f'values="{sl(1, 1, 1.3, 1, 1, 1.6, 1, 1)}" keyTimes="{loop_kt}"/>'
        '</feFuncA></feComponentTransfer></filter>'
    )


def glow_layers(markup, fid="gl"):
    """Blurred copy of the given elements (classes stripped), to be drawn right before them."""
    # keep the font classes (mono/sans) so the halo lines up with the glyphs; drop animation classes
    def keep_fonts(m):
        kept = [c for c in m.group(1).split() if c in ("mono", "sans")]
        return f'class="{" ".join(kept)}"' if kept else ""
    copy = re.sub(r'class="([^"]*)"', keep_fonts, markup)
    return f'<g filter="url(#{fid})">{copy}</g>'


def glow_css():
    return ""


def power_css():
    """Group class .pw: dark until the banner panels power on, a short flicker, then steady.
    After the boot only the glow (glow_filter) follows the banner's glitch bursts."""
    t = lambda x: f"{100 * x / BOOT_S:.2f}%"
    on = POWER_ON
    return (
        f"@keyframes pwOn{{0%,{t(on - .001)}{{opacity:0}}{t(on)}{{opacity:1}}{t(on + .05)}{{opacity:.15}}"
        f"{t(on + .1)}{{opacity:.9}}{t(on + .16)}{{opacity:.3}}{t(on + .22)},100%{{opacity:1}}}}"
        f".pw{{animation:pwOn {BOOT_S:.3f}s steps(1) forwards}}"
        "@media (prefers-reduced-motion:reduce){.pw{animation:none!important}}"
    )


# ------------------------------------------------------------------ section header
def header(name, idx, title, sub, sub_color="#8FA09D", sub_bold=False):
    W, H = 1000, 54
    body = "".join([
        f'<rect x="0" y="8" width="6" height="38" fill="{C["red"]}"/>',
        f'<text x="22" y="33" class="mono" font-size="15" font-weight="700" fill="{C["red"]}">{idx}</text>',
        f'<text x="52" y="33" class="mono" font-size="15" font-weight="700" letter-spacing="6" fill="{C["mint"]}">{title}</text>',
        f'<text x="{W - 150}" y="32" class="mono" font-size="{12 if sub_bold else 11}" font-weight="{700 if sub_bold else 400}" letter-spacing="{1.5 if sub_bold else 0}" fill="{sub_color}" text-anchor="end">{sub}</text>',
        dashes(W - 140, 25, 110, C["yellow"], flip=True),
    ])
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">',
         f"<style>.mono{{font-family:{MONO}}}@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}.b{{animation:blink 1.1s steps(1) infinite}}"
         + power_css() + glow_css() + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>",
         f'<defs>{glow_filter("gl", 2.4, 1.6)}</defs>',
         f'<rect x="0" y="8" width="{W}" height="38" rx="6" fill="{C["bg"]}"/>',
         '<g class="pw">', glow_layers(body), body,
         f'<rect class="b" x="{W - 22}" y="23" width="7" height="8" fill="{C["red"]}"/>',
         "</g></svg>"]
    write(name, "\n".join(p))


# ------------------------------------------------------------------ about card
GLOW = lambda m: glow_layers(m) + m


def about():
    W = 1000
    rows = [
        ("NAME", [[("Tony ", C["text"], True), ("(Tongning)", C["mint"], False), (" Zhang", C["text"], True)]]),
        ("EDU", [[("M.S. Robotics '28", C["text"], True), ("  ·  ", C["dim"], False), ("Georgia Tech", "#8FA09D", False)],
                 [("B.Sc. CompE '26", C["text"], True), ("  ·  ", C["dim"], False), ("UIUC Grainger College", "#8FA09D", False)],
                 [("B.Eng. ECE '26", C["text"], True), ("  ·  ", C["dim"], False), ("ZJU-UIUC Institute", "#8FA09D", False)]]),
        ("FOCUS", [[("Perceptive & Compliant WBT ", C["text"], True), ("(System 0)", C["mint"], False)],
                   [("Whole-Body Manipulation", C["text"], True), ("  ·  ", C["dim"], False), ("Multi-Agent HOI", C["text"], True)]]),
        ("CREW", [[("Cooking in ", C["text"], False), ("GT RoboRambler", C["text"], True), (" (ARCC / RoboMaster North America)", "#8FA09D", False)],
                  [("Prev. ", C["text"], False), ("ZJUI Meta", C["text"], True), (" (RMU / RoboMaster University Series)", "#8FA09D", False)]]),
    ]
    lh, top = 26, 40
    nlines = sum(len(r[1]) for r in rows)
    H = top + nlines * lh + (len(rows) - 1) * 10 + 26
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">',
         "<title id=\"t\">About: Tony (Tongning) Zhang. M.S. in Robotics '28, Georgia Institute of Technology; B.Sc. in Computer Engineering '26, University of Illinois at Urbana-Champaign; B.Eng. in Electrical and Computer Engineering '26, Zhejiang University. Focus: perceptive and compliant whole-body tracking (System 0), "
         "whole-body manipulation, multi-agent human-object interaction. Teams: GT RoboRambler (ARCC / RoboMaster North America), "
         "previously ZJUI Meta (RMU / RoboMaster University Series).</title>",
         f"<style>.mono{{font-family:{MONO}}}.sans{{font-family:{SANS}}}" + power_css() + "</style>",
         f'<defs>{glow_filter("gl", 2.4, 1.6)}{glow_filter("gs", 2.0, .7)}</defs>',
         f'<rect width="{W}" height="{H}" rx="12" fill="{C["bg"]}"/>',
         f'<rect x="150" y="16" width="{W - 300}" height="{H - 32}" fill="{C["teal"]}" opacity=".35"/>',
         '<g class="pw"><g class="pf">',
         GLOW(bracket(14, 12, W - 28, H - 24, C["line"], .8)
              + f'<rect x="{W - 120}" y="22" width="80" height="4" fill="{C["yellow"]}"/><rect x="{W - 134}" y="22" width="8" height="4" fill="{C["yellow"]}"/>'),
         ]
    y = top
    for i, (label, lines) in enumerate(rows):
        p.append('<g>')
        p.append(GLOW(f'<rect x="40" y="{y - 14}" width="8" height="8" fill="{C["red"]}"/>'
                      f'<text x="58" y="{y - 6}" class="mono" font-size="13" font-weight="700" letter-spacing="2" fill="{C["mint"]}">{label}</text>'))
        for line in lines:
            spans = "".join(f'<tspan fill="{col}" font-weight="{700 if b else 400}">{txt.replace("&", "&amp;")}</tspan>' for txt, col, b in line)
            line = f'<text x="150" y="{y - 5}" class="sans" font-size="16" xml:space="preserve">{spans}</text>'
            p.append(glow_layers(line, "gs") + line)
            y += lh
        p.append("</g>")
        y += 10
    p.append(f'<path d="M150 {H - 22}H{W - 150}" stroke="{C["dim"]}" stroke-dasharray="2 8"/>')
    p.append("</g></g></svg>")
    write("hud-about.svg", "\n".join(p))



# ------------------------------------------------------------------ tech stack chips
ICONS = Path(__file__).resolve().parent / "icons"
STACK = [
    ("LEARNING", [("RL", None), ("MuJoCo", None), ("Isaac Lab", "nvidia"), ("Isaac Sim", "nvidia"), ("TensorRT", "nvidia")]),
    ("CODE", [("Python", "python"), ("C/C++", "cplusplus"), ("CUDA", "nvidia"), ("ROS 2", "ros"), ("Linux", "linux"), ("Git", "git")]),
    ("MCU", [("STM32", "stmicroelectronics"), ("TI C2000", None), ("FreeRTOS", None), ("ChibiOS", None)]),
    ("SILICON", [("ZYNQ UltraScale+", None), ("Rockchip / Allwinner", None), ("FPGA", "amd"), ("SystemVerilog", None),
                 ("PCB Design", None), ("Cadence SPB", None)]),
]


def icon_path(name):
    import re
    return re.search(r' d="([^"]+)"', (ICONS / f"{name}.svg").read_text()).group(1)


def stack_chips():
    W, cw, fs, hgt, gap = 1000, 7.6, 12.5, 26, 8
    rows_svg, y = [], 14
    for label, items in STACK:
        x = 4
        lw = len(label) * cw + 20
        lab = f'<rect x="{x}" y="{y}" width="{lw:.0f}" height="{hgt}" fill="{C["red"]}"/>'
        rows_svg.append(glow_layers(lab) + lab + f'<text x="{x + lw / 2:.1f}" y="{y + 17.5}" class="mono" font-size="{fs}" font-weight="700" fill="#FFF3F3" text-anchor="middle">{label}</text>')
        x += lw + gap
        for text, icon in items:
            w = len(text) * cw + 20 + (20 if icon else 0)
            if x + w > W - 4:
                x, y = 4 + lw + gap, y + hgt + 8
            frame = f'<rect x="{x:.1f}" y="{y}" width="{w:.0f}" height="{hgt}" fill="none" stroke="#2A6B6A"/>'
            rows_svg.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.0f}" height="{hgt}" fill="{C["teal"]}"/>' + glow_layers(frame, "gs") + frame)
            tx = x + 10
            g = ""
            if icon:
                g += f'<path transform="translate({tx:.1f} {y + 6}) scale({14 / 24:.4f})" d="{icon_path(icon)}" fill="{C["mint"]}"/>'
                tx += 20
            g += f'<text x="{tx:.1f}" y="{y + 17.5}" class="mono" font-size="{fs}" fill="#D7F5EE" xml:space="preserve">{text.replace("&", "&amp;")}</text>'
            rows_svg.append(glow_layers(g, "gs") + g)
            x += w + gap
        y += hgt + 16
    H = y
    alt = "; ".join(f"{label}: " + ", ".join(t for t, _ in items) for label, items in STACK)
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">',
         f'<title id="t">Tech stack. {alt}.</title>',
         f"<style>.mono{{font-family:{MONO}}}" + power_css() + "</style>",
         f'<defs>{glow_filter("gl", 2.6, 1.5)}{glow_filter("gs", 1.8, .75)}</defs>',
         '<g class="pw"><g class="pf">', *rows_svg, "</g></g></svg>"]
    write("hud-stack-chips.svg", "\n".join(p))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    banner()
    about()
    stack_chips()
    header("hud-about-h.svg", "01", "ABOUT ME", "M.S. ROBOTICS — GEORGIA TECH", C["red"], True)
    header("hud-stack.svg", "02", "TECH STACK", "learning / software / silicon")
    header("hud-stats.svg", "03", "ACTIVITY", "github.com/tz61")
