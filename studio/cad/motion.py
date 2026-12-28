"""Multi-body simulation with MuJoCo: doors, flaps, latches, vibrating units.

Rigid bodies with mass and inertia from the CAD geometry. Bodies hang on the frame via revolute and prismatic joints,
joints can have spring, damping and stops. Interference is not checked by MuJoCo but by the real geometry
at sample points of the motion. Inputs in mm, N, degrees, kg; internally in SI.
"""
from __future__ import annotations

import json
import math

import numpy as np

IMAGES = 80


def mass_inertia_value(shapes):
    """[(shape, density in kg/m³)] to mass in kg, centre of gravity in m and inertia about the centre of gravity in kg m²."""
    parts = []
    for form, rho in shapes:
        for s in form.solids():
            c = s.center()
            c = np.array([c.X, c.Y, c.Z]) * 1e-3
            parts.append((s.volume * 1e-9 * rho, c, np.array(s.matrix_of_inertia) * 1e-15 * rho))
    m = sum(t[0] for t in parts)
    centre = sum(t[0] * t[1] for t in parts) / m
    J = np.zeros((3, 3))
    for mi, c, Ji in parts:
        d = c - centre
        J += Ji + mi * (d @ d * np.eye(3) - np.outer(d, d))
    return m, centre, J


def _mjcf(case, data):
    z = [f'<mujoco><compiler angle="radian" inertiafromgeom="false"/><option timestep="{case.get("step", 0.0005)}" '
         f'integrator="implicitfast" gravity="{" ".join(map(str, case.get("gravity_force", (0, 0, -9.81))))}"/><worldbody>']
    for k, (m, c, J) in zip(case["solid"], data):
        z.append(f'<body name="{k["name"]}" pos="0 0 0">')
        for i, g in enumerate(k["pivots"]):
            turn = g["kind"] == "turn"
            f = (lambda x: math.radians(x)) if turn else (lambda x: x * 1e-3)
            a = f'type="{"hinge" if turn else "slide"}" axis="{" ".join(map(str, g["axis"]))}" pos="{" ".join(str(x * 1e-3) for x in g.get("point", (0, 0, 0)))}"'
            a += f' damping="{g.get("damping", 0)}" stiffness="{g.get("stiffness", 0)}" frictionloss="{g.get("friction", 0)}"'
            if "limits" in g:
                a += f' limited="true" range="{f(g["limits"][0])} {f(g["limits"][1])}"'
            if "rest_position" in g:
                a += f' springref="{f(g["rest_position"])}"'
            z.append(f'<joint name="{k["name"]}_{i}" {a}/>')
        z.append(f'<inertial pos="{c[0]} {c[1]} {c[2]}" mass="{m}" fullinertia="{J[0, 0]} {J[1, 1]} {J[2, 2]} {J[0, 1]} {J[0, 2]} {J[1, 2]}"/></body>')
    return "".join(z) + "</worldbody></mujoco>"


def _force(q, t):
    if not q.get("start", 0) <= t <= q.get("end", 1e9):
        return np.zeros(3)
    if "rotating" in q:   # Imbalance: magnitude N, axis x|y|z, speed in 1/s, optional ramp-up time in s
        d = q["rotating"]
        a, w, an = "xyz".index(d["axis"]), 2 * math.pi * d["hz"], d.get("run_up", 0)
        share = min(1, t / an) if an else 1
        phase = w * (t * t / 2 / an if t < an else t - an / 2) if an else w * t
        f = np.zeros(3)
        f[(a + 1) % 3], f[(a + 2) % 3] = math.cos(phase), math.sin(phase)
        return f * d["amount"] * share ** 2
    return np.asarray(q["force"], float)


def simulate(case, shapes, densities):
    """shapes: {"K12.1": shape}. Returns (values, path, collisions)."""
    import mujoco
    data = []
    for k in case["solid"]:
        unknown = [t for t in k["parts"] if t not in shapes]
        if unknown:
            raise ValueError(f"Motion {case['name']}: unknown parts {unknown}")
        data.append(mass_inertia_value([(shapes[t], densities[t.split(".")[0]]) for t in k["parts"]]))
    mj = mujoco.MjModel.from_xml_string(_mjcf(case, data))
    d = mujoco.MjData(mj)
    n = round(case["elapsed"] / mj.opt.timestep)
    everyone = max(1, n // IMAGES)
    number = {k["name"]: mj.body(k["name"]).id for k in case["solid"]}
    track, duration = {k: [] for k in number}, []
    q_max, force, moment, trace = np.zeros(mj.nq), np.zeros(mj.nbody), np.zeros(mj.nbody), []
    pivot = {k["name"]: np.array(k["pivots"][0].get("point", (0, 0, 0))) * 1e-3 for k in case["solid"]}
    springs = np.zeros(mj.nv)
    for i in range(n + 1):
        d.qfrc_applied[:] = 0
        for q in case.get("forces", []):
            b = number[q["solid"]]
            R = d.xmat[b].reshape(3, 3) if i else np.eye(3)
            f = _force(q, i * mj.opt.timestep)
            f = R @ f if q.get("co_rotating") else f
            point = d.xpos[b] + R @ (np.array(q["point"]) * 1e-3)
            mujoco.mj_applyFT(mj, d, f, np.zeros(3), point, b, d.qfrc_applied)
        mujoco.mj_step1(mj, d)
        mujoco.mj_step2(mj, d)
        if not np.isfinite(d.qpos).all():
            raise ValueError(f"Motion {case['name']}: calculation unstable, check time step or stiffness")
        # Joint reaction from the balance of forces on the body: m a = F_external + m g + F_joint
        mujoco.mj_rnePostConstraint(mj, d)
        for b in number.values():
            M, F = d.cfrc_int[b, :3], d.cfrc_int[b, 3:]
            name = mj.body(b).name
            R = d.xmat[b].reshape(3, 3)
            point = d.xpos[b] + R @ pivot[name]
            Mp = M + np.cross(d.subtree_com[mj.body_rootid[b]] - point, F)
            outer, a_moment = np.zeros(3), np.zeros(3)
            for q in case.get("forces", []):   # cfrc_int does not know qfrc_applied, so subtract hand forces
                if number[q["solid"]] == b:
                    f = _force(q, i * mj.opt.timestep)
                    f = R @ f if q.get("co_rotating") else f
                    outer += f
                    a_moment += np.cross(d.xpos[b] + R @ (np.array(q["point"]) * 1e-3) - point, f)
            force[b] = max(force[b], np.linalg.norm(F - outer))
            moment[b] = max(moment[b], np.linalg.norm(Mp - a_moment))
        q_max = np.maximum(q_max, np.abs(d.qpos))
        if i > 0.75 * n:
            trace.append(d.qpos.copy())
            springs = np.maximum(springs, np.abs(d.qfrc_passive))
        if i % everyone == 0 or i == n:
            duration.append(round(i * mj.opt.timestep, 4))
            for k, b in number.items():
                track[k].append([round(float(x), 6) for x in (*(d.xpos[b] * 1e3), *d.xquat[b])])
    trace = np.array(trace)
    values, j = {}, 0
    for k in case["solid"]:
        name, b = k["name"], number[k["name"]]
        for i, g in enumerate(k["pivots"]):
            turn, addition = g["kind"] == "turn", "" if len(k["pivots"]) == 1 else "_" + g.get("name", str(i + 1))
            f = 180 / math.pi if turn else 1e3
            e = "deg" if turn else "mm"
            values[f"{name}{addition}_max_{e}"] = round(float(q_max[j]) * f, 4)
            values[f"{name}{addition}_finish_{e}"] = round(float(d.qpos[j]) * f, 4)
            if g.get("stiffness"):   # settled: displacement and force via spring and damper
                values[f"{name}{addition}_{'spring_moment_nm' if turn else 'spring_force_n'}"] = round(float(springs[j]), 3)
                values[f"{name}{addition}_amplitude_{e}"] = round(float(np.ptp(trace[:, j])) / 2 * f, 5)
            j += 1
        values[f"{name}_bearing_force_n"] = round(float(force[b]), 2)
        values[f"{name}_bearing_moment_nm"] = round(float(moment[b]), 3)
        values[f"{name}_mass_kg"] = round(data[case["solid"].index(k)][0], 3)
        if k.get("hinge_distance"):   # Couple from the moment plus half the force
            values[f"{name}_hinge_n"] = round(float(moment[b] / k["hinge_distance"] * 1e3 + force[b] / 2), 1)
    return values, {"duration": duration, "solid": [{"parts": k["parts"], "position": track[k["name"]]} for k in case["solid"]]}


def _collision(case, track, shapes):
    """Real geometry at six positions against all fixed parts."""
    from build123d import Location
    moved = {t for k in track["solid"] for t in k["parts"]}
    fixed = [(n, f, f.bounding_box()) for n, f in shapes.items() if n not in moved and n not in case.get("exceptions", [])]
    total, wo = 0.0, []
    spots = sorted({round(i * (len(track["duration"]) - 1) / 5) for i in range(6)}) if case.get("poses") is None else case["poses"]
    for i in spots:
        for k in track["solid"]:
            x, y, z, qw, qx, qy, qz = k["position"][i]
            sinus = math.sqrt(qx * qx + qy * qy + qz * qz)
            axis = (qx, qy, qz) if sinus > 1e-9 else (0, 0, 1)
            site = Location((x, y, z), axis, math.degrees(2 * math.atan2(sinus, qw)))
            for t in k["parts"]:
                g = shapes[t].moved(site)
                bg = g.bounding_box()
                for n, f, bf in fixed:
                    if any(getattr(bg.min, c) >= getattr(bf.max, c) - 1e-3 or getattr(bf.min, c) >= getattr(bg.max, c) - 1e-3 for c in "XYZ"):
                        continue
                    s = g & f
                    v = sum(b.volume for q in (s if isinstance(s, (list, tuple)) else [s] if s is not None else []) for b in q.solids())
                    if v > 0.5:
                        total += v
                        wo.append(f"t = {track['duration'][i]:g} s: {t} with {n}: {v:.0f} mm³")
    return round(total, 1), wo


def calculate(cases, parts, densities, folder, cleaning=True):
    """All simulations. Returns (metrics mbs_<name>_<value>, overview) and writes mbs_<name>.json."""
    shapes = {f"{k}.{i}": t for k, v in parts.items() for i, t in enumerate(v, 1)}
    metrics, listing = {}, []
    for old in folder.glob("mbs_*.json") if cleaning else ():
        old.unlink()
    for case in cases:
        values, track = simulate(case, shapes, densities)
        wo = []
        if case.get("collision", True):
            values["collision_mm3"], wo = _collision(case, track, shapes)
        title = case.get("title", case["name"])
        exaggeration = case.get("exaggeration", 1)
        metrics |= {f"mbs_{case['name']}_{k}": v for k, v in values.items()}
        listing.append({"name": case["name"], "title": title, "assumption": case.get("assumption", ""), "values": values, "collisions": wo[:10], "exaggeration": exaggeration})
        (folder / f"mbs_{case['name']}.json").write_text(json.dumps({"title": title, "exaggeration": exaggeration} | track), encoding="utf-8")
    return metrics, listing
