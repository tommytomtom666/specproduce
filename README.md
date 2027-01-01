<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo.svg" alt="SpecProduce" width="420">
  </picture>
</p>

<p align="center">
  <img src="docs/images/spec-to-3d.jpg" alt="The engineering platform that turns text into 3D CAD models: a written specification of a linear axis on the left becomes a line drawing and then a finished 3D model on the right" width="100%">
</p>

<p align="center">
  <b>You describe a part or a machine. AI agents engineer it. You get STEP, DXF, drawings and a bill of materials, for devices with electronics also schematic, wiring list and software.</b><br>
  And every design becomes a configurator that you set up, publish and take orders with, without writing a line of code. If you want to, you add your own.<br>
  For brackets, furniture, machine axes or whole units: SpecProduce is not tied to one product.
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-0b5d5e">
  <img alt="Django 6.1" src="https://img.shields.io/badge/Django-6.1-0b5d5e">
  <img alt="CAD: build123d" src="https://img.shields.io/badge/CAD-build123d-0b5d5e">
  <img alt="Agents: Kimi K3.1 Pro and Claude Opus 5.6" src="https://img.shields.io/badge/Agents-Kimi_K3.1_Pro_%2B_Claude_Opus_5.6-c8501e">
  <img alt="Runs in Docker" src="https://img.shields.io/badge/Docker-compose_up-18262b">
</p>

<p align="center">
  <a href="https://tommytomtom666.github.io/specproduce/">Website</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#a-configurator-for-configurators">Configurators</a> ·
  <a href="#step-by-step-extend-your-configurator">Step by step</a> ·
  <a href="#the-platform">The platform</a> ·
  <a href="#sample-projects">Sample projects</a> ·
  <a href="#security">Security</a> ·
  <a href="docs/HANDBOOK.md">Handbook</a>
</p>

<p align="center">
  <a href="https://github.com/tommytomtom666/specproduce/raw/main/docs/video/specproduce.mp4"><img src="docs/images/teaser.gif" alt="The configurator rebuilds a table for new dimensions" width="860"></a><br>
  <a href="https://github.com/tommytomtom666/specproduce/raw/main/docs/video/specproduce.mp4"><b>▶ Download the video tour</b></a> (2:07 min, 12 MB, with sound and subtitles)
</p>

**Two tools in one:**

| | 💬 Text to CAD | 🎚️ A configurator for configurators |
|---|---|---|
| **You start with** | a description in words, or a finished STEP model | a finished design |
| **You decide** | what the product must be able to do | what others may adjust, how far, and which rules apply |
| **You get** | a tested, parametric 3D model with drawings and bill of materials | a configurator with a page of its own, where orders are put together |
| **Language model** | writes requirements and code | not needed, new sizes cost no tokens |

## Why SpecProduce?

Asking a language model for a 3D model is quick. Whether the result fits, holds and can be built, nobody knows afterwards.
So SpecProduce makes its agents work like an engineering office: requirements first, then concepts, then calculations, then geometry.
**Every requirement gets a test from the start**, and the finished model is measured without a language model. As long as a mandatory requirement
is not met, the version cannot be released for production.

What comes out is not a frozen mesh but readable, parametric Python code. After that, new dimensions don't cost a single token.

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) with Compose 2.24 or later.

```bash
git clone https://github.com/tommytomtom666/specproduce.git
cd specproduce
cp .env.example .env        # add your API key now or later
docker compose up --build
```

Then open **http://127.0.0.1:8000**. It starts empty. Under *Examples* you load the sample projects you want to look at, one by one.
Their models are calculated on your machine in the background, from about a minute for the mounting bracket to an hour for the octopus night light. The ventilation unit needs about 11 GB of memory.

| | |
|---|---|
| **API key** | From [OpenRouter](https://openrouter.ai/keys), it covers all models. A key from the [Claude Console](https://platform.claude.com) is enough if you only choose Claude models. Only needed for new designs. Examples, configurator, checks and export work without one. After changing `.env`, run `docker compose up -d`. |
| **AI models** | Kimi K3.1 Pro writes specifications and researches, Claude Opus 5.6 writes the code. Choose another model per task in the admin at `/admin/`. Create the account for it once: `docker compose exec specproduce python manage.py createsuperuser` |
| **Projects** | Live in the Docker volume `data` and survive restarts and updates. `docker compose down -v` deletes them. |
| **Another port** | `SPECPRODUCE_PORT=8080` in `.env` |
| **Apple Silicon** | Runs emulated as x86_64 and therefore slower, because gmsh for Linux only exists that way. Starting without Docker is faster there. |
| **Without Docker** | `./start.sh`, or `start.bat` on Windows, with Python 3.12 or [uv](https://docs.astral.sh/uv/) |

## How it works

```mermaid
flowchart LR
  T["💬 Your description"] --> A
  subgraph KI["With a language model"]
    A["<b>1 Analysis</b><br/>requirements, concepts,<br/>calculations"] --> X["<b>Circuit and software</b><br/>only if the product<br/>has electronics"] --> C["<b>2 Code</b><br/>coarse model, subassemblies,<br/>final assembly"]
    P["🔍 Independent<br/>review agents"] -.-> A
    P -.-> C
    P -.-> X
  end
  C --> M["<b>3 Model</b><br/>build, measure,<br/>simulate, export"]
  M -- "test failed" --> C
  M --> E["📐 STEP · DXF · PDF<br/>bill of materials<br/>schematic · software"]
  E --> K["🎚️ <b>Your configurator</b><br/>set up, publish"] --> O["🛒 <b>Orders</b><br/>several sizes"]
  O -- "new dimensions, no AI" --> M
```

The process follows the V-model: down the left side from coarse to fine, up the right side every level is tested against what was required on the left.
Review agents look at the result with an empty memory and are not allowed to change anything.

## A configurator for configurators

Most product configurators are programmed for one product. In SpecProduce the design itself brings one along, and you only set it up:

1. **Set it up.** Choose in a table which dimensions users see, what they are called, and how far each may go. Save presets such as "size 43".
2. **Add rules.** "A table over 1500 mm gets a centre support." The [rulebook](docs/HANDBOOK.md#projects) adjusts the rest by itself and tells the user why. Rules can also rule out combinations and hide fields. Try each one out before you save it.
3. **Publish.** The configurator gets a page of its own with a version number. It stays exactly as published, even while you go on developing the design.
4. **Take orders.** Users put several positions into one order, such as 10 × size 43 and 5 × size 44. Each position is built and checked as an exact model and brings its own drawings and bill of materials.
5. **Leave room for wishes.** "One more hole here, please." Users click the place or describe it, within the limits you set for each part. Bigger wishes reach you as text with the order.
6. **Release.** The order reaches you as a request. You release it, and every position becomes a production order with process plan.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/configurator_setup.png" alt="Table in which the fields of a configurator are set up: visible, name, group, limits, step size"><br>
<b>Setting up a configurator.</b> Which fields, which names, which limits.</td>
<td width="50%" valign="top"><img src="docs/images/order.png" alt="Order with two sizes of a snowboard binding, each with dimensions, documents and bill of materials"><br>
<b>An order made with it.</b> Two sizes of the same binding, each with its own documents.</td>
</tr>
</table>

"Publish" means a page inside the app, which runs on your machine. There is no login for outside users yet, so do not put it on the internet.

## Step by step: extend your configurator

A new plate, one more hole, a part that can be switched off: that is a **building block**, a small Python function on top of the finished model. You click it together, write it yourself or have the AI write it, and it becomes a switch in the configurator.
Clicking and writing yourself need no language model and no API key.

<p align="center">
  <a href="https://github.com/tommytomtom666/specproduce/raw/main/docs/video/building-blocks.mp4"><img src="docs/images/building_blocks.gif" alt="A click on the side wall of a snowboard binding adds a plate, its width becomes a field, and the code follows" width="860"></a><br>
  <a href="https://github.com/tommytomtom666/specproduce/raw/main/docs/video/building-blocks.mp4"><b>▶ Download the how-to video</b></a> (1:35 min, 13 MB, with sound and subtitles)
</p>

To follow along, open the sample project *Snowboard strap binding* and the tab **Building blocks**.

**1. Click the place.** Click the side wall, choose *Plate with screws*, call it "Leash plate" and press *Add*. The app writes the function, and the preview shows the plate:

```python
from blocks import block, count, mm


@block("Leash plate")
def leash_plate(a):
    at = a.place("K03", side="-y", from_right=95, from_bottom=16)
    a.plate("Leash plate", at, width=40, height=20, thickness=4, material="Aluminium EN AW-6061", density=2700)
    a.drill(at, d=6.5, count=2, spacing=24)
```

The place is measured from the edges of the part, so it stays right when the binding gets longer.

**2. Turn a number into a field.** The button ↔ beside *Width* asks for a name and limits. In the code the number becomes an argument of the function. You can also type it yourself:

```python
def leash_plate(a, width=mm("Width of the plate", 40, 30, 60)):
```

**3. Calculate.** The holes should move along with the width, so write a formula instead of the 24: `spacing=width - 16`. Everything you know from Python works here, including loops and conditions.

**4. Try it out.** Choose *smallest* or *largest* and press *Try out*. If something does not fit, the app marks the line and says why. With a smallest width of 20 mm the two holes would run into each other, with 30 mm they fit.

**5. Make an existing part optional.** Click the toe strap, open *Change this part itself* and create a switch. The strap comes from the base model, so `model.py` has to leave it out when the switch is off:
`"K10": [t] if p.get("toe_strap", 1) else []`, the same for its screws and its buckle. As long as the part is still there, the app refuses to build and tells you which one it is.

**6. Build and check.** The app makes a new version from your drafts. It builds every block at its smallest and largest dimensions and together with the others, and tests the design at the limits of all parameters. Look at the list of what is new and press *Accept*.
Until then nothing changes in the configurator.

**7. Say what goes together.** Dependencies belong in the rulebook. The plate needs a solid wall, so: if `cutouts` = 1 and `leash_plate` = 1, *do not offer this combination*.

**8. Publish.** The switch "Leash plate" now stands in the configurator, its width appears as soon as it is on, and in the bill of materials the plate has its own line.

| What you want | Where it goes |
|---|---|
| Hole, cut-out, plate, any extra part | Building block, `blocks/<name>.py` |
| Change the shape of an existing part | Base model, `model.py` |
| "If this, then that", limits, combinations that are not offered | Rulebook, by form or from [one sentence](#rules-from-one-sentence) |
| Another product underneath, on top or beside it, such as a base frame or a roof | [Plug projects together](#plug-projects-together) |
| A new function that changes several parts | [Change by specification](docs/HANDBOOK.md#changing-the-specification) |
| Names, groups and limits of the fields users see | Configurator setup |
| One hole for one customer | Special wish in the order, no code |

### Building block or rule?

**A building block makes something possible. A rule decides when it applies.** If the model lacks something, take a building block. If it is there but should depend on something else, take a rule.

| | Building block | Rulebook |
|---|---|---|
| **Question** | What can the product have? | When does it get it, how much of it, and with what? |
| **What it does** | Adds a part, hole or cut-out, with a switch and fields of its own | Sets fields that already exist, rules out combinations, hides fields, and checks results such as mass or strength |
| **Shape** | Brings new geometry | Adds none of its own, only uses what the model can already do |
| **Applies to** | One design | The whole project, or one design |
| **In force** | After building, checking and accepting a new version | As soon as you save. Published configurators keep the old rules |
| **Written by** | Click, Python or AI | Form, or one sentence to the AI |

| You want | Take |
|---|---|
| "One more holder on the side wall" | Building block |
| "The holes should move with the width of the holder" | Formula inside the building block, it only concerns this one part |
| "The holder does not go with cut-outs" | Rule, it connects two fields |
| "Above 1500 mm a centre support" | Rule, if the model already has a field for supports. If not, first a building block, then the rule |
| "No part heavier than 25 kg" | Rule, checked on the finished model |

Often you need both, one after the other: the leash plate above is a building block, "not together with cut-outs" is the rule for it. If a rule asks for something the model does not have, the rulebook page says that it has no effect.

### Have it written by AI

Describe the building block in the field **Have it written by AI**: "a holder for an action camera on the side of the foot holder, two M5 screws, width adjustable from 30 to 50 mm".
Click a face first if the place matters. The AI writes the Python code, builds the model at the set, smallest and largest dimensions, reads errors and collisions, looks at the picture and corrects its code.

- **Write new building block** or **Change** the open file. After a change you see the changed lines.
- **Have the AI repair it** appears when your own code does not build.
- The result is a draft with a short explanation of what the AI assumed. **Undo** brings back what was there before. It counts once you have built and accepted it.
- It can use everything build123d offers, reshape existing parts and adapt `model.py` when a part of the base model is to become optional. The code runs only in the locked CAD process, like all generated code.

This needs an API key and costs tokens, the page shows how much. The marking on the lid of the [baby sock sensor](studio/example/11_baby_sock_sensor/README.md) was written and changed this way in a real run.

### Rules from one sentence

In the rulebook, write for example "tables below 500 mm in height may not be wider than 800 mm". The AI fills in the form, you check it and save. *Try out* compares 300 random settings and all presets with and without the rule, without building anything.
The overview shows all rules [as a tree](#configure-and-change) and warns about rules that do nothing or contradict each other. Filling in the form yourself needs no API key.

### For developers

The app is made of modules with a fixed order, and each one can be exchanged without touching the ones below it: language model per task, connection types, message broker, file storage. [ARCHITECTURE.md](ARCHITECTURE.md) shows how.

**Not possible yet:** stretching an uploaded STEP part by a field. Uploaded parts can be used as they are in the parts library.
The [handbook](docs/HANDBOOK.md#projects) lists all functions of a building block.

## Plug projects together

Each project is a building brick. A base frame, a ventilation unit or a motor console is designed, checked and maintained by itself, and a **combination** joins them step by step.

1. **Connection type.** The contract between two sides, for example *machine on base frame*: which quantities they agree on, who gives each of them, and how the other side is compared with it. Two types come along, you can add your own.
2. **Connection.** In the project, under *Connections*, you say which side it takes, where the place is, which values it states and which of its own fields follow the other side. It never names the other project, so every project with the matching side can take its place.
3. **Combination.** Start with one project and attach others to its free connections. Dimensions travel through the connection, then the rulebook of the receiving project applies as if somebody had typed them in. If something does not fit, the page says which project and why.
4. **Build everything.** Every project is calculated with all its own checks. Then the app joins the models, looks for interference between them and writes STEP, drawing and one bill of materials.

**Or right inside the project:** the configurator of the ventilation unit offers base frame and roof at its free connections. Choose one and its fields appear there too, with one 3D model and one build for everything.

There are no rules across projects on purpose: you can swap or change one brick without touching the others. A combination keeps the versions it was built with until you take over the changes.
Details are in the [handbook](docs/HANDBOOK.md#combining-projects).

## The platform

SpecProduce covers the way from the first sentence to the job on the shop floor, for a single bracket as well as for an assembly of several hundred parts.

| Step | What you can do |
|---|---|
| **Specify** | Describe the task in words. Add guidelines and notes to the knowledge base, your own design rules to the rulebook, and purchased parts with STEP file and data sheet values to the parts library. Or start from a finished STEP model. |
| **Engineer** | Agents write requirements, compare three concepts, calculate, and build from the coarse model to the final assembly. Independent agents review the result. If the product has electronics, one agent draws the circuit and another writes the software. The app shows what each agent costs. |
| **Verify** | Requirements are measured, calculated or simulated: dimensions, collisions, strength, heat, motion, bending rules, circuit, software. In the 3D view you measure distances, holes and angles yourself. What needs a real test is listed. The design is also tested at the limits of its parameters. |
| **Configure** | Change dimensions, swap purchased parts, save presets. Rules apply by themselves. |
| **Combine** | Plug projects together at their connections, each with its own configurator and rulebook, and build them as one assembly. |
| **Publish** | Set up which fields users see, publish the configurator as a fixed version with its own page, and collect orders with several sizes. |
| **Change** | Write notes on the 3D model, add a new option by specification, add a building block by click or in Python, place a hole by hand, or edit a part in Inventor via STEP. Every version is kept. |
| **Produce** | STEP, STL, DXF and PDF, bill of materials, flat patterns, cutting plan, and a process plan for your machine park. An interface passes released orders on to other software. |

### Design and verify

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/checks.png" alt="Linear axis beside its list of requirements with target, actual value and result"><br>
<b>Requirements with proof.</b> Each requirement shows target, actual value and result. What the app cannot judge is marked for you to check.</td>
<td width="50%" valign="top"><img src="docs/images/fem.png" alt="FEM result"><br>
<b>Strength, heat, motion.</b> FEM with gmsh and scikit-fem, doors and flaps in MuJoCo. The results count as the test of a requirement.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/images/explosion.png" alt="Exploded view of the ventilation unit"><br>
<b>Large assemblies.</b> About 310 parts in the ventilation unit, with bill of materials and collision check. Explode and section it in the browser.</td>
<td width="50%" valign="top"><img src="docs/images/rebuild.png" alt="Rebuild of a table from STEP and DXF"><br>
<b>STEP becomes parametric.</b> Upload a finished model, have it rebuilt, and compare it with the original body by body.</td>
</tr>
</table>

**Housing, circuit and software from one specification.** Devices, voltages, pins and settings stand in the same specification as the dimensions. A board without room in the housing,
a pin that circuit and software use differently, or a fuse that the current can bypass shows up in a check, not on the workbench. The app follows the current through switches and fuses, compares voltages, loads and
wires, and runs the tests of the generated software with a simulated device. All of this happens on paper: **nothing is measured on real hardware**, so the app also lists what to measure before switching on for the first time.
A project without electronics stays as it is.

<img src="docs/images/electronics.png" alt="Octopus night light: schematic on the left, way of the current, devices and signals on the right" width="100%">

### Configure and change

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/configurator.png" alt="Configurator with rulebook"><br>
<b>Configurator and rulebook.</b> Drag a slider and the model rebuilds. Rules such as "a table over 1500 mm gets a centre support" apply by themselves.</td>
<td width="50%" valign="top"><img src="docs/images/linear_axis.png" alt="Linear axis with swappable purchased parts"><br>
<b>Real purchased parts.</b> Upload STEP and data sheet values, swap the motor in the configurator, and the hole pattern follows.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/images/notes.png" alt="Two numbered notes on the 3D model of a table"><br>
<b>Notes on the model.</b> Click a part, write what should change, and send all notes together. The agent changes only what is affected.</td>
<td width="50%" valign="top"><img src="docs/images/manual_edit.png" alt="Form for placing a hole on the carriage plate"><br>
<b>Editing by hand.</b> Click the place for a hole or cut-out. It keeps its distance to the edge in every later version and appears in the drawing.</td>
</tr>
</table>

<img src="docs/images/rulebook_tree.png" alt="Rulebook of a table as a tree: above 2000 mm in length the top is split, and a split top needs two centre supports" width="100%">

**Rulebook as a tree.** You see which dimension triggers what, and which rule sets off the next one. The app warns about rules that do nothing or contradict each other.

**Grows after it is finished.** When a slider is not enough, describe what is missing: "a flat roof if the unit is weatherproof". An agent writes the change as a specification
you review first, following [OpenSpec](https://openspec.dev). Then it is built, tested and becomes an option in the configurator. All specifications end up in one folder from which
code and parts can be written again, and functions that keep coming back collect in the project's tool folder.

<img src="docs/images/change.png" alt="Review of a change: proposal, questions and assumptions" width="100%">

### Produce

<table>
<tr>
<td width="50%" valign="top"><img src="docs/images/drawing.png" alt="Assembly drawing"><br>
<b>Drawings and cutting.</b> Sheets for the assembly and single parts, laser DXF for sheet metal, a cutting plan for panels.</td>
<td width="50%" valign="top"><img src="docs/images/process_plan.png" alt="Process plan of a table with workstations, times and release"><br>
<b>Process plan and release.</b> Work steps with workstation, time and documents. The release is blocked as long as a mandatory requirement is violated or not measured. Machines and times are sample values until you enter your own.</td>
</tr>
</table>

The [handbook](docs/HANDBOOK.md) describes every function in detail.

## Sample projects

Twelve projects come with SpecProduce, from a single part to a complete device. Each one shows a different function.
The [examples folder](studio/example) has a page for each with specification, drawings, bill of materials and check results. On the [website](https://tommytomtom666.github.io/specproduce/#samples) you can turn the models in 3D.

<table>
<tr>
<td width="50%" valign="top"><a href="studio/example/12_base_frame/README.md"><img src="docs/images/samples/base_frame.jpg" alt="Ventilation unit floating above an orange base frame, thin lines show where the two projects join"></a><br>
<b>Base frame for machines: plug projects together.</b> A project with its own configurator and rulebook. Connected to the ventilation unit, it takes over length, width, supports and weight. Above 2400 mm its rulebook adds a third foot per side, above 350 kg a thicker sheet. <a href="studio/example/12_base_frame/README.md">All results</a></td>
<td width="50%" valign="top"><img src="docs/images/combination.png" alt="Configurator of the ventilation unit with attached base frame and roof, 3D model on the left, lists for the components on the right"><br>
<b>All in one configurator.</b> The ventilation unit with attached base frame and roof. Type of unit, fan, heat exchanger and filter are lists. What a connection decides is shown, not asked again.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="studio/example/13_unit_roof/README.md"><img src="docs/images/samples/unit_roof.jpg" alt="Flat roof with a rain hood over its opening, floating above a ventilation unit"></a><br>
<b>Weather roof for machines: a cut-out where the machine needs it.</b> The machine gives length, width and the place of its air intake, the roof makes the opening with upstand, sleeve and hood. Its rulebook sets the rails by width and snow load. <a href="studio/example/13_unit_roof/README.md">All results</a></td>
<td width="50%" valign="top"></td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top"><a href="studio/example/9_snowboard_binding/README.md"><img src="docs/images/samples/snowboard_binding.jpg" alt="Two snowboard bindings side by side, the right one with cut-outs in the foot holder"></a><br>
<b>Snowboard binding: change by specification.</b> Left the finished design, right the same binding after the wish for cut-outs in the foot holder. The change was written as a specification following <a href="https://openspec.dev">OpenSpec</a>, reviewed, built and measured: 159 g lighter. Now it is an option in the configurator. The AI answers were written in advance. It is a demo, not a tested sports device. <a href="studio/example/9_snowboard_binding/README.md">All results</a></td>
<td width="50%" valign="top"><a href="studio/example/6_linear_axis/README.md"><img src="docs/images/samples/linear_axis.jpg" alt="Two linear axes with different stepper motors"></a><br>
<b>Linear axis: swap purchased parts.</b> In front with a NEMA 17 motor, behind with a NEMA 23. Hole pattern, plate and axis height follow the data sheet of the motor. <a href="studio/example/6_linear_axis/README.md">All results</a></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="studio/example/7_rule_table/README.md"><img src="docs/images/samples/rule_table.jpg" alt="A short table in front of a long one with centre supports and a split top"></a><br>
<b>Rope cross table with rulebook: rules that apply by themselves.</b> Set to 2400 × 800 mm, the table gets two centre supports, a split and thicker top and a second rope cross from the rulebook. <a href="studio/example/7_rule_table/README.md">All results</a></td>
<td width="50%" valign="top"><a href="studio/example/8_table_rebuild/README.md"><img src="docs/images/samples/table_rebuild.jpg" alt="Line drawing of the uploaded table next to a smaller rebuilt table"></a><br>
<b>Table from STEP and DXF: finished models become parametric.</b> The lines show the uploaded STEP file. From it came code that can be adjusted, here as a coffee table. <a href="studio/example/8_table_rebuild/README.md">All results</a></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="studio/example/4_rope_cross_table/README.md"><img src="docs/images/samples/rope_cross_table.jpg" alt="Table with its panels laid out as in the cutting plan"></a><br>
<b>Rope cross table: cutting plan and drawings.</b> All panels of the table fit on one raw board of 2500 × 1250 mm. The cutting plan shows how, for a build with nothing but a saw. <a href="studio/example/4_rope_cross_table/README.md">All results</a></td>
<td width="50%" valign="top"><a href="studio/example/1_mounting_bracket/README.md"><img src="docs/images/samples/mounting_bracket.jpg" alt="Three mounting brackets in different sizes"></a><br>
<b>Mounting bracket: new dimensions without AI.</b> One parametric code, three sizes. The configurator rebuilds the part without a language model. <a href="studio/example/1_mounting_bracket/README.md">All results</a></td>
</tr>
<tr>
<td width="50%" valign="top"><a href="studio/example/5_spirulina/README.md"><img src="docs/images/samples/spirulina.jpg" alt="Spirulina unit with open hood, paddle wheel and harvest tray"></a><br>
<b>Spirulina unit: designed by the agents, moved in simulation.</b> Agents wrote analysis and code from a short description. MuJoCo checks that the hood opens and the paddle wheel turns. <a href="studio/example/5_spirulina/README.md">All results</a></td>
<td width="50%" valign="top"><a href="studio/example/3_ventilation_unit/README.md"><img src="docs/images/samples/ventilation_unit.jpg" alt="Ventilation unit with open doors, filter and fan"></a><br>
<b>Ventilation unit: large assemblies with collision check.</b> About 310 parts for 2500 m³/h, with bill of materials, FEM and heat calculation. A flat roof, an intake on top and the option without its own base frame were added later as changes. <a href="studio/example/3_ventilation_unit/README.md">All results</a></td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top"><a href="studio/example/10_octopus_night_light/README.md"><img src="docs/images/samples/octopus_night_light.jpg" alt="Night light in the shape of an octopus with a camera below the mouth, eight curled arms and a round head"></a><br>
<b>Octopus night light: mechanics, circuit and software together.</b> A battery device for a nursery with Raspberry Pi, camera, microphone and dimmable light. Two thermal cut-outs protect the battery even if the software hangs.
The answers of the electronics and software agents were written in advance, the checks ran for real. <a href="studio/example/10_octopus_night_light/README.md">All results</a></td>
<td width="50%" valign="top"><img src="docs/images/samples/octopus_schematic.png" alt="Part of the schematic: battery, changeover switch, charging port, thermal cut-out and Raspberry Pi"><br>
<b>What comes with it.</b> <a href="studio/example/10_octopus_night_light/circuit.json">Circuit</a> with 26 parts, wiring list, 30 software tests and the <a href="studio/example/10_octopus_night_light/software">program</a> with installation guide.
Nobody has built the device yet. It is not a certified baby monitor and does not replace supervision. Calculating it takes about an hour and 13 GB of memory, so it runs next to your other builds.</td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top"><a href="studio/example/11_baby_sock_sensor/README.md"><img src="docs/images/samples/baby_sock_sensor.jpg" alt="Flat sensor pod next to its fabric pocket, beside it taken apart with battery, circuit board and temperature sensors"></a><br>
<b>Temperature sensor for baby socks: a complete agent run.</b> Specification, circuit, program for sensor and phone page, and the 3D model come from one real run with Kimi K3.1 Pro and Claude Opus 5.6.
Nobody has built it yet. It is not a medical device and not a baby monitor. <a href="studio/example/11_baby_sock_sensor/README.md">All results</a></td>
<td width="50%" valign="top"><a href="https://tommytomtom666.github.io/specproduce/examples/baby-sock-sensor/"><img src="docs/images/baby_sock/configurator.gif" alt="Configurator of the sensor: a marking on the lid is switched on and changed"></a><br>
<b>Written by AI, changed in the configurator.</b> The marking on the lid is a building block that the AI wrote and then changed on request. <a href="https://tommytomtom666.github.io/specproduce/examples/baby-sock-sensor/">Film and steps of the run</a></td>
</tr>
</table>

### An example from a real agent run

From "a spirulina factory for the home, for the garden" and a few expert values, the agents developed a unit with tank, paddle wheel, hood and
harvest station, **in 59 minutes for 11.21 dollars**. It is included as an example together with its log (translated from German). The baby sock
sensor also comes from a real run. Claude wrote the analysis and code of the other examples in advance.

## Tech stack

| Area | Building blocks |
|---|---|
| Agents | LangChain Deep Agents. Kimi K3.1 Pro and Claude Opus 5.6 by default, adjustable per task |
| CAD | Python, build123d (Open CASCADE), ezdxf |
| Simulation | gmsh, scikit-fem, MuJoCo |
| Interface | Django, HTMX, Tailwind CSS, three.js, CodeMirror |
| Storage | Project folders and SQLite. In Docker large files go to an S3 bucket (SeaweedFS, or your own MinIO). All on your machine |
| Long work | In Docker Celery workers with Valkey as message broker, otherwise threads of the app |

The code is split into modules with fixed interfaces, see [ARCHITECTURE.md](ARCHITECTURE.md).

Tests, without API calls:

```bash
docker compose run --rm -e SPECPRODUCE_DATA=/tmp/test specproduce python manage.py test
```

## Security

> [!WARNING]
> **Do not expose this to a network.** Apart from the admin for the AI models SpecProduce has no login, and it runs code written by a language model. That is why the port is
> bound to `127.0.0.1`.

The container runs without root, with a read-only file system and without Linux capabilities. Inside it, every CAD process with generated code is
locked in before the first line runs (Landlock and seccomp): no network, no other files than Python and its own job folder, no access to the
server and the API key. An import list and a time limit come on top.

What remains: the code can fill its own job folder, use up computing time, and it supplies the model that is measured. The lock needs Linux 5.13 or
later. **Started directly on Windows or macOS it is missing**, the app says so under *Overview*. Use Docker there.

## Limits

The results are **drafts**. Drawings have no geometric tolerances, and the FEM knows neither contact nor buckling, welds or fatigue.
This does not replace a certified verification. Circuits are only checked against rules and software only with a simulated device: compare every pin assignment with the data sheet and measure before you connect a battery.
The agents only design up to 60 V DC, no mains voltage and no charging circuit for loose lithium cells. Machine park, times and parts named `DUMMY-` are sample values.

## Licence

[MIT](LICENSE). The bundled libraries in `studio/static/studio/vendor/` keep their own licences.
