"""Measuring in the 3D view (static/studio/measure.js): the mesh keeps what it relies on, and known sizes come out of it."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from build123d import Axis, Box, Cylinder, Pos, Rot, Sphere, fillet
from django.test import SimpleTestCase

from .cad import worker

SCRIPT = Path(__file__).resolve().parent / "static/studio/measure.js"
# Reads a scene, prints per body the sizes of its edges and faces, and a distance between the two bores of the plate
NODE = """
import fs from "fs";
const { analyse, between } = await import(process.argv[1]), folder = process.argv[2], out = {};
const raw = fs.readFileSync(folder + "/scene.bin"), bin = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length);
const size = f => f.kind + (f.r ? ` ${f.full ? "D" + (2 * f.r).toFixed(3) : "R" + f.r.toFixed(3)}` : f.length ? " " + f.length.toFixed(3) : "");
for (const t of JSON.parse(fs.readFileSync(folder + "/scene.json"))) {
  const a = analyse(new Float32Array(bin, t.ab, 3 * t.points), new Uint32Array(bin, t.ab + 12 * t.points, 3 * t.triangles));
  const edges = a.edges.map(a.shape), faces = [...new Set(Array.from({ length: t.triangles }, (_, i) => a.face(i)))];
  const rims = edges.filter(f => f.full).map(f => ({ ...f, p: f.c })), low = rims.find(f => f.c[2] < 0), high = rims.find(f => f.c[2] > 0 && Math.abs(f.r - low?.r) > .1);
  out[t.k] = { edges: edges.map(size).sort(), faces: faces.map(size).sort(), sag: a.surfaceSag(0), ...(low && high && { rims: between(low, high) }) };
}
console.log(JSON.stringify(out));
"""


class Measuring(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        plate = fillet(Box(100, 60, 20).edges().filter_by(Axis.Z), 8) - Pos(20, 10, 0) * Cylinder(4.2, 20) - Pos(-20, -20, 0) * Cylinder(3, 20)
        self.parts = {"plate": [plate], "pipe": [Cylinder(12.5, 40) - Rot(90, 0, 0) * Cylinder(4, 60)], "ball": [Sphere(30)]}
        worker.write_scene(self.folder, self.parts)

    def test_mesh_keeps_the_faces_apart_and_its_corners_on_the_surface(self):
        raw = (self.folder / "scene.bin").read_bytes()
        t = json.loads((self.folder / "scene.json").read_text(encoding="utf-8"))[0]
        points = np.frombuffer(raw, "<f4", 3 * t["points"], t["ab"]).reshape(-1, 3)
        root = list(range(t["points"]))

        def top(i):
            while root[i] != i:
                i = root[i]
            return i
        for a, b, c in np.frombuffer(raw, "<u4", 3 * t["triangles"], t["ab"] + 12 * t["points"]).reshape(-1, 3).tolist():
            root[top(a)] = top(b)
            root[top(b)] = top(c)
        self.assertEqual(len({top(i) for i in range(t["points"])}), len(self.parts["plate"][0].faces()))
        distance = np.hypot(points[:, 0] - 20, points[:, 1] - 10)
        self.assertLess(np.abs(distance[distance < 5] - 4.2).max(), 1e-4)

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_known_sizes(self):
        r = subprocess.run(["node", "--input-type=module", "-e", NODE, SCRIPT.as_uri(), str(self.folder)], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        m = json.loads(r.stdout)
        self.assertEqual(m["plate"]["faces"], ["cylinder D6.000", "cylinder D8.400"] + ["cylinder R8.000"] * 4 + ["plane"] * 6)
        self.assertEqual(m["plate"]["edges"], ["circle D6.000"] * 2 + ["circle D8.400"] * 2 + ["circle R8.000"] * 8 + ["line 20.000"] * 8 + ["line 44.000"] * 4 + ["line 84.000"] * 4)
        self.assertAlmostEqual(m["plate"]["rims"]["distance"], 50, 3)   # from axis to axis, although one rim is below and the other above
        self.assertAlmostEqual(m["plate"]["rims"]["offset"], 20, 3)
        self.assertEqual(m["pipe"]["faces"], ["cylinder D25.000", "cylinder D8.000", "plane", "plane"])
        self.assertEqual(m["pipe"]["edges"], ["circle D25.000"] * 2 + ["curve"] * 2)   # the cross bore leaves no circle on the pipe
        self.assertEqual(m["ball"]["faces"], ["free"])
        self.assertGreater(m["ball"]["sag"], .2)   # never silently exact
