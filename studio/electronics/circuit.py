"""The circuit of a design: circuit.json with parts, pins, nets and wires. Written by the electronics agent, checked here without a language model.

What the app can see on paper: whether every pin is connected, voltages fit, current gets where it should and nowhere else, fuses and wires are large enough,
and whether the pins match the ones the software uses. What it cannot see: whether a data sheet was read correctly, heat, radio interference, behaviour in time,
or a mistake while soldering. So nothing here replaces a measurement on the real device.
"""
from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..spec import specification

FILE = "circuit.json"
AMPERE_PER_MM2 = 8   # guide value for short single wires inside a device, assumed
COPPER = 0.0178      # Ohm mm²/m
PIN_KINDS = {"power_out": "supplies", "power_in": "is supplied", "ground": "ground", "output": "output", "input": "input", "bidirectional": "input and output", "open_drain": "pulls to ground only", "passive": "passive"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Pin(Strict):
    name: str = Field(min_length=1, max_length=24, description="As printed on the board or in the data sheet. At the controller exactly the pin names of the signals in spec.json")
    kind: Literal[tuple(PIN_KINDS)]
    net: str | None = Field(default=None, description="Name of the net, null if the pin stays open on purpose")
    volt: float | None = Field(default=None, description="power_out, output: the voltage it puts out. power_in: the voltage it needs")
    max_v: float | None = Field(default=None, description="Highest voltage it may see. Mandatory for power_in, input and bidirectional")
    min_v: float | None = Field(default=None, description="power_in: lowest voltage at which it works")
    ma: float = Field(default=0, ge=0, description="Current an input or a load takes from the output that drives it")
    max_ma: float | None = Field(default=None, description="output: current it can deliver")
    pull: Literal["up", "down"] | None = Field(default=None, description="Pull resistor inside the part that the software switches on")
    label: str = Field(default="", max_length=30, description="Physical position, such as pin 12")


class Link(Strict):
    """Inside a part, current can flow from one pin to another: switch, fuse, thermal cut-out, resistor, transistor, converter."""
    a: str
    b: str
    states: list[str] = Field(default=[], description="States in which it conducts, empty for always. For a switch: the position")
    load: bool = Field(default=False, description="true for resistor, LED, coil: current flows, but it is no short circuit")
    converts: bool = Field(default=False, description="true if the voltage behind it is a different one: converter, charge controller, voltage divider")
    one_way: bool = Field(default=False, description="true if current only flows from a to b: diode, converter, charge controller")


class Part(Strict):
    ref: str = Field(pattern=r"^[A-Z]{1,3}\d{1,3}$", description="U1, R3, F1, J2, SW1, Q1, D1, BT1")
    name: str = Field(max_length=60)
    value: str = Field(default="", max_length=40, description="Such as 330 Ohm 0.25 W, 55 °C")
    device: str = Field(description="Device of spec.json it is or belongs to, E03. Resistors and transistors belong to the device they serve")
    pins: list[Pin] = Field(min_length=1)
    links: list[Link] = []
    rating_a: float | None = Field(default=None, description="Mandatory for switches, fuses, thermal cut-outs, transistors: current it may carry continuously")
    source: str = Field(description="Where pin assignment and limits come from. Write unverified if it is not a data sheet you have seen")


class Wire(Strict):
    id: str = Field(pattern=r"^W\d{2,3}$")
    start: str = Field(description="Part and pin, U1.GPIO18")
    end: str
    kind: Literal["wire", "ribbon", "board"] = Field(default="wire", description="board: track or solder joint on a common board, needs no cross-section")
    mm2: float | None = Field(default=None, gt=0, description="Mandatory for wire")
    colour: str = ""
    length_mm: float = Field(default=0, ge=0)
    note: str = Field(default="", description="Connector, crimp, solder joint, strain relief")


class Circuit(Strict):
    parts: list[Part] = Field(min_length=1)
    wires: list[Wire] = []
    commissioning: list[str] = Field(default=[], description="Measurements before switching on for the first time, in order, each with the expected value")
    notes: list[str] = []


def load(text: str) -> Circuit:
    return Circuit.model_validate(json.loads(text))


# ---------------------------------------------------------------- Following the current
class Grid:
    """The netlist as a graph: nets are the nodes, links inside parts the edges."""

    def __init__(self, c: Circuit):
        self.c, self.nets = c, defaultdict(list)
        for p in c.parts:
            for x in p.pins:
                if x.net:
                    self.nets[x.net].append((p, x))
        self.ground = {n for n, pins in self.nets.items() if any(x.kind == "ground" for _, x in pins)}
        self.edges = []   # (net, net, part, link)
        for p in c.parts:
            net = {x.name: x.net for x in p.pins}
            self.edges += [(net[k.a], net[k.b], p, k) for k in p.links if net.get(k.a) and net.get(k.b)]

    def spread(self, start, state=None, skip=frozenset(), skip_net=None, load=True, converts=True, both=False, ground=False) -> set[str]:
        """All nets that current reaches from these nets. state None: whatever is closed in any state. skip: parts taken out. both: ignore diodes."""
        stop = set() if ground else self.ground
        seen = {n for n in start if n not in stop and n != skip_net}
        pending = list(seen)
        while pending:
            n = pending.pop()
            for a, b, p, k in self.edges:
                if p.ref in skip or state and k.states and state not in k.states or k.load and not load or k.converts and not converts:
                    continue
                for x, y in ((a, b), (b, a)) if both or not k.one_way else ((a, b),):
                    if x == n and y not in seen and y not in stop and y != skip_net:
                        seen.add(y)
                        pending.append(y)
        return seen

    def out(self, device) -> set[str]:
        """Nets a device supplies, also through an output pin that drives a small load. All its nets if it is no source."""
        return self._pins(device, "power_out", "output")

    def into(self, device) -> set[str]:
        """Nets through which it gets its current."""
        return self._pins(device, "power_in")

    def _pins(self, device, *kinds):
        own = [x for p in self.c.parts if p.device == device for x in p.pins if x.net and x.net not in self.ground]
        return {x.net for x in own if x.kind in kinds} or {x.net for x in own}

    def reaches(self, source, dest, state, skip=frozenset(), skip_net=None) -> bool:
        """skip: devices that are open."""
        parts = {p.ref for p in self.c.parts if p.device in skip}
        return bool(self.spread(self.out(source), state, parts, skip_net) & self.into(dest))


def _in_state(d, state, states) -> bool:
    return state in (d.states or states[:1])


def loads(e, state, field) -> dict[str, float]:
    """Ampere per rail in one state, including the rails it feeds."""
    volt, own = {r.name: r.voltage_v for r in e.rails}, {r.name: sum(getattr(d, field) for d in e.devices if d.rail == r.name and _in_state(d, state, e.states)) / 1000 for r in e.rails}

    def total(name):
        return own[name] + sum(total(r.name) * r.voltage_v / volt[name] / r.efficiency for r in e.rails if r.fed_from == name)
    return {n: total(n) for n in own}


def _takes(e, state) -> list[tuple]:
    """(rail, device, ampere): who draws what at peak, including the converters that feed another rail."""
    volt, load = {r.name: r.voltage_v for r in e.rails}, loads(e, state, "peak_ma")
    return ([(r, d.id, d.peak_ma / 1000) for r in e.rails for d in e.devices if d.rail == r.name and d.id != r.source and _in_state(d, state, e.states)]
            + [(r, x.source, load[x.name] * x.voltage_v / volt[r.name] / x.efficiency) for r in e.rails for x in e.rails if x.fed_from == r.name])


def current(grid, e, state, skip=frozenset(), skip_net=None) -> float:
    """Ampere that no longer flow if a part or a net is taken out: that is what it carries at peak load."""
    return sum(a for r, d, a in _takes(e, state) if grid.reaches(r.source, d, state) and not grid.spread(grid.out(r.source), state, skip, skip_net) & grid.into(d))


# ---------------------------------------------------------------- Checks
def check(c: Circuit, s: specification.Specification) -> dict:
    """{"errors": [...], "notes": [...], "metrics": {...}, "wires": [...]}"""
    e, f, h = s.electronics, [], []
    refs, wires = [p.ref for p in c.parts], [w.id for w in c.wires]
    f += [f"{x} exists twice" for x in sorted({x for x in refs + wires if (refs + wires).count(x) > 1})]
    devices = {d.id: d for d in e.devices}
    f += [f"{p.ref}: device {p.device} does not exist in spec.json" for p in c.parts if p.device not in devices]
    f += [f"{d.id} {d.name} is missing in the circuit" for d in e.devices if not any(p.device == d.id for p in c.parts)]
    pins = {}
    for p in c.parts:
        names = [x.name for x in p.pins]
        f += [f"{p.ref}: pin {n} exists twice" for n in sorted({n for n in names if names.count(n) > 1})]
        f += [f"{p.ref}: link names pin {x}, which does not exist" for k in p.links for x in (k.a, k.b) if x not in names]
        f += [f"{p.ref}: link names state {x}, which does not exist" for k in p.links for x in k.states if x not in e.states]
        pins |= {f"{p.ref}.{x.name}": (p, x) for x in p.pins}
        kinds = {x.kind for x in p.pins}
        if kinds & {"power_in", "power_out"} and "ground" not in kinds:
            f.append(f"{p.ref}: has a supply but no ground pin")
        f += [f"{p.ref}.{x.name}: max_v is missing" for x in p.pins if x.net and x.kind in ("power_in", "input", "bidirectional") and x.max_v is None]
        f += [f"{p.ref}.{x.name}: volt is missing" for x in p.pins if x.net and x.kind in ("power_out", "output") and x.volt is None]
        f += [f"{p.ref}.{x.name}: is a supply pin but not connected" for x in p.pins if x.kind in ("power_in", "ground") and not x.net]
        f += [f"{p.ref}.{x.name}: {x.volt:g} V is above {specification.LOW_VOLTAGE} V" for x in p.pins if (x.volt or 0) > specification.LOW_VOLTAGE]
    if f:   # from here on the netlist has to be readable
        return {"errors": f, "notes": h, "metrics": {"elc_errors": len(f)}, "wires": []}
    g = Grid(c)
    f += [f"Net {n} ends at {x[0][0].ref}.{x[0][1].name}, nothing else is connected" for n, x in g.nets.items() if len(x) == 1]
    f += _grounds(g) + _voltages(g, e) + _signals(g, e, c) + _supply(g, e)
    rows, more = _wires(g, e, c, pins)
    f += more
    m = metrics(e, c)
    for r in e.rails:
        if m[f"elc_rail_{r.name}_load_a"] > r.max_a + 1e-9:
            f.append(f"Rail {r.name}: peak load {m[f'elc_rail_{r.name}_load_a']:g} A, the source delivers {r.max_a:g} A")
    for p in c.parts:
        if any(not k.load and not k.converts for k in p.links):
            a = max(current(g, e, z, {p.ref}) for z in e.states)
            if p.rating_a is None:
                f.append(f"{p.ref} {p.name}: rating_a is missing, it carries {a:.2f} A")
            elif a > p.rating_a:
                f.append(f"{p.ref} {p.name}: carries {a:.2f} A, rated for {p.rating_a:g} A")
    if m["elc_unverified_parts"]:
        h.append(f"{m['elc_unverified_parts']} of {len(c.parts)} parts without a data sheet: compare pin assignment and limits before wiring")
    if not c.commissioning:
        f.append("commissioning is empty: which voltages have to be measured before switching on for the first time?")
    return {"errors": list(dict.fromkeys(f)), "notes": h, "metrics": m | {"elc_errors": len(set(f))}, "wires": rows}


def _grounds(g) -> list[str]:
    joined = g.spread(sorted(g.ground)[:1], ground=True, load=False) if g.ground else set()
    return [f"Ground {n} is not connected to ground {sorted(g.ground)[0]}" for n in sorted(g.ground - joined)]


def _voltages(g, e) -> list[str]:
    """Per state: no short circuit, no two sources against each other, no pin above its limit."""
    f, name = [], lambda p, x: f"{p.ref}.{x.name}"
    for state in e.states:
        done = set()
        for start in g.nets:
            if start in done:
                continue
            hard = g.spread([start], state, load=False, converts=False, both=True, ground=True)
            done |= hard
            at = [(p, x) for n in hard for p, x in g.nets[n]]
            sources = [(p, x) for p, x in at if x.kind == "power_out"]
            if sources and hard & g.ground:
                f.append(f"Short circuit in state {state}: {name(*sources[0])} is connected to ground through closed parts")
            if len(sources) > 1:
                f.append(f"State {state}: {', '.join(sorted(name(*z) for z in sources))} feed the same net")
            if len(drivers := [z for z in at if z[1].kind == "output"]) > 1:
                f.append(f"State {state}: outputs work against each other: {', '.join(name(*z) for z in drivers)}")
            if drivers and (sources or hard & g.ground):
                f.append(f"State {state}: output {name(*drivers[0])} is connected directly to the supply or to ground")
        for start in g.nets:   # also through resistors: a pull-up to 5 V destroys a 3.3 V input
            if start in g.ground:
                continue
            soft = g.spread([start], state, converts=False, both=True)
            level = max((x.volt for n in soft for _, x in g.nets[n] if x.kind in ("power_out", "output")), default=None)
            hard = g.spread([start], state, load=False, converts=False, both=True)
            supply = max((x.volt for n in hard for _, x in g.nets[n] if x.kind == "power_out"), default=None)
            for p, x in g.nets[start]:
                if level is not None and x.max_v is not None and level > x.max_v + 1e-9:
                    f.append(f"State {state}: {name(p, x)} sees {level:g} V, allowed are {x.max_v:g} V")
                if x.kind == "power_in" and x.min_v is not None and supply is not None and supply < x.min_v:
                    f.append(f"State {state}: {name(p, x)} gets {supply:g} V, it needs at least {x.min_v:g} V")
    for p in g.c.parts:
        for x in p.pins:
            if x.kind == "output" and x.net and x.max_ma is not None:
                taken = sum(y.ma for n in g.spread([x.net], both=True, converts=False) for q, y in g.nets[n] if y is not x)
                if taken > x.max_ma:
                    f.append(f"{name(p, x)}: {taken:g} mA are drawn, it delivers {x.max_ma:g} mA")
    return f


def _signals(g, e, c) -> list[str]:
    f, at = [], {(p.device, x.name): x for p in c.parts for x in p.pins}
    for s in e.signals:
        x = at.get((e.controller, s.pin))
        if not x:
            f.append(f"Signal {s.name}: the controller has no pin {s.pin}")
            continue
        if not x.net:
            f.append(f"Signal {s.name}: {s.pin} is not connected")
            continue
        nets = g.spread([x.net], converts=False, both=True)
        # What lies behind a supply is no signal path any more
        nets = {x.net} | {n for n in nets if not any(y.kind == "power_out" for _, y in g.nets[n])}
        there = [(p, y) for n in nets for p, y in g.nets[n] if p.device == s.device]
        if not there:
            f.append(f"Signal {s.name}: {s.pin} does not lead to {s.device}")
        needs = {"digital_out": ("output", "bidirectional"), "pwm": ("output", "bidirectional"), "digital_in": ("input", "bidirectional"), "analog_in": ("input",)}.get(s.kind)
        if needs and x.kind not in needs:
            f.append(f"Signal {s.name}: {s.pin} is described as {x.kind}, a {specification.SIGNAL_KINDS[s.kind].lower()} needs {' or '.join(needs)}")
        up = any(y.kind == "power_out" for n in g.spread([x.net], converts=False, both=True) for _, y in g.nets[n])
        if s.kind in ("i2c", "one_wire") and not up and x.pull != "up":
            f.append(f"Signal {s.name}: a {specification.SIGNAL_KINDS[s.kind]} line needs a pull-up resistor")
        if s.kind == "digital_in" and not up and not x.pull and not any(y.kind in ("output", "bidirectional") for p, y in there):
            f.append(f"Signal {s.name}: nothing holds the line at a defined level while the contact is open. Add a pull resistor or set pull")
    known = {s.pin for s in e.signals}
    for p in c.parts:
        if p.device == e.controller:
            f += [f"{p.ref}.{x.name} is connected, but spec.json has no signal for it, so the software does not know it" for x in p.pins
                  if x.net and x.kind in ("output", "input", "bidirectional", "open_drain") and x.name not in known]
    return f


def _supply(g, e) -> list[str]:
    f = []
    for r in e.rails:
        out = [x for p in g.c.parts if p.device == r.source for x in p.pins if x.kind == "power_out"]
        if not out:
            f.append(f"Rail {r.name}: {r.source} has no pin of the kind power_out")
        elif not any(abs(x.volt - r.voltage_v) < 0.01 * r.voltage_v + 1e-9 for x in out):
            f.append(f"Rail {r.name}: {r.source} does not put out {r.voltage_v:g} V")
        f += [f"{d.id} {d.name} gets no current from rail {r.name} in state {z}" for d in e.devices if d.rail == r.name and d.id != r.source
              for z in d.states or e.states[:1] if not g.reaches(r.source, d.id, z)]
    return f


def _wires(g, e, c, pins) -> tuple[list[dict], list[str]]:
    """Every net has to be wired completely, no wire may join two nets, and each has to carry its current."""
    f, rows, by_net, ends = [], [], defaultdict(list), defaultdict(int)
    for w in c.wires:
        if missing := [x for x in (w.start, w.end) if x not in pins]:
            f.append(f"{w.id}: {', '.join(missing)} does not exist")
            continue
        a, b = pins[w.start][1].net, pins[w.end][1].net
        if a != b or not a:
            f.append(f"{w.id}: joins {w.start} (net {a}) with {w.end} (net {b})")
            continue
        by_net[a].append(w)
        ends[w.start] += 1
        ends[w.end] += 1
    for n, members in g.nets.items():
        group = {f"{p.ref}.{x.name}": f"{p.ref}.{x.name}" for p, x in members}

        def head(x, group=group):
            while group[x] != x:
                x = group[x]
            return x
        for w in by_net[n]:
            group[head(w.start)] = head(w.end)
        islands = defaultdict(list)
        for x in group:
            islands[head(x)].append(x)
        if len(islands) > 1:
            f.append(f"Net {n}: no wire between " + " and ".join(", ".join(x) for x in islands.values()))
    peak = {d.id: d.peak_ma / 1000 for d in e.devices}
    whole = {n: max(current(g, e, z, skip_net=n) for z in e.states) for n in g.nets if n not in g.ground}
    for n, listing in by_net.items():
        for w in listing:
            if n in g.ground:
                a = max(_return_current(g, e, c, w, z) for z in e.states)
            elif a := whole[n]:
                a = max(_lost(g, e, c, w, z) for z in e.states)
                if not a and w.end in _spread_pins(c, [w.start], None, w, lambda k: False):   # a second wire beside it: each has to carry everything
                    a = whole[n]
                elif not a:   # leads on inside a consumer, such as to its series resistor
                    a = min(peak[pins[x][0].device] for x in (w.start, w.end))
            if w.kind == "wire":
                if not w.mm2:
                    f.append(f"{w.id}: mm2 is missing")
                elif a > w.mm2 * AMPERE_PER_MM2:
                    f.append(f"{w.id}: {a:.2f} A need at least {a / AMPERE_PER_MM2:.2f} mm², it has {w.mm2:g} mm²")
            rows.append(w.model_dump() | {"net": n, "a": round(a, 3), "drop_mv": round(a * COPPER * w.length_mm / w.mm2) if w.mm2 else None})
    return rows, f


def _spread_pins(c, start, state, without, use) -> set[str]:
    """Like Grid.spread, but from pin to pin along the wires. use(link): may current pass here?"""
    joined = [(w.start, w.end, False) for w in c.wires if w is not without]
    joined += [(f"{p.ref}.{k.a}", f"{p.ref}.{k.b}", k.one_way) for p in c.parts for k in p.links if use(k) and (not k.states or not state or state in k.states)]
    seen, pending = set(start), list(start)
    while pending:
        x = pending.pop()
        for y in [b for a, b, _ in joined if a == x] + [a for a, b, one_way in joined if b == x and not one_way]:
            if y not in seen:
                seen.add(y)
                pending.append(y)
    return seen


def _lost(g, e, c, wire, state) -> float:
    """Ampere through one supply wire: what no longer gets its current without it."""
    pins = {d: {f"{p.ref}.{x.name}" for p in c.parts if p.device == d for x in p.pins if x.net in g.into(d)} for d in {d for _, d, _ in _takes(e, state)}}
    reached = {r.source: _spread_pins(c, [f"{p.ref}.{x.name}" for p in c.parts if p.device == r.source for x in p.pins if x.net in g.out(r.source)], state, wire, lambda k: not k.converts) for r in e.rails}
    return sum(a for r, d, a in _takes(e, state) if g.reaches(r.source, d, state) and not reached[r.source] & pins[d])


def _return_current(g, e, c, wire, state) -> float:
    """Ampere through one ground wire: what flows back to a source that lies on its other side."""
    side = _spread_pins(c, [wire.start], state, wire, lambda k: not k.load)
    sides = defaultdict(set)
    for p in c.parts:
        for x in p.pins:
            if x.net in g.ground:
                sides[p.device].add(f"{p.ref}.{x.name}" in side)
    second = wire.end in side   # two ways back: either has to be able to carry everything
    return sum(a for r, d, a in _takes(e, state) if second or len(sides[d] | sides[r.source]) > 1)


def metrics(e, c) -> dict:
    load = {z: loads(e, z, "peak_ma") for z in e.states}
    out = {"elc_voltage_max_v": max([r.voltage_v for r in e.rails] + [x.volt or 0 for p in c.parts for x in p.pins]),
           "elc_unverified_parts": sum("unverified" in p.source.lower() for p in c.parts)}
    for r in e.rails:
        a = max(x[r.name] for x in load.values())
        out |= {f"elc_rail_{r.name}_load_a": round(a, 3), f"elc_rail_{r.name}_reserve_pct": round((1 - a / r.max_a) * 100, 1)}
    if b := e.battery:
        rails = {r.name: r for r in e.rails}
        # Everything that hangs on the battery in normal operation, without chargers
        watt = sum(a * rails[n].voltage_v for n, a in loads(e, e.states[0], "typical_ma").items() if not rails[n].fed_from and rails[n].source == b.device)
        out |= {"elc_power_w": round(watt, 3)} | ({"elc_runtime_h": round(b.capacity_ah * b.voltage_v * b.efficiency / watt, 2)} if watt else {})
    return out


def path_result(g: Grid, w: dict) -> str:
    """Empty if the path is as required, otherwise what is wrong."""
    if g.reaches(w["source"], w["dest"], w["state"]) != w["connected"]:
        return f"{w['state']}: {w['source']} {'does not reach' if w['connected'] else 'reaches'} {w['dest']}"
    if open_ := [d for d in w.get("through") or [] if g.reaches(w["source"], w["dest"], w["state"], {d})]:
        return f"{w['state']}: current still gets from {w['source']} to {w['dest']} when {', '.join(open_)} opens"
    return ""


def route(g: Grid, e, state) -> list[str]:
    """For humans: who gets current from whom in this state."""
    out = []
    for r in e.rails:
        for d in e.devices:
            if d.rail == r.name and d.id != r.source and _in_state(d, state, e.states):
                cut = [x for x in e.devices if x.id not in (r.source, d.id) and x.kind in ("switch", "protection", "interface") and not g.reaches(r.source, d.id, state, {x.id})]
                order = sorted(cut, key=lambda x: sum(not g.reaches(r.source, x.id, state, {y.id}) for y in cut if y is not x))
                out.append(" → ".join(x.name for x in [next(y for y in e.devices if y.id == r.source), *order, d]))
    return out


# ---------------------------------------------------------------- Documents
def _csv(head, rows) -> str:
    f = io.StringIO()
    w = csv.writer(f, delimiter=";", lineterminator="\n")
    w.writerow(head)
    w.writerows(rows)
    return "\ufeff" + f.getvalue()


def wiring_csv(rows) -> str:
    return _csv(["No.", "From", "To", "Net", "Kind", "mm2", "Colour", "Length mm", "Peak A", "Voltage drop mV", "Note"],
                [[w["id"], w["start"], w["end"], w["net"], w["kind"], w["mm2"] or "", w["colour"], f"{w['length_mm']:g}" if w["length_mm"] else "", w["a"] or "", w["drop_mv"] or "", w["note"]] for w in rows])


def parts_csv(c: Circuit, s) -> str:
    place = {d.id: d.component or "" for d in s.electronics.devices}
    return _csv(["Ref", "Part", "Value", "Device", "Sits in", "Source of the data"], [[p.ref, p.name, p.value, p.device, place.get(p.device, ""), p.source] for p in sorted(c.parts, key=lambda p: (re.sub(r"\d", "", p.ref), int(re.sub(r"\D", "", p.ref))))])
