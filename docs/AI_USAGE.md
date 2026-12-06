# How we used AI to build the compiler

We designed the building rules and compiler flow on paper. We then used OpenAI Codex to implement one stage at a time and checked each stage against its design.

## 1. Design and implementation

1. **Agree on the building rules.** At our first meeting we worked out how foundation stones establish a grid, how pillars attach to stones, and how the floors, walls, openings, rooms and roof follow those pillars.
2. **Draw the data flow.** We drew a flowchart for the whole compiler and one for each phase. Each specified the input, output, data structures and error rules.
3. **Request one module.** For the lexer, for example, we gave Codex our token table and priority order and asked it to implement `Lexer.tokenize`.
4. **Connect and check.** Once a module matched its flowchart, we connected it to the driver. We traced source positions, syntax trees, merged layers and 3D placement through the full pipeline.

| Module | What we asked Codex to implement |
| --- | --- |
| [00 · Driver](../miniusd/stage_00_pipeline.py) | Phase execution, exit codes and source-position lookup |
| [01 · Lexer](../miniusd/stage_01_lexer.py) | Regular-expression scanner and token table |
| [02 · Parser](../miniusd/stage_02_parser.py) | LL(1) parsing rules derived from our FIRST sets |
| [03 · Semantic analysis](../miniusd/stage_03_sema.py) | Nine-layer merge and building-rule checks |
| [04 · IR generation](../miniusd/stage_04_ir.py) | Placement matrices, wall panels and roof fitting |
| [05 · Viewer](../miniusd/stage_05_renderer.py) | Offline 3D preview of the merged scene |

## 2. A suggestion we kept

Codex suggested keeping the **original spelling** of each token alongside its **converted value**. For the window width `1.45`, `Token.text` supplies the spelling for the lexer display and `Token.value` supplies a number for the parser.

The parser also records the line and column of each property value. When semantic analysis discovers an oversized window after merging the house, the diagnostic still points to the authored value at `door_window.usd:9:31`. [Case 05 source](../hanok_usd/examples/05_bad_window/door_window.usd#L9)

## 3. A defect we corrected

| What we observed | What we changed |
| --- | --- |
| An early IR draft made asset links relative to a temporary file. When we followed the handoff in our flowchart and saved the output in another folder, the links broke. | `portable_ir` formats printed links relative to the working directory. `save_merged` writes links relative to the saved scene. |
| During review, we found that windows on interior partitions skipped validation. Invalid window dimensions could reach IR placement. | We moved `check_openings` so every wall's openings pass semantic checks before placement. |

## 4. Authorship and verification

| Contribution | Work |
| --- | --- |
| **Team** | Building rules, paper flowcharts, 26 assets, base nine-layer houses and the review that identified the partition-window bug |
| **Codex-assisted cases** | Cases 04–06 and 09–12, each derived from a working model by changing one input |
| **Automated checks** | Compiler exit codes, source locations, diagnostic formatting, partition openings and Bash runtime selection |

Run the regression suite from the repository root.

```sh
python -m unittest discover -s tests -v
```

[Regression tests](../tests/test_demo.py) · [Example notebooks](../hanok_usd/examples/README.md)

## 5. Two files for the live walkthrough

- **Lexer.** Follow `Lexer.tokenize` from matched text to a token kind, spelling and source position. [Lexer source](../miniusd/stage_01_lexer.py)
- **Parser.** Follow `parse_prim_decl` and `finish_prim_decl` as they build the cottage's nested wall and window. [Parser source](../miniusd/stage_02_parser.py)
