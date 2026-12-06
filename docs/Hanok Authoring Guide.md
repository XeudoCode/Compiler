# Build a one-room hanok

Build a 4.0 × 3.6 m reading house with four granite footings, pine pillars, a lattice window and a gable roof. The nine files below form one complete example named `ReadingHouse`.

[Set up](#set-up-the-folder) · [Structure](#structure) · [Envelope](#envelope) · [Rooms and furniture](#rooms-and-furniture) · [Compile and view](#compile-and-view)

## Set up the folder

1. Create `hanok_usd/examples/reading_house/`. Save each of the nine examples there as a UTF-8 file with the indicated name.
2. Start each file with `#usda 1.0` and use the same root name, `ReadingHouse`. The compiler merges the nine declarations into that root.
3. Use `def` to declare an object and `over` to add to one that exists. The references starting with `../../assets/` resolve from this folder to the shared [asset library](../hanok_usd/assets/).

| Build in this order | Files | What they establish |
| --- | --- | --- |
| Structure | `foundation.usd`, `framework.usd`, `floor.usd` | Four coordinates, four pillars and the deck they support |
| Envelope | `wall.usd`, `door_window.usd`, `roof.usd` | Four wall spans, a centered opening and the roof overhang |
| Rooms and furniture | `inner_wall.usd`, `room.usd`, `interior.usd` | A single study, its floor bounds and furnishings |

## Structure

### 01 · `foundation.usd`

Place F1–F4 around the perimeter. The `foundation` layout uses these stone positions to place the rest of the house.

```usd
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

### 02 · `framework.usd`

Give each stone one pine pillar. All four pillars are 2.6 m tall and name their supporting stone in `base_foundation`.

```usd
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

### 03 · `floor.usd`

List the four pillars in perimeter order. The suffix in `Floor_Study` pairs this floor with `Room_Study`.

```usd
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

## Envelope

### 04 · `wall.usd`

Connect each wall to two pillars. Adjacent walls share a corner. Their spans must not cross.

```usd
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

### 05 · `door_window.usd`

Reopen `Front` with `over`. The zero offset centers its 1.5 × 1.8 m lattice window.

```usd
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

### 06 · `roof.usd`

Reference one gable roof. The 0.55 m eave extends beyond the pillars on each side.

```usd
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Roof" {
        def Xform "MainRoof" (references = @../../assets/roof_gable.usda@</Root>) {
            custom float compiler:eave = 0.55
        }
    }
}
```

## Rooms and furniture

### 07 · `inner_wall.usd`

Keep the `Rooms` scope empty in this layer because the reading house has one room. For a partitioned example, see the [cottage partition](../hanok_usd/examples/02_hip_cottage/inner_wall.usd).

```usd
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Rooms" {}
}
```

### 08 · `room.usd`

Set the room role to `study`. The compiler supports `study`, `bedroom` and `kitchen`, each with its own furniture preset.

```usd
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

### 09 · `interior.usd`

Reopen `Room_Study` and add a writing desk. The study preset supplies the bookshelf and cushion.

```usd
#usda 1.0
def Xform "ReadingHouse" {
    def Scope "Rooms" {
        over Scope "Room_Study" {
            def Xform "WritingDesk" (references = @../../assets/interior_desk.usda@</Root>) {}
        }
    }
}
```

## Compile and view

From the repository root, check the nine layers in Git Bash.

```bash
./run.sh --phase sema hanok_usd/examples/reading_house
```

Expected output: `OK ReadingHouse`

Write the positioned scene to the example folder.

```bash
./run.sh --phase ir hanok_usd/examples/reading_house --emit hanok_usd/examples/reading_house/output/01_merged.usda
```

To see the house in 3D, open the [compiler notebook](../hanok_compiler.ipynb), set `SOURCE` to `"hanok_usd/examples/reading_house"` in the last cell and run all cells.

## Adapt the house

| Change | File | Rule to preserve |
| --- | --- | --- |
| Widen the house | `foundation.usd` | Keep the floor corners rectangular. |
| Choose another roof | `roof.usd` | Keep the eave length positive. |
| Move the window | `door_window.usd` | Keep the opening within the wall bounds. |
| Add a room | `floor.usd` and `room.usd` | Use matching suffixes for `Floor_Name` and `Room_Name`. |

If the compiler returns **2**, follow the filename and position in its diagnostic. [Diagnostic reference](errors.md)
