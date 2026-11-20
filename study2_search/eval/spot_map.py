#!/usr/bin/env python3
"""
A map page for placing the block by hand at the search test spots: the table from above, the base, the set-down area,
the table's AprilTags and the 20 trial squares as landmarks, and an X at the spot to place. One self-contained HTML
file, opened in any browser on the laptop (no server, nothing sent anywhere).

    python study2_search/eval/spot_map.py --spots study2_search/eval/search_spots.json --world arm_data/world.json \
        [--runs <pi_data>/grasp_runs] --out study2_search/eval/spot_map.html

Next/Back (or the arrow keys) step through the spots in the file's order, which is the order search_eval.py runs them.
Rotate/flip turn the map to match where you stand (remembered in the browser). Typing the check's x, y (what the Pi
prints after it finds the block) draws where the block really is and how far off it is.
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "report", "scripts"))

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Search Spot Map</title>
<style>
:root{--bg:#f7f6f2;--ink:#1a1a19;--muted:#76756f;--grid:#e2e1db;--area:#dbe8f7;--tag:#9a9890;--sq:#3c7a3c;--x:#d4462a;--real:#1f5fbf;--card:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#161615;--ink:#ecebe6;--muted:#9b9a93;--grid:#2c2c2a;--area:#1d2c40;--tag:#6e6d67;--sq:#6fbf6f;--x:#ff7a5c;--real:#7fb0ff;--card:#20201e}}
:root[data-theme="dark"]{--bg:#161615;--ink:#ecebe6;--muted:#9b9a93;--grid:#2c2c2a;--area:#1d2c40;--tag:#6e6d67;--sq:#6fbf6f;--x:#ff7a5c;--real:#7fb0ff;--card:#20201e}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.4 system-ui,sans-serif}
main{max-width:980px;margin:0 auto;padding:16px}h1{font-size:20px;margin:0 0 4px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:10px 0}
button,input{font:inherit;padding:6px 12px;border:1px solid var(--muted);border-radius:6px;background:var(--card);color:var(--ink)}
button{cursor:pointer}input{width:9em}input[type=checkbox]{width:auto;padding:0}
.big{font-size:22px;font-weight:600}.muted{color:var(--muted)}
.card{background:var(--card);border-radius:10px;padding:12px 14px;margin:10px 0}
svg{width:100%;height:auto;background:var(--card);border-radius:10px;display:block}
.ok{color:var(--sq);font-weight:600}.bad{color:var(--x);font-weight:600}
</style></head><body><main>
<h1>Where to put the block</h1>
<div class="muted">Rough is fine: the arm checks it and tells you if it's off.</div>
<div class="card" id="live" hidden></div>
<div class="bar"><button id="prev">&larr; Back</button><span class="big" id="name"></span><button id="next">Next &rarr;</button>
<span class="muted" id="count"></span></div>
<div class="card"><div class="big" id="where"></div><div id="near"></div></div>
<div class="bar"><button id="rot">Rotate 90&deg;</button><button id="flip">Flip</button>
<label><input type="checkbox" id="lab" checked> tag numbers</label>
<label><input type="checkbox" id="small"> small 15 mm tags</label></div>
<svg id="map" viewBox="0 0 800 800" role="img" aria-label="Top-down map of the table"></svg>
<div class="card">The check says the block is at
<input id="rx" placeholder="x mm"> <input id="ry" placeholder="y mm"> <button id="show">Show</button>
<span id="off"></span></div>
<div class="muted">Grey squares: the table's AprilTags. Green dots: the trial squares S01&ndash;S20. Blue band: where
the block may go. Red X: this spot.</div>
</main><script>
const D = __DATA__;
const svg = document.getElementById("map"), NS = "http://www.w3.org/2000/svg";
let k = 0, real = null, view = {rot: 0, flip: false};
try { k = Math.min(+localStorage.getItem("spot_k") || 0, D.spots.length - 1); Object.assign(view, JSON.parse(localStorage.getItem("spot_view") || "{}")); } catch (e) {}
const B = D.base, S = 800 / (2 * D.half);
function tr(x, y) {                               // table mm -> svg px, centred on the area's middle
  let u = x - D.cx, v = y - D.cy;
  for (let i = 0; i < view.rot; i++) [u, v] = [-v, u];
  if (view.flip) u = -u;
  return [400 + u * S, 400 - v * S];
}
function el(n, a, txt) { const e = document.createElementNS(NS, n); for (const q in a) e.setAttribute(q, a[q]); if (txt != null) e.textContent = txt; svg.appendChild(e); return e; }
function polar(r, b) { const t = b * Math.PI / 180; return [B[0] + r * Math.cos(t), B[1] + r * Math.sin(t)]; }
function dist(a, b) { return Math.hypot(a[0] - b[0], a[1] - b[1]); }
function dirWord(from, to) {                      // which way from a landmark, in the arm's own terms
  const r0 = dist(from, B), r1 = dist(to, B);
  const b0 = Math.atan2(from[1] - B[1], from[0] - B[0]), b1 = Math.atan2(to[1] - B[1], to[0] - B[0]);
  const dr = r1 - r0, ds = (b1 - b0) * r0, w = [];
  if (Math.abs(dr) > 10) w.push(Math.round(Math.abs(dr)) + " mm " + (dr > 0 ? "farther from" : "closer to") + " the base");
  if (Math.abs(ds) > 10) w.push(Math.round(Math.abs(ds)) + " mm " + (ds > 0 ? "counter-clockwise" : "clockwise") + " (seen from above)");
  return w.length ? w.join(", ") : "right on it";
}
function draw() {
  svg.innerHTML = "";
  const s = D.spots[k], p = [s.x, s.y];
  for (let g = -1000; g <= 1000; g += 100) {      // 10 cm grid
    const a = tr(g, -1000), b = tr(g, 1000), c = tr(-1000, g), d = tr(1000, g);
    el("line", {x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: "var(--grid)"});
    el("line", {x1: c[0], y1: c[1], x2: d[0], y2: d[1], stroke: "var(--grid)"});
  }
  let pts = [];                                    // the set-down area
  for (let b = D.bear[0]; b <= D.bear[1]; b += 1) pts.push(tr(...polar(D.r[1], b)));
  for (let b = D.bear[1]; b >= D.bear[0]; b -= 1) pts.push(tr(...polar(D.r[0], b)));
  el("polygon", {points: pts.map(q => q.join(",")).join(" "), fill: "var(--area)"});
  const lab = document.getElementById("lab").checked;
  const small = document.getElementById("small").checked;
  for (const t of D.tags) {
    if (t.size < 25 && !small) continue;
    const c = tr(t.x, t.y), h = t.size * S / 2;
    el("rect", {x: c[0] - h, y: c[1] - h, width: 2 * h, height: 2 * h, fill: "var(--tag)", rx: 1});
    if (lab && t.size >= 25) el("text", {x: c[0], y: c[1] - h - 2, "text-anchor": "middle", "font-size": 10, fill: "var(--muted)"}, t.id);
  }
  for (const q of D.squares) {
    const c = tr(q.x, q.y);
    el("circle", {cx: c[0], cy: c[1], r: 5, fill: "var(--sq)"});
    el("text", {x: c[0] + 7, y: c[1] + 4, "font-size": 11, fill: "var(--sq)"}, q.name);
  }
  const bc = tr(B[0], B[1]);                       // the base, and a line along bearing 0
  el("circle", {cx: bc[0], cy: bc[1], r: 60 * S, fill: "none", stroke: "var(--ink)", "stroke-width": 2});
  el("text", {x: bc[0], y: bc[1] + 4, "text-anchor": "middle", "font-size": 12, fill: "var(--ink)"}, "base");
  const z = tr(...polar(D.r[1] + 40, 0));
  el("line", {x1: bc[0], y1: bc[1], x2: z[0], y2: z[1], stroke: "var(--muted)", "stroke-dasharray": "4 4"});
  el("text", {x: z[0], y: z[1], "font-size": 11, fill: "var(--muted)"}, "0°");
  const c = tr(s.x, s.y), r = 22;
  el("circle", {cx: c[0], cy: c[1], r: 39.7 * S / 2 + 6, fill: "none", stroke: "var(--x)", "stroke-width": 2});
  el("line", {x1: c[0] - r, y1: c[1] - r, x2: c[0] + r, y2: c[1] + r, stroke: "var(--x)", "stroke-width": 4});
  el("line", {x1: c[0] - r, y1: c[1] + r, x2: c[0] + r, y2: c[1] - r, stroke: "var(--x)", "stroke-width": 4});
  const off = document.getElementById("off");
  off.textContent = "";
  if (real) {
    const q = tr(real[0], real[1]);
    el("line", {x1: c[0], y1: c[1], x2: q[0], y2: q[1], stroke: "var(--real)", "stroke-width": 2});
    el("rect", {x: q[0] - 39.7 * S / 2, y: q[1] - 39.7 * S / 2, width: 39.7 * S, height: 39.7 * S, fill: "none", stroke: "var(--real)", "stroke-width": 3});
    const d = dist(real, p);
    off.innerHTML = d <= D.tol ? `<span class="ok">good: ${d.toFixed(0)} mm off</span>`
      : `<span class="bad">${d.toFixed(0)} mm off: move it ${dirWord(real, p)}</span>`;
  }
  document.getElementById("name").textContent = s.spot;
  document.getElementById("count").textContent = `${k + 1} of ${D.spots.length}`;
  document.getElementById("where").textContent = `${Math.round(s.r_mm)} mm out from the base, ${s.bearing_deg >= 0 ? "+" : ""}${Math.round(s.bearing_deg)}°`;
  const marks = D.tags.filter(t => t.size >= 25).map(t => ({n: "tag " + t.id, x: t.x, y: t.y}))
    .concat(D.squares.map(q => ({n: q.name, x: q.x, y: q.y})))
    .map(m => Object.assign(m, {d: dist([m.x, m.y], p)})).sort((a, b) => a.d - b.d).slice(0, 3);
  document.getElementById("near").innerHTML = marks.map(m => `From <b>${m.n}</b>: ${dirWord([m.x, m.y], p)}`).join("<br>");
  try { localStorage.setItem("spot_k", k); localStorage.setItem("spot_view", JSON.stringify(view)); } catch (e) {}
}
function go(d) { k = (k + d + D.spots.length) % D.spots.length; real = null; ["rx", "ry"].forEach(i => document.getElementById(i).value = ""); draw(); }
document.getElementById("prev").onclick = () => go(-1);
document.getElementById("next").onclick = () => go(1);
document.getElementById("rot").onclick = () => { view.rot = (view.rot + 1) % 4; draw(); };
document.getElementById("flip").onclick = () => { view.flip = !view.flip; draw(); };
document.getElementById("lab").onchange = draw;
document.getElementById("small").onchange = draw;
document.getElementById("show").onclick = () => {
  const x = parseFloat(document.getElementById("rx").value), y = parseFloat(document.getElementById("ry").value);
  real = isFinite(x) && isFinite(y) ? [x, y] : null; draw();
};
let liveSeen = "";
async function poll() {                          // served by search_eval --hand --map: follow the Pi live
  try {
    const r = await fetch("live.json", {cache: "no-store"});
    if (!r.ok) return;
    const L = await r.json(), key = JSON.stringify(L);
    if (key === liveSeen) return;
    liveSeen = key;
    const i = D.spots.findIndex(s => s.spot === L.spot);
    if (i >= 0 && i !== k) { k = i; real = null; }
    real = L.xyz ? [L.xyz[0], L.xyz[1]] : null;
    const box = document.getElementById("live");
    box.hidden = false;
    box.innerHTML = `<b>Live from the Pi:</b> ${L.status}` + (L.xyz ? ` &middot; the check sees the block at x ${L.xyz[0].toFixed(0)}, y ${L.xyz[1].toFixed(0)} (blue square)` : "");
    draw();
  } catch (e) {}
}
if (location.protocol.startsWith("http")) { poll(); setInterval(poll, 1500); }
document.addEventListener("keydown", e => { if (e.target.tagName === "INPUT") return; if (e.key === "ArrowRight") go(1); if (e.key === "ArrowLeft") go(-1); });
draw();
</script></body></html>
"""


def squares_from_runs(runs):
    """The 20 trial squares, where the tagged baseline saw the block on each (as report/scripts/blind_map.py does)."""
    from make_figures import pick_log
    log = pick_log(os.path.join(HERE, "..", "..", "study1_find_block", "trials", "pick_log.md"))
    out = []
    for s, (run, _) in sorted(log["tagged"].items()):
        f = os.path.join(runs, run + ".json")
        if os.path.exists(f):
            blk = json.load(open(f)).get("block") or {}
            if blk.get("xyz"):
                out.append({"name": s, "x": round(blk["xyz"][0], 1), "y": round(blk["xyz"][1], 1)})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spots", required=True)
    ap.add_argument("--world", required=True)
    ap.add_argument("--runs", default=None, help="grasp_runs folder: mark the 20 trial squares")
    ap.add_argument("--tol-mm", type=float, default=30.0, help="what counts as close enough (search_eval's --match-mm)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    w = json.load(open(a.world))
    spots = json.load(open(a.spots))["spots"]
    base = w["base"]["axis_xy_mm"]
    tags = [{"id": k, "x": round(v["t_mm"][0], 1), "y": round(v["t_mm"][1], 1), "size": v["size_mm"]}
            for k, v in w["tags"].items() if v.get("on") == "W"]
    squares = squares_from_runs(a.runs) if a.runs else []
    r, bear = (230.0, 350.0), (-45.0, 50.0)          # the set-down area relocate accepts (PRACTICE_R / _BEARING)
    xs = [base[0] + rr * math.cos(math.radians(b)) for rr in r for b in range(-45, 51, 5)] + [base[0]]
    ys = [base[1] + rr * math.sin(math.radians(b)) for rr in r for b in range(-45, 51, 5)] + [base[1]]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    half = max(max(xs) - min(xs), max(ys) - min(ys)) / 2 + 90
    data = {"spots": spots, "base": base, "tags": tags, "squares": squares, "r": r, "bear": bear,
            "cx": cx, "cy": cy, "half": half, "tol": a.tol_mm}
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", json.dumps(data)))
    print(f"wrote {a.out}: {len(spots)} spots, {len(tags)} table tags, {len(squares)} trial squares")


if __name__ == "__main__":
    main()
