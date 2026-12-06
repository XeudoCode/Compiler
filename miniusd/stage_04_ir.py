"""Generate placement transforms and serialize the checked scene as merged USDA."""

import math
import os
import tempfile
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from .shared_errors import SceneError
from .stage_05_renderer import bounds_by_path, compose
from .shared_usda import Attr


def generate_ir(layer, destination, *, write=False):
    """Lay out a checked layer and optionally write its merged USDA atomically."""
    destination = Path(destination).resolve()
    root = layer.roots[layer.default_prim]
    if "compiler:layout" in root.attrs:
        apply_layout(root, destination.parent)
    if write:
        save_merged(layer, destination)
    return layer


@contextmanager
def temporary_usda(folder):
    folder.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".hanok-", suffix=".usda", dir=folder)
    os.close(fd)
    try:
        yield Path(name)
    finally:
        Path(name).unlink(missing_ok=True)


def save_merged(layer, destination):
    with temporary_usda(destination.parent) as temp:
        layer.save(temp)
        # Publish the layer only after serialization finishes so a failed write preserves the last build.
        temp.replace(destination)


def portable_ir(layer, anchor, cwd):
    """Serialize the displayed IR with asset paths relative to the caller's folder."""
    if anchor == cwd:
        return layer.text()

    def rebase(name):
        absolute = (anchor / name).resolve()
        try:
            return Path(os.path.relpath(absolute, cwd)).as_posix()
        except ValueError:
            return absolute.as_posix()
    for prim in layer.walk():
        prim.refs = [(rebase(file) if file else "", target) for file, target in prim.refs]
    layer.sublayers = [rebase(path) for path in layer.sublayers]
    return layer.text()


# Foundation-based placement
def value(p, key):
    a = p.attrs.get(key)
    if a is None:
        raise SceneError("IR001", f"{p.path}: missing {key}", p.path, key)
    expected = {
        "elevation": "float",
        "compiler:eave": "float",
        "compiler:bounds": "float2",
    }
    if key in expected and a.type_name != expected[key]:
        raise SceneError("IR001", f"{p.path}.{key}: expected {expected[key]}", p.path, key)
    return a.value


def asset_box(filename, target):
    layer = compose(filename)
    prim = layer.get(target) if target else layer.roots.get(layer.default_prim)
    if prim is None:
        raise SceneError("IR001", f"{filename}: missing asset prim {target}")
    box = bounds_by_path(prim).get(prim.path)
    if not box or any(a >= b for a, b in zip(*box)):
        raise SceneError("IR001", f"{filename}: asset needs a nonempty 3D extent")
    low, high = box
    return low, tuple(b - a for a, b in zip(low, high))


def transform(p, origin, axes=((1, 0, 0), (0, 1, 0), (0, 0, 1))):
    if "xformOpOrder" in p.attrs:
        raise SceneError(
            "IR001", f"{p.path}: layout would overwrite an authored transform", p.path
        )
    matrix = tuple((*row, 0) for row in axes) + ((*origin, 1),)
    p.attrs["xformOp:transform"] = Attr("matrix4d", matrix)
    p.attrs["xformOpOrder"] = Attr("token[]", ["xformOp:transform"], "uniform")


def fit(p, box, center_bottom, size=None, along=(1, 0)):
    """Anchor the bottom face and scale native asset dimensions to the requested size."""
    minimum, asset_size = box
    sx, sy, sz = [a / b for a, b in zip(size or asset_size, asset_size)]
    dx, dz = along
    basis = ((sx * dx, 0, sx * dz), (0, sy, 0), (-sz * dz, 0, sz * dx))
    pivot = (minimum[0] + asset_size[0] / 2, minimum[1], minimum[2] + asset_size[2] / 2)
    translation = tuple(
        center_bottom[i] - sum(pivot[j] * basis[j][i] for j in range(3))
        for i in range(3)
    )
    transform(p, translation, basis)


def block(parent, name, center, size, color):
    """Simple solid for the continuous stone base and timber head beams."""
    p = parent.add(name, "Mesh")

    x, y, z = center
    a, b, c = [i / 2 for i in size]
    pts = [
        (x + i * a, y + j * b, z + k * c)
        for i, j, k in (
            (-1, -1, -1),
            (1, -1, -1),
            (1, 1, -1),
            (-1, 1, -1),
            (-1, -1, 1),
            (1, -1, 1),
            (1, 1, 1),
            (-1, 1, 1),
        )
    ]
    p.attrs["points"] = Attr("point3f[]", pts)
    p.attrs["faceVertexCounts"] = Attr("int[]", [4] * 6)
    p.attrs["faceVertexIndices"] = Attr("int[]", [
        0, 3, 2, 1, 4, 5, 6, 7, 0, 1, 5, 4, 3, 7, 6, 2, 1, 2, 6, 5, 0, 4, 7, 3
    ])
    p.attrs["subdivisionScheme"] = Attr("token", "none")
    p.attrs["primvars:displayColor"] = Attr("color3f[]", [color])


def subtract(rectangles, hole):
    result = []
    for x0, x1, y0, y1 in rectangles:
        a, b = max(x0, hole[0]), min(x1, hole[1])
        c, d = max(y0, hole[2]), min(y1, hole[3])
        if a >= b or c >= d:
            result.append((x0, x1, y0, y1))
            continue
        for r in ((x0, a, y0, y1), (b, x1, y0, y1), (a, b, y0, c), (a, b, d, y1)):
            if min(r[1] - r[0], r[3] - r[2]) > 1e-6:
                result.append(r)
    return result


def wall_layout(wall, pillars, height, bounds):
    start_pillar, end_pillar = (pillars[value(wall, key)] for key in ("start_pillar", "end_pillar"))
    dx, dz = end_pillar[0] - start_pillar[0], end_pillar[2] - start_pillar[2]
    length = math.hypot(dx, dz)
    along = (dx / length, dz / length)
    midpoint = ((start_pillar[0] + end_pillar[0]) / 2, start_pillar[1], (start_pillar[2] + end_pillar[2]) / 2)
    depth = value(wall, "thickness")
    box = bounds(wall)
    openings = [child for child in wall.children.values() if "size" in child.attrs]
    if not openings:
        fit(wall, box, midpoint, (length, height, depth), along)
        return
    # Give the parent only a rigid pose, so its children retain metre units.
    unit_x, unit_z = along
    transform(wall, midpoint, ((unit_x, 0, unit_z), (0, 1, 0), (-unit_z, 0, unit_x)))
    rectangles = [(-length / 2, length / 2, 0, height)]
    for window in openings:
        opening_width, opening_height = value(window, "size")
        offset_x, offset_y = value(window, "position_offset")
        bottom = height / 2 + offset_y - opening_height / 2
        # Subtract each opening in wall-local metres before placing the remaining panels.
        half_width = opening_width / 2
        opening_bounds = (offset_x - half_width, offset_x + half_width, bottom, bottom + opening_height)
        rectangles = subtract(rectangles, opening_bounds)
        fit(window, bounds(window), (offset_x, bottom, 0), (opening_width, opening_height, depth * 0.95))
    wall_references = list(wall.refs)
    wall.refs.clear()
    for i, (x0, x1, y0, y1) in enumerate(rectangles, 1):
        panel = wall.add(f"Panel_{i}", "Xform")
        panel.refs = list(wall_references)
        fit(panel, box, ((x0 + x1) / 2, y0, 0), (x1 - x0, y1 - y0, depth))


def furnish(room, floor, bounds):
    x, y, z, floor_width, floor_depth = floor
    room_width, room_depth = value(room, "compiler:bounds")
    if room_width > floor_width + 1e-5 or room_depth > floor_depth + 1e-5:
        raise SceneError(
            "IR001",
            f"{room.path}: room bounds exceed floor",
            room.path,
            "compiler:bounds",
        )
    furniture = [(item, bounds(item)) for item in room.children.values()]
    # Place by footprint in rows from the back, leaving an aisle at the front.
    furniture.sort(key=lambda item: (-item[1][1][2], item[0].name))
    left, back, row_depth = 0.0, 0.0, 0.0
    for item, box in furniture:
        width, _, depth = box[1]
        if left and left + width > room_width:
            left, back, row_depth = 0.0, back + row_depth + 0.10, 0.0
        if width > room_width + 1e-6 or back + depth > room_depth + 1e-6:
            raise SceneError(
                "IR001",
                f"{room.path}: furniture does not fit {item.name}",
                room.path,
                "compiler:bounds",
            )
        fit(item, box, (x - room_width / 2 + left + width / 2, y, z - room_depth / 2 + back + depth / 2))
        left += width + 0.10
        row_depth = max(row_depth, depth)


def apply_layout(root, anchor):
    @lru_cache(maxsize=None)
    def cached_box(asset, target):
        return asset_box((anchor / asset).resolve(), target)

    def bounds(prim):
        if len(prim.refs) != 1:
            raise SceneError("IR001", f"{prim.path}: foundation layout expects one geometry reference", prim.path)
        return cached_box(*prim.refs[0])

    scopes = root.children
    foundation_seats = {}
    for foundation in scopes["Foundations"].children.values():
        x, y, z = value(foundation, "position")
        box = bounds(foundation)
        # Center the footprint on the footing coordinates, including irregular stones.
        fit(foundation, box, (x, y, z))
        foundation_seats[foundation.name] = (x, y + box[1][1], z)
    pillars = {}
    for pillar in scopes["Frameworks"].children.values():
        pos = foundation_seats[value(pillar, "base_foundation")]
        pillar_height = value(pillar, "height")
        box = bounds(pillar)
        fit(pillar, box, pos, (box[1][0], pillar_height, box[1][2]))
        pillars[pillar.name] = pos
    seat_elevations = [position[1] for position in pillars.values()]
    if max(seat_elevations) - min(seat_elevations) > 1e-5:
        raise SceneError(
            "IR001",
            f"{root.path}: foundation layout requires level pillar seats",
            root.path,
        )
    deck_height = seat_elevations[0]
    floor_plans = {}
    beam_edges = set()
    for floor in scopes["Floors"].children.values():
        pillar_ids = list(value(floor, "connect_pillars"))
        corners = [pillars[k] for k in pillar_ids]
        x_coordinates = sorted({point[0] for point in corners})
        z_coordinates = sorted({point[2] for point in corners})
        if len(x_coordinates) != 2 or len(z_coordinates) != 2:
            raise SceneError(
                "IR001",
                f"{floor.path}: layout requires rectangular axis-aligned bays",
                floor.path,
                "connect_pillars",
            )
        x, z = sum(x_coordinates) / 2, sum(z_coordinates) / 2
        w, d = x_coordinates[1] - x_coordinates[0], z_coordinates[1] - z_coordinates[0]
        bottom = deck_height + value(floor, "elevation")
        box = bounds(floor)
        fit(floor, box, (x, bottom, z), (w, box[1][1], d))
        floor_plans[floor.name] = (x, bottom + box[1][1], z, w, d)
        beam_edges.update(tuple(sorted((pillar_ids[i - 1], pillar_ids[i]))) for i in range(4))
    for wall in scopes["Walls"].children.values():
        wall_layout(wall, pillars, pillar_height, bounds)
    for room_part in scopes["Rooms"].children.values():
        if room_part.name.startswith("InnerWall_"):
            wall_layout(room_part, pillars, pillar_height, bounds)
        elif room_part.name.startswith("Room_"):
            floor = "Floor_" + room_part.name[5:]
            if floor not in floor_plans:
                raise SceneError("IR001", f"{room_part.path}: missing {floor}", room_part.path)
            furnish(room_part, floor_plans[floor], bounds)
    xs = [position[0] for position in pillars.values()]
    zs = [position[2] for position in pillars.values()]
    w, d = max(xs) - min(xs), max(zs) - min(zs)
    x, z = (max(xs) + min(xs)) / 2, (max(zs) + min(zs)) / 2
    beams = root.add("Timberwork", "Scope")
    for a, b in sorted(beam_edges):
        start, end = pillars[a], pillars[b]
        block(
            beams,
            f"Beam_{a}_{b}",
            ((start[0] + end[0]) / 2, deck_height + pillar_height, (start[2] + end[2]) / 2),
            (abs(start[0] - end[0]) + 0.22, 0.22, abs(start[2] - end[2]) + 0.22),
            (0.26, 0.13, 0.065),
        )
    masonry = root.add("Stonework", "Scope")
    ground = min(value(foundation, "position")[1] for foundation in scopes["Foundations"].children.values())
    block(
        masonry,
        "Plinth",
        (x, ground - 0.17, z),
        (w + 1.18, 0.34, d + 1.18),
        (0.30, 0.28, 0.25),
    )
    block(
        masonry,
        "Capstone",
        (x, ground - 0.025, z),
        (w + 1.24, 0.05, d + 1.24),
        (0.46, 0.43, 0.39),
    )
    roof = next(iter(scopes["Roof"].children.values()))
    eave = value(roof, "compiler:eave")
    if eave <= 0:
        raise SceneError(
            "IR001", f"{roof.path}: eave must be positive", roof.path, "compiler:eave"
        )
    box = bounds(roof)
    fit(
        roof,
        box,
        (x, deck_height + pillar_height + 0.06, z),
        (w + 2 * eave, box[1][1] * (d + 2 * eave) / box[1][2], d + 2 * eave),
    )
