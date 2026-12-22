#!/usr/bin/env python3
"""Generates an animated contribution-snake SVG.

The snake sweeps across the contribution grid and eats every contribution.
When it has eaten them all, it releases them from its tail and they fly
back to their original squares. Then the loop restarts.

Usage:  GITHUB_TOKEN=... GITHUB_USER=name python3 snake.py out.svg
        python3 snake.py out.svg --demo      (fake data, for testing)
"""
import json, os, random, sys, urllib.request

# ---------- look & feel ----------
LEVELS = ["#4b3a91", "#7c5cd6", "#a78bfa", "#e9d5ff"]   # contribution colours, low -> high
EMPTY, BORDER = "#2a2150", "#3b2f6b"                      # empty squares
SNAKE_HEAD, SNAKE_TAIL = "#f9a8d4", "#8b5cf6"
CELL, PITCH = 12, 15
SNAKE_LEN = 7
STEP = 0.045          # seconds per square while eating
MX, MY = 22, 28       # margins

def fetch_grid(login, token):
    query = """query($login:String!){user(login:$login){contributionsCollection{
      contributionCalendar{weeks{contributionDays{contributionCount weekday}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "snake-generator"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data:
        raise SystemExit(f"GitHub API error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    grid = {}
    for c, w in enumerate(weeks):
        for d in w["contributionDays"]:
            grid[(c, d["weekday"])] = d["contributionCount"]
    return len(weeks), grid

def demo_grid():
    random.seed(4)
    W, grid = 53, {}
    for c in range(W):
        for r in range(7):
            if c == W - 1 and r > 3:
                continue
            grid[(c, r)] = random.choice([0, 0, 0, 0, 0, 1, 2, 4]) if c > 20 else 0
    return W, grid

def f(x, n=5):
    return f"{x:.{n}f}".rstrip("0").rstrip(".")

def build(W, grid):
    L, ROWS = SNAKE_LEN, 7
    px = lambda c: MX + c * PITCH + CELL / 2
    py = lambda r: MY + r * PITCH + CELL / 2
    width, height = MX * 2 + W * PITCH - (PITCH - CELL), MY * 2 + ROWS * PITCH - (PITCH - CELL)

    # route: lead-in squares to the left of the grid, then a zig-zag over every column
    route = [(-(L - k), 0) for k in range(L)]
    order = {}
    for c in range(W):
        rows = range(ROWS) if c % 2 == 0 else range(ROWS - 1, -1, -1)
        for r in rows:
            order[(c, r)] = len(route)
            route.append((c, r))
    M = len(route)
    h0 = L - 1
    steps = M - 1 - h0
    t_eat = steps * STEP

    eaten = sorted([(order[k], k, v) for k, v in grid.items() if v > 0])
    n = len(eaten)
    gap = min(0.07, 4.0 / n) if n else 0
    fly = 0.9
    t_poop0 = t_eat + 0.9
    t_poop_end = t_poop0 + (max(n - 1, 0)) * gap + fly
    fade_start = t_poop_end + 1.0
    C = fade_start + 0.6 + 0.8

    tail_c, tail_r = route[M - L]
    tx, ty = px(tail_c), py(tail_r)
    maxc = max([v for v in grid.values()] + [1])
    def color(v):
        q = v / maxc
        return LEVELS[0 if q <= .25 else 1 if q <= .5 else 2 if q <= .75 else 3]

    out = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
               f'aria-label="A snake eats my GitHub contributions, then releases them back">')
    out.append("<title>Contribution snake</title>")
    d = "M" + " L".join(f"{f(px(c),1)} {f(py(r),1)}" for c, r in route)
    out.append(f'<defs><path id="route" d="{d}"/></defs>')

    for (c, r) in sorted(grid):
        out.append(f'<rect x="{f(px(c)-CELL/2,1)}" y="{f(py(r)-CELL/2,1)}" width="{CELL}" height="{CELL}" '
                   f'rx="2.5" fill="{EMPTY}" stroke="{BORDER}" stroke-width="1"/>')

    T = lambda secs: f(secs / C)
    for idx, (_, (c, r), v) in enumerate(eaten):
        te = (order[(c, r)] - h0) * STEP
        tp = t_poop0 + idx * gap
        cx, cy = px(c), py(r)
        dx, dy = tx - cx, ty - cy
        kt = ";".join(T(x) for x in [0, te, te + .12, tp - .02, tp, tp + fly, C])
        sp = ";".join(["0 0 1 1"] * 4 + ["0.15 0.8 0.3 1", "0 0 1 1"])
        tr = ";".join(["0,0", "0,0", "0,0", f"{f(dx,1)},{f(dy,1)}", f"{f(dx,1)},{f(dy,1)}", "0,0", "0,0"])
        op = ";".join(["1", "1", "0", "0", "1", "1", "1"])
        sc = ";".join(["1", "1", "1", "0.3", "0.3", "1", "1"])
        common = f'dur="{f(C,2)}s" repeatCount="indefinite" calcMode="spline" keyTimes="{kt}" keySplines="{sp}"'
        out.append(
            f'<g transform="translate({f(cx,1)},{f(cy,1)})"><g>'
            f'<animateTransform attributeName="transform" type="translate" values="{tr}" {common}/>'
            f'<g><animate attributeName="opacity" values="{op}" {common}/>'
            f'<animateTransform attributeName="transform" type="scale" values="{sc}" {common}/>'
            f'<rect x="{-CELL/2}" y="{-CELL/2}" width="{CELL}" height="{CELL}" rx="2.5" fill="{color(v)}"/>'
            f'</g></g></g>')

    # snake (tail first so the head is drawn on top)
    out.append('<g>')
    fk = f"0;{T(0.3)};{T(fade_start)};{T(fade_start+0.6)};1"
    out.append(f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="{fk}" dur="{f(C,2)}s" repeatCount="indefinite"/>')
    for i in range(L - 1, -1, -1):
        t = i / max(L - 1, 1)
        size = 13 - 4 * t
        a, b = (h0 - i) / (M - 1), (M - 1 - i) / (M - 1)
        # blend head->tail colour
        h = [int(SNAKE_HEAD[k:k+2], 16) for k in (1, 3, 5)]
        tl = [int(SNAKE_TAIL[k:k+2], 16) for k in (1, 3, 5)]
        col = "#%02x%02x%02x" % tuple(int(h[k] + (tl[k] - h[k]) * t) for k in range(3))
        out.append(
            f'<rect x="{f(-size/2,1)}" y="{f(-size/2,1)}" width="{f(size,1)}" height="{f(size,1)}" rx="4" fill="{col}">'
            f'<animateMotion dur="{f(C,2)}s" repeatCount="indefinite" calcMode="linear" '
            f'keyPoints="{f(a,6)};{f(b,6)};{f(b,6)}" keyTimes="0;{T(t_eat)};1">'
            f'<mpath href="#route" xlink:href="#route"/></animateMotion></rect>')
    out.append('</g></svg>')
    return "\n".join(out), dict(C=C, t_eat=t_eat, t_poop0=t_poop0, t_poop_end=t_poop_end, fade_start=fade_start, n=n)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_path = args[0] if args else "github-snake.svg"
    if "--demo" in sys.argv:
        W, grid = demo_grid()
    else:
        W, grid = fetch_grid(os.environ["GITHUB_USER"], os.environ["GITHUB_TOKEN"])
    svg, info = build(W, grid)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    open(out_path, "w", encoding="utf-8").write(svg)
    print(f"wrote {out_path}: {info['n']} contribution days, {len(svg)//1024} KB, cycle {info['C']:.1f}s")

if __name__ == "__main__":
    main()
