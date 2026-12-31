"""Finite elements for strength and heat conduction: mesh with gmsh, solution with scikit-fem.

Linear elastic or steady state, quadratic tetrahedra. Different bodies of a case are firmly bonded at their
contact faces. No contact, no buckling, no welds, no fatigue.
Units: mm, N, MPa, °C, W/(m K), W/(m² K).
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import shutil
import tempfile
from pathlib import Path

import numpy as np

logging.getLogger("skfem").setLevel(logging.ERROR)
MAX_NODE_SET = 45000   # corner nodes; above this the mesh is coarsened


def _mesh(shapes, span, fine):
    """Common conforming mesh. Returns points (3, n), tetrahedra (4, m) and body number per tetrahedron."""
    import gmsh
    from build123d import export_brep
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        records = []
        with tempfile.TemporaryDirectory() as d:
            for i, f in enumerate(shapes):
                path = str(Path(d) / f"{i}.brep")
                export_brep(f, path)
                records.append([t for t in gmsh.model.occ.importShapes(path) if t[0] == 3])
        flat = [t for e in records for t in e]
        if len(flat) > 1:
            _, card = gmsh.model.occ.fragment(flat[:1], flat[1:])
        else:
            card = [flat]
        gmsh.model.occ.synchronize()
        number, n = {}, 0
        for i, e in enumerate(records):
            for _ in e:
                for dim, tag in card[n]:
                    if dim == 3:
                        number.setdefault(tag, i)
                n += 1
        if fine:   # local refinement: [x1, y1, z1, x2, y2, z2, size]
            fields = []
            for x1, y1, z1, x2, y2, z2, h in fine:
                k = gmsh.model.mesh.field.add("Box")
                for name, w in (("VIn", h), ("VOut", span), ("XMin", x1), ("XMax", x2), ("YMin", y1), ("YMax", y2),
                                ("ZMin", z1), ("ZMax", z2), ("Thickness", 3 * span)):
                    gmsh.model.mesh.field.setNumber(k, name, w)
                fields.append(k)
            m = gmsh.model.mesh.field.add("Min")
            gmsh.model.mesh.field.setNumbers(m, "FieldsList", fields)
            gmsh.model.mesh.field.setAsBackgroundMesh(m)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
        for _ in range(4):
            gmsh.option.setNumber("Mesh.MeshSizeMax", span)
            gmsh.model.mesh.generate(3)
            tags, xyz, _ = gmsh.model.mesh.getNodes()
            if len(tags) <= MAX_NODE_SET:
                break
            gmsh.model.mesh.clear()
            span *= 1.35
        else:
            raise ValueError(f"FEM mesh has {len(tags)} nodes, more than {MAX_NODE_SET}. Use a section or symmetry")
        p = np.asarray(xyz).reshape(-1, 3).T
        position = np.zeros(int(max(tags)) + 1, dtype=np.int64)
        position[np.asarray(tags, dtype=np.int64)] = np.arange(len(tags))
        t, solid = [], []
        for tag, i in number.items():
            _, k = gmsh.model.mesh.getElementsByType(4, tag)
            k = position[np.asarray(k, dtype=np.int64)].reshape(-1, 4)
            t.append(k)
            solid.append(np.full(len(k), i))
        t, solid = np.vstack(t).T, np.concatenate(solid)
        used = np.unique(t)
        new = np.zeros(p.shape[1], dtype=np.int64)
        new[used] = np.arange(len(used))
        return p[:, used], new[t], solid, span
    finally:
        gmsh.finalize()


def _faces(mesh, box, wo):
    """Outer faces whose corners all lie in the box [x1, y1, z1, x2, y2, z2]."""
    b, eps = np.asarray(box, float), 0.02
    margin = mesh.boundary_facets()
    pnt = mesh.p[:, mesh.facets[:, margin]]
    is_inside = ((pnt >= b[:3, None, None] - eps) & (pnt <= b[3:, None, None] + eps)).all(axis=(0, 1))
    if not is_inside.any():
        raise ValueError(f"FEM: {wo} hits no face, please check box {list(box)}")
    return margin[is_inside]


def _solve(K, f, fixed, core=None):
    """Directly with PARDISO if installed. Otherwise small systems with SuperLU, large ones with multigrid and CG."""
    from scipy.sparse.linalg import cg, spsolve
    free = np.setdiff1d(np.arange(K.shape[0]), fixed)
    A, b = K[free][:, free].tocsr(), f[free]
    u = np.zeros(K.shape[0])
    try:
        from pypardiso import spsolve as pardiso
        u[free] = pardiso(A, b)
        return u
    except ImportError:
        pass
    if len(free) < 20000:
        u[free] = spsolve(A.tocsc(), b)
        return u
    import pyamg
    ml = pyamg.smoothed_aggregation_solver(A, B=None if core is None else core[free], max_coarse=500)
    x, info = cg(A, b, rtol=1e-7, maxiter=1500, M=ml.aspreconditioner())
    if info:
        raise ValueError("FEM: system of equations does not converge, check the supports")
    u[free] = x
    return u


def _b64(a, category):
    return base64.b64encode(np.ascontiguousarray(a, dtype=category).tobytes()).decode()


def _image(folder, case, mesh, solid, node_value, u, unit, key_figures):
    """Surface with colour values for the 3D view. Nodes are stored separately for each body."""
    margin = mesh.boundary_facets()
    fac, k = mesh.facets[:, margin], solid[mesh.f2t[0, margin]]
    # outward direction
    a, b, c = (mesh.p[:, fac[i]] for i in range(3))
    heavy = mesh.p[:, mesh.t[:, mesh.f2t[0, margin]]].mean(axis=1)
    turn = np.einsum("ij,ij->j", np.cross((b - a).T, (c - a).T).T, a - heavy) < 0
    fac = fac.copy()
    fac[1, turn], fac[2, turn] = fac[2, turn].copy(), fac[1, turn].copy()
    key, index = np.unique(fac.T.reshape(-1) + mesh.p.shape[1] * np.repeat(k, 3), return_inverse=True)
    kn, kk = key % mesh.p.shape[1], key // mesh.p.shape[1]
    w = node_value[kk, kn]
    data = {"title": case["title"], "kind": case["kind"], "unit": unit, "min": float(w.min()), "max": float(w.max()),
             "key_figures": key_figures, "assumption": case.get("assumption", ""),
             "pos": _b64(mesh.p[:, kn].T, "<f4"), "value": _b64(w, "<f4"), "index": _b64(index, "<u4"),
             "travel": _b64(u[:, kn].T, "<f4") if u is not None else ""}
    (folder / f"fem_{case['name']}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _average(mesh, solid, value, weight, count):
    """Average values at the element corners (4, m) onto the nodes per body. Result (body, node)."""
    n = mesh.p.shape[1]
    s, g = np.zeros(count * n), np.zeros(count * n)
    idx = (mesh.t + solid * n).reshape(-1)
    np.add.at(s, idx, (value * weight).reshape(-1))
    np.add.at(g, idx, np.tile(weight, 4))
    return np.divide(s, g, out=np.full_like(s, np.nan), where=g > 0).reshape(count, n)


def strength(case, folder):
    from skfem import Basis, BilinearForm, ElementTetP2, ElementVector, FacetBasis, LinearForm, MeshTet
    from skfem.helpers import ddot, sym_grad, trace
    ks = case["solid"]
    p, t, solid, span = _mesh([k["form"] for k in ks], case["mesh"], case.get("fine"))
    mesh = MeshTet(p, t)
    e = ElementVector(ElementTetP2())
    basis = Basis(mesh, e, intorder=2)
    E, nu = np.array([k["e"] for k in ks], float)[solid], np.array([k["nu"] for k in ks], float)[solid]
    lam, mu = (E * nu / (1 + nu) / (1 - 2 * nu))[:, None], (E / 2 / (1 + nu))[:, None]

    @BilinearForm
    def stiff(u, v, w):
        eu, ev = sym_grad(u), sym_grad(v)
        return w.lam * trace(eu) * trace(ev) + 2 * w.mu * ddot(eu, ev)

    nq = basis.X.shape[-1]
    K = stiff.assemble(basis, lam=np.repeat(lam, nq, 1), mu=np.repeat(mu, nq, 1))
    f, last = np.zeros(basis.N), np.zeros(3)
    near_edge = []
    for q in case["last"]:
        fb = FacetBasis(mesh, e, facets=_faces(mesh, q["box"], "Load"), intorder=2)
        area = fb.dx.sum()
        if "pressure" in q:   # MPa, presses on the face
            f -= LinearForm(lambda v, w: q["pressure"] * sum(w.n[i] * v[i] for i in range(3))).assemble(fb)
            last -= q["pressure"] * np.einsum("iab,ab->i", fb.normals, fb.dx)
        else:              # N, evenly distributed
            sp = np.asarray(q["force"], float) / area
            f += LinearForm(lambda v, w: sum(sp[i] * v[i] for i in range(3))).assemble(fb)
            last += np.asarray(q["force"], float)
        near_edge.append(np.unique(mesh.facets[:, fb.find]))
    if case.get("dead_weight"):   # Densities in kg/m³, g in m/s² (multiples of 9.81 possible)
        rho = np.array([k.get("density", 0) for k in ks], float)[solid][:, None]
        g = np.asarray(case["dead_weight"], float) * 1e-9
        f += LinearForm(lambda v, w: w.rho * sum(g[i] * v[i] for i in range(3))).assemble(basis, rho=np.repeat(rho, nq, 1))
        last += (rho[:, 0] * basis.dx.sum(axis=1)).sum() * g
    fixed = []
    for q in case["fixed"]:
        fl = _faces(mesh, q["box"], "Support")
        d = basis.get_dofs(facets=fl)
        for a in q.get("axes", "xyz"):
            fixed.append(d.all([f"u^{'xyz'.index(a) + 1}"]))
        near_edge.append(np.unique(mesh.facets[:, fl]))
    fixed = np.unique(np.concatenate(fixed))
    x = basis.doflocs
    core = np.zeros((basis.N, 6))   # Rigid body motions for the multigrid
    axis = np.zeros(basis.N, dtype=int)
    for a in range(3):
        axis[basis.get_dofs(elements=True).all([f"u^{a + 1}"])] = a
        core[axis == a, a] = 1
    for j, (a, b) in enumerate(((0, 1), (1, 2), (2, 0))):
        core[axis == a, 3 + j], core[axis == b, 3 + j] = -x[b][axis == a], x[a][axis == b]
    u = _solve(K, f, fixed, core)
    # Evaluate stress at the element corners, where it is highest in bending
    corners = Basis(mesh, e, quadrature=(np.array([[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.]]), np.full(4, 1 / 24)))
    eu = sym_grad(corners.interpolate(u))
    sp = 2 * mu * eu
    for i in range(3):
        sp[i, i] += lam * trace(eu)
    vm = np.sqrt(0.5 * ((sp[0, 0] - sp[1, 1]) ** 2 + (sp[1, 1] - sp[2, 2]) ** 2 + (sp[2, 2] - sp[0, 0]) ** 2)
                 + 3 * (sp[0, 1] ** 2 + sp[1, 2] ** 2 + sp[2, 0] ** 2))
    vol = basis.dx.sum(axis=1)
    node_set = _average(mesh, solid, vm.T, vol, len(ks))
    travel = np.zeros((3, mesh.p.shape[1]))
    for a in range(3):
        travel[a] = u[basis.nodal_dofs[a]]
    # Supports and loaded faces are artificially stiff, stress does not count there
    nah = np.zeros(mesh.p.shape[1], bool)
    nah[np.unique(np.concatenate([r for r, q in zip(near_edge, case["last"] + case["fixed"]) if q.get("hide", True) and "pressure" not in q]
                                 or [np.array([], int)]))] = True
    nah = np.isin(np.arange(mesh.p.shape[1]), np.unique(mesh.t[:, nah[mesh.t].any(axis=0)])) if nah.any() else nah
    je = [np.nanmax(np.where(nah, np.nan, k)) if not (nah | np.isnan(k)).all() else 0.0 for k in node_set]
    safe = min((q["yield_strength"] / s if s > 0 else 999 for q, s in zip(ks, je)), default=0)
    reaction = [float((K @ u - f)[fixed[axis[fixed] == a]].sum()) for a in range(3)]
    error = float(np.linalg.norm(np.array(reaction) + last) / max(np.linalg.norm(last), 1e-9))
    if error > 0.01 and all(q.get("axes", "xyz") == "xyz" for q in case["fixed"]):
        raise ValueError(f"FEM {case['name']}: balance of forces violated ({error:.1%})")
    values = {"stress_mpa": round(float(max(je)), 2), "stress_tip_mpa": round(float(np.nanmax(node_set)), 2),
             "deformation_mm": round(float(np.linalg.norm(travel, axis=0).max()), 4), "safety": round(float(safe), 2)}
    info = {"last_n": [round(float(v), 1) for v in last], "node_set": int(mesh.p.shape[1]), "elements": int(mesh.t.shape[1]),
            "degrees_of_freedom": int(basis.N), "mesh_mm": round(span, 1)}
    _image(folder, case, mesh, solid, node_set, travel, "MPa", values | info)
    return values, info


def heat(case, folder):
    from skfem import Basis, BilinearForm, ElementTetP2, FacetBasis, LinearForm, MeshTet
    from skfem.helpers import dot, grad
    ks = case["solid"]
    p, t, solid, span = _mesh([k["form"] for k in ks], case["mesh"], case.get("fine"))
    mesh = MeshTet(p, t)
    e = ElementTetP2()
    basis = Basis(mesh, e, intorder=2)
    lam = np.array([k["lambda"] for k in ks], float)[solid][:, None] * 1e-3   # W/(mm K)
    K = BilinearForm(lambda u, v, w: w.lam * dot(grad(u), grad(v))).assemble(basis, lam=np.repeat(lam, basis.X.shape[-1], 1))
    f, sides = np.zeros(basis.N), []
    for q in case["margin"]:
        fl = np.unique(np.concatenate([_faces(mesh, b, "Thermal boundary") for b in (q["box"] if isinstance(q["box"][0], (list, tuple)) else [q["box"]])]))
        fb = FacetBasis(mesh, e, facets=fl, intorder=4)
        a, T = q["alpha"] * 1e-6, float(q["t"])
        K = K + BilinearForm(lambda u, v, w: a * u * v).assemble(fb)
        f += LinearForm(lambda v, w: a * T * v).assemble(fb)
        sides.append((fb, fl, a, T))
    u = _solve(K, f, np.array([], dtype=int))
    node_set = u[basis.nodal_dofs[0]]
    current = [float((a * (T - fb.interpolate(u)) * fb.dx).sum()) for fb, _, a, T in sides]
    if abs(sum(current)) > 0.01 * max(map(abs, current)):
        raise ValueError(f"FEM {case['name']}: heat balance does not add up")
    warm, cold = max(range(len(sides)), key=lambda i: sides[i][3]), min(range(len(sides)), key=lambda i: sides[i][3])
    tw, tk = sides[warm][3], sides[cold][3]
    outer = node_set[np.unique(mesh.facets[:, sides[cold][1]])]
    inner = node_set[np.unique(mesh.facets[:, sides[warm][1]])]
    values = {"heat_flow_w": round(current[warm], 3), "t_outer_max_c": round(float(outer.max()), 2),
             "t_inner_min_c": round(float(inner.min()), 2), "t_inner_max_c": round(float(inner.max()), 2),
             "kb": round(float((tw - outer.max()) / (tw - tk)), 3)}
    info = {"node_set": int(mesh.p.shape[1]), "elements": int(mesh.t.shape[1]), "degrees_of_freedom": int(basis.N), "mesh_mm": round(span, 1)}
    _image(folder, case, mesh, solid, np.tile(node_set, (len(ks), 1)), None, "°C", values | info)
    return values, info


def fingerprint(case):
    """Equal only if geometry, mesh, loads, supports and materials are equal."""
    def form(f):
        return [[[round(c, 4) for c in v.center()] for v in f.vertices()], [[round(x, 3) for x in (g.area, *g.center())] for g in f.faces()], round(f.volume, 2)]
    data = {k: v for k, v in case.items() if k not in ("title", "assumption")} | {"solid": [k | {"form": form(k["form"])} for k in case["solid"]]}
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()[:20]


def calculate(cases, folder, cache=None, cleaning=True):
    """All cases of a model. Returns (metrics fem_<name>_<value>, overview). cache: folder for results of unchanged cases."""
    metrics, listing = {}, []
    for old in folder.glob("fem_*.json") if cleaning else ():
        old.unlink()
    for case in cases:
        case = {"title": case["name"], "kind": "strength"} | case
        image = folder / f"fem_{case['name']}.json"
        bay = cache and cache / fingerprint(case)
        known = json.loads((bay / "values.json").read_text(encoding="utf-8")) if bay and (bay / "values.json").exists() else None
        if known and (case["kind"] != "heat" or "t_inner_max_c" in known[0]):   # results of older versions lack this value
            values, info = known
            shutil.copy2(bay / "image.json", image)
        else:
            values, info = (heat if case["kind"] == "heat" else strength)(case, folder)
            if bay:
                bay.mkdir(parents=True, exist_ok=True)
                shutil.copy2(image, bay / "image.json")
                (bay / "values.json").write_text(json.dumps([values, info]), encoding="utf-8")
        metrics |= {f"fem_{case['name']}_{k}": v for k, v in values.items()}
        listing.append({"name": case["name"], "title": case["title"], "kind": case["kind"], "assumption": case.get("assumption", ""), "values": values, "mesh": info})
    return metrics, listing
