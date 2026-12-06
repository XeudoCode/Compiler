# Hanok test cases

Open a notebook and choose **Restart Kernel and Run All Cells**. Each notebook compiles nine USD layers once. The phase cells show the tokens, parse trees, semantic result and merged scene from that run.

[Compilation results](../../docs/compiler-results/README.md) · [Working scenes](#working-scenes) · [Semantic errors](#semantic-errors) · [Pavilion errors](#pavilion-errors) · [Terminal commands](../../README.md#ready-to-run-phase-tests)

## Working scenes

All five builds return **0**. The mesh counts below come from the saved 3D previews.

| Notebook | Building | Visible meshes |
| --- | --- | ---: |
| [01 · Gable schoolhouse](01_gable_schoolhouse/compile.ipynb) | Two bays with a study and an archive | 172 |
| [02 · Hip-roofed cottage](02_hip_cottage/compile.ipynb) | Kitchen and bedroom with lattice windows | 143 |
| [03 · Hip-and-gable residence](03_hip_gable_residence/compile.ipynb) | Kitchen, library and bedroom under one roof | 210 |
| [07 · Unequal-bay residence](07_new_test_case/compile.ipynb) | Eight posts on a 6 × 6 m footprint | 210 |
| [08 · Open pavilion](08_stone_override_pavilion/compile.ipynb) | Four posts and a gable roof over a single deck | 34 |

### What to inspect

- **01 · Room presets.** Both rooms use `study`. Find their declarations and check that semantic analysis prints `OK Seodang`. [Room layer](01_gable_schoolhouse/room.usda)
- **02 · Window nesting.** Follow `Wall_P1_P2` to its child `Changho` in the parse tree. Its 1.45 × 1.92 m opening fits between the pillars. [Window layer](02_hip_cottage/door_window.usd)
- **03 · Roof placement.** The input specifies a 0.65 m eave. In the merged scene, find the computed `xformOp:transform` on `MainRoof`. [Roof layer](03_hip_gable_residence/roof.usd) · [Merged scene](03_hip_gable_residence/output/01_merged.usda)
- **07 · Floor geometry.** Trace the four pillar IDs of each floor to its corners. The kitchen, library and bedroom occupy bays 1.9 m, 1.9 m and 2.2 m wide. [Floor connections](07_new_test_case/floor.usd) · [Foundation positions](07_new_test_case/foundation.usd)
- **08 · Material override.** The parse tree contains a definition of footing `F1` and a later `over "F1"`. The merged footing uses `weathered_granite`. [Foundation layer](08_stone_override_pavilion/foundation.usd) · [Merged scene](08_stone_override_pavilion/output/01_merged.usda)

## Semantic errors

These cases return **2** after lexing and parsing all nine files. Each row pairs the failing notebook with its working model. Source links open at the reported line.

| Error notebook | Diagnostic location | Change that restores the working model |
| --- | --- | --- |
| [04 · Unknown pillar](04_bad_pillar/compile.ipynb) | `SEM002` · [wall.usd:9:33](04_bad_pillar/wall.usd#L9) | Wall `Wall_P1_P2` names the missing pillar `P99`. Set `end_pillar` to `"P2"` as in [01](01_gable_schoolhouse/wall.usda). |
| [05 · Oversized window](05_bad_window/compile.ipynb) | `SEM003` · [door_window.usd:9:31](05_bad_window/door_window.usd#L9) | The 12 m window exceeds the wall span. Restore `size = (1.45, 1.92)` as in [02](02_hip_cottage/door_window.usd). |
| [06 · Unknown room role](06_bad_role/compile.ipynb) | `SEM004` · [room.usd:10:43](06_bad_role/room.usd#L10) | The library requests the unknown role `"garage"`. Restore the `"study"` preset from [03](03_hip_gable_residence/room.usd). |

## Pavilion errors

Each notebook changes one layer of [case 08](08_stone_override_pavilion/compile.ipynb) and returns **2**. Case 09 uses visibly corrupted text in a pillar height. Case 10 uses readable tokens and reaches the parser.

| Notebook | First failing phase | What to inspect and restore |
| --- | --- | --- |
| [09 · Garbage input](09_invalid_character/compile.ipynb) | **Lexer** · `LEX001`, then `this is not valid.` | The pillar height contains three replacement characters (`���`). Restore `2.6`. [framework.usd:9:28](09_invalid_character/framework.usd#L9) |
| [10 · Missing equals sign](10_missing_equals/compile.ipynb) | **Parser** · `PAR001` | The number is a valid token. The parser expects `=` before it. Restore `float height = 2.6`. [framework.usd:9:26](10_missing_equals/framework.usd#L9) |
| [11 · Negative eave](11_negative_eave/compile.ipynb) | **IR** · `IR001` | Semantic analysis prints `OK Pavilion`. Roof placement rejects `-0.5` m. Restore `0.5`. [roof.usd:8:42](11_negative_eave/roof.usd#L8) |
| [12 · Empty layer](12_empty_layer/compile.ipynb) | **Lexer** · `LEX002`, then `this is not valid.` | The foundation file is zero bytes. Restore the [foundation from case 08](08_stone_override_pavilion/foundation.usd). [Empty input](12_empty_layer/foundation.usd) |

See the [diagnostic reference](../../docs/errors.md) for the complete code list.
