# SpecProduce handbook

[Back to the overview](../README.md)

You describe a part in words. The app develops it in three stages and saves every version.

| Stage | What happens | Result |
|---|---|---|
| 1 Analysis | A deep agent (LangChain), by default with Kimi K3.1 Pro, works through a system design method: use, requirements with level and test, black box, function structure, three concepts, utility analysis, rough calculations. A separate review agent rates the concepts. | `analysis.md`, `spec.json` |
| 2 Code | A second deep agent, by default with Claude Opus 5.6, turns this into parametric build123d code, from coarse to fine: coarse model, each subassembly, final assembly. It sees pictures of its model along the way. Then two independent review agents do the acceptance. | `model.py` |
| 3 Model | Without a language model: build from scratch, measure, export. | `model.step`, `drawing.dxf`, blanks, PDF, STL, FEM and MuJoCo results, `measurement.json` |

## Starting

With Docker: see the [overview](../README.md#quick-start). Settings and keys are in `.env` next to `compose.yaml`, projects in the volume `data`, large files of finished versions in the volume `files`. *Back up project as ZIP* puts both into one ZIP.
The network terminal (`--terminal`) is only available when starting directly.

Without Docker you need Python 3.12 or [uv](https://docs.astral.sh/uv/).

- Windows: double-click `start.bat`
- macOS, Linux: `./start.sh`

The first start downloads the packages (several hundred MB) and asks for the API key. It comes from the
[OpenRouter](https://openrouter.ai/keys) or, for Claude models, from the [Claude Console](https://platform.claude.com) and is then stored only in `.env`. The provider bills
the API usage, independently of a claude.ai subscription.
The page opens at http://127.0.0.1:8000/. Another port: `start.bat --port 8080`.

## Choosing the AI models

Every task has its own language model. They are set in the Django admin, *AI models* in the navigation or http://127.0.0.1:8000/admin/.

| Task | Default | Thinking effort |
|---|---|---|
| Specification and research | `moonshotai/kimi-k3.1-pro` | high |
| Concept review | `moonshotai/kimi-k3.1-pro` | high |
| Details of purchased parts | `moonshotai/kimi-k3.1-pro` | high |
| Writing code | `anthropic/claude-opus-5.6` | medium |
| Review of the finished model | `anthropic/claude-opus-5.6` | medium |
| Circuit | `moonshotai/kimi-k3.1-pro` | high |
| Software | `anthropic/claude-opus-5.6` | medium |
| Review of circuit and software | `anthropic/claude-opus-5.6` | medium |

- **Account:** the admin needs a login. Create it once with `docker compose exec specproduce python manage.py createsuperuser`, without Docker with
  `.venv/bin/python manage.py createsuperuser` (Windows: `.venv\Scripts\python manage.py createsuperuser`).
- **Names** are those of the [OpenRouter list](https://openrouter.ai/models). When you save, the app asks OpenRouter whether the model exists, can call tools, can look at
  pictures where that is needed, and knows the chosen effort. Kimi K3.1 Pro only knows low, high and max.
- **Keys:** `OPENROUTER_API_KEY` covers all models. If `ANTHROPIC_API_KEY` is set as well, Claude models use that one. All other models, Kimi included, only run through
  OpenRouter. If a key is missing, the app names the model it is missing for.
- **Providers:** many companies offer Kimi at OpenRouter, at different prices. OpenRouter picks one. You can exclude providers in the settings of your OpenRouter account.
- A change applies from the next step of a run. `SPECPRODUCE_MODEL` and `SPECPRODUCE_EFFORT` in `.env` are only starting values for the first start.

## V-model

| Level | Develop | Test |
|---|---|---|
| System | Requirements, system design, coarse model from simple bodies | Final assembly with all verifications, acceptance |
| Subassembly | Interfaces and task per subassembly, then worked out one by one | Gate of the subassembly: its requirements, no collision |
| Part | Bent parts, hole patterns, profiles | Measurement on the part, FEM, bending rules |

- Every requirement has a level and a test: measurement on the model, calculation, FEM, MuJoCo or visual check. Only what cannot be done virtually remains as a physical test, with a reason.
- After every step the app measures for itself. The agent gets two attempts to fix things, then open points move visibly into the next step.
- **Acceptance:** A visual reviewer and a technical reviewer look at the model with an empty memory. Critical and significant defects go back to the agent, for at most
  three review rounds (`SPECPRODUCE_REVIEW_ROUNDS`). What is still open afterwards is listed with the design under *Check*.
- **Speed:** The agent builds with `quick_build` in seconds, calculates FEM and MuJoCo cases one at a time and changes many places in one call. The full run comes at the end.
- If stage 2 breaks off, for example because the OpenRouter credit is used up, a restart continues at the same point, even in the middle of a subassembly.
- **Saving tokens:** Each subassembly starts with a fresh conversation and an extract: its own requirements, parts and functions, and only task and interface of the others.
- **Cost:** The *Cost* tab of a design shows model, calls, tokens and dollars per agent and per step, so you can see what is expensive. OpenRouter reports the
  billed amount with every answer. With a key from Anthropic the dollars are estimated from list prices without web searches, the bill of the provider counts. Other prices go into `SPECPRODUCE_PRICES`, see `.env.example`.

### Main and interface dimensions

`spec.json` holds the dimensions that several subassemblies have to agree on as fixed fields, not as text:

```json
"main_dimensions": [{"name": "shaft_centre_z", "value": "tank_height + 80", "description": "Tank floor to the centre of the shaft", "used_by": ["B1", "B3"]}]
```

- `value` is a number or a formula from parameters, technical data and other main dimensions. Every part also has a quantity (`qty`) and outer dimensions (`envelope_mm`).
- The model code measures each main dimension on the finished geometry, and the app compares it with `value`, also at the limits of the parameters. A deviation
  counts as a violated mandatory requirement for every subassembly in `used_by`. Quantity and outer dimensions of the parts are only a hint.
- **When something changes**, the app derives the affected neighbours from it. If the agreement itself changes, every subassembly that uses it goes back to the agent. If only
  the size changes, because a parameter has a new value, the app checks these subassemblies again without a language model and calls the agent only if something no longer fits.
  The log names them.
- New analyses have to state these fields. Older versions without them keep working, but they have nothing to compare.

## Assemblies

If the design has several parts, the app checks for collisions and creates a bill of materials, part drawings and, if the agent
asks for it, a detail section. The 3D view can be exploded and sectioned.

**Measuring:** *Measure* in the 3D view turns on picking by mouse or finger. One pick shows the length of an edge, the diameter of a hole or the radius of a rounding,
a second one the distance or the angle. Two holes are measured from axis to axis. Parts of an exploded view are measured as assembled. The view uses a light mesh, but its
corner points lie on the real surface, so flat faces, straight edges, circles and cylinders are exact to the digits shown. On free-form shapes the value carries a ≈ and the page says how
far it may be off. Results of FEM and motion are not measured. The binding dimensions are those in the drawing and the STEP file.
Examples: a ventilation unit with about 310 parts, a rope cross table made of pressed panels and climbing rope,
a linear axis from uploaded purchased parts,
and a Spirulina unit that the agents of the app developed themselves with Claude Opus 5.6 (the log is with the design). The app starts without them. The page *Examples* loads each one
when you want it, a combination brings its projects along. In the terminal `python manage.py example` lists them, `python manage.py example 3_ventilation_unit` loads one and `--all` all except the two that take longest.
If loading is interrupted, *Continue* goes on after the last finished model.

## FEM, motion and sheet metal

- **FEM** (gmsh, scikit-fem): linear elastic strength and steady-state heat conduction. The agent describes the cases in `fem(p, parts)`,
  the results are called `fem_<name>_…` and can be checked as requirements.
- **MuJoCo:** doors, flaps and vibrating units as rigid bodies with masses from the CAD model. Cases in `motion(p, parts)`,
  results `mbs_<name>_…`. The app checks for interference along the way on the real geometry.
- **Sheet metal:** Bent parts are created from one record as a 3D part and a flat pattern. On top there is a blank sheet, a laser DXF at 1:1
  and a check against common bending guide values. k-factor 0.4, please compare with your sheet metal shop.
- **Panels:** With `cutting_plan(p)` in the model you get a sheet with the layout of the raw panels.
- FEM and MuJoCo run with the nominal dimensions. The parameter test checks geometry, collision and bending rules.
- On Linux without a desktop gmsh needs `apt install libglu1-mesa libxft2 libxcursor1 libxinerama1`.

## Electronics and software

If a product contains electronics, `spec.json` gets two more sections. For everything else nothing changes, no agent more runs.

| Section | Contents |
|---|---|
| `electronics` | devices with their component in the housing and their current, supply voltages, states such as *operate* and *charge*, battery, signals with the pin of the controller |
| `software` | platform, functions including what happens on failures, settings with limits |

Three agents work with it. They run after the analysis and before the model, so that a part they miss still gets room in the housing:

1. The **electronics agent** writes `circuit.json`: parts with pins and nets, what conducts inside a switch, fuse or transistor, every wire with cross-section and colour, and what to measure before switching on for the first time.
2. The **software agent** writes the folder `software/`: logic, tests with a simulated device, installation guide. Only `hardware.py` may touch the device. The app writes `board.py` with pins and settings from the specification, so every pin exists only once.
3. The **electronics and software reviewer** takes part in the acceptance next to the two other reviewers. Its findings go back to the agent that can fix them, those on the housing to the code agent.

**What the app checks without a language model:**

- **Circuit:** every net wired, no short circuit in any state, no two sources against each other, no pin above its limit, also through a pull-up resistor. Peak current of every supply, fuse, switch and wire (8 A/mm², assumed), pull-ups for I2C and 1-Wire, defined level at inputs.
- **Current paths:** a requirement can say that in the state *charge* the port reaches the battery through the thermal cut-out, and does not reach the controller. The app opens each protective part and looks whether current still gets through.
- **Between the trades:** every device sits in a component, every signal is connected at exactly its pin, no pin is written as a fixed value in the program, every signal and setting is used.
- **Software:** the tests run in the same lock as the CAD code, without network and other files. Where the lock is missing (Windows, macOS without Docker) they do not run, and the requirement stays open. The name of a test contains the requirement it proves: `test_a57_…` belongs to A-57.

Requirements use the methods `circuit`, with a metric such as `elc_runtime_h` or with `paths`, and `software`. The rows `ERC` and `SW` stand for the circuit and all tests as a whole. If one of them is violated, the release for production is blocked.

The design page shows the tabs *Schematic*, *Electronics* and *Software*. Files: `schematic.svg`, `.pdf` and `.png`, `wiring.csv`, `electrical_parts.csv`, `software.zip`. Electronics can also be added later to a finished design, as a [change](#changing-the-specification).

**What stays with you:** nobody has measured anything. Compare the parts marked *unverified* with their data sheets, go through the measurements under *Before switching on for the first time*, and test every protection on the real device.
The agents only design up to 60 V DC. Mains voltage belongs in a finished power supply, lithium cells only as a pack with its own protection circuit.
Tests for safety, radio, electromagnetic compatibility and batteries are not included.

The example *Octopus night light* shows all of it. It takes about an hour and 13 GB of memory to calculate, less memory with `SPECPRODUCE_PROCESSES=2` in `.env`. Load it on the page *Examples*.

## Changing and reusing

- **Notes on the model:** On the design page click a part in the 3D model, write what should change, click more places, and send everything
  together. For each note the agent gets part, place and picture and changes only what is affected. The analysis does not run again. Then the app
  recalculates everything, a visual reviewer looks at the result, and the page shows which parts have changed. If a wish goes beyond single parts,
  the agent says so and asks for a new analysis.
- **What counts:** Each design has one specification in force. Notes, larger changes, uploaded code and *Write the code again* start from its version and are only proposals until you choose
  *Accept* on the design page, which lists what they change in the specification. If something else was accepted in the meantime, *Build again* repeats notes and larger changes on the new state.
  A version with other dimensions from the configurator is a variant and never becomes the standard by itself.
- **Larger change in words:** The analysis is adapted instead of rewritten. The app carries over subassemblies whose requirements do not change, without
  a language model, if they pass the tests.
- **Building on a project:** Choose a finished design when creating a project or design. Expert values, requirements, tests, calculations, code,
  knowledge base and parts come along, and only what changes is checked and built.
- **Short analysis:** Simple parts don't need three concepts. The agent decides for itself, or you set the scope with the design.
- **Interruption:** The conversation with the agent is saved to disk after every step (`v<version>_conversations/`). Restarting continues at the same point.

## Changing the specification

A slider only moves what the design already knows. For everything else, such as a roof, an opening or cut-outs that make a part lighter, the configurator has the form
*Add what the configurator cannot do yet*. It starts a change, following the idea of [OpenSpec](https://openspec.dev): first agree on the specification, then build.

1. **Propose.** Say what is missing. An agent reads the specification in force, measures the model and writes `proposal.md` (why and what), `design.md` (how, with calculations),
   `tasks.md` and `delta.yaml` (exactly what is added, modified and removed). It writes no code. Whatever you did not say becomes a question with an assumption.
2. **Review.** The page shows the change row by row. Answer the questions, ask for a revision, or edit the documents yourself. The app checks the delta: numbers, formulas,
   subassemblies, conflicts with other changes, and that every new option is tested.
3. **Build.** Only after *Approve and build* does the code agent implement the tasks. Subassemblies the change does not touch are carried over without a language model.
   Instead of the agent you can upload your own `model.py`.
4. **Try and accept.** The new option is already in the configurator, marked as not accepted. *Accept* makes the change part of the specification in force, *Discard* leaves everything as it was.
   *Revise* takes a built change back to the review. If another change was accepted in the meantime, *Review and build again* merges both first.

- **Options** are whole numbers from 0 to 1, shown as Yes and No, and are off by default, so the design without the option stays the same.
- **Scenarios** are requirements of the kind "when weatherproof is on and the intake is on top, then the free opening is at least 0.2 m²". The app really builds every scenario and measures it.
  FEM only runs for the values that are set, so build a version with the option switched on before you rely on its strength.
- Every option has to be switched over in at least one scenario, no matter whether it comes from the analysis, a note, an upload or a change.
- The reviewers get the approved change with your answers and pictures of up to four configurations, those of the change first. They can look at the others themselves.
- If the code agent adds a forgotten part, it is entered in the change, so you see it before accepting.
- Without an API key you write the documents and the code yourself. All checks are the same.
- Examples: the ventilation unit has the changes *Weatherproof with flat roof* and *Intake on top*, the snowboard binding has *Cut-outs in the foot holder*.

### Specifications folder

`openspec/` in the project folder holds everything needed to have code and 3D models written again. View it and download it as ZIP under *Specifications*.

```
openspec/
  README.md
  specs/<design>/            in force: spec.md to read, spec.json for machines, analysis.md, rules.json
  changes/<change>/          under discussion: proposal.md, design.md, tasks.md, delta.yaml, questions.yaml, specs/
  changes/archive/<date>-…/  accepted and discarded changes
tools/                       functions this project uses again and again
```

The Markdown files follow the OpenSpec format and pass `openspec validate --all --strict`. *Write the code again* starts a new version from the specification alone, without the old code.
It uses the rulebook of today and stops with a message if the specification no longer complies with it.

### Tools of the project

Agents save functions they would otherwise write again, such as a row of pockets or a rain hood, in `tools/<name>.py`. Later versions, changes and designs of the project import them with
`from tools.<name> import …`. Every version keeps its own copy, so an old model still builds after a tool has changed. Tools of a change reach the project only when the change is accepted.
Under *Tools* you can read, edit and add them. They run in the same locked process and under the same import list as `model.py`.

## Finding your way

- **Project:** a folder for one product, with its designs, parts, rules and knowledge. Its tabs *Overview*, *Configurator*, *Versions* and *Production* hold the work,
  *Specifications*, *Rulebook*, *Building blocks*, *Parts*, *Knowledge* and *Tools* hold what it rests on.
- **Configurator:** the sliders of a finished design. Every design brings one along. *Configurators* in the navigation lists all of them with their project, their published versions and their orders.
- **Published configurator version:** a fixed state of the configurator with a page of its own, see [Configurators and orders](#configurators-and-orders).
- **Order:** what users put together there. *Orders* in the navigation lists all of them, open requests first. Once released, every position is a *production order* under *Production*.
- **Version:** every state built from a design. *Versions* in the project lists them, newest first, with what created them and what is new. **In force** is the version whose
  specification counts. A variant from the configurator does not change that, a change does once you accept it.

**Language:** the switch at the top right chooses German or English and is remembered in the browser. Without a choice the browser language decides. Analyses, specifications and code
stay in the language in which they were written, the agents write English. How to add texts: [`frontend/README.md`](../frontend/README.md#texts-and-languages).

## Configurators and orders

SpecProduce is a configurator for configurators: you set up what others may adjust, and publish it.

1. **Set up.** *Configure the configurator* on the configurator page shows all dimensions in a table: visible or not, name, group, limits, step size, fixed values. It writes `configurator.yaml`,
   which can also be edited as text. Presets are saved on the configurator page, dependencies belong in the rulebook.
2. **Publish.** This is always a deliberate click. The published version keeps the version of the design, the fields and limits, and the rules of that day. If the project changes afterwards,
   the configurator page says what its users do not see yet. Only the version in force or a variant of it can be published, and only if every mandatory requirement is met.
3. **Order.** On the page of the published configurator, users set dimensions and add them to an order as a position with name and quantity. Limits and rules are checked again on the server.
   Each position is then built completely in the background: exact model, checks, drawings, bill of materials. The same configuration is only built once.
4. **Special wishes.** Users can add holes and cut-outs to a single position, by clicking the place in the model or by describing it. You decide in the setup table for which parts, up to which size
   and how close to an edge; parts that carry load can require your check at the release. The text field needs an API key: the language model (task *parts and data sheets*) only fills in the form, it writes no code,
   and the app checks its entries against your limits and shows them in the model. Every other wish goes along as text. The project settles it before the release, for example with a change.
5. **Request and release.** The user sends the order as a request, after that it is locked. You release it, give it back or decline it with an answer. At the release all positions become
   production orders, or none if something stands in the way. The process plan uses the machine park of that day.

**While a slider is pulled,** the browser stretches every part at once, with values the app works out once per version in the background. The exact model follows by itself a few seconds later and replaces it.
Only the exact model counts for checks, drawings and orders. The stretched one can be off by a few millimetres, and parts that a rule adds only appear with the exact model.

Versions built for an order never become the basis of anything else in the project and do not appear in the version list. *Take no new orders* closes an old configurator version, existing orders go on.
A project with orders cannot be deleted.

**Not built yet:** logins and groups. Everybody who can open the app can also publish and release, so it still belongs on your own machine only.

## Combining projects

*Combinations* in the top bar joins finished projects, like a ventilation unit on a base frame. The code is a part of its own, `studio/combining/`. Outside of it only the configurator page of a project knows it, through `combining/attached.py`.

**Connection types** are YAML files with two sides and the quantities they agree on. Three come along in `studio/combining/types/`, your own lie in `connection_types/` in the data folder. A type cannot be changed once it exists, because projects rely on it.

```yaml
name: Machine on base frame
sides: {machine: Machine, frame: Base frame}
quantities:
- {name: length, label: Length of the bearing surface, unit: mm, given_by: machine, op: "==", tolerance: 0.5}
- {name: load, label: Weight to be carried, unit: kg, given_by: machine, op: ">="}
```

**Connections** belong to a design, in `connections.yaml` or in the form under *Connections*. Both sides describe the same point and the same axes, each in the coordinates of its own model. The app places the models from that.

```yaml
connections:
- name: top
  label: Bearing surface for a machine
  type: machine_on_base_frame
  side: frame
  at: [0, 0, bearing_level]                                      # number, parameter, main dimension or formula
  states: {length: frame_length, load: load}                     # what this design states for each quantity
  follows: {length: length, load: round_up(load / 10) * 10}      # own parameter: formula of what the other side gives
```

`sets` fixes parameters as soon as something is connected, for example `own_base_frame: 0` at the ventilation unit.

**Attached inside a project.** The configurator of a project with connections offers what fits on each of them, for example *Base frame* and *Roof* at the ventilation unit. Choose one, and its fields, its rulebook and its model appear right there, and *Build everything* builds all of them. Behind it is an ordinary combination that belongs to this project, with one difference: it always follows the versions in force. *Only this project* leads back to the configurator without what is attached.

If two connections want different values for the same parameter, the page names both projects instead of picking one.

**What happens to a value.** The side named in `given_by` states it, the parameter of the other side follows, limits and rulebook of that project apply. Measured values such as the weight are only known after a build, so the project that gives them is built first. If two projects wait for each other, the page names both.

**Changes in a project** do not reach a combination of its own by themselves. It keeps version, fields, rules and connections of the day the project was added, until you click *Take over the changes from the project*. Projects in a combination cannot be deleted.

**Results** lie in `combinations/<number>/build/` in the data folder. The ZIP also has the documents of every project.

**Not built yet:** rings of connections, screws between two projects, publishing a combination as a configurator and ordering it. FEM and motion are calculated per project, not across the joint.

## Projects

A project is a folder under `data/projects/<short name>/`. Nothing is lost between two runs:

```
knowledge/                 Guidelines, standards, notes (Markdown, text, CSV, YAML)
parts/<article number>/    part.md and model.step
rulebook.yaml              Design rules: if, then, reason
tools/<name>.py            Functions used again and again
openspec/                  Specifications in force and all changes
designs/<number>/
  configurator.yaml        Groups, limits and presets of the configurator
  process_plan.yaml        Decisions of production planning
  v<version>/              analysis.md, spec.json, model.py, blocks/, specification.md, STEP, DXF, PDF, results
```

The agent reads knowledge, parts, machine park and the specifications of the other designs. What it knew at the time is stored with the version.

- **Configurator:** opens with the project and controls the parameters. New values give a new version without a language model and without cost.
- **Rulebook:** rules such as "table longer than 1500 mm, then at least one centre support", maintained in the app. The configurator sets the parameters
  accordingly and takes the change back when the condition no longer applies. The app checks rules on metrics (mass, FEM) on the finished model. Values may be
  formulas. The agents get the rules as `rules.json` and cannot continue if the specification violates them. Parts that only appear above a certain
  dimension carry `optional: true` in `spec.json`. Example: *Rope cross table with rulebook*. All limits there are **assumptions**.
  A parameter with whole numbers can have names for its values (`choices` in the specification, such as *Water coil* and *Electric heater*). The configurator then offers a list, and rules, notes and orders use the names.
  Rules also make the configurator more precise: *Do not offer this combination* (`forbid`) refuses entries that do not go together and tells the user why, *is not shown* (`hide`)
  removes fields that have no effect at the moment. Below every field the configurator says what the rules leave of it with the other entries.
  The overview shows the rules as a **tree**: each branch starts with the quantity that triggers it, and rules that set off other rules have them hanging below. *Table* lists them one by one.
  Above it the app names rules that do nothing (unknown quantity, limit outside the model, missing design), say the same twice or contradict each other for some settings. It tests 300 random settings for that.
  *Write a rule in one sentence* fills in the form with a language model (needs an API key). *Try out* compares 300 random settings and all presets with and without the rule, without building
  or saving anything. Published configurators keep the rules they were published with.
- **Building blocks:** parts, holes and options on top of `model.py`, one Python file each. The name of the function is the switch, its arguments are the fields of the configurator.

      from blocks import block, mm

      @block("Leash plate")
      def leash_plate(a, width=mm("Width of the plate", 40, 30, 60)):
          at = a.place("K03", side="-y", from_right=95, from_bottom=16)
          a.plate("Leash plate", at, width=width, height=20, thickness=4, material="Aluminium", density=2700)
          a.drill(at, d=6.5, count=2, spacing=width - 16)

  - `a.place` names a part, a side and the distance to its edges, so the place follows when the part grows. `a.drill`, `a.cutout`, `a.plate` and `a.add` (any build123d shape) work on it. Calculations, loops and conditions are
    normal Python, only a new part has to stand outside of loops so that it gets its own line in the bill of materials. `a.p` holds the dimensions of the base model.
  - A click in the model writes these lines or opens the line a hole comes from. The card changes plain numbers, everything else is changed in the editor. Drafts lie in `designs/<number>/blocks_draft/` and change nothing.
  - *Build and check* makes a version. The specification of the block (switch, fields, components, a requirement) follows from the code. The app builds the block at its smallest and largest dimensions, together with the other
    blocks and at the limits of all parameters, and measures collisions. Combinations that a rule forbids are left out. The version counts once you accept it.
  - *An existing part as an option:* the block declares `controls=["K10"]`, and `model.py` leaves the part and its holes out if `p["toe_strap"]` is 0. The app refuses to build as long as the part is still there.
  - The code runs in the same locked CAD process as `model.py`, with the same import list. When agents write the base model anew, the blocks go on top again, or the log says why they do not fit.
- **Building blocks written by AI:** a field on the same page. The agent (task *Writing code* under AI models) works in a folder of its own and may only write its own block, and `model.py` if the wish needs it. The app builds the result as set, smallest, largest
  and, if `model.py` changed, with the base model alone, and sends the agent back up to three times. It stops after 80 answers. The finished code becomes a draft, *Undo* restores the state before. One run per design at a time, *Stop* ends it. The cost is listed under the version in force.
- **Parts:** upload a STEP file with article number, material, purpose, processing and assembly note, as a form, as a finished `part.md`
  or as a suggestion from the agent. The parts in the ventilation unit are **dummy values**.
  - *Technical data* (`hole_spacing_mm: 31`) controls the design. In code: `from parts import load, data; load("K08"); data("K08")["hole_spacing_mm"]`.
    The app compares bounding dimensions (`length_x_mm`, `width_y_mm`, `height_z_mm`) and diameters (names ending in `_d_mm`) with the STEP file.
  - *Exchange group:* articles of the same group can be chosen in the configurator. Hole patterns and distances follow, and the check reports what does not fit.
  - Example: linear axis, eight articles with values from data sheets. The STEP models there are simplified rebuilds.
- **Machine park:** `data/machine_park.yaml`, editable in the app. The bundled version contains **sample values**. After entering
  your own machines set `example: false`.
- **Production:** process plan with a workstation per step. The release freezes it as an order. It is **blocked as long as a mandatory requirement is violated or was not
  measured**, and the page lists which ones. Requirements that only a person can judge (physical tests, visual checks without a result) have to be confirmed by hand, and the
  order records that.
- **Show the analysis first:** stops after stage 1 until you release it.

## Importing a finished model

Under *Overview*, *Import a finished model*, a STEP file, optionally with DXF drawings, becomes a configurator:

1. **Measure**, without a language model: parts, outlines, holes and positions from the STEP file, dimensions and texts from the DXF. Dimensions that don't exist on the model are reported.
2. **Rebuild:** The agent writes parametric code and a specification. If you already have `model.py` and `spec.json`, upload them instead.
3. **Compare:** For every version the app also builds the model with the dimensions of the original and compares it body by body, limit 0.1 mm. It compares corners,
   edge centres, face centres and volume, not every point of the surface. Deviations can be permitted with a reason, and the comparison can be ended.

No STEP or DXF file says which dimensions grow along and which loads act. That belongs in the task, otherwise it is an assumption. Everything about it is stored per version in `original/`.
Example: *Table from STEP and DXF*, rebuilt without looking at the code of the rope cross table, then extended by centre support, second rope cross and rules.

## Continuing by hand

*Edit manually* on the design page:

- **Hole or cut-out:** click in the 3D model and enter the distance to the edge. It is stored in `hand.json`, applied again after every build and
  appears in drawing, flat pattern and laser DXF. Only flat faces along the axes.
- **Inventor:** download a part as STEP, edit it, keep the origin, upload the STEP file. If the generated part changes later because of new dimensions,
  the generated one applies again and the check reports the conflict. For sheet metal add the new flat pattern as PDF and DXF.
- **Replace a drawing:** your own DXF or PDF, applies to this version only.

## Interface to the terminal

[`interface/INTERFACE.md`](../interface/INTERFACE.md) describes responsibilities, process and open points, `/api/v1/openapi.yaml` the fields. To try it out:

```
SPECPRODUCE_URL=http://127.0.0.1:8000 SPECPRODUCE_TOKEN=<content of data/interface_token> .venv/bin/python interface/example_terminal.py runserver 8002
```

`./start.sh --terminal 192.168.1.20:8001` opens only this interface in the local network, unencrypted.

## Limits

- The drawing is a draft without geometric tolerances and surface details. The FEM knows no contact, no buckling,
  no welds and no fatigue. It does not replace a certified verification.
- The agent code runs in its own process with an import list and a time limit. On Linux and in the container the process is also locked in (`studio/cad/sandbox.py`): no network,
  no files apart from Python and its job folder, no access to other processes. Windows and macOS do not offer this lock, use Docker there.
- The code supplies both the model and most of its measured values. The lock keeps it away from your data, but not from measuring wrongly. The formulas and load cases in `model.py`
  are also written by the agent, so read them before you build something that has to carry a load.
- The answers of the agents in the example *Snowboard strap binding* were written by Claude in advance. It is a demo of the change workflow, not a tested sports device.
- The same goes for the electronics and software agents in the example *Octopus night light*. Its circuit and software were checked on paper and with a simulated device, nobody has built it. It is not a certified baby monitor.
- The example *Baby sock comfort temperature pod* comes from a real agent run. Nobody has built or tried it. It is not a medical device and not a baby monitor. Its page lists what the reviewers still object to.
- Apart from the admin the server has no login, and it is only reachable on your own machine. Do not expose it to a network.
- With Anthropic, Claude Opus 5.6 requires a data retention of 30 days.

## Structure

Modules, their order and interfaces: [ARCHITECTURE.md](../ARCHITECTURE.md). `studio/jobs/` long work with or without message broker, `studio/storage/` large files with or without bucket, `studio/design/versions.py` creating versions.

`studio/ai/prompts.py` method, `studio/ai/agents.py` deep agents, `studio/ai/tools.py` their tools, `studio/cad/image.py` pictures without a graphics card, `studio/pipeline/workflow.py` the three stages, `studio/design/extract.py` what a step gets to read,
`studio/ai/conversation.py` saved conversations, `studio/design/memos.py` notes on the model, `studio/cad/memento.py` cache of the calculation run, `studio/spec/specification.py` schema,
`studio/engine/parts.py` parts library, `studio/spec/configurator.py`, `studio/orders/publishing.py` with `studio/web/order_views.py` published configurators and orders, `studio/spec/rulebook.py` with `studio/cad/rules.py` rulebook, `studio/spec/rule_overview.py` its tree and check, `studio/production/production.py` machine park, process plan and release, `studio/ai/costs.py` tokens and dollars per step, `studio/engine/execution.py` starts the CAD process, `studio/cad/sandbox.py` locks it in, `studio/engine/postprocessing.py` manual work,
`studio/electronics/circuit.py` circuit and its checks, `studio/electronics/schematic.py` draws it, `studio/electronics/software.py` software folder with `studio/cad/software_test.py`, `studio/electronics/controls.py` joins both with workflow and pages, `studio/design/changes.py` changes to a specification, `studio/design/specs.py` specifications folder, `studio/design/building.py` with `studio/web/block_views.py` and `studio/cad/blocks.py` building blocks, `studio/pipeline/block_writer.py` the agent that writes them, `studio/engine/toolbox.py` tools of a project, `studio/combining/` connections between projects with `studio/cad/combine.py` for the joined model, `studio/design/rebuild.py` importing finished models, `studio/web/api.py` interface, `studio/design/overview.py` which versions and configurators belong together, `studio/wording.py` German texts for what Python writes, `studio/cad/` everything that runs in the CAD process. User interface: HTMX and Tailwind CSS, see [`frontend/README.md`](../frontend/README.md).
Tests: `python manage.py test` (without API calls).
