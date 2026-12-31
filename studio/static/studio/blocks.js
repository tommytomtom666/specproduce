// The page "Building blocks": editor, card and preview. Every step goes to the server, which answers with code, card and list.
import { basicSetup, EditorView, python, keymap, Prec, indentWithTab, setDiagnostics } from "./vendor/codemirror.js";

const $ = id => document.getElementById(id), form = $("blockform"), say = globalThis.gettext ?? (x => x);
let block = form.dataset.block, key = "", last = Promise.resolve();

const editor = new EditorView({
  doc: $("blockcode").value, parent: $("editor"),
  extensions: [Prec.highest(keymap.of([{ key: "Mod-s", run: () => (act("try"), true) }, { key: "Mod-Enter", run: () => (act("try"), true) }])), basicSetup, EditorView.lineWrapping, keymap.of([indentWithTab]), python(),
    EditorView.contentAttributes.of({ "aria-label": say("Code") })],
});
const text = () => editor.state.doc.toString();

function jump(line) {
  if (!line || line > editor.state.doc.lines) return;
  const l = editor.state.doc.line(line);
  editor.dispatch({ selection: { anchor: l.from, head: l.to }, effects: EditorView.scrollIntoView(l.from, { y: "center" }) });
}
function fault(message, line, below = true) {
  repairable();   // the preview shows its own message, then the mark in the code is enough
  $("blockerror").hidden = !message || !below;
  $("blockerror").textContent = message ?? "";
  const l = message && line && line <= editor.state.doc.lines ? editor.state.doc.line(line) : null;
  editor.dispatch(setDiagnostics(editor.state, l ? [{ from: l.from, to: l.to, severity: "error", message }] : []));
  if (l) jump(line);
}
function body(what, more = {}) {
  const d = new FormData();
  d.append("csrfmiddlewaretoken", JSON.parse(document.body.getAttribute("hx-headers"))["X-CSRFToken"]);
  for (const [k, w] of Object.entries({ what, block, key, size: $("blocksize").value, ...(block && { text: text() }), ...more })) d.append(k, w);
  document.querySelectorAll("[data-on]:checked").forEach(x => d.append("on", x.dataset.on));
  return d;
}
const act = (what, more) => last = last.then(() => step(what, more));   // one after the other, so that no click gets lost
async function step(what, more) {
  try {
    const reply = await fetch(form.dataset.act, { method: "POST", body: body(what, more) });
    if (!reply.ok) throw new Error(reply.status);
    const a = await reply.json();
    const other = a.block !== block;
    block = a.block;
    $("blockfile").textContent = block === "model.py" ? block : block ? `blocks/${block}.py` : "";
    $("blockdelete").hidden = !block || block === "model.py";
    if (a.code !== undefined && a.code.trimEnd() !== text().trimEnd()) editor.dispatch({ changes: { from: 0, to: editor.state.doc.length, insert: a.code } });
    if (a.listing) $("blocklist").innerHTML = a.listing;
    if (a.card) { $("blockcard").innerHTML = a.card; only(); }
    fault(a.error, a.line);
    if (a.error && (what === "try" || what === "open")) repairable(a.error, block);
    if (a.ai !== undefined) panel(a.ai);
    if (a.place) { place = more.spot; $("aispot").hidden = false; $("aispot").querySelector("strong").textContent = a.place; }
    if (what === "ai" && $("blockai").querySelector("[data-running]") && more.typed) $("aiwish").value = "";
    if (what === "adopt" && a.block) document.querySelector("#aipanel").scrollIntoView({ block: "nearest" });
    named();
    if (a.mark) jump(a.mark);
    if (a.key) { key = a.key; watch(); }
    else if (other) $("blocksize").value = "";
  } catch (e) { console.warn(e); fault(say("That did not work. Please try again.")); }
}
// ---- Written by AI
let place = "", broken = null;
function repairable(message, target) {
  broken = message ? { message, target } : null;
  if ($("blockrepair")) $("blockrepair").hidden = !broken;
}
function named() {   // the second button names what it changes
  $("aichange").hidden = !block;
  $("aichange").textContent = say("Change {0}").replace("{0}", block === "model.py" ? block : `blocks/${block}.py`);
}
function panel(html) {
  if (html !== undefined) { $("blockai").innerHTML = html; htmx.process($("blockai")); }
  const running = !!$("blockai").querySelector("[data-running]");
  document.querySelectorAll("[data-write], [data-repair]").forEach(b => { b.disabled = running || $("aiwish").disabled; });
  const ready = $("blockai").querySelector("[data-ready]");
  if (ready) { ready.removeAttribute("data-ready"); act("adopt"); }   // the code in the editor is kept for the way back, then the new one takes its place
}
document.addEventListener("click", e => {
  const b = e.target.closest("button"), d = b?.dataset;
  if (!b) return;
  if (d.ai) act(d.ai);
  else if ("forget" in d) { place = ""; $("aispot").hidden = true; }
  else if ("repair" in d) act("ai", { target: broken.target, error: broken.message });
  else if ("write" in d) act("ai", { target: d.write === "open" ? block : d.write, wish: d.wish ?? $("aiwish").value, ...(!d.wish && { typed: 1, ...(place && { spot: place }) }) });
});

const watch = () => htmx.ajax("GET", `${form.dataset.preview}${key}`, { target: "#preview", swap: "innerHTML" });

// A failed build names file and line, the editor marks it
document.body.addEventListener("htmx:afterSettle", event => {
  if (event.target.closest("#blockai")) return panel();
  if (!event.target.closest("#preview")) return;
  const e = $("preview").querySelector("[role=alert]")?.textContent, hit = e?.match(/blocks\/(\w+)\.py, \D+(\d+)/);
  if (hit && hit[1] === block) fault(e.trim().split("\n").slice(-1)[0], Number(hit[2]), false);
  if (e) repairable(e.trim(), hit?.[1] ?? block);
});

// ---- Card
const add = () => $("addform");
function only() {
  const f = add();
  if (!f) return;
  const kind = f.querySelector("[name=kind]").value, into = f.querySelector("[name=into]")?.value ?? "new";
  f.querySelectorAll("[data-only]").forEach(x => { x.hidden = !x.dataset.only.split(" ").some(k => k === kind || k === into); });
}
$("blockcard").addEventListener("change", e => {
  if (e.target.closest("#addform")) return only();
  const n = e.target.dataset.argument;
  if (n) act("set", { line: e.target.closest("[data-line]").dataset.line, argument: n, value: e.target.value });
});
$("blockcard").addEventListener("click", e => {
  const b = e.target.closest("button"), line = b?.closest("[data-line]")?.dataset.line, d = b?.dataset;
  if (!b) return;
  if (d.adjust) { const x = b.closest("[data-line]").querySelector(`[data-limits="${d.adjust}"]`); x.hidden = !x.hidden; b.setAttribute("aria-expanded", !x.hidden); }
  else if (d.field) act("field", { line, argument: d.field, ...Object.fromEntries([...b.parentElement.querySelectorAll("[data-k]")].map(x => [x.dataset.k, x.value])) });
  else if (d.remove) act("remove", { line: d.remove });
  else if (d.jump) jump(Number(d.jump));
  else if (d.option) act("option", { part: d.option, label: $("blockcard").querySelector("[data-option-label]").value });
  else if ("add" in d) {
    const x = Object.fromEntries([...add().querySelectorAll("[name]")].map(i => [i.name, i.value])), [material, density] = x.material.split("|");
    act("add", { ...x, material, density, d: x.kind === "plate" ? x.plate_d : x.d, spot: add().dataset.spot });
  }
});
document.addEventListener("click", e => { const o = e.target.closest("[data-open]"); if (o) act("open", { next: o.dataset.open }); });
document.addEventListener("spot", e => act("click", { spot: JSON.stringify(e.detail) }));
$("blocklist").addEventListener("change", () => act("try"));
$("blocksize").addEventListener("change", () => act("try"));
$("blocktry").addEventListener("click", () => act("try"));
document.querySelectorAll("[data-what]").forEach(b => b.addEventListener("click", () => act(b.dataset.what)));
$("blockdelete").hidden = !block || block === "model.py";
$("blockbuild").addEventListener("click", async () => {
  $("blockbuild").disabled = true;
  const reply = await fetch(form.dataset.build, { method: "POST", body: body("build") }), t = await reply.text();
  if (reply.ok) location.href = t; else { fault(t, Number(t.match(/\.py, \D+(\d+)/)?.[1])); $("blockbuild").disabled = false; }
});
named();
panel();
if (block) act("open");
