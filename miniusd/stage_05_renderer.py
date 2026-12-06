"""Resolve a merged USDA scene, transform its geometry and display the model."""

import base64
import html
from dataclasses import dataclass, replace
from itertools import product
from math import cos, radians, sin
from pathlib import Path

from .shared_errors import SceneError
from .shared_usda import Attr, Layer, Prim, Target, read_layer


def render_merged(path, title="Hanok"):
    """Display a merged USDA file with its currently referenced assets."""
    show_model(load_meshes(path), title=title)


# Layer composition and link validation
def _error(path, message):
    raise SceneError("SEM005", f"{path}: {message}", path)


@dataclass(frozen=True)
class _Site:
    prim: Prim
    file: Path
    stack: Path
    source: str
    destination: str
    trail: tuple


def _children(groups, name):
    return [
        [replace(s, prim=s.prim.children[name]) for s in group if name in s.prim.children]
        for group in groups if any(name in s.prim.children for s in group)
    ]


def _arcs(group, key):
    """Apply explicit, prepend, and append list operations from weakest to strongest in a layer stack."""
    result = []
    for s in reversed(group):
        arcs = s.prim.refs if key == "references" else s.prim.payloads
        if key not in s.prim.arc_ops and not arcs:
            continue
        new = [((s.file.parent / f).resolve() if f else s.stack, t, s) for f, t in arcs]
        mode = s.prim.arc_ops.get(key, "")
        if not mode:
            result = new
        else:
            keys = {(f, t) for f, t, _ in new}
            others = [a for a in result if a[:2] not in keys]
            result = new + others if mode == "prepend" else others + new
    return result


def _target_value(value, site):
    if isinstance(value, list):
        return [_target_value(item, site) for item in value]
    if value is None:
        return None
    if not isinstance(value, Target):
        _error(site.prim.path, f"invalid relationship or connection path {value!r}")
    src = site.source
    if src == site.destination or not value.startswith("/"):
        return value
    if value == src or value.startswith((src + "/", src + ".")):
        return Target(site.destination + value[len(src):])
    _error(site.prim.path, f"path <{value}> points outside the referenced tree {src}")


def _attrs(result, site):
    for name, attr in site.prim.attrs.items():
        val = attr.value
        if attr.type_name == "rel" or name.endswith(".connect"):
            val = _target_value(val, site)
        old = result.attrs.get(name)
        if old is not None and val is None:
            val = old.value
        meta = {**(old.metadata if old else {}), **attr.metadata}
        result.attrs[name] = Attr(attr.type_name, val, attr.qualifier, meta)


def _metadata(result, site):
    for key, value in site.prim.metadata.items():
        name = key.split()[-1]
        if name == "variantSets":
            continue
        if name == "apiSchemas":
            values = [value] if isinstance(value, str) else list(value)
            if key != name:
                old = [v for v in result.metadata.get(name, []) if v not in values]
                if key == "prepend apiSchemas":
                    values = values + old
                elif key == "append apiSchemas":
                    values = old + values
                else:
                    _error(result.path, f"unsupported list operation {key}")
            result.metadata[name] = values
        elif key in ("kind", "customData", "documentation", "displayName", "hidden", "comment"):
            result.metadata[key] = value
        else:
            _error(result.path, f"unsupported prim metadata {key}")


class _Composer:
    def __init__(self):
        self.layers = {}
        self.stacks = {}

    def layer_stack(self, filename, active=()):
        if filename in active:
            _error(filename, "subLayers cycle: " + " -> ".join(map(str, (*active, filename))))
        if filename not in self.stacks:
            if filename not in self.layers:
                self.layers[filename] = read_layer(filename)
            layer = self.layers[filename]
            stack = [(filename, layer)]
            for asset in layer.sublayers:
                target = (filename.parent / asset).resolve()
                stack.extend(self.layer_stack(target, (*active, filename)))
            self.stacks[filename] = stack
        return self.stacks[filename]

    def root_group(self, filename, root, trail):
        return [
            _Site(layer.roots[root], file, filename, "/" + root, "/" + root, trail)
            for file, layer in self.layer_stack(filename) if root in layer.roots
        ]

    def target(self, filename, target, destination, site):
        stack = self.layer_stack(filename)
        if not target:
            default = next((layer.default_prim for _, layer in stack if layer.default_prim), "")
            if not default:
                _error(destination, f"{filename}: missing defaultPrim for reference")
            target = "/" + default
        if not target.startswith("/") or "." in target or "//" in target:
            _error(destination, f"reference target must be an absolute prim path: {target}")
        identity = (filename, target)
        if identity in site.trail:
            chain = " -> ".join(str(f) + "<" + t + ">" for f, t in (*site.trail, identity))
            _error(destination, f"reference or payload cycle: {chain}")
        trail = (*site.trail, identity)
        parts = target[1:].split("/")
        groups = [self.root_group(filename, parts[0], trail)]
        parent = "/" + parts[0]
        for part in parts[1:]:
            expanded = self.opinions(groups, parent)
            groups = _children(expanded, part)
            parent += "/" + part
        if not any(groups):
            _error(destination, f"{filename}: reference target {target} was not found")
        return [
            [replace(s, source=s.prim.path, destination=destination) for s in group]
            for group in groups
        ]

    def expand(self, groups, path, choices):
        """Yield opinions from each stack in order: local, selected variants, references, then payloads."""
        for group in groups:
            if not group:
                continue
            yield group
            sets = {}
            for s in group:
                for key, order in s.prim.metadata.items():
                    if key.split()[-1] == "variantSets":
                        sets.update(dict.fromkeys([order] if isinstance(order, str) else order))
                sets.update(dict.fromkeys(s.prim.variants))
            for name in sets:
                choice = choices.get(name)
                branches = [
                    replace(s, prim=s.prim.variants[name][choice]) for s in group
                    if choice in s.prim.variants.get(name, {})
                ]
                if branches:
                    yield from self.expand([branches], path, choices)
            for key in ("references", "payload"):
                for filename, target, site in _arcs(group, key):
                    mounted = self.target(filename, target, path, site)
                    yield from self.expand(mounted, path, choices)

    def opinions(self, groups, path):
        choices, seen = {}, set()
        while True:
            expanded = list(self.expand(groups, path, choices))
            selected, available = {}, {}
            for group in expanded:
                for s in group:
                    for name, value in s.prim.selections.items():
                        selected.setdefault(name, value)
                    for name, variants in s.prim.variants.items():
                        available.setdefault(name, set()).update(variants)
            if selected == choices:
                for name, value in choices.items():
                    if value and value not in available.get(name, ()):
                        _error(path, f"unknown variant {name}={value}")
                return expanded
            state = tuple(sorted(selected.items()))
            if state in seen:
                _error(path, "cycle in variant selections")
            seen.add(state)
            choices = selected

    def prim_sites(self, groups, path):
        expanded = self.opinions(groups, path)
        sites = [s for group in expanded for s in group]
        if not any(s.prim.specifier == "def" for s in sites):
            _error(path, "no matching def for over")
        yield path, sites
        children = dict.fromkeys(name for s in sites for name in s.prim.children)
        for name in children:
            yield from self.prim_sites(_children(expanded, name), path + "/" + name)

    def scene_sites(self, filename):
        stack = self.layer_stack(filename)
        for name in dict.fromkeys(n for _, layer in stack for n in layer.roots):
            path = "/" + name
            group = self.root_group(filename, name, ((filename, path),))
            yield from self.prim_sites([group], path)

    def compose(self, filename):
        stack = self.layer_stack(filename)
        result = Layer()
        for _, layer in reversed(stack):
            for key, value in layer.metadata.items():
                if key not in ("metersPerUnit", "upAxis", "customLayerData", "documentation", "comment",
                               "startTimeCode", "endTimeCode", "framesPerSecond", "timeCodesPerSecond"):
                    _error(filename, f"unsupported layer metadata {key}")
                result.metadata[key] = value
            result.default_prim = layer.default_prim or result.default_prim
        for path, sites in self.scene_sites(filename):
            parent_path, _, name = path.rpartition("/")
            typ = next((s.prim.type_name for s in sites if s.prim.type_name), "")
            if parent_path:
                prim = result.get(parent_path).add(name, typ)
            else:
                prim = result.roots[name] = Prim(name, typ)
            for site in reversed(sites):
                _metadata(prim, site)
                _attrs(prim, site)
        return result


def validate_links(layer, filename):
    """Check active references, variants and overrides without building a mesh scene."""
    reader = _Composer()
    reader.layers[filename] = layer
    try:
        for _ in reader.scene_sites(filename):
            pass
    except RecursionError as exc:
        raise SceneError("SEM005", f"{filename}: composition nesting limit exceeded") from exc


def compose(path):
    """Read the current linked scene into memory for geometry queries or rendering."""
    try:
        return _Composer().compose(Path(path).resolve())
    except RecursionError as exc:
        raise SceneError("SEM005", f"{path}: composition nesting limit exceeded") from exc


# World-space transforms and bounds
IDENTITY = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


def attr(prim, name, default=None):
    authored = prim.attrs.get(name)
    return authored.value if authored is not None and authored.value is not None else default


def multiply(a, b):
    return tuple(tuple(sum(x * y for x, y in zip(row, col)) for col in zip(*b)) for row in a)


def transform_point(matrix, point):
    x, y, z = point
    a, b, c, t = matrix
    return tuple(x * a[i] + y * b[i] + z * c[i] + t[i] for i in range(3))


def operation(kind, value):
    if kind == "transform":
        return value
    if kind == "translate":
        return (*IDENTITY[:3], (*value, 1))
    if kind == "scale":
        x, y, z = value
        return ((x, 0, 0, 0), (0, y, 0, 0), (0, 0, z, 0), IDENTITY[3])
    if kind.startswith("rotate") and kind[6:] in ("X", "Y", "Z", "XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"):
        axes = kind[6:]
        angles = {axes: value} if len(axes) == 1 else dict(zip("XYZ", value))
        result = IDENTITY
        for axis in axes:
            i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[axis]
            angle = radians(angles[axis])
            rotation = [list(row) for row in IDENTITY]
            rotation[i][i] = rotation[j][j] = cos(angle)
            rotation[i][j], rotation[j][i] = sin(angle), -sin(angle)
            result = multiply(result, rotation)
        return result
    raise ValueError(f"Unsupported static xform operation: {kind}")


def walk_geometry(prim, matrix=IDENTITY, visible=True, purpose="default", material=None):
    for name in attr(prim, "xformOpOrder", ()):
        if name == "!resetXformStack!":
            matrix = IDENTITY
        else:
            if not name.startswith("xformOp:") or name not in prim.attrs:
                raise ValueError(f"{prim.path}: unsupported or missing transform {name}")
            local = operation(name.split(":")[1], attr(prim, name))
            matrix = multiply(local, matrix)
    visible = visible and attr(prim, "visibility") != "invisible"
    purpose = attr(prim, "purpose", purpose)
    material = attr(prim, "material:binding", material)
    yield prim, matrix, visible, purpose, material
    for child in prim.children.values():
        yield from walk_geometry(child, matrix, visible, purpose, material)


def bounds_by_path(root):
    boxes = {}
    for prim, matrix, visible, purpose, _ in walk_geometry(root):
        if not visible or purpose not in ("default", "render"):
            continue
        extent = attr(prim, "extent")
        if extent:
            points = product(*zip(*extent))
        else:
            points = attr(prim, "points", ())
        axes = list(zip(*(transform_point(matrix, point) for point in points)))
        if not axes:
            continue
        low, high = tuple(map(min, axes)), tuple(map(max, axes))
        path = prim.path
        while path:
            if path in boxes:
                old_low, old_high = boxes[path]
                low = tuple(map(min, old_low, low))
                high = tuple(map(max, old_high, high))
            boxes[path] = low, high
            if path == root.path:
                break
            path = path.rsplit("/", 1)[0]
    return boxes


# Mesh extraction, materials and notebook display
GROUPS = {
    "Foundations": "Foundation stones",
    "Frameworks": "Pillars",
    "Floors": "Floors",
    "Walls": "Exterior walls and openings",
    "Rooms": "Rooms and interior walls",
    "Roof": "Roof",
}


def _triangulate(poly, points):
    if len(poly) == 3:
        return [poly]
    ring = [points[i] for i in poly]
    normal = [0.0, 0.0, 0.0]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            normal[i] += (a[j] - b[j]) * (a[k] + b[k])
    # Project onto the plane with the largest area to keep winding tests stable.
    projection_axis = max(range(3), key=lambda i: abs(normal[i]))
    plane = {i: tuple(x for axis, x in enumerate(points[i]) if axis != projection_axis) for i in poly}
    direction = 1 if normal[projection_axis] * (-1 if projection_axis == 1 else 1) >= 0 else -1

    def turn(a, b, c):
        x, y = plane[a]
        u, v = plane[b]
        s, t = plane[c]
        return direction * ((u - x) * (t - y) - (v - y) * (s - x))

    if all(turn(poly[i - 2], poly[i - 1], c) >= 0 for i, c in enumerate(poly)):
        return [[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]
    remaining, triangles = list(poly), []
    while len(remaining) > 3:
        for i, b in enumerate(remaining):
            a, c = remaining[i - 1], remaining[(i + 1) % len(remaining)]
            if turn(a, b, c) <= 0:
                continue
            if any(min(turn(a, b, p), turn(b, c, p), turn(c, a, p)) >= 0
                   for p in remaining if p not in (a, b, c)):
                continue
            triangles.append([a, b, c])
            remaining.pop(i)
            break
        else:
            raise ValueError("Cannot triangulate the face as a simple polygon.")
    return triangles + [remaining]


def _mesh_triangles(prim, points):
    counts = attr(prim, "faceVertexCounts", ())
    indices = attr(prim, "faceVertexIndices", ())
    if any(n < 0 for n in counts) or sum(counts) != len(indices):
        raise ValueError(f"{prim.path}: invalid per-face vertex count.")
    if any(i < 0 or i >= len(points) for i in indices):
        raise ValueError(f"{prim.path}: vertex index is outside the points array.")
    holes = set(attr(prim, "holeIndices", ()))
    left = attr(prim, "orientation") == "leftHanded"
    start, triangles = 0, []
    for face, count in enumerate(counts):
        poly = list(indices[start:start + count])
        start += count
        if face in holes or count < 3:
            continue
        triangles.extend(_triangulate(poly[::-1] if left else poly, points))
    return triangles


def _target(layer, value):
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    path, _, prop = str(value or "").partition(".")
    return layer.get(path) if path else None, prop


def _color(layer, prim, binding):
    material, _ = _target(layer, binding)
    color = None
    if material is not None:
        color = attr(material, "inputs:diffuseColor")
        shader, _ = _target(layer, attr(material, "outputs:surface.connect"))
        if color is None and shader is not None:
            source, prop = _target(layer, attr(shader, "inputs:diffuseColor.connect"))
            color = attr(source, prop) if source is not None else attr(shader, "inputs:diffuseColor")
    if color is None:
        colors = attr(prim, "primvars:displayColor", ())
        indices = attr(prim, "primvars:displayColor:indices", ())
        color = colors[indices[0] if indices else 0] if colors else (0.55, 0.55, 0.55)

    def srgb(value):
        c = min(1.0, max(0.0, value))
        return round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))

    return "#%02x%02x%02x" % tuple(map(srgb, color))


def load_meshes(path):
    """Resolve the merged file and its current assets when the viewer requests geometry."""
    layer = compose(path)
    meshes, hidden_count = [], 0
    for root in layer.roots.values():
        for prim, matrix, visible, _, material in walk_geometry(root):
            if prim.type_name != "Mesh":
                continue
            if not visible:
                hidden_count += 1
                continue
            points = attr(prim, "points", ())
            triangles = _mesh_triangles(prim, points)
            if not triangles:
                continue
            path_parts = prim.path.strip("/").split("/")
            group = path_parts[1] if path_parts[0] == layer.default_prim and len(path_parts) > 1 else path_parts[0]
            vertices = [[round(coordinate, 7) for coordinate in transform_point(matrix, point)] for point in points]
            meshes.append({"group": group, "xyz": vertices, "tri": triangles, "color": _color(layer, prim, material)})
    if not meshes:
        raise ValueError("No meshes are visible at the default time.")
    return {"meshes": meshes, "hidden": hidden_count, "up": layer.metadata.get("upAxis", "Y")}


def _preview_pixels(triangles, colors, up):
    """Draw an orthographic view with per-pixel depth so hidden faces stay hidden."""
    import numpy as np

    width, height = 966, 540
    sample = 2
    elevation = radians(22)
    azimuth = radians(43 if up == "y" else -46)
    eye = np.array([cos(azimuth) * cos(elevation), sin(azimuth) * cos(elevation), sin(elevation)])
    vertical = np.array([0, 0, 1])
    if up == "y":
        eye, vertical = np.roll(eye, -1), np.roll(vertical, -1)
    right = np.cross(vertical, eye)
    right /= np.linalg.norm(right)
    screen_up = np.cross(eye, right)
    projected = triangles @ np.stack((right, -screen_up, eye)).T

    # Fit both screen axes with one scale to preserve the proportions of the house.
    xy = projected[:, :, :2]
    low = xy.min(axis=(0, 1))
    high = xy.max(axis=(0, 1))
    size = np.array([width, height]) * sample
    scale = 0.87 * np.min(size / np.maximum(high - low, 1e-9))
    xy[:] = (xy - (low + high) / 2) * scale + size / 2
    first = np.maximum(np.ceil(xy.min(axis=1)).astype(int), 0)
    last = np.minimum(np.floor(xy.max(axis=1)).astype(int), size - 1)
    pixels = np.full((height * sample, width * sample, 3), [246, 248, 247], dtype=np.uint8)
    depth = np.full(pixels.shape[:2], -np.inf)
    depth_epsilon = max(np.ptp(projected[:, :, 2]), 1.0) * 1e-10
    rgb = np.rint(colors * 255).astype(np.uint8)

    for (a, b, c), (x0, y0), (x1, y1), color in zip(projected, first, last, rgb):
        if x0 > x1 or y0 > y1:
            continue
        ab, ac = b - a, c - a
        area = ab[0] * ac[1] - ab[1] * ac[0]
        if abs(area) < 1e-10:
            continue
        dx = np.arange(x0, x1 + 1) - a[0]
        dy = np.arange(y0, y1 + 1)[:, None] - a[1]
        u = (dx * ac[1] - dy * ac[0]) / area
        v = (dy * ab[0] - dx * ab[1]) / area
        z = a[2] + u * ab[2] + v * ac[2]
        region = np.s_[y0:y1 + 1, x0:x1 + 1]
        # Only covered samples closer to the camera can replace the visible surface.
        visible = (u >= 0) & (v >= 0) & (u + v <= 1) & (z > depth[region] + depth_epsilon)
        np.copyto(depth[region], z, where=visible)
        np.copyto(pixels[region], color, where=visible[:, :, None])

    return pixels.reshape(height, sample, width, sample, 3).mean(axis=(1, 3)).astype(np.uint8)


def show_model(scene, title="Hanok"):
    """Embed an offline Plotly viewer and a static PNG for notebook preview clients."""
    import io
    import numpy as np
    import plotly.graph_objects as go
    from plotly.offline import get_plotlyjs
    from matplotlib.image import imsave
    from matplotlib.colors import to_rgb
    from IPython.display import display

    groups = {}
    for mesh in scene["meshes"]:
        group = groups.setdefault(
            mesh["group"], {"xyz": [], "tri": [], "colors": [], "n": 0}
        )
        vertex_offset = len(group["xyz"])
        group["xyz"].extend(mesh["xyz"])
        group["tri"].extend(
            [[a + vertex_offset, b + vertex_offset, c + vertex_offset] for a, b, c in mesh["tri"]]
        )
        group["colors"].extend([mesh["color"]] * len(mesh["tri"]))
        group["n"] += 1

    fig = go.Figure()
    triangle_batches, face_colors = [], []
    for name, mesh_group in groups.items():
        xyz, triangle_indices = np.asarray(mesh_group["xyz"]), np.asarray(mesh_group["tri"])
        label = GROUPS.get(name, name)
        fig.add_mesh3d(
            x=xyz[:, 0],
            y=xyz[:, 1],
            z=xyz[:, 2],
            i=triangle_indices[:, 0],
            j=triangle_indices[:, 1],
            k=triangle_indices[:, 2],
            facecolor=mesh_group["colors"],
            name=f"{label} ({mesh_group['n']})",
            showlegend=True,
            flatshading=True,
            hovertemplate=html.escape(label) + "<extra></extra>",
            lighting=dict(ambient=0.6, diffuse=0.85, specular=0.12, roughness=0.8),
        )
        triangle_batches.append(xyz[triangle_indices])
        face_colors.extend(to_rgb(c) for c in mesh_group["colors"])
    up = scene["up"].lower()
    if up not in ("y", "z"):
        raise ValueError(f"unsupported upAxis: {up}")
    camera_up = dict(x=0, y=int(up == "y"), z=int(up == "z"))
    eye = dict(x=1.45, y=0.95, z=1.55) if up == "y" else dict(x=1.45, y=-1.55, z=0.95)
    fig.update_layout(
        height=545,
        autosize=True,
        paper_bgcolor="#f6f8f7",
        margin=dict(l=0, r=0, t=0, b=0),
        legend=dict(orientation="h", x=0.02, y=0.01, bgcolor="rgba(255,255,255,0.88)"),
        scene=dict(
            aspectmode="data",
            dragmode="orbit",
            bgcolor="#f6f8f7",
            camera=dict(up=camera_up, eye=eye),
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            zaxis=dict(visible=False),
        ),
    )

    # Render the same triangles in software for previews without a WebGL context.
    triangles = np.concatenate(triangle_batches)
    normals = np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    )
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    light = np.array([0.4, 0.85, 0.35]) if up == "y" else np.array([0.4, -0.35, 0.85])
    shade = 0.62 + 0.38 * np.abs((normals / np.maximum(lengths, 1e-12)) @ light)
    colors = np.clip(np.asarray(face_colors) * shade[:, None], 0, 1)
    buf = io.BytesIO()
    imsave(buf, _preview_pixels(triangles, colors, up), format="png")
    png = base64.b64encode(buf.getvalue()).decode("ascii")

    # srcdoc keeps the JavaScript bundle and mesh arrays inside the saved notebook.
    # The preview stays visible while initializing or when WebGL is unavailable.
    document = (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<style>*{box-sizing:border-box}body{margin:0;background:#f6f8f7;font:14px sans-serif}
#preview,#plot{position:absolute;inset:0;width:100%;height:545px}
#preview{object-fit:contain}#plot{visibility:hidden}#note{position:absolute;bottom:6px;left:12px}</style>
<img id="preview" alt="3D model preview" src="data:image/png;base64,"""
        + png
        + """">
<div id="plot"></div><span id="note"></span><script>"""
        + get_plotlyjs()
        + """</script><script>
const fig = """
        + fig.to_json().replace("</", "<\\/")
        + """;
const canvas=document.createElement("canvas");
const opt={responsive:true,scrollZoom:true,displaylogo:false};
const plot=document.getElementById("plot");
if(canvas.getContext("webgl2")||canvas.getContext("webgl")){
  Plotly.newPlot(plot,fig.data,fig.layout,opt).then(()=>{
    plot.style.visibility="visible";document.getElementById("preview").hidden=true
  }).catch(()=>document.getElementById("note").textContent="Static preview");
}else{document.getElementById("note").textContent="Static preview · WebGL unavailable"}
</script></html>"""
    )
    frame = (
        '<iframe title="'
        + html.escape(title, quote=True)
        + '" sandbox="allow-scripts" '
        'style="display:block;width:100%;height:552px;border:0" srcdoc="'
        + html.escape(document, quote=True)
        + '"></iframe>'
    )
    count = len(scene["meshes"])
    display(
        {
            "text/html": frame,
            "image/png": png,
            "text/plain": f"{title} · {count} visible meshes · {scene['hidden']} hidden",
        },
        raw=True,
    )
    print(
        f"{title} · {count} visible meshes · {scene['hidden']} hidden · {len(triangles):,} triangles"
    )
