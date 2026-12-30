#!/usr/bin/env python3
"""Draws the charts of README.md, in a light and a dark version, from results.csv.

charts.py: only draws. charts.py new: first puts what warm.py and speed.py measured (build/speed/*.json) into results.csv.
"""
import csv, json, math, os, sys
here = os.path.dirname(os.path.abspath(__file__)); measured = here + "/../../build/speed/"

if sys.argv[1:] == ["new"]:
    with open(here + "/results.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["set", "program", "engine", "ms", "mb"])
        for name, file in [("compilers", "warm-compilers"), ("interpreters", "warm-interpreters"), ("loading", "loading")]:
            for r in json.load(open(measured + file + ".json")): w.writerow([name, r["program"], r["engine"], f"{r['ms']:.1f}", f"{r['mb']:.1f}"])
rows = list(csv.DictReader(open(here + "/results.csv")))

THEMES = {
    "light": dict(bg="#ffffff", ink="#1f2328", muted="#59636e", line="#d8dee4", ours="#257de0", other="#878787"),
    "dark": dict(bg="#0d1117", ink="#f0f6fc", muted="#9198a1", line="#30363d", ours="#4a9af5", other="#878787"),
}
WIDTH, LEFT, RIGHT, TOP, ROW = 760, 150, 590, 88, 30
PROGRAMS = {"calls": "Recursive calls", "sieve": "Prime sieve", "matrix": "Matrix product", "sha256": "SHA-256", "sqlite": "SQLite",
    "an empty module": "Empty, 50 bytes", "the module of the four above, 23 KB": "4 programs, 23 KB"}

def mark(shape, x, y, c):
    if shape == "ours": return f'<circle cx="{x:.1f}" cy="{y}" r="7" fill="{c["ours"]}" stroke="{c["bg"]}" stroke-width="1.5"/>'
    if shape == "ours, open": return f'<circle cx="{x:.1f}" cy="{y}" r="8.5" fill="{c["bg"]}" stroke="{c["ours"]}" stroke-width="2"/>'
    if shape == "square": return f'<rect x="{x - 5:.1f}" y="{y - 5}" width="10" height="10" fill="{c["other"]}" stroke="{c["bg"]}" stroke-width="1.5"/>'
    return f'<path d="M{x:.1f} {y - 7}l7 7l-7 7l-7 -7z" fill="{c["bg"]}" stroke="{c["other"]}" stroke-width="2"/>'

def chart(name, which, value, title, base, shapes):
    """A row for each program: each engine's time or memory as a multiple of `base`'s, on a log scale. The numbers are blood-wasm's."""
    unit = "ms" if value == "ms" else "MB"
    of = {}
    for r in rows:
        if r["set"] == which: of.setdefault(r["program"], {})[r["engine"]] = float(r[value])
    ratios = {p: {e: v[e] / v[base] for e in shapes if e in v} for p, v in of.items()}
    every = [x for r in ratios.values() for x in r.values()]
    low, high = min(every + [0.9]) / 1.12, max(every + [1.1]) * 1.12
    ticks = [t for t in (0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50) if low <= t <= high]
    x = lambda v: LEFT + (RIGHT - LEFT) * math.log(v / low) / math.log(high / low)
    height = TOP + ROW * len(of) + 10
    for theme, c in THEMES.items():
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" role="img" aria-label="{title}"'
               ' font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" font-size="13">',
               f'<rect width="{WIDTH}" height="{height}" fill="{c["bg"]}"/>',
               f'<text x="12" y="24" font-size="15" font-weight="600" fill="{c["ink"]}">{title}</text>']
        at = 12
        for engine, shape in shapes.items():
            out += [mark(shape, at + 7, 44, c), f'<text x="{at + 20}" y="48.5" fill="{c["muted"]}">{engine}</text>']
            at += 20 + 6.1 * len(engine) + 16
        out += [f'<path d="M{at + 5:.1f} 37v14" stroke="{c["muted"]}" stroke-width="2" stroke-dasharray="4 3"/>',
                f'<text x="{at + 14:.1f}" y="48.5" fill="{c["muted"]}">{base}</text>']
        for t in ticks: out.append(f'<text x="{x(t):.1f}" y="{TOP - 9}" text-anchor="middle" font-size="12" fill="{c["muted"]}">{t}x</text>')
        ours = next(iter(shapes))
        out.append(f'<text x="{WIDTH - 12}" y="{TOP - 9}" text-anchor="end" font-size="12" fill="{c["muted"]}">{ours}</text>')
        for i, (p, r) in enumerate(ratios.items()):
            y = TOP + ROW * i; mid = y + ROW // 2
            tip = ", ".join(f"{e} {v:g} {unit}" for e, v in of[p].items())
            out += [f'<g><title>{PROGRAMS.get(p, p)}: {tip}</title>', f'<path d="M12 {y}H{WIDTH - 12}" stroke="{c["line"]}"/>',
                    f'<text x="12" y="{mid + 4.5}" font-weight="600" fill="{c["ink"]}">{PROGRAMS.get(p, p)}</text>']
            if i == 0: line = len(out)
            out += [mark(shapes[e], x(v), mid, c) for e, v in reversed(r.items())]
            out.append(f'<text x="{WIDTH - 12}" y="{mid + 4.5}" text-anchor="end" fill="{c["ink"]}">{of[p][ours]:.{0 if of[p][ours] >= 100 else 1}f} {unit}, {r[ours]:.2f}x</text></g>')
        # Under the marks: the engine that the others are compared with.
        out.insert(line - 3, f'<path d="M{x(1):.1f} {TOP}V{height - 10}" stroke="{c["muted"]}" stroke-width="2" stroke-dasharray="5 4"/>')
        out.append("</svg>")
        open(f"{here}/{name}-{theme}.svg", "w").write("\n".join(out) + "\n")
    print(name, {p: {e: round(v, 2) for e, v in r.items()} for p, r in ratios.items()})

compilers = {"blood-wasm": "ours", "wazero": "square", "native C": "diamond"}
interpreters = {"blood-wasm": "ours", "wasmtime, Pulley": "square", "wazero": "diamond"}
chart("compilers-time", "compilers", "ms", "Compilers: processor time compared with wasmtime (less is better)", "wasmtime", compilers)
chart("compilers-memory", "compilers", "mb", "Compilers: memory compared with wasmtime (less is better)", "wasmtime", compilers)
chart("interpreters-time", "interpreters", "ms", "Interpreters: processor time compared with wasm3 (less is better)", "wasm3", interpreters)
chart("interpreters-memory", "interpreters", "mb", "Interpreters: memory compared with wasm3 (less is better)", "wasm3", interpreters)
loading = {"blood-wasm, compiler": "ours", "blood-wasm, interpreter": "ours, open", "wazero, compiler": "square", "wazero, interpreter": "diamond"}
chart("loading-time", "loading", "ms", "Loading a module: processor time compared with wasmtime (less is better)", "wasmtime", loading)
chart("loading-memory", "loading", "mb", "Loading a module: most memory compared with wasmtime (less is better)", "wasmtime", loading)
