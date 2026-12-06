# Hanok MiniUSD Compiler

Compile nine text USD layers into a traditional Korean house. The compiler checks how the building parts fit together and writes a merged USDA scene with its placement transforms.

[Run a notebook](#quick-start) · [Browse 12 examples](hanok_usd/examples/README.md) · [Run a phase test](#ready-to-run-phase-tests) · [Write a house](docs/Hanok%20Authoring%20Guide.md)

<a href="hanok_usd/examples/01_gable_schoolhouse/compile.ipynb"><img src="docs/images/schoolhouse-preview.png" width="520" alt="Rendered two-bay schoolhouse with a gable roof, timber posts and lattice windows"></a>

*Case 01 · Gable schoolhouse. Open the preview to inspect the nine layers and the compiled model.*

## Quick start

**Terminal.** From the repository root, run a single phase with Python 3.10 or later. The command-line compiler uses the standard library.

```sh
python -m miniusd --phase sema hanok_usd/examples/02_hip_cottage
```

Expected output: `OK Cottage`

**Jupyter.** Install the viewer dependencies once, then open the schoolhouse notebook.

```sh
python -m pip install -r requirements.txt
python -m jupyterlab hanok_usd/examples/01_gable_schoolhouse/compile.ipynb
```

Select **Restart Kernel and Run All Cells**. Expand a filename in the Lexer or Parser cell to see its tokens or tree. The final cell displays the model from `output/01_merged.usda`.

## Follow the compiler

| Stage | What to inspect |
| --- | --- |
| [01 · Lexer](miniusd/stage_01_lexer.py) | Each token retains its kind, original spelling, line and column. |
| [02 · LL(1) parser](miniusd/stage_02_parser.py) | The cottage window tree places `Changho` inside its wall. |
| [03 · Semantic analysis](miniusd/stage_03_sema.py) | The nine layers share a root. Each wall must name two existing pillars. |
| [04 · IR generation](miniusd/stage_04_ir.py) | The residence roof gains a placement matrix in the merged USDA. |
| [05 · 3D viewer](miniusd/stage_05_renderer.py) | The viewer follows the merged scene's asset links and renders the meshes. |

Explore the [phase driver](miniusd/stage_00_pipeline.py) or run the [full compiler notebook](hanok_compiler.ipynb).

## Ready-to-run phase tests

Use **Git Bash** in the repository root. In **PowerShell**, replace `./run.sh` with `python -m miniusd`. Run one command at a time and check its status immediately with `echo $?` in Bash or `$LASTEXITCODE` in PowerShell. Easy and Medium return **0**. Each Error case returns **2**.

### Lexer

```bash
# Easy — token rows with source positions
./run.sh --phase lex hanok_usd/examples/08_stone_override_pavilion/roof.usd
# Medium — find NUMBER with the spelling "1.45"
./run.sh --phase lex hanok_usd/examples/02_hip_cottage/door_window.usd
# Error — LEX001 at framework.usd:9:28
./run.sh --phase lex hanok_usd/examples/09_invalid_character
```

### Parser

```bash
# Easy — MainRoof is a child of Roof
./run.sh --phase parse hanok_usd/examples/08_stone_override_pavilion/roof.usd
# Medium — follow the nested wall and Changho window
./run.sh --phase parse hanok_usd/examples/02_hip_cottage/door_window.usd
# Error — PAR001 at framework.usd:9:26
./run.sh --phase parse hanok_usd/examples/10_missing_equals
```

### Semantic analysis

```bash
# Easy — OK Pavilion
./run.sh --phase sema hanok_usd/examples/08_stone_override_pavilion
# Medium — OK Cottage
./run.sh --phase sema hanok_usd/examples/02_hip_cottage
# Error — SEM002 at wall.usd:9:33
./run.sh --phase sema hanok_usd/examples/04_bad_pillar
```

### IR generation

```bash
# Easy — inspect the material override on footing F1
./run.sh --phase ir hanok_usd/examples/08_stone_override_pavilion
# Medium — inspect the transform on MainRoof
./run.sh --phase ir hanok_usd/examples/03_hip_gable_residence
# Error — IR001 at roof.usd:8:42
./run.sh --phase ir hanok_usd/examples/11_negative_eave
```

To save the residence scene, append `--emit output/residence.usda` to its IR command.

<details>
<summary><strong>Single-file checks and regression tests</strong></summary>

```bash
# Empty layer → LEX002, exit 2
./run.sh --phase ir hanok_usd/examples/12_empty_layer/foundation.usd
# Invalid character → LEX001, exit 2
./run.sh --phase ir hanok_usd/examples/09_invalid_character/framework.usd
# Automated regression suite
python -m unittest discover -s tests -v
```

</details>

## Ten-minute demo

| Time | On screen |
| --- | --- |
| 0–1 min | Introduce the language with the [schoolhouse roof](hanok_usd/examples/01_gable_schoolhouse/roof.usda). |
| 1–2 min | Run the lexer and read one token, including its line and column. |
| 2–4 min | Run the parser on the cottage window and trace its nesting. |
| 4–6 min | Open the [diagnostic reference](docs/errors.md) and run cases 04, 05 and 06. |
| 6–8 min | Run IR on the residence, explain the roof matrix and show the 3D model. |
| 8–9 min | Run the instructor's input and show the exit code. |
| 9–10 min | Both presenters explain the code on GitHub and discuss the [AI use record](docs/AI_USAGE.md). |

**More documentation** · [Notebook compiler guide (Korean PDF)](docs/Notebook%20Compiler%20Guide.pdf) · [Line-by-line code guide (Korean HTML)](docs/Line-by-Line%20Code%20Guide.html)
