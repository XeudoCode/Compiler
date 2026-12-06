# Compiler diagnostics

Every failed phase writes a diagnostic with the filename, one-based line and column, error code and message to standard error. Three input failures append `this is not valid.` on its own line: blank input (`LEX002`), a Unicode replacement character (`�`) or NUL (`LEX001`), and undecodable UTF-8 bytes (`SRC001`). All three return status 2.

```text
wall.usd:9:33: error[SEM002]: /Seodang/Walls/Wall_P1_P2: pillar P99 was not found
```

[Exit codes](#exit-codes) · [Reproduce an error](#reproduce-an-error) · [Find a code](#code-reference)

## Exit codes

| Status | Meaning | Output from a single phase command |
| ---: | --- | --- |
| **0** | Phase completed | The result on standard output |
| **2** | Input or command error | One diagnostic on standard error |
| **1** | Runtime or output failure | One `RUN001` diagnostic on standard error |

Check the status immediately after the command with `echo $?` in Git Bash or `$LASTEXITCODE` in PowerShell.

## Reproduce an error

### Three semantic checks

Run each command separately from the repository root.

```bash
./run.sh --phase sema hanok_usd/examples/04_bad_pillar
./run.sh --phase sema hanok_usd/examples/05_bad_window
./run.sh --phase sema hanok_usd/examples/06_bad_role
```

| Case and code | Source position | Repair |
| --- | --- | --- |
| **04** · `SEM002` | [wall.usd:9:33](../hanok_usd/examples/04_bad_pillar/wall.usd#L9) | The wall names the missing pillar `P99`. Set its end pillar to `P2`. |
| **05** · `SEM003` | [door_window.usd:9:31](../hanok_usd/examples/05_bad_window/door_window.usd#L9) | A 12 m window exceeds its wall. Restore `size = (1.45, 1.92)`. |
| **06** · `SEM004` | [room.usd:10:43](../hanok_usd/examples/06_bad_role/room.usd#L10) | The library requests `garage`. Select the supported role `study`. |

Openings on interior partitions undergo the same type and size checks as openings on exterior walls. Only exterior openings affect whether the interior is hidden.

### Lexer, parser and IR checks

```bash
# LEX001 at framework.usd:9:28, then "this is not valid."
./run.sh --phase lex hanok_usd/examples/09_invalid_character
# LEX002 at foundation.usd:1:1, then "this is not valid."
./run.sh --phase lex hanok_usd/examples/12_empty_layer
# PAR001 · missing equals sign at framework.usd:9:26
./run.sh --phase parse hanok_usd/examples/10_missing_equals
# IR001 · negative eave at roof.usd:8:42
./run.sh --phase ir hanok_usd/examples/11_negative_eave
```

## Code reference

### Command, input and parsing

| Code | Cause | Example trigger |
| --- | --- | --- |
| `CLI001` | Invalid command, phase or output option | Supply `--emit` with `--phase lex`. |
| `SRC001` | Missing, ambiguous, unreadable or incorrectly encoded input | Pass a missing file or supply both `floor.usd` and `floor.usda` in one house. |
| `LEX001` | Unknown character, malformed literal or unrepresentable number | Use `%` as a pillar height. |
| `LEX002` | Input yields no tokens | Pass an empty or comment-only file. Only blank input adds the second line. |
| `PAR001` | Unexpected token, declaration or typed value | Omit the equals sign in a property. |
| `PAR002` | Declarations exceed the available recursion depth | Nest prim declarations beyond the runtime limit. |

### Semantics, placement and runtime

| Code | Cause | Example trigger |
| --- | --- | --- |
| `SEM001` | Invalid prim name, property type, shared root or scope | Declare a property twice, or give an opening a string-valued `size`. |
| `SEM002` | Invalid pillar or foundation reference | Point a wall to `P99`. |
| `SEM003` | Invalid geometry, dimensions, count or wall intersection | Make a window wider than its wall. |
| `SEM004` | Unsupported room role or layout mode | Give the library the role `garage`. |
| `SEM005` | Unresolved asset, invalid composition link, unmatched override or link cycle | Reference a missing asset file. |
| `IR001` | Placement cannot satisfy a layout rule | Set a roof eave to `-0.5`. |
| `RUN001` | Unavailable Python runtime, output failure or internal exception | Set `HANOK_PYTHON` to a missing executable before running `run.sh`. |

[Open the example notebooks](../hanok_usd/examples/README.md) · [Return to the demo commands](../README.md#ready-to-run-phase-tests)
