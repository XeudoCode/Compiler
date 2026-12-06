"""Check hanok building rules and apply room presets and enclosure visibility."""

import math
from itertools import combinations
from pathlib import Path

from .shared_errors import SceneError
from .stage_02_parser import StringArrayNode, VectorNode
from .shared_project import asset_path
from .stage_05_renderer import validate_links
from .shared_usda import Layer, Prim, set_attr


SCOPES = {"Foundations", "Frameworks", "Floors", "Walls", "Roof", "Rooms"}
PRESETS = {
    "study": (
        ("StudyDesk", "desk"),
        ("StudyCushion", "cushion"),
        ("StudyBookshelf", "bookshelf"),
    ),
    "bedroom": (
        ("BedroomScreen", "screen"),
        ("BedroomBedding", "bedding"),
        ("BedroomChest", "chest"),
    ),
    "kitchen": (
        ("KitchenCauldron", "cauldron"),
        ("KitchenCabinet", "cabinet"),
        ("KitchenSoban", "low_table"),
    ),
}


SCHEMA = {
    "position": "float3",
    "base_foundation": "string",
    "height": "float",
    "connect_pillars": "string[]",
    "start_pillar": "string",
    "end_pillar": "string",
    "thickness": "float",
    "compiler:occludes_interior": "bool",
    "size": "float2",
    "position_offset": "float2",
    "is_open": "bool",
    "compiler:role": "string",
    "compiler:bounds": "float2",
}


def analyze(programs, assets, destination):
    """Merge parsed declarations and validate the resulting scene before IR layout."""
    destination = Path(destination).resolve()
    layer = Layer()
    sublayers = []
    for source, program in programs:
        for node in program.prims:
            author(
                layer,
                None,
                node,
                source,
                Path(assets),
                destination.parent,
                sublayers,
            )
    if len(layer.roots) != 1 or next(iter(layer.roots.values())).specifier != "def":
        raise SceneError(
            "SEM001", "class files must define a single shared def root"
        )
    root = next(iter(layer.roots.values()))
    layer.default_prim = root.name
    layer.sublayers = sublayers
    layer.metadata.update(upAxis="Y", metersPerUnit=1.0)
    inspect_hanok(root, Path(assets), destination.parent)
    layout_mode = root.attrs.get("compiler:layout")
    if layout_mode is not None:
        if not SCOPES.issubset(root.children):
            raise SceneError("SEM001", f"{root.path}: foundation layout requires six scopes", root.path)
        if layout_mode.value != "foundation":
            raise SceneError(
                "SEM004",
                f"{root.path}: unknown layout mode {layout_mode.value}",
                root.path,
                "compiler:layout",
            )
    validate_links(layer, destination)
    return layer


def author(layer, parent, node, source, assets, out, sublayers):
    if not node.name.isidentifier():
        raise SceneError("SEM001", f"invalid prim name {node.name!r}", site=node)
    children = parent.children if parent else layer.roots
    prim = children.get(node.name)
    if prim is None:
        if parent:
            prim = parent.add(node.name, node.type_name or "", node.specifier)
        else:
            prim = Prim(node.name, node.type_name or "", node.specifier)
            children[node.name] = prim
    if node.type_name and prim.type_name and node.type_name != prim.type_name:
        raise SceneError("SEM001", f"{prim.path}: conflicting prim types", site=node)
    if node.type_name:
        prim.type_name = node.type_name
    if node.specifier == "def":
        prim.specifier = "def"
    path = prim.path
    refs = []
    weak_refs = []
    for arc in node.metadata.subLayers:
        filename = asset_path(arc.asset_path, source, assets, out, site=arc)
        if arc.prim_path:
            # A USD sublayer has no prim selector. Mount this MiniUSD form on its owner.
            weak_refs.append((filename, arc.prim_path))
        elif filename not in sublayers:
            sublayers.append(filename)
    for arc in node.metadata.references:
        filename = asset_path(arc.asset_path, source, assets, out, site=arc)
        refs.append((filename, arc.prim_path or ""))
    # Keep the strongest reference first and drop later duplicates without reordering.
    prim.refs = list(dict.fromkeys(refs + prim.refs + weak_refs))
    prim.selections.update(node.metadata.variants)

    seen = set()
    for prop in node.properties:
        if prop.name in seen:
            raise SceneError(
                "SEM001",
                f"duplicate property {path}.{prop.name}",
                site=prop,
            )
        seen.add(prop.name)
        value = prop.value
        if isinstance(value, VectorNode):
            value = tuple(value.values)
        elif isinstance(value, StringArrayNode):
            value = list(value.values)
        set_attr(prim, prop.name, prop.data_type, value, prop.is_custom)
    for child in node.children:
        author(layer, prim, child, source, assets, out, sublayers)


def read_attr(p, name):
    attr = p.attrs.get(name)
    if attr is None:
        raise SceneError("SEM001", f"{p.path}: missing required property {name}", p.path, name)
    expected = SCHEMA[name]
    if attr.type_name != expected:
        raise SceneError(
            "SEM001",
            f"{p.path}.{name}: expected type {expected}, found {attr.type_name}",
            p.path,
            name,
        )
    return attr.value


def room_presets(room, assets, out):
    role = read_attr(room, "compiler:role")
    if role not in PRESETS:
        raise SceneError(
            "SEM004",
            f"{room.path}: unknown room role {role}",
            room.path,
            "compiler:role",
        )
    if min(read_attr(room, "compiler:bounds")) <= 0:
        raise SceneError(
            "SEM003",
            f"{room.path}: room width and depth must be positive",
            room.path,
            "compiler:bounds",
        )
    existing_assets = {
        Path(filename).stem
        for child in room.children.values()
        for filename, _ in child.refs
    }
    for name, asset in PRESETS[role]:
        stem = "interior_" + asset
        if "Preset_" + name in room.children or stem in existing_assets:
            continue
        asset_file = assets / (stem + ".usda")
        asset_reference = asset_path(str(asset_file.resolve()), asset_file, assets, out)
        furniture = room.add("Preset_" + name, "Xform")
        furniture.refs = [(asset_reference, "/Root")]
        if asset == "screen":
            furniture.selections["style"] = "sipjangsaeng"


def turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def bad_intersection(a, b, c, d):
    orient = (turn(a, b, c), turn(a, b, d), turn(c, d, a), turn(c, d, b))
    if orient[0] * orient[1] < 0 and orient[2] * orient[3] < 0:
        return True

    def strictly_inside(p, u, v):
        return (
            p != u
            and p != v
            and turn(u, v, p) == 0
            and min(u[0], v[0]) <= p[0] <= max(u[0], v[0])
            and min(u[1], v[1]) <= p[1] <= max(u[1], v[1])
        )

    return (
        {a, b} == {c, d}
        or strictly_inside(a, c, d)
        or strictly_inside(b, c, d)
        or strictly_inside(c, a, b)
        or strictly_inside(d, a, b)
    )


def check_pillars(root):
    bases = {
        p.name: tuple(read_attr(p, "position"))
        for p in root.children["Foundations"].children.values()
    }
    if len(bases) < 4 or len(
        {tuple(round(x, 4) for x in pos) for pos in bases.values()}
    ) != len(bases):
        raise SceneError(
            "SEM003",
            f"{root.path}: at least four distinct foundation stone positions are required",
            root.path,
        )
    pillars, occupied, heights = {}, set(), set()
    for p in root.children["Frameworks"].children.values():
        base = read_attr(p, "base_foundation")
        if base not in bases or base in occupied:
            raise SceneError(
                "SEM002",
                f"{p.path}: foundation stone {base} is missing or already occupied",
                p.path,
                "base_foundation",
            )
        occupied.add(base)
        x, _, z = bases[base]
        pillars[p.name] = (x, z)
        heights.add(read_attr(p, "height"))
    if len(heights) != 1 or min(heights) <= 0:
        raise SceneError(
            "SEM003", f"{root.path}: pillars must have the same positive height", root.path
        )
    return pillars, heights.pop()


def pillar_points(pillars, ids, p, fields):
    for key, field in zip(ids, fields):
        if key not in pillars:
            raise SceneError(
                "SEM002", f"{p.path}: pillar {key} was not found", p.path, field
            )
    return [pillars[k] for k in ids]


def check_floors(floors, pillars):
    floor_edges = {}
    for floor in floors.children.values():
        pillar_ids = list(read_attr(floor, "connect_pillars"))
        if len(pillar_ids) != 4 or len(set(pillar_ids)) != 4:
            raise SceneError(
                "SEM003",
                f"{floor.path}: four distinct pillars are required",
                floor.path,
                "connect_pillars",
            )
        points = pillar_points(pillars, pillar_ids, floor, ["connect_pillars"] * len(pillar_ids))
        turns = [turn(points[i - 2], points[i - 1], points[i]) for i in range(4)]
        if not (min(turns) > 0 or max(turns) < 0):
            raise SceneError(
                "SEM003",
                f"{floor.path}: floor corners must form a convex quadrilateral in perimeter order",
                floor.path,
                "connect_pillars",
            )
        for i in range(4):
            edge = tuple(sorted((pillar_ids[i - 1], pillar_ids[i])))
            floor_edges[edge] = floor_edges.get(edge, 0) + 1
    # An edge shared by two floor bays lies inside the building perimeter.
    return {edge for edge, count in floor_edges.items() if count == 1}


def check_openings(wall, width, height):
    """Validate wall openings and report whether any is open."""
    has_open_window = False
    for opening in wall.children.values():
        if "size" not in opening.attrs:
            continue
        opening_width, opening_height = read_attr(opening, "size")
        offset_x, offset_y = read_attr(opening, "position_offset")
        if (
            min(opening_width, opening_height) <= 0
            or abs(offset_x) + opening_width / 2 > width / 2 + 1e-6
            or abs(offset_y) + opening_height / 2 > height / 2 + 1e-6
        ):
            field = (
                "size"
                if min(opening_width, opening_height) <= 0 or opening_width > width + 2e-6 or opening_height > height + 2e-6
                else "position_offset"
            )
            raise SceneError(
                "SEM003",
                f"{opening.path}: opening extends beyond the wall bounds",
                opening.path,
                field,
            )
        if read_attr(opening, "is_open"):
            has_open_window = True
    return has_open_window


def check_walls(scopes, pillars, height):
    walls = list(scopes["Walls"].children.values())
    inner_walls = [wall for wall in scopes["Rooms"].children.values() if wall.name.startswith("InnerWall_")]
    segments, exterior_edges = [], set()
    closed = bool(walls)
    for wall in walls + inner_walls:
        pillar_ids = (read_attr(wall, "start_pillar"), read_attr(wall, "end_pillar"))
        start, end = pillar_points(pillars, pillar_ids, wall, ("start_pillar", "end_pillar"))
        if start == end or read_attr(wall, "thickness") <= 0:
            raise SceneError(
                "SEM003",
                f"{wall.path}: wall length and thickness must be positive",
                wall.path,
                "thickness",
            )
        segments.append((wall, start, end))
        # Validate every opening before layout; only exterior openings affect enclosure.
        has_open_window = check_openings(wall, math.dist(start, end), height)
        if wall in inner_walls:
            continue
        exterior_edges.add(tuple(sorted(pillar_ids)))
        if "compiler:occludes_interior" not in wall.attrs or not read_attr(
            wall, "compiler:occludes_interior"
        ):
            closed = False
        if has_open_window:
            closed = False
    for (wall, start, end), (other_wall, other_start, other_end) in combinations(segments, 2):
        if bad_intersection(start, end, other_start, other_end):
            raise SceneError(
                "SEM003", f"{wall.path}, {other_wall.path}: wall segments intersect or overlap", other_wall.path
            )
    return closed, exterior_edges


def inspect_hanok(root, assets, out):
    scopes = root.children
    if not SCOPES.intersection(scopes.keys()):
        return
    missing = SCOPES.difference(scopes.keys())
    if missing:
        raise SceneError(
            "SEM001",
            f"{root.path}: missing scopes: {', '.join(sorted(missing))}",
            root.path,
        )
    pillars, height = check_pillars(root)
    boundary = check_floors(scopes["Floors"], pillars)
    if len(scopes["Roof"].children) != 1:
        raise SceneError(
            "SEM003", f"{root.path}: exactly one roof is required", scopes["Roof"].path
        )
    closed, exterior = check_walls(scopes, pillars, height)
    for room in scopes["Rooms"].children.values():
        if room.name.startswith("Room_") and "compiler:role" in room.attrs:
            room_presets(room, assets, out)
    if closed and boundary and boundary.issubset(exterior):
        for name in ("Rooms", "Floors"):
            set_attr(scopes[name], "visibility", "token", "invisible")
