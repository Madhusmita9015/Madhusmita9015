#!/usr/bin/env python3
"""Adds a "release" ending to a snake SVG made by Platane/snk (v3).

The snake moves exactly as the original. After it has eaten everything and
returned to its starting pose, every contribution it ate is released from its
tail and flies back to its square. Then the loop restarts.

Usage: python3 snake_release.py input.svg output.svg
"""
import re, sys

PAUSE_MS = 600        # snake rests before releasing
GAP_MS_MAX = 70       # delay between two released contributions
RELEASE_MAX_MS = 4000 # the stream of releases never lasts longer than this
FLY_MS = 1100         # flight time of one contribution
WAYPOINTS = 10        # points along each flight arc
ARC_MAX = 22          # how high (px) a contribution is tossed
HOLD_MS = 2000        # all contributions rest in place before the loop restarts

def pct(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")

def main(src, dst):
    svg = open(src, encoding="utf-8").read()
    m = re.search(r"<style>(.*?)</style>", svg, re.S)
    if not m:
        raise SystemExit("no <style> found: unexpected snake file")
    style, head, tail_svg = m.group(1), svg[:m.start()], svg[m.end():]

    D = int(re.search(r"animation:none[^;}]*?(\d+)ms", style).group(1))

    # --- contributed cells and the moment they get eaten
    cells = {}
    for km in re.finditer(r"@keyframes (c[0-9a-z]+)\{([\d.]+)%\{fill:var\(--(c\d)\)\}[\d.]+%,100%\{fill:var\(--ce\)\}\}", style):
        cells[km.group(1)] = (float(km.group(2)), km.group(3))
    if not cells:
        open(dst, "w", encoding="utf-8").write(svg)
        print("no contributions found - copied the snake unchanged")
        return

    # --- tail of the snake in its final (resting) pose
    segs = sorted(re.findall(r'<rect class="s s(\d+)" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', tail_svg), key=lambda t: int(t[0]))
    last = segs[-1]
    sid = last[0]
    tr = re.search(r"\.s\.s%s\{transform:translate\((-?[\d.]+)px,(-?[\d.]+)px\)" % sid, style)
    tail_x = float(tr.group(1)) + float(last[1]) + float(last[3]) / 2
    tail_y = float(tr.group(2)) + float(last[2]) + float(last[4]) / 2

    # --- new timeline
    order = sorted(cells, key=lambda k: cells[k][0])
    n = len(order)
    gap = min(GAP_MS_MAX, RELEASE_MAX_MS / n)
    start = D + PAUSE_MS
    end = start + (n - 1) * gap + FLY_MS
    D2 = int(round(end + HOLD_MS))
    k = D / D2                       # old percentages are squeezed by this factor
    P = lambda ms: ms / D2 * 100     # ms -> new percent

    # --- cell positions
    pos = {}
    for rm in re.finditer(r'<rect class="c (c[0-9a-z]+)" x="([\d.]+)" y="([\d.]+)"', tail_svg):
        pos[rm.group(1)] = (float(rm.group(2)) + 6, float(rm.group(3)) + 6)

    rings = set(cells)
    style += "".join("@keyframes r%s{0%%{opacity:0}}" % c for c in cells)
    style += ".r{fill:none;stroke:var(--cs);stroke-width:1.6px;opacity:0;width:12px;height:12px;transform-box:fill-box;transform-origin:center;animation:none linear %dms infinite}" % D
    style += "".join(".r.r%s{animation-name:r%s}" % (c, c) for c in cells)

    def block(mm):
        name, body = mm.group(1), mm.group(2)
        if name in cells:
            eat, col = cells[name]
            e = eat * k
            i = order.index(name)
            cx, cy = pos[name]
            dx, dy = tail_x - cx, tail_y - cy
            t0 = start + i * gap                       # launch (ms)
            t1 = t0 + FLY_MS                           # touchdown (ms)
            spin = 360 if i % 2 == 0 else -360
            H = min(ARC_MAX, abs(dy) * 0.5 + 6)
            REST = "translate(0px,0px) rotate(%ddeg) scale(1)" % spin
            kf = ["%s%%{fill:var(--%s);transform:none}" % (pct(e), col),
                  "%s%%{fill:var(--ce)}" % pct(e + 0.02 * k),
                  "%s%%{fill:var(--ce);transform:none;animation-timing-function:step-end}" % pct(P(t0) - 0.03)]
            for j in range(WAYPOINTS + 1):             # tossed in an arc, spinning, accelerating into the landing
                u = j / WAYPOINTS
                sp = u ** 1.8
                tx = dx * (1 - sp)
                ty = dy * (1 - sp) - H * 4 * sp * (1 - sp)
                sc = 0.3 + 0.7 * sp ** 0.7
                kf.append("%s%%{fill:var(--%s);transform:translate(%spx,%spx) rotate(%sdeg) scale(%s);animation-timing-function:linear}" % (
                    pct(P(t0 + FLY_MS * u)), col, pct(tx), pct(ty), pct(spin * sp), pct(sc)))
            kf += ["%s%%{fill:#ffffff;transform:translate(0px,0px) rotate(%ddeg) scale(1.75)}" % (pct(P(t1 + 130)), spin),
                   "%s%%{fill:var(--%s);transform:translate(0px,0px) rotate(%ddeg) scale(.82)}" % (pct(P(t1 + 330)), col, spin),
                   "%s%%{fill:var(--%s);transform:translate(0px,0px) rotate(%ddeg) scale(1.12)}" % (pct(P(t1 + 480)), col, spin),
                   "%s%%{fill:var(--%s);transform:%s}100%%{fill:var(--%s);transform:%s}" % (pct(P(t1 + 620)), col, REST, col, REST)]
            return "@keyframes %s{%s}" % (name, "".join(kf))
        if name.startswith("r") and name[1:] in rings:
            cname = name[1:]
            i = order.index(cname)
            t1 = start + i * gap + FLY_MS
            return ("@keyframes %s{%s%%{opacity:0;transform:scale(1);animation-timing-function:step-end}"
                    "%s%%{opacity:.95;transform:scale(1);animation-timing-function:cubic-bezier(.1,.7,.3,1)}"
                    "%s%%{opacity:0;transform:scale(2.7)}100%%{opacity:0}}") % (
                    name, pct(P(t1) - 0.03), pct(P(t1)), pct(P(t1 + 520)))
        scaled = re.sub(r"([\d.]+)%(?=[,{])", lambda q: pct(float(q.group(1)) * k) + "%" if q.group(1) != "100" else "100%", body)
        return "@keyframes %s{%s}" % (name, scaled)

    style = re.sub(r"@keyframes ([a-z0-9]+)\{((?:[^{}]|\{[^{}]*\})*)\}", block, style)
    style = style.replace(f"{D}ms", f"{D2}ms")
    style = style.replace(".c{", ".c{transform-box:fill-box;transform-origin:center;", 1)

    # --- markup: an empty square stays behind, the real one is drawn on top later
    animated = []
    def rect(mm):
        name = mm.group(1)
        if name in cells:
            animated.append(mm.group(0))
            return mm.group(0).replace(f'class="c {name}"', 'class="c"')
        return mm.group(0)
    body = re.sub(r'<rect class="c (c[0-9a-z]+)"[^>]*/>', rect, tail_svg)
    marker = body.index('<rect class="u ')
    ring_rects = "".join('<rect class="r r%s" x="%s" y="%s" rx="2" ry="2"/>' % (c, re.search(r'x="([\d.]+)"', a).group(1), re.search(r'y="([\d.]+)"', a).group(1))
                         for a in animated for c in [re.search(r'class="c (c[0-9a-z]+)"', a).group(1)])
    body = body[:marker] + ring_rects + "".join(animated) + body[marker:]

    open(dst, "w", encoding="utf-8").write(head + "<style>" + style + "</style>" + body)
    print(f"{n} contributions will be released; loop {D/1000:.1f}s -> {D2/1000:.1f}s")

if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2])
    except Exception as exc:                      # never break the workflow: fall back to the plain snake
        print(f"warning: could not add the release ending ({exc}); using the plain snake instead")
        open(sys.argv[2], "w", encoding="utf-8").write(open(sys.argv[1], encoding="utf-8").read())
