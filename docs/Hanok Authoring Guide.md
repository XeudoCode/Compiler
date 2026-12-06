# Author a Hanok in MiniUSD

Build a one-room reading house with a timber frame, clay walls, a lattice opening and a gable roof. Each of the nine file blocks below is complete. At the end you can compile the house, open it in the notebook and lift the roof to see the desk.

## 1. Lay out the house

From the repository root, create `hanok_usd/examples/reading_house/`. Save the nine blocks there as UTF-8 text, using the filenames shown. This location matters: `../../assets/` leads from each input file to the shared [asset library](../hanok_usd/assets/).

The four posts form a rectangle 4 m wide and 3.6 m deep. Coordinates are `(X, Y, Z)`, with Y pointing up. Each post stands on the foundation with the same number. Looking down from above:

```text
                  X = -2                  X = +2
Z = +1.8          P1 ─── lattice opening ─── P2
                  │                          │
                  │        Floor_Study       │
                  │                          │
Z = -1.8          P4 ─────────────────────── P3
```

Every file starts with `#usda 1.0` and contributes to the same root, `ReadingHouse`. A `def` declares a named scene object (a *prim*). An `over` reopens an existing prim at the same path so a later layer can add a window or furniture. The compiler accepts its MiniUSD text grammar in either `.usd` or `.usda` files. Use one file per part name.

## 2. Set the foundations, posts and floor

### `foundation.usd`

Set `compiler:layout` to `"foundation"` to request automatic placement. These four positions drive the rest of the house. In an asset reference, the text between the at signs names the external file and `</Root>` selects its geometry.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    custom token compiler:layout = "foundation"
    def Scope "Foundations" {
        def Xform "F1" (references = @../../assets/foundation_granite.usda@</Root>) {
            float3 position = (-2, 0, 1.8)
        }
        def Xform "F2" (references = @../../assets/foundation_granite.usda@</Root>) {
            float3 position = (2, 0, 1.8)
        }
        def Xform "F3" (references = @../../assets/foundation_granite.usda@</Root>) {
            float3 position = (2, 0, -1.8)
        }
        def Xform "F4" (references = @../../assets/foundation_granite.usda@</Root>) {
            float3 position = (-2, 0, -1.8)
        }
    }
}
```

### `framework.usd`

Give each post its own foundation and the same positive height. Keeping the foundation asset and elevation consistent also keeps the post seats level.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Frameworks" {
        def Xform "P1" (references = @../../assets/frame_pine.usda@</Root>) {
            string base_foundation = "F1"
            float height = 2.6
        }
        def Xform "P2" (references = @../../assets/frame_pine.usda@</Root>) {
            string base_foundation = "F2"
            float height = 2.6
        }
        def Xform "P3" (references = @../../assets/frame_pine.usda@</Root>) {
            string base_foundation = "F3"
            float height = 2.6
        }
        def Xform "P4" (references = @../../assets/frame_pine.usda@</Root>) {
            string base_foundation = "F4"
            float height = 2.6
        }
    }
}
```

### `floor.usd`

Trace the perimeter in order. Automatic placement uses four distinct posts at the corners of an axis-aligned rectangle. The suffix `Study` pairs this floor with `Room_Study` below.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Floors" {
        def Xform "Floor_Study" (references = @../../assets/floor_wood_plank.usda@</Root>) {
            string[] connect_pillars = ["P1", "P2", "P3", "P4"]
            float elevation = 0.04
        }
    }
}
```

## 3. Enclose the room and place the roof

### `wall.usd`

Each wall connects two posts. Adjacent walls can share an endpoint. Give them positive thickness and avoid crossing or overlapping segments.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Walls" {
        def Xform "Front" (references = @../../assets/wall_solid_clay.usda@</Root>) {
            string start_pillar = "P1"
            string end_pillar = "P2"
            float thickness = 0.18
        }
        def Xform "Right" (references = @../../assets/wall_solid_clay.usda@</Root>) {
            string start_pillar = "P2"
            string end_pillar = "P3"
            float thickness = 0.18
        }
        def Xform "Back" (references = @../../assets/wall_solid_clay.usda@</Root>) {
            string start_pillar = "P3"
            string end_pillar = "P4"
            float thickness = 0.18
        }
        def Xform "Left" (references = @../../assets/wall_solid_clay.usda@</Root>) {
            string start_pillar = "P4"
            string end_pillar = "P1"
            float thickness = 0.18
        }
    }
}
```

### `door_window.usd`

Reopen `/ReadingHouse/Walls/Front` and add its lattice opening. Both `size` and `position_offset` are in metres in the wall's local plane. An offset of `(0, 0)` centers the opening. Here the 1.5 × 1.8 m opening fits within a 4 × 2.6 m wall.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Walls" {
        over Xform "Front" {
            def Xform "Changho" (references = @../../assets/window_grid_lattice.usda@</Root>) {
                float2 size = (1.5, 1.8)
                float2 position_offset = (0, 0)
                bool is_open = false
            }
        }
    }
}
```

### `roof.usd`

Declare one roof. The compiler fits it to the post footprint and extends it on each side by the positive eave distance.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Roof" {
        def Xform "MainRoof" (references = @../../assets/roof_gable.usda@</Root>) {
            custom float compiler:eave = 0.55
        }
    }
}
```

## 4. Define the room and furnish it

### `inner_wall.usd`

This one-room plan has no partition. The folder loader still expects this file, so it contributes an empty `Rooms` scope. For a two-room plan, place an `InnerWall_...` prim here with an inner-wall asset, two endpoint posts and a thickness. [Two-room partition example](../hanok_usd/examples/02_hip_cottage/inner_wall.usd)

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Rooms" {}
}
```

### `room.usd`

Use the floor's suffix in the room name. The bounds give the furniture layout a 3.8 × 3.4 m area inside the 4 × 3.6 m floor. The supported room roles are `study`, `bedroom` and `kitchen`. Each selects a different furniture preset.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Rooms" {
        def Scope "Room_Study" {
            custom string compiler:role = "study"
            custom float2 compiler:bounds = (3.8, 3.4)
        }
    }
}
```

### `interior.usd`

Reopen the room to supply a desk explicitly. The study preset recognizes the desk asset and adds its other furnishings, including a bookshelf and a cushion.

```usda
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Rooms" {
        over Scope "Room_Study" {
            def Xform "WritingDesk" (references = @../../assets/interior_desk.usda@</Root>) {}
        }
    }
}
```

## 5. Compile and view the house

Run these commands from the repository root. The first checks all nine layers as one house. The second prints the tokens and trees, then writes the merged scene.

```sh
python -m miniusd --phase sema hanok_usd/examples/reading_house
python -m miniusd build --input-dir hanok_usd/examples/reading_house --out hanok_usd/examples/reading_house/output
```

Expect `OK ReadingHouse` from the first command, exit status 0 from both, and `hanok_usd/examples/reading_house/output/01_merged.usda` from the build. In that file, find `MainRoof` and its `xformOp:transform`. The compiler computed that matrix from the footprint and eave length you wrote. To move the compiled house, preserve its relative paths to the assets.

To view it in 3D, open [the implementation notebook](../hanok_compiler.ipynb), run its definition cells, and set the last cell to:

```python
SOURCE = "hanok_usd/examples/reading_house"
status = present(SOURCE, model=True)
```

Run the cell. The reading house shows 82 visible meshes. The notebook writes its own merged file under the **repository's** `output/` directory. Rotate the model and toggle the roof in the legend to inspect the study. For separate phase cells, copy a working example's `compile.ipynb` into your new folder, change `example_name` in its setup cell to `"reading_house"`, and run all cells. [Notebook setup](../README.md)

## 6. Make it your own

| Change | Edit | Check |
|---|---|---|
| Widen the house | In `foundation.usd`, move F2 and F3 to the same larger X coordinate. | The floor stays rectangular and the roof expands to match. |
| Change the roof silhouette | In `roof.usd`, use `roof_hip.usda` or `roof_hip_and_gable.usda`. | Keep `</Root>` and a positive eave length. Choose from the [asset library](../hanok_usd/assets/). |
| Move the front opening | In `door_window.usd`, change the horizontal offset to 0.5. | Its outer edge is 0.5 + 1.5/2 = 1.25 m from center, inside the wall's 2 m half-width. |
| Add another bay | Extend the post grid, add its foundations, posts and floor, then redraw the outside wall segments. | Give each room its own matching floor suffix. Use the shared edge for the partition. [Two-bay cottage](../hanok_usd/examples/02_hip_cottage/) |

**When a build fails**, start with the filename, line, column and error code. For `SEM002`, check post IDs and foundation names. For `SEM003` on an opening, compare its size and offset with the wall dimensions. For `SEM005`, resolve the asset path from the file containing the reference and check its target prim. For `IR001`, check the room-to-floor name, furniture clearance and eave length. [Full diagnostic reference](errors.md)

