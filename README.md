# Hanok MiniUSD compiler

Build a traditional Korean house from nine text USD layers. The compiler reads the building parts, checks how they fit together and writes a single USDA scene with placement transforms and relative links to the geometry. Python 3.10 or later runs the compiler using the standard library.

Write your own nine-layer house using the [Hanok authoring guide](docs/Hanok%20Authoring%20Guide.md).

## Open an example notebook

Extract the entire ZIP or clone the repository. In the project root, install the notebook dependencies once, then open the [schoolhouse notebook](hanok_usd/examples/01_gable_schoolhouse/compile.ipynb):

```sh
python -m pip install -r requirements.txt
python -m jupyterlab hanok_usd/examples/01_gable_schoolhouse/compile.ipynb
```

Select **Restart Kernel and Run All Cells**. The compile cell calls the [shared Python pipeline](miniusd/stage_00_pipeline.py) once for all nine layers. Each numbered cell displays one result from that run. Expand a filename under **Lexer** or **Parser** to inspect its tokens or tree. The following cells show the semantic result, merged IR and 3D preview. After editing an input, rerun the compile cell and the cells below it.

The notebooks include saved stage outputs and static previews for reading on GitHub. Running a successful example opens the interactive model and writes `output/01_merged.usda` inside that example folder. The kernel can start in the example folder or at the project root.

## Choose a scene

Each row pairs a working building with a copy containing one changed property. The mesh counts below are from the 3D viewer. The last column gives the diagnostic and its one-based source position.

| Working example | Rooms and visible meshes | Error example | Changed property and expected diagnostic |
|---|---|---|---|
| [01_gable_schoolhouse](hanok_usd/examples/01_gable_schoolhouse/compile.ipynb) · gable roof | Study and archive · 172 | [04_bad_pillar](hanok_usd/examples/04_bad_pillar/compile.ipynb) | Wall points to `P99` · `SEM002` at `wall.usd:9:33` |
| [02_hip_cottage](hanok_usd/examples/02_hip_cottage/compile.ipynb) · hip roof | Kitchen and bedroom · 143 | [05_bad_window](hanok_usd/examples/05_bad_window/compile.ipynb) | 12 m window exceeds the wall width · `SEM003` at `door_window.usd:9:31` |
| [03_hip_gable_residence](hanok_usd/examples/03_hip_gable_residence/compile.ipynb) · hip-and-gable roof | Kitchen, library and bedroom · 210 | [06_bad_role](hanok_usd/examples/06_bad_role/compile.ipynb) | Library role is `garage` · `SEM004` at `room.usd:10:43` |

[07_new_test_case](hanok_usd/examples/07_new_test_case/compile.ipynb) is a fourth working example. Its 6 × 6 m footprint contains a kitchen, library and bedroom in three bays, with eight posts and two interior partitions.

Each valid case includes its compiled USDA. In error notebooks 04–06 the **Semantic analysis** cell shows compiler status 2, the source location and the diagnostic. The remaining cells explain why the IR and model were skipped. The Python kernel stays available to inspect the earlier outputs.

### Pavilion phase examples

Examples 08–12 use the same four-post pavilion. Each folder contains nine USD layers and a `compile.ipynb` notebook with saved phase outputs. The open sides and single deck leave the wall, opening, partition, room and furnishing layers empty of geometry. In each error example, compare the indicated file with example 08 to see the one change.

| Notebook | What to look for |
|---|---|
| [08 · Stone override pavilion](hanok_usd/examples/08_stone_override_pavilion/compile.ipynb) | In `foundation.usd`, the declaration `over "F1"` changes the granite footing's material to `weathered_granite`. Inspect it in the merged USDA and open the 3D preview. |
| [09 · Invalid character](hanok_usd/examples/09_invalid_character/compile.ipynb) | The lexer encounters `%` in a pillar height at `framework.usd:9:28` and reports `LEX001`. |
| [10 · Missing equals sign](hanok_usd/examples/10_missing_equals/compile.ipynb) | The height tokens pass lexing. The parser expects `=` before the number at `framework.usd:9:26` and reports `PAR001`. |
| [11 · Negative eave](hanok_usd/examples/11_negative_eave/compile.ipynb) | Semantic analysis prints `OK Pavilion`. IR rejects the negative eave at `roof.usd:8:42` with `IR001`. |
| [12 · Empty layer](hanok_usd/examples/12_empty_layer/compile.ipynb) | The foundation file is zero bytes. The lexer reports `LEX002` at `foundation.usd:1:1`. |

## Inspect the compiler implementation

To edit the compiler stages in notebook cells, open the full implementation from the project root:

```sh
python -m jupyterlab hanok_compiler.ipynb
```

In the [notebook](hanok_compiler.ipynb), select **Restart Kernel and Run All Cells**. The last cell shows the schoolhouse tokens, syntax trees, semantic result, IR and model. Rotate the building or toggle the roof in the legend. To change buildings, edit the last cell and press **Shift+Enter**:

```python
SOURCE = "hanok_usd/examples/03_hip_gable_residence"
status = present(SOURCE, model=True)
```

Use `model=False` for a text-only run. The notebook writes to `output/<input_stem>_merged.usda` **at the repository root**. The viewer follows the merged layer's references. When moving a packaged preview, copy the entire [hanok_usd](hanok_usd/) directory so that relative asset paths still resolve. The package includes the 26 assets used by the scenes and room presets. Supply any additional assets referenced by a live input at its authored paths.

## Inspect a compiler phase

Use Bash for the course interface below. In PowerShell replace `./run.sh` with `python -m miniusd`. The phase command prints the requested result. A folder supplies all nine layers in this order: `foundation`, `framework`, `floor`, `wall`, `door_window`, `roof`, `inner_wall`, `room`, `interior`. Use one text `.usd` or `.usda` per part. A single instructor-supplied text file is also accepted.

```sh
./run.sh --phase lex hanok_usd/examples/01_gable_schoolhouse/foundation.usda
./run.sh --phase parse hanok_usd/examples/02_hip_cottage/door_window.usd
./run.sh --phase sema hanok_usd/examples/04_bad_pillar
./run.sh --phase ir hanok_usd/examples/03_hip_gable_residence --emit output/residence.usda
```

| Phase | What to point out |
|---|---|
| [Lexer](miniusd/stage_01_lexer.py) | Each token row contains the kind, quoted source spelling, line and column. |
| [LL(1) parser](miniusd/stage_02_parser.py) | In the cottage window layer, indentation places `Changho` inside `Wall_P1_P2`. |
| [Semantic analysis](miniusd/stage_03_sema.py) | The wall and window declarations share a prim path. The analyzer merges them and checks the opening against the distance between its pillars. |
| [IR generation](miniusd/stage_04_ir.py) | The emitted `xformOp:transform` on `MainRoof` positions and scales the roof over the foundation footprint. The source tree contains its asset and eave length. |
| [Renderer](miniusd/stage_05_renderer.py) | After a successful build, the viewer reads the saved layer, follows the asset links and applies the transforms to its meshes. |

The [pipeline](miniusd/stage_00_pipeline.py) runs the stages in order. For a single-file build use `python -m miniusd build --scene <path> --out output`. With `--phase ir --emit`, saved asset links are relative to the destination file. Printed IR uses the current working directory as its base.

## Ten-minute demo

| Time | Show |
|---|---|
| 0–1 min | Open the schoolhouse roof layer and explain the roof reference and eave length. |
| 1–2 min | Run the lexer on the schoolhouse foundation and read one complete token row. |
| 2–4 min | Run the parser on the cottage window layer and follow the nesting to `Changho`. |
| 4–6 min | Open the diagnostic reference, then show the semantic analysis cells in notebooks 04, 05 and 06. |
| 6–8 min | Run IR on the residence, explain its roof transform and show the compiled model. |
| 8–9 min | Pass the supplied file path to the requested phase. Keep the same command ready for a second input. |
| 9–10 min | Both presenters explain their source on GitHub and describe their AI use. |

## Ready-to-run phase tests

Start Git Bash in the extracted repository. Each row below is a saved input. Run the command and immediately run `echo $?`. A successful phase prints its result and returns 0. Each intentional error prints one diagnostic on standard error and returns 2.

| Phase | Level | Command from the repository root | Expected observation |
|---|---|---|---|
| Lexer | Easy | `./run.sh --phase lex hanok_usd/examples/08_stone_override_pavilion/roof.usd` | Token kind, spelling, line and column · 0 |
| Lexer | Medium | `./run.sh --phase lex hanok_usd/examples/02_hip_cottage/door_window.usd` | `NUMBER` with spelling `"1.45"` · 0 |
| Lexer | Error | `./run.sh --phase lex hanok_usd/examples/09_invalid_character` | `LEX001` at framework.usd:9:28 · 2 |
| Parser | Easy | `./run.sh --phase parse hanok_usd/examples/08_stone_override_pavilion/roof.usd` | MainRoof nested inside the Roof scope · 0 |
| Parser | Medium | `./run.sh --phase parse hanok_usd/examples/02_hip_cottage/door_window.usd` | Changho nested under Wall_P1_P2 · 0 |
| Parser | Error | `./run.sh --phase parse hanok_usd/examples/10_missing_equals` | `PAR001` at framework.usd:9:26 · 2 |
| Semantic | Easy | `./run.sh --phase sema hanok_usd/examples/08_stone_override_pavilion` | `OK Pavilion` · 0 |
| Semantic | Medium | `./run.sh --phase sema hanok_usd/examples/02_hip_cottage` | `OK Cottage` · 0 |
| Semantic | Error | `./run.sh --phase sema hanok_usd/examples/04_bad_pillar` | `SEM002` in wall.usd at 9:33 · 2 |
| IR | Easy | `./run.sh --phase ir hanok_usd/examples/08_stone_override_pavilion` | Footing F1 with material `weathered_granite` · 0 |
| IR | Medium | `./run.sh --phase ir hanok_usd/examples/03_hip_gable_residence` | Roof placement in `xformOp:transform` · 0 |
| IR | Error | `./run.sh --phase ir hanok_usd/examples/11_negative_eave` | `IR001` at roof.usd:8:42 · 2 |

Use one layer to demonstrate tokens and nesting, and the whole example folder to demonstrate semantic analysis and IR. Run `./run.sh --phase sema hanok_usd/examples/11_negative_eave` to see `OK Pavilion` before demonstrating its IR failure. For the Section 4 single-file checks, run `./run.sh --phase ir hanok_usd/examples/12_empty_layer/foundation.usd` and `./run.sh --phase ir hanok_usd/examples/09_invalid_character/framework.usd`. They return 2 with `LEX002` and `LEX001`, respectively.

**Windows runtime.** The launcher probes Python candidates on PATH for Python 3.10+ and skips unusable candidates. To select Anaconda explicitly, set `HANOK_PYTHON` to its executable path in Git Bash (quote paths containing spaces). An unusable explicit selection reports `RUN001` and status 1. Check the interpreter and the test cases before the Zoom session. Run the regression suite from the repository root with `python -m unittest discover -s tests -v`.

**GitHub and both presenters.** Schedule the final push for **December 6, 2026** and verify its date on the remote repository. Before joining Zoom, open the terminal, the docs folder and the GitHub source pages for the [lexer](miniusd/stage_01_lexer.py) and the [parser](miniusd/stage_02_parser.py). Explain code using those GitHub pages. Each presenter should be ready to answer independently about implementation and AI use. [Diagnostic codes](docs/errors.md) · [AI use record](docs/AI_USAGE.md) · [Notebook guide (Korean PDF)](docs/Notebook%20Compiler%20Guide.pdf) · [Line-by-line source guide (Korean HTML)](docs/Line-by-Line%20Code%20Guide.html)
