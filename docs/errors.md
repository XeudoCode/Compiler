# Compiler diagnostics

A diagnostic is one line on standard error:

```text
file:line:column: error[CODE]: message
```

Coordinates start at 1. A `build` can complete earlier phases before it detects a bad value. Its token and tree output remains on standard output. A single `--phase` command prints its requested result on success. Exit statuses are 0 for success, 2 for a command or input error and 1 for a runtime failure.

## Reproduce the three presentation errors

Open an error notebook ([04_bad_pillar](../hanok_usd/examples/04_bad_pillar/compile.ipynb), [05_bad_window](../hanok_usd/examples/05_bad_window/compile.ipynb), [06_bad_role](../hanok_usd/examples/06_bad_role/compile.ipynb)) and run all cells. **Semantic analysis** reports compiler status 2 after nine token streams and nine trees. **Intermediate representation** and **3D preview** show that the build stopped. For the same diagnostic and process exit status in a terminal, run `python -m miniusd --phase sema hanok_usd/examples/04_bad_pillar` from the project root and substitute the desired case folder.

| Location | Expected diagnostic message | Working value |
|---|---|---|
| [wall.usd](../hanok_usd/examples/04_bad_pillar/wall.usd) · 9:33 | `error[SEM002]: /Seodang/Walls/Wall_P1_P2: pillar P99 was not found` | End pillar `P2` |
| [door_window.usd](../hanok_usd/examples/05_bad_window/door_window.usd) · 9:31 | `error[SEM003]: /Cottage/Walls/Wall_P1_P2/Changho: opening extends beyond the wall bounds` | Size `(1.45, 1.92)` |
| [room.usd](../hanok_usd/examples/06_bad_role/room.usd) · 10:43 | `error[SEM004]: /Residence/Rooms/Room_Library: unknown room role garage` | Role `"study"` |

Partition openings under `Rooms/InnerWall_…` use the same type and size checks as exterior openings. Declaring `string size = "abc"` reports `SEM001` during semantic analysis; a correctly typed opening wider than its partition reports `SEM003`. In either case the compiler status is 2. Only exterior walls affect enclosure visibility.

For saved lexer, parser and IR errors, open the [pavilion example notebooks](../README.md#pavilion-phase-examples) or use the [phase test commands](../README.md#ready-to-run-phase-tests).

## Code reference

| Code | Condition | Example |
|---|---|---|
| `CLI001` | Invalid command, phase or output argument | Request `--emit` during lexing. |
| `SRC001` | Missing, ambiguous or unreadable input, invalid UTF-8, or incorrect input kind | Give a nine-layer directory two files for the same class. |
| `LEX001` | Invalid token, malformed literal or unrepresentable number | Insert a `%` outside a quoted string. |
| `LEX002` | The lexer reaches the end without an input token | Pass an empty file. |
| `PAR001` | Declaration, delimiter, metadata or typed value violates the grammar | Remove the equals sign from a property. |
| `PAR002` | Nested declarations exceed the runtime recursion limit | Nest prim declarations beyond the available stack depth. |
| `SEM001` | Invalid prim, property, type, scope or shared root | Declare one property twice in a prim. |
| `SEM002` | Invalid pillar or foundation relationship | Reference a missing pillar. |
| `SEM003` | Invalid geometry, dimension, count or intersection | Make an opening wider than its wall. |
| `SEM004` | Unsupported room role or layout selection | Assign `garage` as a room role. |
| `SEM005` | Broken asset or composition link, unmatched override, invalid variant or malformed linked layer | Reference a missing roof asset. |
| `IR001` | Placement cannot satisfy layout requirements | Set a roof eave to a negative value in a copy of a valid building. |
| `RUN001` | Runtime unavailable, output inaccessible or unexpected internal failure | Give the Bash launcher an unavailable Python executable via `HANOK_PYTHON`. |

The CLI includes the source path in the diagnostic. Its separators follow the host operating system. Check the status with `echo $?` in Bash or `$LASTEXITCODE` in PowerShell immediately after the command.
