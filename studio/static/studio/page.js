
// ---------- Wording: wording.js brings the texts of the active language, fill() puts values into {0}, {1}
const say = globalThis.gettext ?? (x => x), fill = (text, ...values) => say(text).replace(/\{(\d)\}/g, (_, i) => values[i]);

// ---------- Tabs
let view3d = null;
function show(btn) {
  for (const k of document.querySelectorAll(`[data-group="${btn.dataset.group}"]`)) {
    const an = k === btn;
    k.setAttribute("aria-selected", an);
    document.getElementById(k.dataset.dest).hidden = !an;
  }
  if (btn.dataset.dest === "analysis") drawDiagrams();
  if (btn.dataset.dest === "b3d") view3d?.();
}
document.querySelectorAll("[data-group]").forEach(k => k.addEventListener("click", () => show(k)));
const dossier = [...document.querySelectorAll('[data-group="dossier"]')], cfg = document.getElementById("side")?.dataset ?? {};
const wish = location.hash ? location.hash.slice(1) : cfg.running === "1" || ["error", "stopped"].includes(cfg.status) ? "log" : cfg.status === "release" ? "analysis" : "check_spec";

// ---------- Mermaid (only on opening, because hidden diagrams have no size)
let drawn = false;
async function drawDiagrams() {
  if (drawn || !document.querySelector("code.language-mermaid")) return;
  drawn = true;
  if (!window.mermaid) await new Promise(r => addEventListener("load", r, { once: true }));
  if (!window.mermaid) return;
  mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: "neutral", fontFamily: "system-ui, sans-serif" });
  let i = 0;
  for (const c of document.querySelectorAll("code.language-mermaid")) {
    try {
      const { svg } = await mermaid.render(`diagram${i++}`, c.textContent);
      const d = document.createElement("div");
      d.className = "diagram";
      d.innerHTML = svg;
      c.closest("pre").replaceWith(d);
    } catch (e) { console.warn("Diagram cannot be displayed", e); }  // source text stays visible
  }
}
if (dossier.length) show(dossier.find(k => k.dataset.dest === wish) || dossier[dossier.length - 1]);
else drawDiagrams();

// ---------- Configurator: slider and number field belong together, presets set all fields
const fields = document.getElementById("fields");
if (fields) {
  const put = (name, w) => fields.querySelectorAll(`[data-input_field="${name}"]`).forEach(x => { x.value = w; if (x.selectedOptions?.[0]) x.selectedOptions[0].disabled = false; });   // a disabled option would not be sent
  const report = () => fields.dispatchEvent(new Event("changed", { bubbles: true }));
  fields.addEventListener("input", e => { if (e.target.dataset.input_field) put(e.target.dataset.input_field, e.target.value); });
  fields.addEventListener("change", e => { if (e.target.dataset.input_field || "article" in e.target.dataset) report(); });
  document.addEventListener("click", e => {
    const k = e.target.closest("[data-values]");
    if (!k) return;
    for (const [n, w] of Object.entries(JSON.parse(k.dataset.values))) put(n, w);
    for (const [n, w] of Object.entries(JSON.parse(k.dataset.article_choice ?? "{}"))) { const x = document.getElementById(`article-${n}`); if (x) x.value = w; }
    if ("go_back" in k.dataset) fields.querySelectorAll("[data-article] option").forEach(o => { o.selected = o.defaultSelected; });
    report();
  });
  const rules = () => {   // what the rulebook leaves of the fields, delivered with every preview
    fields.querySelectorAll("[id^=rule-]").forEach(x => {
      const left = x.dataset.options ? JSON.parse(x.dataset.options) : null;
      x.parentElement.querySelectorAll("select option").forEach(o => { o.disabled = !!left && !o.selected && !left.some(w => Math.abs(w - Number(o.value)) < 1e-6); });
    });
    fields.querySelectorAll("fieldset").forEach(g => { const own = [...g.querySelectorAll("[id^=rule-]")]; g.hidden = own.length > 0 && own.every(x => "hidden" in x.dataset); });
  };
  document.addEventListener("htmx:afterSettle", rules);
  rules();
}

// ---------- Manual holes and cut-outs
const manualform = document.getElementById("manualform");
if (manualform) {
  const $ = id => document.getElementById(id), names = JSON.parse($("part_names").textContent);
  let hand = JSON.parse($("manuallist").textContent), spot = null;
  const allowed = manualform.dataset.allowed ? JSON.parse(manualform.dataset.allowed) : null;   // published configurator: only these parts
  const sides = [["left", "right"], ["front", "rear"], ["lower", "upper"]], comma = x => Number(x).toLocaleString(document.documentElement.lang, { useGrouping: false });
  const text = a => a.kind === "hole" ? fill("Hole Ø {0} mm", comma(a.d)) : a.kind === "cutout" ? fill("Cut-out {0} × {1} mm", comma(a.b), comma(a.h)) : say("Edited file from Inventor");
  const draw = () => {
    $("hand").value = JSON.stringify(hand);
    $("manualrows").replaceChildren(...hand.map(a => {
      const li = document.createElement("li"), t = document.createElement("span"), b = document.createElement("button");
      li.className = "flex items-center justify-between gap-3 border-b border-stroke py-2 last:border-0";
      t.textContent = `${a.id}: ${text(a)}${a.part ? ` ${say("in")} ${a.part} ${names[a.part] ?? ""}` : ""}${a.remark ? `, ${a.remark}` : ""}`;
      b.type = "button"; b.className = "btn small flex-none"; b.textContent = say("Remove"); b.setAttribute("aria-label", fill("Remove {0}", a.id));
      b.addEventListener("click", () => { hand = hand.filter(x => x !== a); draw(); check(); });
      li.append(t, b);
      return li;
    }));
    $("manualempty").hidden = hand.length > 0;
  };
  const check = () => $("hand").dispatchEvent(new Event("changed", { bubbles: true }));
  document.addEventListener("spot", e => {
    const d = e.detail, axis = d.n.findIndex(x => Math.abs(x) > .999);
    manualform.closest("details")?.setAttribute("open", "");
    if (allowed && !allowed[d.part]) {
      $("manualspot").hidden = true; $("manualhelp").hidden = false; spot = null;
      $("manualhelp").textContent = fill("{0} cannot be changed here. Please describe your wish to the project below.", names[d.part] ?? say("Design"));
      return;
    }
    $("manualspot").hidden = axis < 0; $("manualhelp").hidden = axis >= 0;
    if (axis < 0) { $("manualhelp").textContent = say("This face is inclined or curved. Please choose a flat face."); spot = null; return; }
    const crosswise = [[1, 2], [0, 2], [0, 1]][axis], plus = d.n[axis] > 0;
    spot = { part: d.part, instance: d.instance, area: (plus ? "+" : "-") + "xyz"[axis], depth_from: Math.round(1000 * (plus ? d.max[axis] - d.p[axis] : d.p[axis] - d.min[axis])) / 1000 };
    $("manualpart").textContent = `${d.part} ${names[d.part] ?? say("Design")}`.trim();
    const count = Number($("part_count").dataset[d.part.toLowerCase()] ?? 1);
    $("manualset").textContent = count > 1 ? fill("Applies to all {0} instances of this part.", count) : "";
    crosswise.forEach((q, i) => {
      const a = "uv"[i], left = d.p[q] - d.min[q], right = d.max[q] - d.p[q], start = left <= right ? "min" : "max";
      const w = $(a + "start");
      w.options[0].text = say(`to the ${sides[q][0]} edge`); w.options[2].text = say(`to the ${sides[q][1]} edge`);
      w.value = start; w.dataset.centre = (d.max[q] - d.min[q]) / 2; w.dataset.alt = start;
      $(a + "mm").value = Math.round(2 * Math.min(left, right)) / 2;
      $(a + "axis").textContent = "XYZ"[q];
    });
  });
  for (const a of "uv") $(a + "start").addEventListener("change", e => {   // Switch reference, keep location
    const w = e.target, h = Number(w.dataset.centre), x = Number($(a + "mm").value), position = { min: x, centre: h + x, max: 2 * h - x }[w.dataset.alt];
    $(a + "mm").value = Math.round(100 * { min: position, centre: position - h, max: 2 * h - position }[w.value]) / 100;
    w.dataset.alt = w.value;
  });
  const form = () => { const hole = $("manualkind").value === "hole"; $("onlyhole").hidden = !hole; $("onlycutout").hidden = hole; $("onlydepth").hidden = $("through").value !== "depth"; };
  $("manualkind").addEventListener("change", form); $("through").addEventListener("change", form); form();
  $("manualadd").addEventListener("click", () => {
    if (!spot) return;
    const z = id => Number($(id).value), kind = $("manualkind").value, nr = Math.max(0, ...hand.map(a => Number(a.id.slice(1)))) + 1;
    const a = { id: `H${nr}`, kind, ...spot, u: { start: $("ustart").value, mm: z("umm") }, v: { start: $("vstart").value, mm: z("vmm") }, through: $("through").value, remark: $("manualremark").value.trim() };
    if (kind === "hole") a.d = z("hole_d"); else { a.b = z("cut_w"); a.h = z("cut_h"); }
    if (a.through === "depth") a.depth = z("depth");
    hand.push(a); draw(); check();
  });
  $("wishsend")?.addEventListener("click", async e => {
    const text = $("wishtext").value.trim(), reply = $("wishreply"), button = e.target;
    if (!text) { $("wishtext").focus(); return; }
    button.disabled = true; reply.textContent = say("One moment, the wish is being entered.");
    try {
      const body = new FormData(); body.append("text", text); body.append("csrfmiddlewaretoken", document.querySelector("[name=csrfmiddlewaretoken]").value);
      const a = await (await fetch(button.dataset.to, { method: "POST", body })).json();
      reply.textContent = a.error ?? a.understood;
      if (a.entries?.length) {
        const nr = Math.max(0, ...hand.map(x => Number(x.id.slice(1))));
        hand.push(...a.entries.map((x, i) => ({ ...x, id: `H${nr + i + 1}` }))); $("wishtext").value = ""; draw(); check();
      } else if (a.request) { $("request").value = [$("request").value.trim(), a.request].filter(Boolean).join("\n"); $("wishtext").value = ""; }
    } catch { reply.textContent = say("That did not work. Please click the place in the model."); }
    button.disabled = false;
  });
  draw();
  if (allowed && hand.length) check();
}

// ---------- Notes on the model: click, write the request, send them together
const noteform = document.getElementById("noteform");
let mark = () => {};   // the 3D view places the marks
if (noteform) {
  const $ = id => document.getElementById(id), memento = `memos-${noteform.dataset.version}`, at_most = Number(noteform.dataset.at_most);
  const names = $("colours3d") ? JSON.parse($("colours3d").textContent) : {};
  let listing = [], spot = null;
  try { listing = JSON.parse(localStorage.getItem(memento)) ?? []; } catch { /* without a saved list it starts empty */ }
  const name = n => `${n.part} ${names[n.part]?.name ?? ""}`.trim() || say("Design");
  const close_off = () => { spot = null; $("notefield").hidden = true; draw(); };
  const open_up = (n, x, y) => {
    spot = n;
    $("notepart").textContent = name(n);
    $("notetext").value = n.text ?? "";
    const f = $("notefield"), space = $("space");
    f.hidden = false;
    f.style.left = `${Math.max(8, Math.min(x + 14, space.clientWidth - f.offsetWidth - 8))}px`;
    f.style.top = `${Math.max(8, Math.min(y + 14, space.clientHeight - f.offsetHeight - 8))}px`;
    draw();
    $("notetext").focus({ preventScroll: true });
  };
  const draw = () => {
    try { localStorage.setItem(memento, JSON.stringify(listing)); } catch { /* private window */ }
    $("memos").value = JSON.stringify(listing.map(({ part, instance, point, normal, text }) => ({ part, instance, point, normal, text })));
    $("noterows").replaceChildren(...listing.map((n, i) => {
      const li = document.createElement("li"), t = document.createElement("span"), change = document.createElement("button"), travel = document.createElement("button");
      t.className = "min-w-0 grow"; t.textContent = `${i + 1}. ${name(n)}: ${n.text}`;
      for (const [b, word, tu] of [[change, "Change", () => open_up(n, 20, 20)], [travel, "Remove", () => { listing = listing.filter(x => x !== n); close_off(); }]]) {
        b.type = "button"; b.className = "btn small flex-none"; b.textContent = say(word); b.setAttribute("aria-label", `${fill("Note {0}", i + 1)}: ${say(word)}`); b.addEventListener("click", tu);
      }
      li.className = "flex items-center gap-2 border-b border-stroke py-2"; li.append(t, change, travel);
      return li;
    }));
    const markers = listing.map((n, i) => [n.point, String(i + 1)]);
    if (spot && !listing.includes(spot)) markers.push([spot.point, String(listing.length + 1)]);
    mark(markers);
    $("notehelp").textContent = listing.length ? say("Click another place or send.") : say("Click a part in the model and write what should change.");
    $("notesend").hidden = !listing.length;
    $("notesend").textContent = listing.length === 1 ? say("Send note") : fill("Send {0} notes", listing.length);
  };
  document.addEventListener("spot", e => {
    const d = e.detail, r1 = (x, s) => Math.round(x * s) / s;
    if (listing.length >= at_most) { $("notehelp").textContent = fill("More than {0} notes at once are not possible. Please send first.", at_most); return; }
    open_up({ part: d.part, instance: d.instance, point: d.p.map(x => r1(x, 10)), normal: d.n.map(x => r1(x, 1000)) }, d.x, d.y);
  });
  const remember = () => {
    const text = $("notetext").value.trim();
    if (!spot || text.length < 3) { $("notetext").focus(); return; }
    spot.text = text;
    if (!listing.includes(spot)) listing.push(spot);
    close_off();
  };
  $("notekeep").addEventListener("click", remember);
  $("noteremove").addEventListener("click", close_off);
  $("notetext").addEventListener("keydown", e => { if (e.key === "Escape") close_off(); if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) remember(); });
  noteform.addEventListener("submit", () => { try { localStorage.removeItem(memento); } catch { /* does not matter */ } });
  draw();
  noteform.draw = draw;
}

// ---------- Drawing sheets
document.getElementById("sheet_choice")?.addEventListener("change", e => {
  document.getElementById("sheet_image").src = e.target.value + ".png";
  document.getElementById("sheet_pdf").href = e.target.value + ".pdf";
  document.getElementById("sheet_dxf").href = e.target.value + ".dxf?download";
  const laser = document.getElementById("sheet_laser");
  laser.hidden = !e.target.value.includes("flat_pattern_");
  laser.href = e.target.value + "_laser.dxf?download";
});

// ---------- 3D
const area = document.getElementById("space");
if (area) load3d(area).catch(e => { console.warn(e); area.textContent = say("The 3D view needs WebGL. The drawing and the files work anyway."); area.classList.add("empty"); });
async function load3d(el) {
  const THREE = await import("three");
  const { STLLoader } = await import("./vendor/STLLoader.js");
  const { OrbitControls } = await import("./vendor/OrbitControls.js");
  const { measuring } = await import("./measure.js");
  const $ = id => document.getElementById(id), basis = el.dataset.basis;
  const r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  r.setPixelRatio(Math.min(devicePixelRatio, 2));
  r.localClippingEnabled = true;
  el.append(r.domElement);
  const scene = new THREE.Scene(), came = new THREE.PerspectiveCamera(32, 1, 0.1, 1e5);
  came.up.set(0, 0, 1);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a9a9c, 2.2));
  const light = new THREE.DirectionalLight(0xffffff, 2.2);
  came.add(light); light.position.set(1, 1.5, 1); scene.add(came);
  const level = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 1e6);

  // ---- Geometry per instance
  const colours = $("colours3d") ? JSON.parse($("colours3d").textContent) : {};
  const lies = async site => {
    const [listing, bin] = await Promise.all([fetch(site + "scene.json").then(a => a.json()), fetch(site + "scene.bin").then(a => a.arrayBuffer())]);
    return listing.map(t => {
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(bin, t.ab, 3 * t.points), 3));
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(bin, t.ab + 12 * t.points, 3 * t.triangles), 1));
      return { id: t.id, k: t.k, g };
    });
  };
  const m = new THREE.Vector3(), quantity = new THREE.Vector3(), model = new THREE.Group();
  let pieces = [], radius = 1;
  scene.add(model);
  const edge = new THREE.LineBasicMaterial({ color: 0x1d3438, clippingPlanes: [level] }), substances = {};
  function extendAt(new_items) {
    for (const s of pieces) { model.remove(s.gr); s.g.dispose(); s.gr.children[1].geometry.dispose(); }
    pieces = new_items;
    const envelope = new THREE.Box3();
    for (const s of pieces) { s.g.computeBoundingBox(); envelope.union(s.g.boundingBox); s.centre = s.g.boundingBox.getCenter(new THREE.Vector3()); }
    envelope.getCenter(m); envelope.getSize(quantity); radius = quantity.length() / 2;
    model.position.copy(m).negate();
    for (const s of pieces) {
      substances[s.k] ??= new THREE.MeshStandardMaterial({ color: colours[s.k]?.colour || ($("blockform") ? "#d2541b" : "#9fb3b8"), metalness: .1, roughness: .6, side: THREE.DoubleSide, flatShading: true, clippingPlanes: [level],
        ...(colours[s.k]?.clear && { transparent: true, opacity: .28, depthWrite: false }) });
      s.gr = new THREE.Group();
      s.gr.add(new THREE.Mesh(s.g, substances[s.k]), new THREE.LineSegments(new THREE.EdgesGeometry(s.g, 25), edge));
      model.add(s.gr);
    }
    // Explode: flat assemblies along the thin direction in part order, otherwise away from the centre
    const axis = ["x", "y", "z"].reduce((a, b) => quantity[b] < quantity[a] ? b : a);
    const flat = quantity[axis] < .2 * Math.max(quantity.x, quantity.y, quantity.z);
    if (flat) {
      const position = {};
      for (const s of pieces) (position[s.k] ??= []).push(s.centre[axis]);
      const row = Object.entries(position).map(([k, v]) => [k, v.reduce((a, b) => a + b) / v.length]).sort((a, b) => a[1] - b[1]).map(x => x[0]);
      for (const s of pieces) s.dest = new THREE.Vector3().setComponent("xyz".indexOf(axis), (row.indexOf(s.k) - (row.length - 1) / 2) * radius * .28);
    } else for (const s of pieces) s.dest = s.centre.clone().sub(m).multiplyScalar(1.1);
  }
  extendAt(el.dataset.scene === "1" ? await lies(basis) : [{ id: ".1", k: "", g: await new STLLoader().loadAsync(el.dataset.stl) }]);

  const st = new OrbitControls(came, r.domElement);
  const labels_drawn = [];   // Numbers of the notes above the picture: [element, point in the model]
  let gauge = null;   // measuring, see measure.js
  const male = () => {
    r.render(scene, came);
    gauge?.update();
    for (const [e, p] of labels_drawn) {
      const q = model.localToWorld(p.clone()).project(came);
      e.style.left = `${(q.x + 1) / 2 * el.clientWidth}px`; e.style.top = `${(1 - q.y) / 2 * el.clientHeight}px`;
      e.hidden = !model.visible || q.z > 1;
    }
  };
  const camera_views = (wheel, dest = new THREE.Vector3()) => {
    const startFront = quantity.x > 1.5 * quantity.y;   // show long devices from the operating side
    st.target.copy(dest);
    came.position.copy(dest).add(new THREE.Vector3(startFront ? -1.25 : 2.4, startFront ? -2.7 : 2.6, startFront ? 1.35 : 2).multiplyScalar(wheel));
    came.near = wheel / 100; came.far = wheel * 100; came.updateProjectionMatrix(); st.update();
  };
  view3d = () => {
    if (!el.clientWidth) return;
    r.setSize(el.clientWidth, el.clientHeight);
    came.aspect = el.clientWidth / el.clientHeight; came.updateProjectionMatrix(); male();
  };
  st.addEventListener("change", male);
  new ResizeObserver(view3d).observe(el);
  camera_views(radius); view3d();

  // ---- Measuring: needs the mesh per instance. While a slider stretches the parts their sizes are only a stand-in
  if (el.dataset.scene === "1") gauge = measuring(THREE, {
    box: el, canvas: r.domElement, camera: came, draw: male, clip: level, say,
    pieces: () => model.visible ? pieces.filter(s => s.gr.visible && s.gr.children[0].visible).map(s => ({ mesh: s.gr.children[0], res: 0 })) : [],
    ready: () => pieces.every(s => { const o = s.gr.children[0]; return o.position.length() < 1e-4 && o.scale.toArray().every(k => Math.abs(k - 1) < 1e-6); }),
  });

  // ---- Controls for the model
  $("explosion")?.addEventListener("input", e => { for (const s of pieces) s.gr.position.copy(s.dest).multiplyScalar(e.target.value); male(); });
  const cut = () => {
    const a = $("section_axis").value, w = Number($("section_position").value), front = a === "y";
    // Across Y opens from the operating side, otherwise from the high end
    level.normal.set(0, 0, 0)[a] = front ? 1 : -1;
    level.constant = w > 0 ? quantity[a] * (.5 - w) : 1e6;
    male();
  };
  $("section_position")?.addEventListener("input", cut);
  $("section_axis")?.addEventListener("change", cut);
  const visible = () => { const an = {}; document.querySelectorAll("[data-part]").forEach(c => an[c.dataset.part] = c.checked); for (const s of pieces) s.gr.visible = an[s.k] ?? true; male(); };
  document.querySelectorAll("[data-part]").forEach(c => c.addEventListener("change", visible));
  document.querySelectorAll("[data-all_items]").forEach(b => b.addEventListener("click", () => { document.querySelectorAll("[data-part]").forEach(c => c.checked = b.dataset.all_items === "1"); visible(); }));

  // ---- While a slider is pulled: every part is stretched and moved by what the server worked out for this dimension, the exact model follows
  const entered = () => Object.fromEntries([...(fields?.querySelectorAll('[name][data-input_field]') ?? [])].map(x => [x.name, Number(x.value)]));
  let steps = {}, shown = entered(), asked = shown;
  if (fields && el.dataset.stretch) fetch(el.dataset.stretch).then(a => a.json()).then(d => { steps = d.steps; stretch(); }).catch(() => {});
  const moved = (row, w, id) => {   // difference to the base at this value, null if the part does not exist there
    const at = row.findIndex(z => z[0] >= w), hi = row[at < 0 ? row.length - 1 : at], lo = at < 1 ? hi : row[at - 1];
    const a = lo[1][id], b = hi[1][id], q = hi[0] === lo[0] ? 0 : Math.min(1, (w - lo[0]) / (hi[0] - lo[0]));
    if (a === null || b === null) return (q < .5 ? a : b) === null ? null : (a ?? b);
    return a || b ? [0, 1, 2, 3, 4, 5].map(i => (a?.[i] ?? 0) * (1 - q) + (b?.[i] ?? 0) * q) : undefined;
  };
  function stretch() {
    const now = entered(), different = Object.keys(steps).filter(n => n in now && now[n] !== shown[n]);
    for (const s of pieces) {
      const b = s.g.boundingBox, lo = b.min.toArray(), hi = b.max.toArray();
      let there = true;
      for (const n of different) {
        const x = moved(steps[n], now[n], s.id), y = moved(steps[n], shown[n], s.id);
        if (x === null) there = false;
        else for (let i = 0; i < 3; i++) { lo[i] += (x?.[i] ?? 0) - (y?.[i] ?? 0); hi[i] += (x?.[i + 3] ?? 0) - (y?.[i + 3] ?? 0); }
      }
      for (const o of s.gr.children) {
        o.visible = there;
        "xyz".split("").forEach((a, i) => {
          const size = b.max[a] - b.min[a], k = size > .01 ? Math.max(.001, (hi[i] - lo[i]) / size) : 1;
          o.scale[a] = k; o.position[a] = lo[i] - b.min[a] * k;
        });
      }
    }
    male();
  }
  fields?.addEventListener("input", () => { gauge?.clear(); stretch(); });
  fields?.addEventListener("changed", () => { asked = entered(); stretch(); });

  // ---- Configurator preview: new geometry, view and controls stay
  let wished_scene = "";
  document.body.addEventListener("model", async e => {
    const site = wished_scene = e.detail.basis;
    try {
      const new_items = await lies(site);
      if (site !== wished_scene) return;   // a newer preview has arrived in the meantime
      gauge?.clear();
      extendAt(new_items);
      shown = asked; stretch();   // the slider may already be somewhere else again
      if ($("explosion")) $("explosion").dispatchEvent(new Event("input"));
      if ($("section_position")) cut();
      visible();
    } catch (x) { console.warn("Preview cannot be loaded", x); }
  });

  if (noteform) {
    mark = markers => {
      for (const [e] of labels_drawn.splice(0)) e.remove();
      for (const [p, text] of markers) {
        const e = document.createElement("span");
        e.className = "notemarker"; e.textContent = text; el.append(e);
        labels_drawn.push([e, new THREE.Vector3(...p)]);
      }
      model.updateMatrixWorld(); male();
    };
    noteform.draw();
  }

  // ---- Click on a face: place for a manual hole or a note
  if ($("manualform") || $("blockform") || noteform) {
    const ray = new THREE.Raycaster(), marker = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), new THREE.MeshBasicMaterial({ color: 0xe0561e, depthTest: false }));
    marker.visible = false; marker.renderOrder = 9; scene.add(marker);
    let ab = null;
    r.domElement.addEventListener("pointerdown", e => { ab = [e.clientX, e.clientY]; });
    r.domElement.addEventListener("pointerup", e => {
      if (!ab || Math.hypot(e.clientX - ab[0], e.clientY - ab[1]) > 4 || !model.visible || gauge?.on) return;   // Rotating is not a click, and a click that measures changes nothing
      const q = r.domElement.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2((e.clientX - q.left) / q.width * 2 - 1, 1 - (e.clientY - q.top) / q.height * 2), came);
      const hits = ray.intersectObjects(pieces.filter(s => s.gr.visible).map(s => s.gr.children[0]))
        .find(t => level.distanceToPoint(t.point) >= 0);   // cut-away parts do not count
      if (!hits) return;
      const s = pieces.find(x => x.gr.children[0] === hits.object), p = hits.object.worldToLocal(hits.point.clone()), n = hits.face.normal.clone();
      if (n.dot(ray.ray.direction) > 0) n.negate();
      marker.position.copy(hits.point); marker.scale.setScalar(came.position.distanceTo(hits.point) * .006); marker.visible = !noteform; male();
      const [k, nr] = [s.k, Number(s.id.slice(s.id.lastIndexOf(".") + 1))];
      document.dispatchEvent(new CustomEvent("spot", { detail: { part: k, instance: nr, x: e.clientX - q.left, y: e.clientY - q.top, p: p.toArray(), n: n.toArray(), min: s.g.boundingBox.min.toArray(), max: s.g.boundingBox.max.toArray() } }));
    });
    document.body.addEventListener("model", () => { marker.visible = false; });
  }

  // ---- FEM and motion
  const views = $("views") ? JSON.parse($("views").textContent) : [];
  let fem = null, mbs = null, clock = 0;
  const input_field = (t, F) => { const b = Uint8Array.from(atob(t), c => c.charCodeAt(0)); return new F(b.buffer); };
  const num = x => x.toLocaleString(document.documentElement.lang, { maximumSignificantDigits: 3 });
  const stages = ["#2c3e8f", "#2f7fc1", "#3fb7a5", "#a8cf4f", "#f3c13a", "#e4672b", "#b3202c"].map(c => new THREE.Color(c));
  const colour = x => { const y = Math.min(.9999, Math.max(0, x)) * (stages.length - 1), i = Math.floor(y); return stages[i].clone().lerp(stages[i + 1], y - i); };
  function deform() {
    if (!fem?.travel) return;
    // Slider centre = largest deformation appears as 4 % of the part size
    const f = Number($("exaggeration").value) * 2 * fem.factor, p = fem.g.attributes.position;
    for (let i = 0; i < p.array.length; i++) p.array[i] = fem.pos[i] + f * fem.travel[i];
    p.needsUpdate = true; fem.g.computeVertexNormals();
    fem.scale_bar(f); male();
  }
  async function showView(nr) {
    cancelAnimationFrame(clock); clock = 0;
    if (fem) { scene.remove(fem.mesh); fem.g.dispose(); fem = null; }
    if (mbs) for (const s of pieces) { s.gr.position.set(0, 0, 0); s.gr.quaternion.identity(); }
    mbs = null;
    const a = nr === "" ? null : views[nr];
    model.visible = a?.kind !== "fem"; gauge?.show(!a);   // deformed or moving parts are not measured
    $("onlymodel").hidden = !!a; $("onlyfem").hidden = a?.kind !== "fem"; $("onlymbs").hidden = a?.kind !== "mbs";
    if (!a) { $("explosion").dispatchEvent(new Event("input")); camera_views(radius); return male(); }
    const d = await (await fetch(basis + a.file)).json();
    if (a.kind === "fem") {
      const g = new THREE.BufferGeometry(), pos = input_field(d.pos, Float32Array), value = input_field(d.value, Float32Array);
      // Colour scale up to the governing value, numerical peaks at supports run into the end colour
      const top = d.key_figures.stress_mpa ?? d.max, bottom = d.kind === "heat" ? d.min : 0;
      const col = new Float32Array(pos.length);
      value.forEach((w, i) => colour((w - bottom) / (top - bottom || 1)).toArray(col, 3 * i));
      g.setAttribute("position", new THREE.BufferAttribute(pos.slice(), 3));
      g.setAttribute("color", new THREE.BufferAttribute(col, 3));
      g.setIndex(new THREE.BufferAttribute(input_field(d.index, Uint32Array), 1));
      g.computeVertexNormals(); g.computeBoundingSphere();
      const mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: .8, metalness: 0 }));
      const c = g.boundingSphere.center, wheel = g.boundingSphere.radius;
      mesh.position.copy(c).negate(); scene.add(mesh);
      const travel = d.travel ? input_field(d.travel, Float32Array) : null;
      const beam = `<i style="background:linear-gradient(90deg,${stages.map(s => "#" + s.getHexString()).join()})"></i>`;
      fem = { mesh, g, pos, travel, factor: travel ? .04 * 2 * wheel / (d.key_figures.deformation_mm || 1) : 0,
        scale_bar: f => { $("scale_bar").innerHTML = `${num(bottom)} ${beam} ${num(top)} ${d.unit}` + (travel ? `, ${say("deformation")} ${num(f)}×` : ""); } };
      $("exaggeration").parentElement.hidden = !travel;
      fem.scale_bar(0); camera_views(wheel); travel ? deform() : male();
    } else {
      mbs = d;
      for (const s of pieces) s.gr.position.set(0, 0, 0);
      camera_views(radius * 1.2);   // Room for doors and hoods that open
      $("duration").value = 0; spot(0); clearances();
    }
  }
  const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3(), v2 = new THREE.Vector3();
  function spot(x) {
    const n = mbs.duration.length - 1, i = Math.min(n - 1, Math.floor(x * n)), f = x * n - i;
    for (const k of mbs.solid) {
      const a = k.position[i], b = k.position[i + 1];
      v1.fromArray(a).lerp(v2.fromArray(b), f).multiplyScalar(mbs.exaggeration);
      q1.set(a[4], a[5], a[6], a[3]).slerp(q2.set(b[4], b[5], b[6], b[3]), f);
      for (const s of pieces) if (k.parts.includes(s.id)) { s.gr.position.copy(v1); s.gr.quaternion.copy(q1); }
    }
    $("time_value").textContent = `${num(x * mbs.duration[n])} s` + (mbs.exaggeration > 1 ? fill(", travel {0}× exaggerated", mbs.exaggeration) : "");
    male();
  }
  function clearances() {
    $("play").textContent = say("Pause");
    let previous = performance.now();
    const elapsed = Math.max(3, mbs.duration.at(-1));
    const step = t => {
      let x = Number($("duration").value) + (t - previous) / 1000 / elapsed; previous = t;
      if (x > 1) x = 0;
      $("duration").value = x; spot(x); clock = requestAnimationFrame(step);
    };
    clock = requestAnimationFrame(step);
  }
  const stop_now = () => { cancelAnimationFrame(clock); clock = 0; $("play").textContent = say("Play"); };
  $("view")?.addEventListener("change", e => showView(e.target.value));
  $("exaggeration")?.addEventListener("input", deform);
  $("play")?.addEventListener("click", () => clock ? stop_now() : clearances());
  $("duration")?.addEventListener("input", e => { stop_now(); spot(Number(e.target.value)); });
  document.querySelectorAll("[data-show]").forEach(b => b.addEventListener("click", () => {
    show(document.querySelector('[data-dest="b3d"]'));
    $("view").value = views.findIndex(a => a.file === b.dataset.show);
    showView($("view").value);
    el.scrollIntoView({ block: "nearest" });
  }));
}
