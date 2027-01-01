"""Shaded pictures from scene.json and scene.bin, with NumPy and Pillow only. Needs no graphics card and runs no model code.

This lets the agents see what they have built: overview from four directions, individual subassemblies, sections and the end position of a motion.
"""
from __future__ import annotations

import base64
import io
import json
import math
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

CAMERA_VIEWS = {"front oblique": (1, -1.6, 0.9), "rear oblique": (-1, 1.6, 0.9), "from below": (1, -1.6, -0.9), "front": (0, -1, 0), "rear": (0, 1, 0),
          "right": (1, 0, 0), "left": (-1, 0, 0), "top": (0, 0, 1), "bottom": (0, 0, -1)}
PALETTE = ("#8fa3ad", "#c9a24b", "#6d8fb3", "#a8b87c", "#b57f6a", "#7fb0a5", "#9a86b5", "#c4b59d", "#5f7d6e", "#c98fa0", "#7a7f8c", "#d0c26a")
CAUSE = np.array([247, 249, 249], np.float32)
FINE = 2   # Samples per output pixel and direction


@lru_cache
def font(quantity):
    return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"), quantity)


def load(folder: Path, spec: dict | None = None, motion: str = "", share: float = 1.0):
    """[{id, k, d (n, 3, 3), colour, clear}] per instance. With motion the moving parts are placed as in the MuJoCo calculation."""
    raw = (folder / "scene.bin").read_bytes()
    comp = (spec or {}).get("components") or []
    colour = {k["id"]: k.get("colour") or PALETTE[i % len(PALETTE)] for i, k in enumerate(comp)}
    clear = {k["id"] for k in comp if k.get("transparent")}
    positions = _positions(folder, motion, share) if motion else {}
    parts = []
    for s in json.loads((folder / "scene.json").read_text(encoding="utf-8")):
        p = np.frombuffer(raw, "<f4", 3 * s["points"], s["ab"]).reshape(-1, 3).astype(np.float64)
        t = np.frombuffer(raw, "<u4", 3 * s["triangles"], s["ab"] + 12 * s["points"]).reshape(-1, 3)
        if s["id"] in positions:
            R, v = positions[s["id"]]
            p = p @ R.T + v
        f = colour.get(s["k"], PALETTE[0])
        d = p[t]
        # Needle-thin triangles have no usable face direction and would leave dots on smooth faces
        height = np.linalg.norm(np.cross(d[:, 1] - d[:, 0], d[:, 2] - d[:, 0]), axis=1) / np.maximum(np.linalg.norm(d - np.roll(d, 1, 1), axis=2).max(1), 1e-9)
        d = d[height > 0.02] if (height > 0.02).any() else d
        parts.append({"id": s["id"], "k": s["k"], "d": d, "colour": [int(f[i:i + 2], 16) for i in (1, 3, 5)], "clear": s["k"] in clear})
    return parts


def _positions(folder, name, share):
    path = folder / f"mbs_{name}.json"
    if not name.replace("_", "").isalnum() or not path.exists():
        raise ValueError(f"For motion {name} there is no calculation yet")
    out = {}
    for k in json.loads(path.read_text(encoding="utf-8"))["solid"]:
        x, y, z, w, a, b, c = k["position"][round(min(1, max(0, share)) * (len(k["position"]) - 1))]
        R = np.array([[1 - 2 * (b * b + c * c), 2 * (a * b - c * w), 2 * (a * c + b * w)], [2 * (a * b + c * w), 1 - 2 * (a * a + c * c), 2 * (b * c - a * w)],
                      [2 * (a * c - b * w), 2 * (b * c + a * w), 1 - 2 * (a * a + b * b)]])
        out |= {t: (R, np.array([x, y, z])) for t in k["parts"]}
    return out


def _trim(d, width, height):
    """Drops triangles outside the picture and quarters large ones until they hardly extend beyond the edge. When zooming in on a small
    part the other triangles would otherwise be many picture widths large. Returns (triangles, indices in the input)."""
    done, numbers, nr = [], [], np.arange(len(d))
    while len(d):
        lo, hi = d[..., :2].min(axis=1), d[..., :2].max(axis=1)
        is_inside = (hi[:, 0] >= -1) & (lo[:, 0] <= width) & (hi[:, 1] >= -1) & (lo[:, 1] <= height)
        d, nr = d[is_inside], nr[is_inside]
        protrudes = (lo[is_inside] < 0).any(axis=1) | (hi[is_inside, 0] > width) | (hi[is_inside, 1] > height)
        large = np.linalg.norm(d[:, [1, 2, 0], :2] - d[:, :, :2], axis=2).max(axis=1, initial=0) > max(width, height) / np.where(protrudes, 2, 1)
        done.append(d[~large])
        numbers.append(nr[~large])
        d, nr = d[large], np.repeat(nr[large], 4)
        a, b, c = d[:, 0], d[:, 1], d[:, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        d = np.stack([np.stack(x, axis=1) for x in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))], axis=1).reshape(-1, 3, 3)
    return (np.concatenate(done), np.concatenate(numbers)) if done else (d, nr)


def _raster(d, width, height):
    """Pixels of all triangles in blocks: (pixel index, depth, triangle). Sampled along the longest edge, finer than one pixel."""
    d, numbers = _trim(d, width, height)
    if not len(d):
        return
    edges = np.linalg.norm(d[:, [1, 2, 0], :2] - d[:, :, :2], axis=2)
    long_, item_row = edges.argmax(axis=1), np.arange(len(d))
    A, B, C = (d[item_row, (long_ + i) % 3] for i in range(3))
    l_max = edges.max(axis=1)
    area = np.abs((B - A)[:, 0] * (C - A)[:, 1] - (B - A)[:, 1] * (C - A)[:, 0])
    na = np.ceil(l_max * 1.25).astype(np.int64) + 1
    nb = np.ceil(area / np.maximum(l_max, 1e-9) * 1.25).astype(np.int64) + 1
    for block in np.split(item_row, np.flatnonzero(np.diff(np.cumsum(na * nb) // 200_000)) + 1):
        m = na[block] * nb[block]
        i = np.repeat(block, m)
        local = np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m)
        t = ((local % na[i]) / np.maximum(na[i] - 1, 1))[:, None]
        q = ((local // na[i]) / np.maximum(nb[i] - 1, 1))[:, None]
        pnt = (1 - q) * (A[i] + t * (B[i] - A[i])) + q * C[i]
        x, y = np.rint(pnt[:, 0]).astype(np.int64), np.rint(pnt[:, 1]).astype(np.int64)
        is_inside = (x >= 0) & (x < width) & (y >= 0) & (y < height)
        yield y[is_inside] * width + x[is_inside], pnt[is_inside, 2], numbers[i[is_inside]]


def _front(d, numbers, width, height, section, behind=None):
    """Frontmost triangle per pixel. section = (normal, distance) in image coordinates drops everything in front of it."""
    depth, who = np.full(width * height, -np.inf), np.full(width * height, -1, np.int64)
    if not len(d):
        return depth, who
    for px, t, i in _raster(d, width, height):
        if section is not None:
            n, a = section
            ok = n[0] * (px % width) + n[1] * (px // width) + n[2] * t <= a
            px, t, i = px[ok], t[ok], i[ok]
        if behind is not None:
            ok = t > behind[px] + 0.02
            px, t, i = px[ok], t[ok], i[ok]
        ok = t > depth[px]
        px, t, i = px[ok], t[ok], i[ok]
        ordering = np.argsort(t, kind="stable")   # the last entry wins, i.e. the frontmost triangle
        depth[px[ordering]], who[px[ordering]] = t[ordering], i[ordering]
    return depth, np.where(who >= 0, numbers[who], -1)


def view(parts, look="front oblique", width=760, height=560, section=None, cutout=None, names=True, title="", markers=()):
    """One picture. section = (axis, position in mm) cuts open and shows the side facing away from the viewer.
    cutout = parts to zoom in on. markers = [(point in mm, text)] draws circles at these points."""
    z = np.array(CAMERA_VIEWS[look], float)
    z /= np.linalg.norm(z)
    top = np.array([0, 1.0, 0]) if abs(z[2]) > 0.99 else np.array([0, 0, 1.0])
    x = np.cross(top, z)
    x /= np.linalg.norm(x)
    M = np.array([x, np.cross(z, x), z])
    B, H = width * FINE, height * FINE
    frame = np.concatenate([t["d"].reshape(-1, 3) for t in cutout or parts]) @ M.T
    centre = (frame.min(0) + frame.max(0)) / 2
    span_range = np.maximum(np.ptp(frame, axis=0), 1e-6)
    f = min(B * 0.9 / span_range[0], (H - 60) * 0.92 / span_range[1])
    world = np.concatenate([t["d"] for t in parts])
    d = (world @ M.T - centre) * f
    d[..., 0] += B / 2
    d[..., 1] = (H + 40) / 2 - d[..., 1]
    whom = np.concatenate([np.full(len(t["d"]), i) for i, t in enumerate(parts)])
    n = np.cross(world[:, 1] - world[:, 0], world[:, 2] - world[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    level = None
    if section:
        axis, position = section
        e = np.zeros(3)
        e["xyz".index(axis)] = 1
        e = e if e @ z >= 0 else -e
        # Plane e·w = e·position in image coordinates: w = M.T @ (image / f + centre)
        q = M @ e
        a = float(e.sum() * position)
        level = (np.array([q[0] / f, -q[1] / f, q[2] / f]), a - q @ centre + q[0] * B / 2 / f - q[1] * (H + 40) / 2 / f)
    clear = np.array([t["clear"] for t in parts])[whom]
    all_items = np.arange(len(d))
    t0, w0 = _front(d[~clear], all_items[~clear], B, H, level)
    colours = np.array([t["colour"] for t in parts], np.float32)
    light = np.array([0.35, 0.45, 0.82]) @ M

    def tones(w):
        nn = n[w]
        back = nn @ z < 0
        hell = 0.52 + 0.48 * np.clip(np.abs(nn @ light), 0, 1)
        c = colours[whom[w]] * hell[:, None]
        if section:   # Back faces are only visible in cut-open bodies, they appear as the section face
            c[back] = colours[whom[w[back]]] * 0.45 + np.array([120, 30, 25], np.float32) * 0.55
        return c

    image = np.tile(CAUSE, (B * H, 1))
    ja = w0 >= 0
    image[ja] = tones(w0[ja])
    _edges(image, t0, w0, n, whom, B, H)
    identifier = np.where(ja, whom[w0], -1)
    if clear.any():
        t1, w1 = _front(d[clear], all_items[clear], B, H, level, t0)
        jb = w1 >= 0
        image[jb] = image[jb] * 0.68 + (tones(w1[jb]) * 0.5 + np.array([95, 165, 205], np.float32) * 0.5) * 0.32
        _edges(image, t1, w1, n, whom, B, H, 0.5)
        identifier = np.where(ja, identifier, np.where(jb, whom[w1], -1))
    im = Image.fromarray(np.clip(image, 0, 255).astype(np.uint8).reshape(H, B, 3)).resize((width, height), Image.BOX)
    if names:
        _label(im, identifier.reshape(H, B)[::FINE, ::FINE], parts)
    pen = ImageDraw.Draw(im)
    for point, text_m in markers:
        q = (M @ np.asarray(point, float) - centre) * f / FINE
        u, w = q[0] + width / 2, height / 2 + 20 / FINE - q[1]
        pen.ellipse((u - 11, w - 11, u + 11, w + 11), fill=(224, 86, 30), outline=(255, 255, 255), width=2)
        pen.text((u, w), text_m, anchor="mm", fill=(255, 255, 255), font=font(13))
    mass = np.ptp(np.concatenate([t["d"].reshape(-1, 3) for t in cutout or parts]), axis=0)
    text = title or look
    if section:
        text += f", section {section[0]} = {section[1]:g}"
    pen.text((8, 5), f"{text}   {mass[0]:.0f} x {mass[1]:.0f} x {mass[2]:.0f} mm", fill=(20, 40, 50), font=font(14))
    return im


def _edges(image, depth, who, n, whom, B, H, thickness_=1.0):
    """Dark lines where part, face direction or depth jumps."""
    w, t = who.reshape(H, B), depth.reshape(H, B)
    part = np.where(w >= 0, whom[w], -1)
    stroke = np.zeros((H, B), bool)
    for a, b in ((np.s_[:, 1:], np.s_[:, :-1]), (np.s_[1:, :], np.s_[:-1, :])):
        different = part[a] != part[b]
        equal = ~different & (w[a] >= 0) & (w[a] != w[b])
        buckling = np.zeros_like(different)
        wa, wb = w[a][equal], w[b][equal]
        buckling[equal] = (np.einsum("ij,ij->i", n[wa], n[wb]) < 0.85) | (np.abs(t[a][equal] - t[b][equal]) > 12)
        stroke[a] |= different | buckling
    m = stroke.ravel()
    image[m] = image[m] * (1 - 0.72 * thickness_) + np.array([25, 38, 45], np.float32) * 0.72 * thickness_


def _label(im, identifier, parts):
    """Component number on the largest visible patch of each component, without overlap."""
    comp = sorted({t["k"] for t in parts} - {""})
    if len(comp) < 2:
        return
    zu = np.array([comp.index(t["k"]) for t in parts] + [-1])
    k = zu[identifier]
    pen, occupied = ImageDraw.Draw(im), []
    num = np.bincount(k[k >= 0], minlength=len(comp))
    for i in np.argsort(-num):
        if num[i] < 25:
            break
        ys, xs = np.nonzero(k == i)
        for q in (0.5, 0.25, 0.75, 0.1, 0.9):
            j = int(q * (len(ys) - 1))
            x, y = int(xs[j]), int(ys[j])
            casebox = (x - 15, y - 9, x + 15, y + 9)
            if all(casebox[2] < b[0] or casebox[0] > b[2] or casebox[3] < b[1] or casebox[1] > b[3] for b in occupied):
                occupied.append(casebox)
                pen.text((x, y), comp[i], anchor="mm", fill=(10, 20, 30), stroke_width=2, stroke_fill=(255, 255, 255), font=font(12))
                break


def stock_sheet(images, columns=2):
    b, h = images[0].size
    item_rows = math.ceil(len(images) / columns)
    im = Image.new("RGB", (b * columns, h * item_rows), (255, 255, 255))
    for i, x in enumerate(images):
        im.paste(x, (i % columns * b, i // columns * h))
    pen = ImageDraw.Draw(im)
    for i in range(1, columns):
        pen.line((i * b, 0, i * b, h * item_rows), fill=(190, 200, 205))
    for i in range(1, item_rows):
        pen.line((0, i * h, b * columns, i * h), fill=(190, 200, 205))
    return im


def png(im) -> bytes:
    buffer = io.BytesIO()
    im.save(buffer, "PNG")
    return buffer.getvalue()


def overview(folder, spec=None, only=None, title=""):
    """Panel with four pictures. only = components of one subassembly."""
    parts = [t for t in load(folder, spec) if only is None or t["k"] in only]
    if not parts:
        raise ValueError("No matching parts in the model")
    camera_views = ("front oblique", "rear oblique", "front", "top") if only is None else ("front oblique", "rear oblique", "from below", "top")
    return several([(parts, b, {"title": f"{title} {b}".strip()}) for b in camera_views])


def several(orders):
    """[(parts, look, arguments for view)] rendered at the same time and combined into one panel."""
    with ThreadPoolExecutor(4) as pool:
        return stock_sheet(list(pool.map(lambda a: view(a[0], a[1], **a[2]), orders)), min(2, len(orders)))


def content(im, text) -> list[dict]:
    """Picture with text for a message to a language model."""
    return [{"type": "text", "text": text}, {"type": "image", "base64": base64.b64encode(png(im)).decode(), "mime_type": "image/png"}]
