# How we used AI to build the compiler

To our team, the single most important principle when working with AI is that you must never hand everything over to it—the developers themselves have to keep a firm grip on the overall flow and architecture from start to finish. Because of this belief, we intentionally began the project **without using AI at all**, first studying compiler fundamentals and grasping the overall structure before starting implementation. Below is the full story of how we designed and built the compiler step by step.

## 1. Our design process, workflow, and AI tools

### Starting with brainstorming (no AI)

At our very first meeting, we began with open brainstorming, because we felt there was no better way to freely exchange ideas as a team. A wide range of ideas came up—from a game character customization system to extending ongoing lab research on merging perovskite crystal lattice structures. As we compared ideas, we were drawn to the concept of constructing a traditional Korean house (*Hanok*) directly as a 3D architectural model.

Once we decided on Hanok, we started a second brainstorming session with *"Hanok"* written in the center. We used Google search to explore Hanok architecture in depth: its structural principles, characteristic features, and the different kinds of building components, while looking closely at photographs of real Hanok buildings to understand how they are actually put together.

### Systematizing our ideas with flowcharts

Most of our core architectural rules and foundational design decisions—such as using the foundation stones (*주춧돌*) as the spatial anchor for the rest of the building—came directly out of that first brainstorming session.

However, we knew that feeding raw brainstorming notes straight into an AI would almost certainly cause us to lose sight of the overall structure. To avoid that, we used **flowcharts** as our tool to organize and systematize our ideas. Matching the stages of a compiler (`lex`, `parse`, `sema`, `ir`), we wrote out the structure and the detailed logic of each stage **by hand**, reviewing each other's notes and filling in the gaps that the other teammate had missed. After completing our rough hand-drawn flowcharts, we took photos of our paper sketches, uploaded them, and turned them into clean online flowcharts.

### Working block by block with OpenAI Codex

Only after our flowcharts were in place did we begin collaborating actively with AI (**OpenAI Codex**). Because our flowcharts were drawn by hand, they naturally had missing details and rough edges. Even so, rather than asking AI to fix or generate the entire compiler at once, we stuck to our original goal of keeping full control of the structure: we opened up **one flowchart block at a time**, refined it, verified it together, and—most importantly—learned from each piece as we went.

Had we generated the whole codebase in a single pass, trying to study thousands of lines of unfamiliar code would have been nearly impossible. Working block by block kept each unit to roughly **10–30 lines of code**, which made it genuinely manageable to read, understand, and check. By assembling those verified blocks one by one, we built the lexer, then combined the next set of blocks into the parser, and gradually constructed the full compiler.

### What surprised us about this approach

That is how we designed and built the entire codebase. What surprised us most was the outcome. We originally chose this hand-drawn architecture and flowchart-first workflow because our professor emphasized that we must thoroughly understand every file and line of our code. Yet compared to previous projects we had worked on—and even compared to projects where everything is generated all at once—this method gave us not only much stronger understanding and higher project completeness, but also **faster overall completion**. Because we genuinely understood the structure of our compiler, locating bugs and making fixes became far easier.

| Module | What we asked OpenAI Codex to implement (block by block) |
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

## 5. Two files we can explain line by line

- [`miniusd/stage_01_lexer.py`](../miniusd/stage_01_lexer.py): `TokenType` definitions, `Token` (`value` and original `text`), regular-expression priority order in `Lexer.tokenize`, and line/column tracking for `LEX001` diagnostics.
- [`miniusd/stage_02_parser.py`](../miniusd/stage_02_parser.py): AST dataclasses (`ProgramNode`, `PrimNode`, `PropertyNode`, `MetadataNode`), LL(1) single-token lookahead parsing for nested prims and typed values, and `PAR001` error reporting.

Run the [phase checks](../README.md#ready-to-run-phase-tests) or open the [example notebooks](../hanok_usd/examples/README.md) to inspect the expected outputs.
