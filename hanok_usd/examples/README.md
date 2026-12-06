# Hanok MiniUSD test cases

Each notebook compiles nine USD layers once. Open a case below and choose **Restart Kernel and Run All Cells** to follow its tokens, parse trees, semantic result and merged USDA. A successful build also displays a 3D preview. In an error case, the cell for the failing phase shows the diagnostic and its source location.

## Working scenes · exit 0

| Notebook | What the case demonstrates | What to verify |
|---|---|---|
| [01 · Gable schoolhouse](01_gable_schoolhouse/compile.ipynb) | A gable roof spans a study and an archive. Both rooms use the `study` preset. [Room declarations](01_gable_schoolhouse/room.usda) | Semantic analysis prints `OK Seodang`. The preview shows 172 visible meshes. |
| [02 · Hip-roofed cottage](02_hip_cottage/compile.ipynb) | A kitchen and a bedroom share a hip roof. In the parse tree, the lattice window `Changho` sits under `Wall_P1_P2`. [Window layer](02_hip_cottage/door_window.usd) | The window size is `(1.45, 1.92)`. The scene passes its wall-boundary check and renders 143 visible meshes. |
| [03 · Hip-and-gable residence](03_hip_gable_residence/compile.ipynb) | Three bays house a kitchen, library and bedroom. The roof source specifies a 0.65 m eave. The IR computes the transform that fits the roof over the building. [Roof layer](03_hip_gable_residence/roof.usd) | Find `xformOp:transform` on `MainRoof` in the merged USDA. The preview shows 210 visible meshes. |
| [07 · Residence with unequal bays](07_new_test_case/compile.ipynb) | Eight posts define a 6 × 6 m footprint. The kitchen, library and bedroom occupy adjacent bays 1.9 m, 1.9 m and 2.2 m wide. [Floor connections](07_new_test_case/floor.usd) · [Foundation positions](07_new_test_case/foundation.usd) | Trace each floor's four pillar IDs to its corners. The preview shows the furnished three-bay layout with 210 visible meshes. |
| [08 · Stone override pavilion](08_stone_override_pavilion/compile.ipynb) | Four posts support a gable roof over an open deck. The foundation layer defines footing `F1` with material `granite`, then changes it with `over "F1"`. [Foundation layer](08_stone_override_pavilion/foundation.usd) | The parse tree shows both declarations. The merged footing has material `weathered_granite`, and the pavilion renders 34 visible meshes. |

## Intentional errors · exit 2

The **Working case** column identifies the model to compare against. Locations are one-based and point into the linked USD source.

| Notebook | Working case | Input change | First failing phase and location | How to restore the model |
|---|---|---|---|---|
| [04 · Unknown pillar](04_bad_pillar/compile.ipynb) | 01 | Wall `Wall_P1_P2` names `P99` as its end pillar. The framework defines no such pillar. | Semantic analysis · `SEM002` · [wall.usd:9:33](04_bad_pillar/wall.usd#L9) | Set `end_pillar` to `"P2"`. |
| [05 · Oversized window](05_bad_window/compile.ipynb) | 02 | The 12 m width of `Changho` exceeds the span between its wall's pillars. | Semantic analysis · `SEM003` · [door_window.usd:9:31](05_bad_window/door_window.usd#L9) | Restore `size = (1.45, 1.92)`. |
| [06 · Unknown room role](06_bad_role/compile.ipynb) | 03 | The library requests the role `"garage"`, which has no furnishing preset. | Semantic analysis · `SEM004` · [room.usd:10:43](06_bad_role/room.usd#L10) | Set `compiler:role` to `"study"`. |
| [09 · Invalid character](09_invalid_character/compile.ipynb) | 08 | Pillar P1 contains `float height = %`. The lexer cannot produce a token for `%`. | Lexer · `LEX001` · [framework.usd:9:28](09_invalid_character/framework.usd#L9) | Replace `%` with `2.6`. |
| [10 · Missing equals sign](10_missing_equals/compile.ipynb) | 08 | `float height 2.6` produces valid tokens. The parser reaches the number while expecting `=`. | Parser · `PAR001` · [framework.usd:9:26](10_missing_equals/framework.usd#L9) | Restore `float height = 2.6`. |
| [11 · Negative eave](11_negative_eave/compile.ipynb) | 08 | Semantic analysis prints `OK Pavilion`. During roof placement, IR rejects the eave length of `-0.5` m. | IR · `IR001` · [roof.usd:8:42](11_negative_eave/roof.usd#L8) | Set `compiler:eave` to `0.5`. |
| [12 · Empty foundation layer](12_empty_layer/compile.ipynb) | 08 | The foundation file exists and contains zero bytes. The lexer reaches end of input before reading a token. | Lexer · `LEX002` · [foundation.usd:1:1](12_empty_layer/foundation.usd) | Restore the [foundation layer from case 08](08_stone_override_pavilion/foundation.usd). |

For the Easy, Medium and Error commands for each phase, see the [demo command table](../../README.md#ready-to-run-phase-tests). The [diagnostic reference](../../docs/errors.md) explains each error code.
