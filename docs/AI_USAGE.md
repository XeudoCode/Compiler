# AI use in the Hanok compiler

## 1. Tools and scope

OpenAI Codex assisted with the regular-expression lexer, LL(1) parser, semantic diagnostics, USDA generation, viewer and presentation notebook. It also helped organize the modules and write the examples, checks and documentation.

## 2. A useful contribution

Codex helped preserve original token spelling alongside the parsed value and source position. The lexer can now display the exact text a presenter points to, and a later phase can report where a bad value was written. Compare the displayed tree for the cottage window with the token rows for its size.

## 3. A mistake and its correction

An early IR printer used the location of a temporary output file when formatting asset paths. Moving that text to another directory made the links point to the wrong place. The compiler now formats printed IR relative to the working directory and saved USDA relative to its destination. Rebuilding and reopening a scene from a relocated copy tests that distinction.

## 4. Test authorship and checks

The original project supplied the asset collection and source material. Codex assisted with generating the presentation cases and verification commands. Each error building changes one property of a working building. The checks execute each example notebook, inspect its phase outputs, compare compiler status and diagnostic location, and render the successful buildings. Team members can repeat the checks with **Restart Kernel and Run All Cells** in each example folder.

The team reported the unchecked inner-wall opening. Codex reproduced it through the public CLI, prepared the saved phase inputs and added regression tests for partition openings, diagnostic paths and Windows runtime selection. Run the tests with `python -m unittest discover -s tests -v`.

## 5. Two files for the walkthrough

- Follow `Lexer.tokenize` from matched spelling to token kind, line and column. [stage_01_lexer.py](../miniusd/stage_01_lexer.py)
- Follow `Parser.parse_prim_decl` and `finish_prim_decl` through the nested wall and window declarations. [stage_02_parser.py](../miniusd/stage_02_parser.py)
