// Measuring in the 3D view, used by the app (page.js) and by the example pages of the website (docs/examples/page.js).
//
// The view only has a triangle mesh, but the mesher puts every corner point exactly on the real surface and keeps the points of each
// face of the CAD model apart. So the faces and edges of the model can be recovered: a hole gets its diameter from a circle through the
// corner points, not from the flat triangles between them. Where that is not possible (free-form surfaces) the value is marked with ≈.

const CORNER = Math.cos(28 * Math.PI / 180);   // the mesher turns by at most 0.45 rad (26°) per piece of a curve
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const along = (p, d, t) => [p[0] + d[0] * t, p[1] + d[1] * t, p[2] + d[2] * t], size = a => Math.hypot(a[0], a[1], a[2]);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = a => { const l = size(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const mean = ps => ps.reduce((s, p) => along(s, p, 1 / ps.length), [0, 0, 0]);
const across = d => { const u = unit(cross(d, Math.abs(d[0]) < .7 ? [1, 0, 0] : [0, 1, 0])); return [u, cross(d, u)]; };

function solve(m) {   // Gauss with pivoting, last column is the right side; null if there is no clear solution
  const n = m.length;
  for (let i = 0; i < n; i++) {
    let k = i;
    for (let j = i + 1; j < n; j++) if (Math.abs(m[j][i]) > Math.abs(m[k][i])) k = j;
    if (Math.abs(m[k][i]) < 1e-12) return null;
    [m[i], m[k]] = [m[k], m[i]];
    for (let j = 0; j < n; j++) if (j !== i) { const f = m[j][i] / m[i][i]; for (let c = i; c <= n; c++) m[j][c] -= f * m[i][c]; }
  }
  return m.map((z, i) => z[n] / z[i]);
}
function leastSquares(rows, n) {   // rows: n coefficients and the right side
  const m = Array.from({ length: n }, () => new Array(n + 1).fill(0));
  for (const z of rows) for (let i = 0; i < n; i++) for (let j = 0; j <= n; j++) m[i][j] += z[i] * z[j];
  return solve(m);
}

// Circle around axis n through points that lie (nearly) in one plane
function circleIn(points, n) {
  const m = mean(points), [u, v] = across(n), scale = Math.max(...points.map(p => size(sub(p, m)))) || 1;
  const x = leastSquares(points.map(p => { const q = sub(p, m), a = dot(q, u) / scale, b = dot(q, v) / scale; return [a, b, 1, a * a + b * b]; }), 3);
  if (!x) return null;
  const c = along(along(m, u, x[0] / 2 * scale), v, x[1] / 2 * scale);
  return { c, n, r: Math.sqrt(x[2] + (x[0] ** 2 + x[1] ** 2) / 4) * scale };
}

export function fitLine(ps, eps) {
  const a = ps[0], b = ps.at(-1), d = unit(sub(b, a));
  return size(sub(b, a)) > eps && ps.every(p => size(cross(sub(p, a), d)) < eps) ? { kind: "line", a, b, d, length: size(sub(b, a)) } : null;
}
export function fitCircle(ps, closed, eps) {
  if (ps.length < 4) return null;   // three points always lie on some circle and prove nothing
  const k = ps.length, n = cross(sub(ps[Math.floor(k / 3)], ps[0]), sub(ps[Math.floor(2 * k / 3)], ps[0]));
  const x = size(n) > 0 && circleIn(ps, unit(n));
  if (!x || !ps.every(p => { const q = sub(p, x.c), h = dot(q, x.n); return Math.abs(h) < eps && Math.abs(size(along(q, x.n, -h)) - x.r) < eps; })) return null;
  return { kind: "circle", ...x, full: closed };
}
export function fitPlane(ps, n, eps) {
  const c = mean(ps);
  return ps.every(p => Math.abs(dot(sub(p, c), n)) < eps) ? { kind: "plane", c, n } : null;
}
export function fitCylinder(ps, normals, eps) {   // normals: of the triangles, as long as the triangle is large
  const first = normals.reduce((a, b) => size(b) > size(a) ? b : a);
  let d = [0, 0, 0];
  for (const n of normals) { const x = cross(first, n); d = along(d, x, dot(d, x) < 0 ? -1 : 1); }
  if (size(d) < 1e-9 * dot(first, first)) return null;
  d = unit(d);
  const some = ps.filter((_, i) => i % Math.ceil(ps.length / 400) === 0);
  let x = circleIn(some, d);
  if (!x) return null;
  let { c, r } = x;
  const reach = Math.max(...some.map(p => Math.abs(dot(sub(p, c), d)))) || 1;
  for (let i = 0; i < 12; i++) {
    const [u, v] = across(d);
    const step = leastSquares(some.map(p => {
      const q = sub(p, c), h = dot(q, d), w = along(q, d, -h), l = size(w) || 1, a = dot(w, u) / l, b = dot(w, v) / l;
      return [a, b, a * h / reach, b * h / reach, 1, l - r];
    }), 5);
    if (!step) return null;
    c = along(along(c, u, step[0]), v, step[1]); d = unit(along(along(d, u, step[2] / reach), v, step[3] / reach)); r += step[4];
    if (Math.max(...step.map(Math.abs)) < 1e-7) break;
  }
  const [u, v] = across(d), turn = [];
  for (const p of ps) {
    const q = sub(p, c), w = along(q, d, -dot(q, d));
    if (!(Math.abs(size(w) - r) < eps)) return null;
    turn.push(Math.atan2(dot(w, v), dot(w, u)));
  }
  turn.sort((a, b) => a - b);
  const gaps = turn.map((w, i) => (i ? w - turn[i - 1] : w + 2 * Math.PI - turn.at(-1)));
  if (gaps.filter(w => w * r > 2 * eps).length < 4) return null;
  return { kind: "cylinder", c, d, r, full: Math.max(...gaps) < .6 };
}

// Faces and edges of one body from its mesh. res: step of the coordinates if they were rounded
export function analyse(xyz, index, res = 0) {
  const n = xyz.length / 3, count = index.length / 3, eps = Math.max(.003, 1.5 * res), at = i => [xyz[3 * i], xyz[3 * i + 1], xyz[3 * i + 2]];
  const root = Uint32Array.from({ length: n }, (_, i) => i), top = i => { while (root[i] !== i) i = root[i] = root[root[i]]; return i; };
  const keys = new Float64Array(3 * count);
  for (let t = 0; t < count; t++) for (let k = 0; k < 3; k++) {
    const a = index[3 * t + k], b = index[3 * t + (k + 1) % 3];
    root[top(a)] = top(b); keys[3 * t + k] = Math.min(a, b) * n + Math.max(a, b);
  }
  // Edges of a face: sides that only one triangle has. The same place in two faces gets one number
  keys.sort();
  const places = new Map(), spots = [], cell = Math.max(.001, res / 2), near = cell / 50, number = new Map();
  const weld = i => {
    if (number.has(i)) return number.get(i);
    const p = at(i), [xs, ys, zs] = p.map(x => [...new Set([Math.floor((x - near) / cell), Math.floor((x + near) / cell)])]);
    const names = xs.flatMap(x => ys.flatMap(y => zs.map(z => `${x},${y},${z}`)));
    const id = names.map(k => places.get(k)).find(x => x !== undefined) ?? spots.push(p) - 1;
    for (const k of names) if (!places.has(k)) places.set(k, id);
    number.set(i, id);
    return id;
  };
  const sides = new Map();
  for (let i = 0; i < keys.length; i++) {
    if (keys[i] === keys[i + 1]) { while (keys[i] === keys[i + 1]) i++; continue; }
    const a = Math.floor(keys[i] / n), b = keys[i] - a * n, x = weld(a), y = weld(b);
    if (x === y) continue;
    const k = x < y ? `${x} ${y}` : `${y} ${x}`;
    if (!sides.has(k)) sides.set(k, { a: x, b: y, faces: [] });
    sides.get(k).faces.push(top(a));
  }
  // Sides between the same two faces form one edge. Where a face meets itself is only its seam
  const groups = new Map();
  for (const s of sides.values()) {
    if (s.faces.length > 1 && s.faces.every(f => f === s.faces[0])) continue;
    const k = s.faces.sort((a, b) => a - b).join();
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(s);
  }
  const edges = [];
  for (const g of groups.values()) {
    const meets = new Map();
    for (const s of g) for (const p of [s.a, s.b]) (meets.get(p) ?? meets.set(p, []).get(p)).push(s);
    const bend = p => {   // end of an edge: nothing follows, a fork or a corner
      const m = meets.get(p);
      if (m.length !== 2) return true;
      const [u, v] = m.map(s => unit(sub(spots[s.a === p ? s.b : s.a], spots[p])));
      return -dot(u, v) < CORNER;
    };
    const ends = new Map([...meets.keys()].map(p => [p, bend(p)])), used = new Set();
    const walk = (s, from) => {
      const row = [from];
      for (let p = from; s && !used.has(s);) {
        used.add(s); p = s.a === p ? s.b : s.a; row.push(p);
        if (ends.get(p)) break;
        s = meets.get(p).find(x => !used.has(x));
      }
      edges.push({ row: row.map(p => spots[p]), closed: row.length > 3 && row[0] === row.at(-1) && !ends.get(row[0]) });
    };
    for (const [p, end] of ends) if (end) for (const s of meets.get(p)) if (!used.has(s)) walk(s, p);
    for (const s of g) if (!used.has(s)) walk(s, s.a);
  }
  const shape = e => e.shape ??= (!e.closed && fitLine(e.row, eps)) || fitCircle(e.closed ? e.row.slice(1) : e.row, e.closed, eps) || { kind: "curve" };
  const faces = new Map();
  const face = triangle => {   // the whole face this triangle belongs to
    const id = top(index[3 * triangle]);
    if (!faces.has(id)) {
      const corners = [], normals = [], points = new Map();
      for (let t = 0; t < count; t++) if (top(index[3 * t]) === id) {
        const [a, b, c] = [index[3 * t], index[3 * t + 1], index[3 * t + 2]];
        corners.push(a, b, c); normals.push(cross(sub(at(b), at(a)), sub(at(c), at(a))));
        for (const i of [a, b, c]) points.has(i) || points.set(i, at(i));
      }
      const ps = [...points.values()], sum = normals.reduce((s, x) => along(s, x, 1), [0, 0, 0]);
      const c = mean(ps), extent = Math.max(...ps.map(p => size(sub(p, c))));
      faces.set(id, { corners, extent, ...(size(sum) && fitPlane(ps, unit(sum), eps) || fitCylinder(ps, normals, eps) || { kind: "free" }) });
    }
    return faces.get(id);
  };
  const turned = (a, b) => Math.acos(Math.min(1, Math.max(-1, dot(unit(a), unit(b)))));
  const surfaceSag = triangle => {   // how far a flat triangle may be off its curved face: side length times turn to the neighbours
    const own = [0, 1, 2].map(k => index[3 * triangle + k]), normal = t => { const [a, b, c] = [0, 1, 2].map(k => at(index[3 * t + k])); return cross(sub(b, a), sub(c, a)); };
    let turn = 0;
    for (let t = 0; t < count; t++) if (own.includes(index[3 * t]) || own.includes(index[3 * t + 1]) || own.includes(index[3 * t + 2])) turn = Math.max(turn, turned(normal(triangle), normal(t)));
    return Math.max(...own.map((a, k) => size(sub(at(a), at(own[(k + 1) % 3]))))) * turn / 4;
  };
  const edgeSag = (e, i) => {   // the same for piece i of a curved edge
    const d = sub(e.row[i], e.row[i - 1]), others = [e.row[i - 2] && sub(e.row[i - 1], e.row[i - 2]), e.row[i + 1] && sub(e.row[i + 1], e.row[i])].filter(Boolean);
    return size(d) * Math.max(0, ...others.map(o => turned(d, o))) / 6;
  };
  const nearest = p => {   // the edge next to a point: [distance, edge, point on it, number of the piece]
    let best = [Infinity];
    for (const e of edges) for (let i = 1; i < e.row.length; i++) {
      const a = e.row[i - 1], d = sub(e.row[i], a), q = along(a, d, Math.min(1, Math.max(0, dot(sub(p, a), d) / dot(d, d)))), l = size(sub(p, q));
      if (l < best[0]) best = [l, e, q, i];
    }
    return best;
  };
  return { edges, shape, face, nearest, surfaceSag, edgeSag };
}

// Two things that were picked: distance or angle. from and to are the ends of the dimension line
export function between(one, two) {
  const role = { point: 0, curve: 0, free: 0, circle: 0, line: 1, cylinder: 1, plane: 2 };
  const back = role[one.kind] > role[two.kind], [a, b] = back ? [two, one] : [one, two], kinds = "ple"[role[a.kind]] + "ple"[role[b.kind]];
  const place = f => f.kind === "circle" ? f.c : f.kind === "cylinder" ? along(f.c, f.d, dot(sub(f.p, f.c), f.d)) : f.p;
  const p = place(a), q = place(b), slack = Math.max(.0009, a.blur ?? 0, b.blur ?? 0);   // 0.05°, more for short pieces of a rounded mesh
  const out = (from, to, rest) => ({ from: back ? to : from, to: back ? from : to, distance: size(sub(to, from)), ...rest });
  const onLine = (z, l) => along(l.kind === "line" ? l.a : l.c, l.d, dot(sub(z, l.kind === "line" ? l.a : l.c), l.d)), onPlane = (z, e) => along(z, e.n, -dot(sub(z, e.c), e.n));
  const angle = s => ({ from: back ? q : p, to: back ? p : q, angle: s * 180 / Math.PI });
  if (a.kind === "circle" && b.kind === "circle" && size(cross(a.n, b.n)) < Math.max(.003, slack)) {
    // Two holes: what counts is the distance of their axes, whether the front or the rear rim was hit
    const offset = dot(sub(q, p), a.n), to = along(q, a.n, -offset);
    if (size(sub(to, p)) > .01 + 2 * slack) return out(p, to, { steps: sub(to, p).map(Math.abs), axes: true, offset: Math.abs(offset) });
  }
  if (kinds === "pp") return out(p, q, { steps: sub(q, p).map(Math.abs) });
  if (kinds === "pl") return out(p, onLine(p, b), { square: true });
  if (kinds === "pe") return out(p, onPlane(p, b), { square: true });
  if (kinds === "ll") {
    const s = size(cross(a.d, b.d));
    return s < slack ? out(p, onLine(p, b), { square: true }) : angle(Math.atan2(s, Math.abs(dot(a.d, b.d))));
  }
  if (kinds === "le") {
    const s = Math.abs(dot(a.d, b.n));
    return s < slack ? out(p, onPlane(p, b), { square: true }) : angle(Math.asin(Math.min(1, s)));
  }
  const s = size(cross(a.n, b.n));
  return s < slack ? out(p, onPlane(p, b), { square: true }) : angle(Math.atan2(s, Math.abs(dot(a.n, b.n))));
}

const STYLE = `
.measure-button,.measure-box{position:absolute;z-index:15;font:500 15px/1.35 inherit;font-family:inherit;color:#17262a;background:#fffffff2;border:1px solid #8ea3a5;border-radius:6px}
.measure-button{top:10px;right:10px;min-height:40px;padding:0 14px;cursor:pointer}
.measure-button:hover{border-color:#0b5c63}.measure-button[aria-pressed=true]{background:#0b5c63;border-color:#0b5c63;color:#fff}
.measure-box{left:10px;bottom:10px;max-width:min(calc(100% - 20px),30rem);padding:8px 12px;display:flex;align-items:center;gap:6px 14px;font-weight:400;pointer-events:none}
.measure-box b{display:block;font-size:17px;font-weight:650;font-variant-numeric:tabular-nums}.measure-box small{display:block;font-size:13px;color:#51646a}
.measure-box button{flex:none;pointer-events:auto;min-height:36px;padding:0 10px;font:inherit;font-size:14px;color:inherit;background:#fff;border:1px solid #8ea3a5;border-radius:6px;cursor:pointer}
.measure-lines{position:absolute;inset:0;width:100%;height:100%;z-index:5;pointer-events:none;overflow:hidden}
.measure-lines *{fill:none;stroke-linecap:round;stroke-linejoin:round}.measure-lines .under{stroke:#fff;stroke-width:6;opacity:.85}
.measure-lines .edge{stroke:#c2410c;stroke-width:3.5}.measure-lines .span{stroke:#17262a;stroke-width:2}.measure-lines .span.angle{stroke-dasharray:3 6}
.measure-lines .dot{fill:#c2410c;stroke:#fff;stroke-width:2}.measure-lines .hover{opacity:.55}
.measure-lines text{fill:#17262a;stroke:#fff;stroke-width:5;paint-order:stroke;font:650 16px system-ui,sans-serif;text-anchor:middle}
@media(pointer:coarse){.measure-button,.measure-box button{min-height:44px}}
[data-measuring] canvas{cursor:crosshair!important}`;

// Button, picking and display. host: what the 3D view around it provides
//   box       element that holds the canvas             pieces()  [{ mesh, res }] that are visible; the mesh in assembled coordinates, res their rounding
//   draw()    renders the view and calls update()       clip      THREE.Plane that cuts the view open, or nothing
//   ready()   false while the view shows a stand-in      say       translation     toggled(on) after switching
export function measuring(THREE, { box, canvas, camera, draw, pieces, clip, ready = () => true, say, toggled = () => {} }) {
  const fill = (text, ...values) => say(text).replace(/\{(\d)\}/g, (_, i) => values[i]);
  const make = (tag, css, text = "") => { const e = document.createElement(tag); e.className = css; e.textContent = text; if (tag === "button") e.type = "button"; return e; };
  const style = make("style", "", STYLE), button = make("button", "measure-button"), panel = make("div", "measure-box"), words = make("div", ""), again = make("button", "");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "measure-lines"); svg.setAttribute("aria-hidden", "true");
  words.setAttribute("aria-live", "polite"); panel.append(words, again); document.head.append(style);
  if (getComputedStyle(box).position === "static") box.style.position = "relative";
  box.append(svg, button, panel);
  const known = new WeakMap(), ray = new THREE.Raycaster(), V = (p = [0, 0, 0]) => new THREE.Vector3(...p);
  let on = false, picks = [], hover = null, message = "";
  const model = s => { const g = s.mesh.geometry; if (!known.has(g)) known.set(g, analyse(g.attributes.position.array, g.index.array, s.res)); return known.get(g); };
  const world = (pick, p) => pick.piece.mesh.localToWorld(V(p));

  // ---- From the place on the screen to a corner, an edge or a face
  const screen = p => { const q = p.clone().project(camera); return [(q.x + 1) / 2 * canvas.clientWidth, (1 - q.y) / 2 * canvas.clientHeight, q.z]; };
  const shoot = (x, y) => {
    ray.setFromCamera(new THREE.Vector2(x / canvas.clientWidth * 2 - 1, 1 - y / canvas.clientHeight * 2), camera);
    const all = pieces(), t = ray.intersectObjects(all.map(s => s.mesh), false).find(t => !clip || clip.distanceToPoint(t.point) >= 0);
    return t && { distance: t.distance, piece: all.find(s => s.mesh === t.object), triangle: t.faceIndex, p: t.object.worldToLocal(t.point.clone()).toArray() };
  };
  const snap = (hit, x, y, reach) => {
    const shape = model(hit.piece), pixel = 2 * hit.distance * Math.tan(camera.fov * Math.PI / 360) / camera.zoom / canvas.clientHeight;
    const [far, edge, p, piece] = shape.nearest(hit.p), pick = { piece: hit.piece, p };
    const apart = q => { const s = screen(world(pick, q)); return Math.hypot(s[0] - x, s[1] - y); };
    if (!edge || far > 3 * reach * pixel || apart(p) > reach || clip && clip.distanceToPoint(world(pick, p)) < 0) return null;
    if (!edge.closed) for (const end of [edge.row[0], edge.row.at(-1)]) {
      const [a, b] = [edge.row[0], edge.row.at(-1)].map(q => screen(world(pick, q)));
      if (apart(end) < Math.min(.7 * reach, .35 * Math.hypot(a[0] - b[0], a[1] - b[1]))) return { ...pick, kind: "point", p: end };
    }
    const f = shape.shape(edge);
    return { ...pick, ...f, edge, sag: f.kind === "curve" ? Math.max(.05, shape.edgeSag(edge, piece)) : 0, blur: 2 * hit.piece.res / (f.length ?? f.r ?? 1) };
  };
  const find = (x, y, reach, around) => {
    const hit = shoot(x, y), direct = hit && snap(hit, x, y, reach);
    if (direct) return direct;
    // A finger is wide: an edge in front may be just beside the place
    if (around) for (let i = 0; i < 8; i++) {
      const near = shoot(x + reach * .8 * Math.cos(i * Math.PI / 4), y + reach * .8 * Math.sin(i * Math.PI / 4));
      const other = near && (!hit || near.piece !== hit.piece || near.distance < hit.distance * .99) && snap(near, x, y, reach);
      if (other) return other;
    }
    if (!hit) return null;
    const shape = model(hit.piece), face = shape.face(hit.triangle);
    return { piece: hit.piece, p: hit.p, ...face, face, sag: face.kind === "free" ? Math.max(.05, shape.surfaceSag(hit.triangle)) : 0, blur: 4 * hit.piece.res / face.extent };
  };

  // ---- Values
  const value = (x, ...from) => {   // as many digits as the mesh can answer for
    const sag = Math.max(...from.map(f => f.sag ?? 0)), res = Math.max(...from.map(f => f.piece.res));
    return `${sag ? "≈ " : ""}${x.toLocaleString(document.documentElement.lang, { useGrouping: false, maximumFractionDigits: sag >= .5 ? 0 : sag || res > .005 ? 1 : 2 })}`;
  };
  const degrees = w => w.toLocaleString(document.documentElement.lang, { maximumFractionDigits: 1 });
  const name = f => f.kind === "line" ? fill("Edge: {0} mm", value(f.length, f)) : f.kind === "circle" ? fill(f.full ? "Circle: Ø {0} mm" : "Arc: R {0} mm", value(f.full ? 2 * f.r : f.r, f))
    : f.kind === "cylinder" ? fill(f.full ? "Cylinder: Ø {0} mm" : "Rounding: R {0} mm", value(f.full ? 2 * f.r : f.r, f))
      : say({ point: "Corner", plane: "Flat face", curve: "Point on a curved edge", free: "Point on a curved surface" }[f.kind]);
  const result = () => {
    const [a, b] = picks, x = between(a, b), place = f => f.kind === "cylinder" || x.axes ? say("axis") : f.kind === "circle" ? say("centre") : "", what = [a, b].map(f => place(f) ? `${name(f)} (${place(f)})` : name(f)).join(" → "), lines = [what];
    if (x.angle !== undefined) return { ...x, short: `${degrees(x.angle)}°`, text: x.angle > 89.95 ? fill("Angle {0}°", degrees(x.angle)) : fill("Angle {0}° or {1}°", degrees(x.angle), degrees(180 - x.angle)), lines };
    const short = `${value(x.distance, a, b)} mm`;
    if (x.steps) lines.push(x.steps.map((w, i) => `Δ${"XYZ"[i]} ${value(w, a, b)}`).join("   "));
    if (x.offset > .005 + a.piece.res) lines.push(fill("Offset along the axis: {0} mm", value(x.offset, a, b)));
    if (x.square) lines.push(say("measured at a right angle"));
    const sag = Math.max(a.sag ?? 0, b.sag ?? 0);
    if (sag) lines.push(fill("Curved shape: accurate to about {0} mm", degrees(Math.ceil(10 * sag) / 10)));
    if (a.piece !== b.piece && world(a, [0, 0, 0]).distanceTo(world(b, [0, 0, 0])) > .001) lines.push(say("Distance in the assembled state"));
    return { ...x, short, text: fill("Distance {0}", short), lines };
  };

  // ---- Display
  const draw2d = (tag, css, at) => { const e = document.createElementNS(svg.namespaceURI, tag); e.setAttribute("class", css); for (const k in at) e.setAttribute(k, at[k]); svg.append(e); return e; };
  const path = points => points.every(p => p[2] < 1) ? "M" + points.map(p => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join("L") : "";
  function update() {
    svg.replaceChildren();
    if (!on) return;
    for (const f of hover ? [...picks, hover] : picks) {
      const css = f === hover ? " hover" : "";
      if (f.edge) { const d = path(f.edge.row.map(p => screen(world(f, p)))); draw2d("path", "under" + css, { d }); draw2d("path", "edge" + css, { d }); }
      const centre = f.kind === "circle" ? f.c : f.kind === "point" || f.kind === "free" || f.kind === "curve" ? f.p : null, q = centre && screen(world(f, centre));
      if (q && q[2] < 1) draw2d("circle", "dot" + css, { cx: q[0], cy: q[1], r: f.kind === "circle" ? 4 : 6 });
    }
    if (picks.length < 2) return;
    const x = result(), a = screen(world(picks[0], x.from)), b = screen(world(picks[1], x.to)), d = path([a, b]);
    if (!d) return;
    draw2d("path", "under", { d }); draw2d("path", "span" + (x.angle === undefined ? "" : " angle"), { d });
    for (const p of [a, b]) draw2d("circle", "dot", { cx: p[0], cy: p[1], r: 4 });
    draw2d("text", "", { x: Math.min(canvas.clientWidth - 50, Math.max(50, (a[0] + b[0]) / 2)), y: Math.min(canvas.clientHeight - 90, Math.max(24, (a[1] + b[1]) / 2 - 10)) }).textContent = x.short;
  }
  const paint = new THREE.MeshBasicMaterial({ color: 0xe8713c, transparent: true, opacity: .55, side: THREE.DoubleSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, clippingPlanes: clip ? [clip] : [] });
  let painted = [];
  function colour() {   // the picked faces
    for (const m of painted) { m.removeFromParent(); m.geometry.dispose(); }
    painted = (hover ? [...picks, hover] : picks).filter(f => f.face).map(f => {
      const g = new THREE.BufferGeometry(), m = new THREE.Mesh(g, paint);
      g.setAttribute("position", f.piece.mesh.geometry.attributes.position); g.setIndex(f.face.corners);
      m.raycast = () => {}; f.piece.mesh.add(m);
      return m;
    });
  }
  function render() {
    button.textContent = say("Measure"); button.setAttribute("aria-pressed", on); again.textContent = say("New"); panel.hidden = !on; panel.style.display = on ? "" : "none"; again.style.display = picks.length ? "" : "none";
    const x = picks.length > 1 ? result() : null, b = make("b", "", x ? x.text : picks.length ? name(picks[0]) : say("Measure"));
    const rows = message ? [message] : x ? x.lines : [say(picks.length ? "Now choose a second place." : "Choose a corner, an edge, a hole or a face.")];
    words.replaceChildren(b, ...rows.map(t => make("small", "", t)));
    colour(); draw();
  }
  const clear = () => { picks = []; hover = null; message = ""; render(); };
  const turn = state => { if (state === on) return; on = state; box.toggleAttribute("data-measuring", on); toggled(on); clear(); };
  button.addEventListener("click", () => turn(!on)); again.addEventListener("click", clear);

  // ---- Mouse and finger: turning and zooming stay possible, only a short tap picks
  const fingers = new Set(), at = e => { const q = canvas.getBoundingClientRect(); return [e.clientX - q.left, e.clientY - q.top]; }, reach = e => e.pointerType === "mouse" ? 9 : 18;
  let start = null, waiting = 0;
  canvas.addEventListener("pointerdown", e => { fingers.add(e.pointerId); start = fingers.size === 1 ? [e.clientX, e.clientY] : null; });
  addEventListener("pointercancel", e => { fingers.delete(e.pointerId); start = null; });
  addEventListener("pointerup", e => {
    if (!fingers.delete(e.pointerId) || !start || !on) return;
    const moved = Math.hypot(e.clientX - start[0], e.clientY - start[1]);
    start = null;
    if (moved > (e.pointerType === "mouse" ? 4 : 10)) return;
    hover = null; message = "";
    if (!ready()) message = say("The exact model is still being calculated.");
    else {
      const f = find(...at(e), reach(e), e.pointerType !== "mouse");
      if (f) picks = picks.length > 1 ? [f] : [...picks, f];
    }
    render();
  });
  canvas.addEventListener("pointermove", e => {
    if (!on || e.pointerType !== "mouse" || e.buttons || waiting) return;
    waiting = requestAnimationFrame(() => {
      waiting = 0;
      if (!on) return;
      const f = ready() ? find(...at(e), 9, false) : null;
      if (!f && !hover || f && hover && (f.edge ?? f.face) === (hover.edge ?? hover.face) && f.kind === hover.kind && !["point", "free", "curve"].includes(f.kind)) return;
      hover = f; colour(); draw();
    });
  });
  canvas.addEventListener("pointerleave", () => { if (hover) { hover = null; colour(); draw(); } });
  addEventListener("keydown", e => { if (e.key === "Escape" && on) picks.length ? clear() : turn(false); });
  render();
  return { update, render, clear, stop: () => turn(false), show: state => { if (!state) turn(false); button.style.display = state ? "" : "none"; }, get on() { return on; } };
}
