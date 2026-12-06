# Example compilation results

Run completed on **2026-12-06 16:41 KST** with Git Bash on Windows. All **12** example directories were built from their nine source layers. **5** produced a merged USDA. **7** returned their expected input error with exit code **2**. All 12 example notebooks were also run from fresh kernels with cleared outputs; their compiler statuses and results matched the terminal runs.

## Results by case

| Example notebook | Full build | Compiler result |
| --- | ---: | --- |
| [01_gable_schoolhouse](../../hanok_usd/examples/01_gable_schoolhouse/compile.ipynb) | 0 | `OK Seodang` · [USDA](01_gable_schoolhouse/01_merged.usda) · 172 visible meshes |
| [02_hip_cottage](../../hanok_usd/examples/02_hip_cottage/compile.ipynb) | 0 | `OK Cottage` · [USDA](02_hip_cottage/01_merged.usda) · 143 visible meshes |
| [03_hip_gable_residence](../../hanok_usd/examples/03_hip_gable_residence/compile.ipynb) | 0 | `OK Residence` · [USDA](03_hip_gable_residence/01_merged.usda) · 210 visible meshes |
| [04_bad_pillar](../../hanok_usd/examples/04_bad_pillar/compile.ipynb) | 2 | **SEMA** · `SEM002` at `wall.usd:9:33` |
| [05_bad_window](../../hanok_usd/examples/05_bad_window/compile.ipynb) | 2 | **SEMA** · `SEM003` at `door_window.usd:9:31` |
| [06_bad_role](../../hanok_usd/examples/06_bad_role/compile.ipynb) | 2 | **SEMA** · `SEM004` at `room.usd:10:43` |
| [07_new_test_case](../../hanok_usd/examples/07_new_test_case/compile.ipynb) | 0 | `OK Residence` · [USDA](07_new_test_case/01_merged.usda) · 210 visible meshes |
| [08_stone_override_pavilion](../../hanok_usd/examples/08_stone_override_pavilion/compile.ipynb) | 0 | `OK Pavilion` · [USDA](08_stone_override_pavilion/01_merged.usda) · 34 visible meshes |
| [09_invalid_character](../../hanok_usd/examples/09_invalid_character/compile.ipynb) | 2 | **LEX** · `LEX001` at `framework.usd:9:28` |
| [10_missing_equals](../../hanok_usd/examples/10_missing_equals/compile.ipynb) | 2 | **PARSE** · `PAR001` at `framework.usd:9:26` |
| [11_negative_eave](../../hanok_usd/examples/11_negative_eave/compile.ipynb) | 2 | `OK Pavilion` → **IR** · `IR001` at `roof.usd:8:42` |
| [12_empty_layer](../../hanok_usd/examples/12_empty_layer/compile.ipynb) | 2 | **LEX** · `LEX002` at `foundation.usd:1:1` |

## Diagnostics

The following blocks reproduce the full-build standard error. No failing build generated a USDA file.

**04_bad_pillar**

```text
hanok_usd\examples\04_bad_pillar\wall.usd:9:33: error[SEM002]: /Seodang/Walls/Wall_P1_P2: pillar P99 was not found
```

**05_bad_window**

```text
hanok_usd\examples\05_bad_window\door_window.usd:9:31: error[SEM003]: /Cottage/Walls/Wall_P1_P2/Changho: opening extends beyond the wall bounds
```

**06_bad_role**

```text
hanok_usd\examples\06_bad_role\room.usd:10:43: error[SEM004]: /Residence/Rooms/Room_Library: unknown room role garage
```

**09_invalid_character**

```text
hanok_usd\examples\09_invalid_character\framework.usd:9:28: error[LEX001]: unexpected character '\ufffd'
this is not valid.
```

**10_missing_equals**

```text
hanok_usd\examples\10_missing_equals\framework.usd:9:26: error[PAR001]: expected token ASSIGN
```

**11_negative_eave**

```text
hanok_usd\examples\11_negative_eave\roof.usd:8:42: error[IR001]: /Pavilion/Roof/MainRoof: eave must be positive
```

**12_empty_layer**

```text
hanok_usd\examples\12_empty_layer\foundation.usd:1:1: error[LEX002]: input contains no tokens
this is not valid.
```

## Reproduce the results

A full build prints completed token streams and syntax trees to the terminal. On success it writes the merged USDA to the output directory. Diagnostics go to standard error. Run `echo $?` immediately after the command to display its exit status in Git Bash.

From the project root, for example:

```bash
./run.sh build --input-dir hanok_usd/examples/03_hip_gable_residence --out docs/compiler-results/03_hip_gable_residence
echo $?
./run.sh --phase ir hanok_usd/examples/09_invalid_character
echo $?
```
