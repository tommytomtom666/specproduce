"""Writes the README of every example, the overview of the folder and the pages of the website.

    python docs/examples/pages.py

Sources: texts.yaml (texts in both languages), de.json (German for texts of the specification)
and the results in studio/example/*/output/, which outputs.py copies out of the app.
Do not edit the generated files by hand.
"""
import html
import json
import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SITE = "https://tommytomtom666.github.io/specproduce/"
CODE = "https://github.com/tommytomtom666/specproduce/tree/main/studio/example/"
GERMAN = json.loads((HERE / "de.json").read_text(encoding="utf-8"))
MISSING = set()

UNITS = [("_mw_m2", "mW/m²"), ("_mm2", "mm²"), ("_pct", "%"), ("_a", "A"), ("_h", "h"), ("_mm3", "mm³"), ("_mm", "mm"), ("_mpa", "MPa"), ("_kgm3", "kg/m³"), ("_kg", "kg"), ("_deg", "°"), ("_percent", "%"), ("_nm", "Nm"),
         ("_kw", "kW"), ("_w", "W"), ("_ms", "m/s"), ("_m2", "m²"), ("_m", "m"), ("_n", "N"), ("_k", "K"), ("_c", "°C"), ("_pa", "Pa"), ("_l", "l")]
KINDS = {"F": ("Fixed", "Fest"), "M": ("Minimum", "Mindestens"), "W": ("Wish", "Wunsch")}
METHODS = {"measurement": ("Measured on the model", "Am Modell gemessen"), "calculation": ("Calculated", "Gerechnet"), "fem": ("FEM", "FEM"),
           "mbs": ("Motion simulation", "Bewegungssimulation"), "image": ("Checked by eye", "Sichtprüfung"), "scenario": ("Scenarios", "Szenarien"),
           "circuit": ("Checked in the circuit", "Im Schaltplan geprüft"), "software": ("Software tests", "Softwaretests"),
           "trial": ("Trial on the real part", "Versuch am echten Teil")}
OPS = {"==": "=", ">=": "≥", "<=": "≤", ">": ">", "<": "<"}
FEM = {"stress_mpa": ("Highest stress", "Höchste Spannung", "MPa"),
       "stress_tip_mpa": ("Numerical peak at support or load edge", "Rechnerische Spitze an Auflage oder Lastrand", "MPa"),
       "deformation_mm": ("Deformation", "Verformung", "mm"),
       "safety": ("Safety", "Sicherheit", ""), "elements": ("Elements", "Elemente", ""), "heat_flow_w": ("Heat flow", "Wärmestrom", "W"), "kb": ("Thermal bridging factor kb", "Wärmebrückenfaktor kb", ""),
       "t_inner_min_c": ("Coldest spot inside", "Kälteste Stelle innen", "°C"), "t_inner_max_c": ("Warmest spot inside", "Wärmste Stelle innen", "°C")}


def de(text):
    text = str(text)
    if text not in GERMAN and re.search(r"[a-z]{3}", text):
        MISSING.add(text)
    return GERMAN.get(text, text)


def number(value, lang="en"):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "–" if value is None else str(value)
    text = f"{value:,.0f}" if abs(value) >= 1000 else f"{value:.3g}" if abs(value) < 100 else f"{value:.1f}".removesuffix(".0")
    text = text.removesuffix(".0")
    return text.translate(str.maketrans(",.", ".,")) if lang == "de" else text


def unit(metric):
    return next((u for end, u in UNITS if (metric or "").endswith(end)), "")


def esc(text):
    return html.escape(str(text), quote=True)


def bi(en, german, tag="span"):
    if en == german:
        return esc(en)
    return f'<{tag} lang="en">{esc(en)}</{tag}><{tag} lang="de">{esc(german)}</{tag}>'


def both(entry, tag="span"):
    return bi(entry["en"], entry["de"], tag)


def num(value, u=""):
    tail = f" {u}" if u else ""
    return bi(number(value) + tail, number(value, "de") + tail)


def method(check):
    metric = check.get("metric") or ""
    guess = next((m for start, m in (("fem_", "fem"), ("calc_", "calculation"), ("mbs_", "mbs")) if metric.startswith(start)), "measurement" if metric else "image")
    return METHODS.get(check.get("method") or guess, (str(check.get("method")),) * 2)


def result(check):
    status = check["status"]
    if status == "manual":
        return "look", "verify by hand", "von Hand nachweisen"
    if status == "met":
        return "ok", "met", "erfüllt"
    if status == "violated":
        return ("look", "wish not met", "Wunsch verfehlt") if check["kind"] == "W" else ("bad", "not met", "verfehlt")
    if status == "visual check":
        return "look", "check by eye", "Sichtprüfung"
    if status == "trial":
        return "look", "trial needed", "Versuch nötig"
    return "look", status, de(status)


def target(check, lang):
    if check.get("scenarios"):
        return f"{len(check['scenarios'])} {'scenarios' if lang == 'en' else 'Szenarien'}"
    if "op" not in check or check.get("target") is None:
        return "–"
    u = unit(check["metric"])
    return f"{OPS.get(check['op'], check['op'])} {number(check['target'], lang)}{' ' + u if u else ''}"


def actual(check, lang):
    if check.get("scenarios"):
        return f"{sum(s['ok'] for s in check['scenarios'])} {'met' if lang == 'en' else 'erfüllt'}"
    if check.get("actual") is None:
        return "–"
    u = unit(check.get("metric"))
    return f"{number(check['actual'], lang)}{' ' + u if u else ''}"


class Example:
    def __init__(self, entry):
        self.t, self.folder = entry, ROOT / "studio/example" / entry["folder"]
        self.slug = entry["slug"]
        self.out = self.folder / "output"
        source = self.out / "spec_in_force.json"
        self.spec = json.loads((source if source.exists() else self.folder / "spec.json").read_text(encoding="utf-8"))
        self.m = json.loads((self.out / "measurement.json").read_text(encoding="utf-8"))
        self.task = (self.folder / "description.txt").read_text(encoding="utf-8").strip()
        self.checks = [c for c in self.m["checks"] if c.get("text")]
        main = [c for c in self.checks if not c["id"].startswith("D-")]
        self.main, self.dimensions = main, [c for c in self.checks if c["id"].startswith("D-")]
        self.bom = self.m.get("bom") or []

    def facts(self):
        metrics = self.m["metrics"]
        size = " × ".join(number(round(metrics[k])).replace(",", "") for k in ("length_x_mm", "width_y_mm", "height_z_mm")) + " mm"
        met = sum(c["status"] == "met" for c in self.main)
        pieces = sum(int(p.get("qty") or 1) for p in self.bom) or 1
        yield ("Size", "Größe"), (size, size)
        yield ("Mass", "Masse"), tuple(f"{number(metrics['mass_kg'], l)} kg" for l in ("en", "de"))
        yield ("Pieces", "Teile"), tuple(number(pieces, l) for l in ("en", "de"))
        yield ("Requirements met", "Anforderungen erfüllt"), (f"{met} of {len(self.main)}", f"{met} von {len(self.main)}")

    def sheets(self):
        """Pictures of drawings: file, caption, further files."""
        names = {"drawing": ("Drawing sheet of the assembly", "Zeichnungsblatt der Baugruppe") if self.bom else ("Drawing sheet", "Zeichnungsblatt"),
                 "drawing_inner": ("Opened assembly without the outer parts", "Geöffnete Baugruppe ohne die äußeren Teile"),
                 "drawing_section": ("Section with dimensions", "Schnitt mit Maßen"),
                 "cutting_plan": ("Cutting plan for the raw panel", "Zuschnittplan für die Rohplatte"),
                 "schematic": ("Circuit diagram", "Schaltplan")}
        part = self.t.get("part")
        if part:
            name = next(c["name"] for c in self.spec["components"] if c["id"] == part)
            names[f"drawing_{part}"] = f"Part sheet: {name}", f"Teileblatt: {de(name)}"
            names[f"flat_pattern_{part}"] = f"Flat pattern: {name}", f"Abwicklung: {de(name)}"
        for stem, caption in names.items():
            if (self.out / f"{stem}.png").exists():
                more = [(f"{stem}{end}", kind) for end, kind in ((".pdf", "PDF"), (".dxf", "DXF"), ("_laser.dxf", "DXF")) if (self.out / f"{stem}{end}").exists()]
                if stem == f"drawing_{part}" and (self.out / f"laser_{part}.dxf").exists():
                    more.append((f"laser_{part}.dxf", "DXF"))
                yield f"{stem}.png", caption, more

    def files(self):
        """Path from the example folder, name and purpose in both languages."""
        step = "model.step" if (self.out / "model.step").exists() else "model.step.zip"
        listing = [(f"output/{step}", "STEP", "3D model for any CAD program", "3D-Modell für jedes CAD-Programm"),
                   ("output/drawing.pdf", "PDF", "Drawing", "Zeichnung"),
                   ("output/bom.csv", "CSV", "Bill of materials", "Stückliste"),
                   ("output/specification.md", "Markdown", "Specification sheet with all results", "Spezifikationsblatt mit allen Ergebnissen"),
                   ("model.py", "Python", "Parametric code of the model", "Parametrischer Code des Modells"),
                   ("spec.json", "JSON", "Specification", "Spezifikation"),
                   ("analysis.md", "Markdown", "Analysis: functions, variants, calculations", "Analyse: Funktionen, Varianten, Rechnungen"),
                   ("output/wiring.csv", "CSV", "Wiring list with colours and cross-sections", "Kabelliste mit Farben und Querschnitten"),
                   ("assembly", "PDF", "Assembly manual", "Montageanleitung"),
                   ("circuit.json", "JSON", "Circuit", "Schaltung"), ("software", "", "Program", "Programm"),
                   ("rulebook.yaml", "YAML", "Rulebook", "Regelbuch"), ("blocks", "", "Building blocks written by the AI", "Von der KI geschriebene Bausteine"), ("changes", "", "Accepted changes with proposal and tasks", "Angenommene Änderungen mit Vorschlag und Aufgaben"),
                   ("agent_run.json", "JSON", "Log of the agent run", "Protokoll des Agentenlaufs"), ("parts", "", "Purchased parts with data", "Kaufteile mit Daten"),
                   ("original", "", "The uploaded STEP and DXF files", "Die hochgeladenen STEP- und DXF-Dateien"),
                   ("knowledge", "", "Expert knowledge for the agents", "Fachwissen für die Agenten")]
        return [f for f in listing if (self.folder / f[0]).exists()]


# ---------- README ----------

def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows] + [""]


def readme(e):
    t = e.t
    w = [f"# {t['title']['en']}", "", f"**{t['fn']['en']}**", "",
         f"![{t['alt']['en']}](../../../docs/images/samples/{t['picture']}.jpg)", "", t["about"]["en"], ""]
    if "note" in t:
        w += [f"> {t['note']['en']}", ""]
    w += [f"[Turn the model in 3D on the website]({SITE}examples/{e.slug}/) · [All examples](../README.md)", "", "## Task", ""]
    w += ["> " + line if line else ">" for line in e.task.splitlines()] + [""]
    w += table([k[0] for k, _ in e.facts()], [[v[0] for _, v in e.facts()]])
    for m in t.get("more", []):
        w += [f"## {m['title']['en']}", ""] + sum(([p["en"], ""] for p in m.get("text", [])), [])
        if "rows" in m:
            w += table([c["en"] for c in m["head"]], [[c["en"] if isinstance(c, dict) else c for c in r] for r in m["rows"]])
        for step in m.get("steps", []):
            w += [f"**{step['title']['en']}**", "", step["en"], ""]
            if "image" in step:
                w += [f"![{step['alt']['en']}](../../../docs/{step['image']})", ""]
        if "video" in m:
            w += [f"[![{m['video']['alt']['en']}](../../../docs/{m['video']['poster']})]({SITE}examples/{e.slug}/#{m['id']})", "", m["video"]["en"], ""]
        for link in m.get("links", []):
            w += [f"[{link['en']}]({link['file']})", ""]
    w += ["## Requirements and results", "", "SpecProduce checks everything that can be measured or calculated, and does so again for each new version.", ""]
    w += table(["No.", "Requirement", "Kind", "Target", "Actual", "Check", "Result"],
               [[c["id"], c["text"], KINDS[c["kind"]][0], target(c, "en"), actual(c, "en"), method(c)[0], result(c)[1]] for c in e.main])
    if e.dimensions:
        w += [f"In addition, {len(e.dimensions)} main dimensions and quantities between the subassemblies are checked. All results are in [measurement.json](output/measurement.json).", ""]
    s = e.m.get("stress_test") or {}
    if s.get("cases"):
        w += [f"The code was also built with {s['cases']} other sets of dimensions. {s['passed']} of them gave a valid model.", ""]
    w += ["## Drawings", ""]
    for file, caption, more in e.sheets():
        w += [f"**{caption[0]}** " + " ".join(f"[{k}](output/{f})" for f, k in more), "", f"![{caption[0]}](output/{file})", ""]
    if e.m.get("fem"):
        w += ["## Simulation", ""]
        for f in e.m["fem"]:
            w += [f"**{f['title']}**: " + ", ".join(f"{a.lower()} {number(v)}{' ' + u if u else ''}" for a, _, u, v in fem_values(f, t.get("fem", {}))) + ".", "", f["assumption"], ""]
            if (e.out / f"fem_{f['name']}.png").exists():
                w += [f"![{f['title']}](output/fem_{f['name']}.png)", ""]
    if e.m.get("mbs"):
        w += ["**Motion in MuJoCo**", ""] + [f"- {x['title']}. {x['assumption']}" for x in e.m["mbs"]] + [""]
    if e.bom:
        w += ["## Bill of materials", ""] + (["<details><summary>Show all items</summary>", ""] if len(e.bom) > 20 else [])
        w += table(["Item", "Qty", "Name", "Material", "Mass in kg"], [[p["pos"], p["qty"], p["name"], p["material"], number(p.get("mass_kg"))] for p in e.bom])
        w += ["</details>", ""] if len(e.bom) > 20 else []
    w += ["## Parameters", "", "These dimensions can be changed in the configurator without a language model.", ""]
    w += table(["Parameter", "Value", "From", "To"], [[p["description"], f"{number(p['value'])} {p.get('unit') or ''}".strip(), number(p["min"]), number(p["max"])] for p in e.spec["parameter"]])
    if e.spec["assumptions"] or e.spec["notes"]:
        w += ["## Assumptions and limits", ""] + [f"- {a}" for a in e.spec["assumptions"] + e.spec["notes"]] + [""]
    w += ["## Files", ""] + table(["File", "Content"], [[f"[{f}]({f})", en] for f, _, en, _ in e.files()])
    w += ["STL, part files and the other sheets are created by the app when it builds the example.", ""]
    (e.folder / "README.md").write_text("\n".join(w), encoding="utf-8")


def fem_values(f, names):
    for key, label in (FEM | names).items():
        if not label:
            continue
        en, german, u = label
        if f["values"].get(key) is not None and not (key == "stress_tip_mpa" and f["values"][key] == f["values"]["stress_mpa"]):
            yield en, german, u, f["values"][key]


def overview(examples):
    w = ["# Examples", "", "Each folder holds one finished design. Load the ones you want on the page *Examples* of the app, or with `python manage.py example 3_ventilation_unit`. That works without a language model and without an API key. Most take a few minutes, the ventilation unit and the temperature sensor for baby socks about a quarter of an hour, the octopus night light about an hour.", "",
         f"The same examples can be turned in 3D on the [website]({SITE}#samples).", "", "<table>"]
    for i in range(0, len(examples), 2):
        w.append("<tr>")
        for e in examples[i:i + 2]:
            t, f = e.t, dict(e.facts())
            w += ['<td width="50%" valign="top">', f'<a href="{e.t["folder"]}/README.md"><img src="../../docs/images/samples/{t["picture"]}.jpg" alt="{esc(t["alt"]["en"])}"></a>', "",
                  f"**[{t['title']['en']}]({t['folder']}/README.md)**<br>{t['fn']['en']}<br>" + ", ".join((v[0] + (" pieces" if k[0] == "Pieces" and v[0] != "1" else " piece" if k[0] == "Pieces" else "")) for k, v in f.items() if k[0] in ("Mass", "Pieces")), "", "</td>"]
        w.append("</tr>")
    w += ["</table>", "", "## What is in a folder", ""]
    w += table(["File", "Content"], [["`README.md`", "Everything about the example on one page"], ["`description.txt`", "The task in the user's words"], ["`spec.json`", "Specification: requirements, components, parameters"],
                                     ["`analysis.md`", "Functions, variants, calculations"], ["`model.py`", "Parametric model in build123d"], ["`output/`", "Selected results: drawings, bill of materials, measurement, STEP file"],
                                     ["`changes/`", "Changes that were specified and accepted later"], ["`rulebook.yaml`", "Design rules"], ["`circuit.json`, `software/`", "Circuit and program, if the device has electronics"], ["`blocks/`", "Building blocks on top of the model"], ["`parts/`", "Purchased parts with data"], ["`knowledge/`", "Expert knowledge for the agents"]])
    w += ["The spirulina unit and the temperature sensor for baby socks come from real agent runs. The octopus night light began with a real run and was finished by Claude. For the other examples Claude wrote analysis and code in advance. Building, measuring and simulation ran for real in all of them.", "",
          "The README files and `output/` are generated, see [docs/examples](../../docs/examples).", ""]
    (ROOT / "studio/example/README.md").write_text("\n".join(w), encoding="utf-8")


# ---------- website ----------

def rows(head, lines, css=""):
    return (f'<div class="scroll{css}" tabindex="0"><table><thead><tr>' + "".join(f"<th>{bi(*h)}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(c if c.startswith("<td") else f"<td>{c}</td>" for c in line) + "</tr>\n" for line in lines) + "</tbody></table></div>")


def section(title, body, mist=False, id=""):
    return f'<section class="band{" mist" if mist else ""}"{f" id={id!r}" if id else ""}><div class="in">\n<h2>{bi(*title)}</h2>\n{body}\n</div></section>\n'


def picture(src, alt_en, alt_de, lazy=True):
    from PIL import Image
    width, height = Image.open((ROOT / "examples/x" / src).resolve()).size
    return f'<img{" loading=lazy" if lazy else ""} src="{src}" width="{width}" height="{height}" alt="{esc(alt_en)}" data-alt-de="{esc(alt_de)}">'


def motion(e):
    if not e.m.get("mbs"):
        return ""
    return (f'<h3 style="margin-top:36px">{bi("Motion in MuJoCo", "Bewegung in MuJoCo")}</h3><ul class="plain">'
            + "".join(f"<li><b>{bi(x['title'], de(x['title']))}</b><br>{bi(x['assumption'], de(x['assumption']))}</li>" for x in e.m["mbs"]) + "</ul>")


def page(e, before, after):
    t, base = e.t, f"../../studio/example/{e.t['folder']}/"
    title = t["title"]
    code = CODE + t["folder"]
    hero = "../../docs/images/samples/" + t["picture"] + ".jpg"
    parts = []

    names = esc(json.dumps({c["id"]: [c["name"], de(c["name"])] for c in e.spec.get("components", [])}, ensure_ascii=False))
    view = f'<p class="lead">{bi("Drag to turn, click a part to see its name. With Measure you read off distances, holes and angles.", "Ziehen zum Drehen, ein Teil anklicken für den Namen. Mit „Messen“ lassen sich Abstände, Bohrungen und Winkel ablesen.") if len(e.bom) > 1 else bi("Drag to turn. With Measure you read off distances, holes and angles.", "Ziehen zum Drehen. Mit „Messen“ lassen sich Abstände, Bohrungen und Winkel ablesen.")}'
    if "view_note" in t:
        view += " " + both(t["view_note"])
    explode = f'<label>{bi("Take apart", "Zerlegen")}<input type="range" id="explode" min="0" max="1.4" step="0.02" value="0"></label>' if len(e.bom) > 1 else ""
    view += f'</p><div class="view" data-model="{base}output/model.mesh.gz" data-names="{names}"><div class="msg">{bi("Loading the 3D model", "3D-Modell wird geladen")}</div><div class="part" aria-live="polite"></div></div><div class="ctl">{explode}<label>{bi("Zoom", "Zoom")}<input type="range" id="zoom" min="0.7" max="4" step="0.05" value="1"></label></div>'
    parts.append(("3D model", "3D-Modell", view))

    task = f'<blockquote>{bi(e.task, de(e.task))}</blockquote>'
    if "note" in t:
        task += f'<p class="hint">{both(t["note"])}</p>'
    parts.append(("The task", "Die Aufgabe", task))

    for m in t.get("more", []):
        body = "".join(f'<p class="lead">{both(p)}</p>' for p in m.get("text", []))
        if "rows" in m:
            body += rows([(c["en"], c["de"]) for c in m["head"]], [[both(c) if isinstance(c, dict) else esc(c) for c in r] for r in m["rows"]])
        if "steps" in m:
            body += '<ol class="steps">' + "".join(
                f'<li><div><h3>{both(s["title"])}</h3><p>{both(s)}</p></div>' + (picture(f'../../docs/{s["image"]}', s["alt"]["en"], s["alt"]["de"]) if "image" in s else "") + "</li>" for s in m["steps"]) + "</ol>"
        if "video" in m:
            v = m["video"]
            body += (f'<video controls playsinline preload="none" poster="../../docs/{v["poster"]}" aria-label="{esc(v["alt"]["en"])}"><source src="../../docs/{v["file"]}" type="video/mp4"></video>'
                     f'<p class="hint">{both(v)}</p>')
        if "links" in m:
            body += '<p class="lead">' + "<br>".join(f'<a href="{CODE.replace("/tree/", "/blob/") if "." in l["file"].split("/")[-1] else CODE}{t["folder"]}/{l["file"]}">{both(l)}</a>' for l in m["links"]) + "</p>"
        parts.append((m["title"]["en"], m["title"]["de"], body, m.get("id", "")))

    checks = f'<p class="lead">{bi("SpecProduce checks everything that can be measured or calculated, and does so again for each new version.", "SpecProduce prüft alles, was sich messen oder rechnen lässt, und das bei jeder neuen Version erneut.")}</p>'
    lines = []
    for c in e.main:
        css, en, german = result(c)
        lines.append([f'<td class="n">{c["id"]}</td>', bi(c["text"], de(c["text"])), bi(*KINDS[c["kind"]]), f'<td class="n">{bi(target(c, "en"), target(c, "de"))}</td>', f'<td class="n">{bi(actual(c, "en"), actual(c, "de"))}</td>',
                      bi(*method(c)), f'<td class="{css}">{bi(en, german)}</td>'])
    checks += rows([("No.", "Nr."), ("Requirement", "Anforderung"), ("Kind", "Art"), ("Target", "Soll"), ("Actual", "Ist"), ("Check", "Prüfung"), ("Result", "Ergebnis")], lines, " req")
    s = e.m.get("stress_test") or {}
    if s.get("cases"):
        checks += f'<p class="hint">{bi(f"""The code was also built with {s["cases"]} other sets of dimensions. {s["passed"]} of them gave a valid model.""", f"""Der Code wurde außerdem mit {s["cases"]} anderen Maßkombinationen gebaut. {s["passed"]} davon ergaben ein gültiges Modell.""")}</p>'
    parts.append(("Requirements and results", "Anforderungen und Ergebnisse", checks))

    sheets = "".join(f'<figure><a href="{base}output/{more[0][0] if more else file}">{picture(base + "output/" + file, *caption)}</a><figcaption>{bi(*caption)}<br>' + "".join(f'<a href="{base}output/{f}">{k}</a>' for f, k in more) + "</figcaption></figure>" for file, caption, more in e.sheets())
    parts.append(("Drawings", "Zeichnungen", f'<p class="lead">{bi("The app creates the sheets from the model. Texts on them are in English.", "Die App erzeugt die Blätter aus dem Modell. Die Texte darauf sind englisch.")}</p><div class="sheets">{sheets}</div>'))

    if e.m.get("fem"):
        body = ""
        for f in e.m["fem"]:
            values = " ".join(f'{bi(en, german)}: <b class="n">{num(v, u)}</b><br>' for en, german, u, v in fem_values(f, t.get("fem", {})))
            image = picture(f"{base}output/fem_{f['name']}.png", f["title"], de(f["title"])) if (e.out / f"fem_{f['name']}.png").exists() else ""
            body += f'<figure>{image}<figcaption><h3>{bi(f["title"], de(f["title"]))}</h3>{values}<p class="hint">{bi(f["assumption"], de(f["assumption"]))}</p></figcaption></figure>'
        parts.append(("Simulation", "Simulation", f'<div class="sheets">{body}</div>' + motion(e)))

    if e.bom:
        body = rows([("Item", "Pos."), ("Qty", "Menge"), ("Name", "Benennung"), ("Material", "Werkstoff"), ("Mass", "Masse")],
                    [[str(p["pos"]), str(p["qty"]), bi(p["name"], de(p["name"])), bi(p["material"], de(p["material"])), f'<td class="n">{num(p.get("mass_kg"), "kg")}</td>'] for p in e.bom], " bom")
        parts.append(("Bill of materials", "Stückliste", f'<details><summary>{bi(f"Show all {len(e.bom)} items", f"Alle {len(e.bom)} Positionen zeigen")}</summary>{body}</details>' if len(e.bom) > 16 else body))

    parts.append(("Parameters", "Parameter", f'<p class="lead">{bi("These dimensions can be changed in the configurator without a language model.", "Diese Maße lassen sich im Konfigurator ohne Sprachmodell ändern.")}</p>' + rows(
        [("Parameter", "Parameter"), ("Value", "Wert"), ("From", "Von"), ("To", "Bis")], [[bi(p["description"], de(p["description"])), f'<td class="n">{num(p["value"], p.get("unit"))}</td>', num(p["min"]), num(p["max"])] for p in e.spec["parameter"]])))
    limits = e.spec["assumptions"] + e.spec["notes"]
    if limits:
        parts.append(("Assumptions and limits", "Annahmen und Grenzen", '<ul class="plain">' + "".join(f"<li>{bi(a, de(a))}</li>" for a in limits) + "</ul>"))
    links = ""
    for f, kind, en, german in e.files():
        href = base + f if f.startswith("output/") and not f.endswith(".md") else f"{(CODE.replace('/tree/', '/blob/') if (e.folder / f).is_file() else CODE)}{t['folder']}/{f}"
        links += f'<li><a href="{href}"><b>{bi(en, german)}</b><span>{esc(f.removeprefix("output/"))}</span></a></li>'
    parts.append(("Files", "Dateien", f'<ul class="files">{links}</ul>'))

    body = "".join(section((en, german), content, i % 2 == 1, *anchor) for i, (en, german, content, *anchor) in enumerate(parts))
    facts = "".join(f"<div><dt>{bi(*k)}</dt><dd>{bi(*v)}</dd></div>" for k, v in e.facts())
    text = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title["en"])} | SpecProduce</title>
<meta name="description" content="{esc(t["about"]["en"])}">
<meta property="og:title" content="{esc(title["en"])} | SpecProduce"><meta property="og:description" content="{esc(t["fn"]["en"])}">
<meta property="og:image" content="{SITE}docs/images/samples/{t["picture"]}.jpg"><meta property="og:url" content="{SITE}examples/{e.slug}/">
<link rel="icon" href="../../docs/images/mark.svg" type="image/svg+xml"><link rel="stylesheet" href="../../docs/examples/page.css">
<script>try{{var l=new URLSearchParams(location.search).get("lang");if(l)localStorage.setItem("lang",l);l=l||localStorage.getItem("lang")||navigator.language}}catch(e){{l=navigator.language}}document.documentElement.lang=/^de/i.test(l)?"de":"en"</script>
<script type="importmap">{{"imports":{{"three":"../../studio/static/studio/vendor/three.module.js"}}}}</script>
<script type="module" src="../../docs/examples/page.js"></script></head>
<body data-title-de="{esc(title["de"])} | SpecProduce">
<header class="top"><div class="in"><nav><a class="brand" href="../../"><img src="../../docs/images/mark.svg" width="34" height="34" alt="">SpecProduce</a><a href="../../#samples">{bi("All examples", "Alle Beispiele")}</a><a class="wide" href="{code}">GitHub</a><div class="lang" role="group" aria-label="Language"><button data-l="en" aria-label="English">EN</button><button data-l="de" aria-label="Deutsch">DE</button></div></nav>
<div class="head"><div><h1>{both(title)}</h1><p class="fn">{both(t["fn"])}</p><p class="about">{both(t["about"])}</p></div>
{picture(hero, t["alt"]["en"], t["alt"]["de"], False)}</div>
<dl class="facts">{facts}</dl></div></header>
<main>{body}</main>
<section class="band mist"><div class="in next"><a href="../{before.slug}/">← {both(before.t["title"])}</a><a href="../{after.slug}/">{both(after.t["title"])} →</a></div></section>
<footer><div class="in"><a href="../../">SpecProduce</a><a href="{code}">{bi("This example on GitHub", "Dieses Beispiel auf GitHub")}</a></div></footer>
</body></html>
'''
    file = ROOT / "examples" / e.slug / "index.html"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    entries = yaml.safe_load((HERE / "texts.yaml").read_text(encoding="utf-8"))
    examples = [Example(t) for t in entries if (ROOT / "studio/example" / t["folder"] / "output/measurement.json").exists()]
    for i, e in enumerate(examples):
        readme(e)
        page(e, examples[i - 1], examples[(i + 1) % len(examples)])
    overview(examples)
    index = ROOT / "examples/index.html"
    index.write_text('<!DOCTYPE html><meta charset="utf-8"><title>SpecProduce</title><meta http-equiv="refresh" content="0;url=../#samples"><a href="../#samples">SpecProduce</a>\n', encoding="utf-8")
    print(len(examples), "examples")
    for text in sorted(MISSING):
        print("No German for:", text)
