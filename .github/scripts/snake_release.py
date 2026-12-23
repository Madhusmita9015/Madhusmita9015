#!/usr/bin/env python3
"""Adds a "release" ending to a snake SVG made by Platane/snk (v3).

* The snake moves exactly like the original, just faster (SPEED).
* When it has eaten everything and is back in its starting pose, every
  contribution it ate is released from its tail, floats up into the air,
  swirls in a random circular orbit, then dives back onto its own square
  with a flash, a bounce and a shockwave ring.

Usage: python3 snake_release.py input.svg output.svg
"""
import math, random, re, sys

SPEED = 1.6           # 1.0 = original speed, 1.6 = 60% faster
PAUSE_MS = 600        # snake rests before releasing
GAP_MS_MAX = 55       # delay between two contributions leaving the tail
RELEASE_MAX_MS = 2400 # the stream of releases never lasts longer than this
LAUNCH_MS = 650       # tail -> orbit
ORBIT_MS = 3200       # floating in circles
DIVE_MS = 800         # orbit -> its own square
SETTLE_MS = 700       # flash / bounce after landing
HOLD_MS = 2000        # everything rests before the loop restarts

def pct(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")

def num(x, n=1):
    t = f"{x:.{n}f}"
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return "0" if t in ("", "-", "-0") else t

def main(src, dst):
    svg = open(src, encoding="utf-8").read()
    m = re.search(r"<style>(.*?)</style>", svg, re.S)
    if not m:
        raise SystemExit("no <style> found: unexpected snake file")
    style, head, tail_svg = m.group(1), svg[:m.start()], svg[m.end():]
    D = int(re.search(r"animation:none[^;}]*?(\d+)ms", style).group(1))
    Dq = D / SPEED                                    # the original animation now lasts this long

    cells = {}
    for km in re.finditer(r"@keyframes (c[0-9a-z]+)\{([\d.]+)%\{fill:var\(--(c\d)\)\}[\d.]+%,100%\{fill:var\(--ce\)\}\}", style):
        cells[km.group(1)] = (float(km.group(2)), km.group(3))
    if not cells:
        open(dst, "w", encoding="utf-8").write(svg)
        print("no contributions found - copied the snake unchanged")
        return

    segs = sorted(re.findall(r'<rect class="s s(\d+)" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', tail_svg), key=lambda t: int(t[0]))
    last = segs[-1]
    tr = re.search(r"\.s\.s%s\{transform:translate\((-?[\d.]+)px,(-?[\d.]+)px\)" % last[0], style)
    tail_x = float(tr.group(1)) + float(last[1]) + float(last[3]) / 2
    tail_y = float(tr.group(2)) + float(last[2]) + float(last[4]) / 2

    # grid size -> where the floating contributions swirl
    pos = {}
    for rm in re.finditer(r'<rect class="c (c[0-9a-z]+)" x="([\d.]+)" y="([\d.]+)"', tail_svg):
        pos[rm.group(1)] = (float(rm.group(2)) + 6, float(rm.group(3)) + 6)
    xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
    gx0, gx1 = min(xs), max(xs)
    gy0, gy1 = min(ys), max(ys)

    order = sorted(cells, key=lambda k: cells[k][0])
    n = len(order)
    gap = min(GAP_MS_MAX, RELEASE_MAX_MS / n)
    start = Dq + PAUSE_MS
    end = start + (n - 1) * gap + LAUNCH_MS + ORBIT_MS + DIVE_MS + SETTLE_MS
    D2 = int(round(end + HOLD_MS))
    k = Dq / D2
    P = lambda ms: ms / D2 * 100
    wl, wd = (4, 6) if n <= 150 else (3, 4)           # waypoints (fewer when there are very many squares)

    plan = {}
    for i, name in enumerate(order):
        rnd = random.Random(1000 + i * 7919)
        cx, cy = pos[name]
        Cx = rnd.uniform(gx0 + 0.15 * (gx1 - gx0), gx1 - 0.15 * (gx1 - gx0))
        Cy = rnd.uniform(gy0 + 0.25 * (gy1 - gy0), gy0 + 0.6 * (gy1 - gy0))
        r = rnd.uniform(24, max(26, min(62, Cy - gy0 + 22, gy1 + 24 - Cy)))
        phi = rnd.uniform(0, 2 * math.pi)
        plan[name] = dict(
            i=i, Cx=Cx, Cy=Cy, R=rnd.choice([-1, 1]) * 360 * rnd.choice([1, 1, 2]),
            sx=Cx + r * math.cos(phi) - cx, sy=Cy + r * math.sin(phi) - cy,
            dx=tail_x - cx, dy=tail_y - cy, dirn=rnd.choice([-1, 1]),
            t0=start + i * gap)
        p = plan[name]
        p["ta"], p["to"], p["tl"] = p["t0"] + LAUNCH_MS, p["t0"] + LAUNCH_MS + ORBIT_MS, p["t0"] + LAUNCH_MS + ORBIT_MS + DIVE_MS

    rings = set(cells)
    style += "".join("@keyframes r%s{0%%{opacity:0}}" % c for c in cells)
    style += ".r{fill:none;stroke:var(--cs);stroke-width:1.6px;opacity:0;width:12px;height:12px;transform-box:fill-box;transform-origin:center;animation:none linear %dms infinite}" % D
    style += "".join(".r.r%s{animation-name:r%s}" % (c, c) for c in cells)

    def block(mm):
        name, body = mm.group(1), mm.group(2)
        if name in cells:
            eat, col = cells[name]
            p = plan[name]
            dirn = p["dirn"]
            T = lambda tx, ty, rot, sc: "transform:translate(%spx,%spx) rotate(%sdeg) scale(%s)" % (num(tx), num(ty), num(rot, 0), num(sc, 2))
            F = "fill:var(--%s);" % col
            kf = ["%s%%{%stransform:none}" % (pct(eat * k), F),
                  "%s%%{fill:var(--ce)}" % pct((eat + 0.02) * k),
                  "%s%%{fill:var(--ce);transform:none;animation-timing-function:step-end}" % pct(P(p["t0"]) - 0.03)]
            for j in range(wl + 1):                              # tail -> orbit (tossed up, spinning)
                u = j / wl
                sp = 1 - (1 - u) ** 2
                tx = p["dx"] + (p["sx"] - p["dx"]) * sp
                ty = p["dy"] + (p["sy"] - p["dy"]) * sp - 18 * 4 * u * (1 - u)
                kf.append("%s%%{%s%s;animation-timing-function:linear}" % (pct(P(p["t0"] + LAUNCH_MS * u)), F, T(tx, ty, 360 * dirn * sp, 0.3 + 0.85 * sp)))
            kf.append("%s%%{%s%s}" % (pct(P(p["ta"] + ORBIT_MS / 2)), F, T(p["sx"], p["sy"], 360 * dirn, 0.95)))   # gentle pulse while floating
            kf.append("%s%%{%s%s}" % (pct(P(p["to"])), F, T(p["sx"], p["sy"], 360 * dirn, 1.15)))
            for j in range(1, wd + 1):                           # orbit -> its own square (accelerating dive)
                u = j / wd
                sp = u ** 2
                tx = p["sx"] * (1 - sp)
                ty = p["sy"] * (1 - sp) - 14 * 4 * sp * (1 - sp)
                kf.append("%s%%{%s%s;animation-timing-function:linear}" % (pct(P(p["to"] + DIVE_MS * u)), F, T(tx, ty, 360 * dirn + 360 * dirn * sp, 1.15 - 0.15 * sp)))
            rest = T(0, 0, 720 * dirn, 1)
            kf += ["%s%%{fill:#ffffff;%s}" % (pct(P(p["tl"] + 130)), T(0, 0, 720 * dirn, 1.75)),
                   "%s%%{%s%s}" % (pct(P(p["tl"] + 330)), F, T(0, 0, 720 * dirn, 0.82)),
                   "%s%%{%s%s}" % (pct(P(p["tl"] + 480)), F, T(0, 0, 720 * dirn, 1.12)),
                   "%s%%{%s%s}100%%{%s%s}" % (pct(P(p["tl"] + 620)), F, rest, F, rest)]
            return "@keyframes %s{%s}" % (name, "".join(kf))
        if name.startswith("r") and name[1:] in rings:
            tl = plan[name[1:]]["tl"]
            return ("@keyframes %s{%s%%{opacity:0;transform:scale(1);animation-timing-function:step-end}"
                    "%s%%{opacity:.95;transform:scale(1);animation-timing-function:cubic-bezier(.1,.7,.3,1)}"
                    "%s%%{opacity:0;transform:scale(2.7)}100%%{opacity:0}}") % (
                    name, pct(P(tl) - 0.03), pct(P(tl)), pct(P(tl + 520)))
        scaled = re.sub(r"([\d.]+)%(?=[,{])", lambda q: pct(float(q.group(1)) * k) + "%" if q.group(1) != "100" else "100%", body)
        return "@keyframes %s{%s}" % (name, scaled)

    style = re.sub(r"@keyframes ([a-z0-9]+)\{((?:[^{}]|\{[^{}]*\})*)\}", block, style)
    style = style.replace(f"{D}ms", f"{D2}ms")
    style = style.replace(".c{", ".c{transform-box:fill-box;transform-origin:center;", 1)

    animated = []
    def rect(mm):
        name = mm.group(1)
        if name in cells:
            animated.append((name, mm.group(0)))
            return mm.group(0).replace(f'class="c {name}"', 'class="c"')
        return mm.group(0)
    body = re.sub(r'<rect class="c (c[0-9a-z]+)"[^>]*/>', rect, tail_svg)

    ring_markup, cell_markup = [], []
    for name, tag in animated:
        p = plan[name]
        x, y = re.search(r'x="([\d.]+)"', tag).group(1), re.search(r'y="([\d.]+)"', tag).group(1)
        ring_markup.append('<rect class="r r%s" x="%s" y="%s" rx="2" ry="2"/>' % (name, x, y))
        ta, to = p["ta"] / D2, p["to"] / D2
        piv = "%s %s" % (num(p["Cx"]), num(p["Cy"]))
        cell_markup.append(
            '<g><animateTransform attributeName="transform" type="rotate" values="0 %s;0 %s;%d %s;%d %s" '
            'keyTimes="0;%.5f;%.5f;1" dur="%dms" repeatCount="indefinite"/>%s</g>' % (piv, piv, p["R"], piv, p["R"], piv, ta, to, D2, tag))
    marker = body.index('<rect class="u ')
    body = body[:marker] + "".join(ring_markup) + "".join(cell_markup) + body[marker:]

    open(dst, "w", encoding="utf-8").write(head + "<style>" + style + "</style>" + body)
    print(f"{n} contributions will be released; loop {D/1000:.1f}s -> {D2/1000:.1f}s, {len(head + style + body)//1024} KB")

if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2])
    except Exception as exc:                      # never break the workflow: fall back to the plain snake
        print(f"warning: could not add the release ending ({exc}); using the plain snake instead")
        open(sys.argv[2], "w", encoding="utf-8").write(open(sys.argv[1], encoding="utf-8").read())
