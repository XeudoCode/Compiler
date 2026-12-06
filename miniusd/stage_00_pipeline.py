"""Drive the lex, parse, semantic and IR phases and report diagnostics at source locations."""

from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from .shared_errors import SceneError
from .stage_04_ir import generate_ir, portable_ir
from .stage_01_lexer import CorruptTextError, HanokLexError, Lexer, token_text
from .stage_02_parser import HanokSyntaxError, Parser, nodes, tree_text
from .shared_project import ASSETS, class_files
from .stage_03_sema import analyze


INVALID_SOURCE_TEXT = "this is not valid."


@dataclass
class Compilation:
    sections: list = field(default_factory=list)
    status: int = 0
    diagnostic: str = ""
    phase: str = "lex"
    output: Path | None = None


def locate(programs, issue):
    candidates = []
    for file, program in programs:
        for path, node, _ in nodes(program):
            if issue.site is not None:
                sites = [node, *node.properties, *node.metadata.subLayers, *node.metadata.references]
                # An exact AST node identifies the authored location even after layers have been merged.
                if any(site is issue.site for site in sites):
                    return file, issue.site.line, issue.site.column
            if issue.path == path or issue.path.startswith(path + "/"):
                prop = next((p for p in node.properties if p.name == issue.field), None)
                line, column = (prop.value_line, prop.value_column) if prop else (node.line, node.column)
                candidates.append((len(path), prop is not None, len(candidates), file, line, column))
    if candidates:
        # Prefer the deepest matching prim, then its property, then the latest declaration.
        return max(candidates)[-3:]
    file, program = programs[0]
    return file, program.prims[0].line, program.prims[0].column


def compile_phases(source, stop="ir", emit=None, *, assets=ASSETS, cwd=None, on_section=None):
    """Collect completed sections and optionally notify on_section(phase, filename, text) immediately."""
    source = Path(source)
    source_file = source
    result = Compilation()
    line = column = 1
    programs = []

    def record(phase, filename, section_text):
        result.sections.append((phase, filename, section_text))
        if on_section is not None:
            on_section(phase, filename, section_text)

    def reject(code, message, status=2, *, invalid_text=False):
        result.status = status
        result.diagnostic = f"{source_file}:{line}:{column}: error[{code}]: {' '.join(str(message).split())}"
        if invalid_text:
            result.diagnostic += "\n" + INVALID_SOURCE_TEXT
        return result

    if stop not in ("lex", "parse", "sema", "ir"):
        return reject("CLI001", "unsupported compiler phase")
    if emit is not None:
        emit = Path(emit)
        if stop != "ir" or emit.suffix.lower() != ".usda":
            return reject("CLI001", "--emit requires --phase ir and a .usda output")
    try:
        try:
            source_files = class_files(source) if source.is_dir() else [source]
        except ValueError as error:
            return reject("SRC001", error)
        if emit is not None and any(emit.resolve() == path.resolve() for path in source_files):
            return reject("CLI001", "output file is the same as the input file")

        # Lex layers in source order so later corrupt text cannot mask an earlier error.
        token_streams = []
        for source_file in source_files:
            try:
                source_text = source_file.read_text(encoding="utf-8-sig")
            except OSError as error:
                return reject("SRC001", error.strerror)
            except UnicodeDecodeError as error:
                prefix = error.object[:error.start].decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
                line, column = prefix.count("\n") + 1, len(prefix.rpartition("\n")[2]) + 1
                return reject("SRC001", error, invalid_text=True)
            tokens = Lexer(source_text).tokenize()
            if len(tokens) == 1:
                line, column = tokens[0].line, tokens[0].column
                return reject("LEX002", "input contains no tokens", invalid_text=not source_text.strip())
            record("lex", source_file.name, token_text(tokens))
            token_streams.append((source_file, tokens))
        if stop == "lex":
            return result

        # PARSE: token streams -> syntax trees
        result.phase = "parse"
        for source_file, tokens in token_streams:
            program = Parser(tokens).parse()
            programs.append((source_file, program))
            record("parse", source_file.name, tree_text(program))
        if stop == "parse":
            return result

        # SEMA: syntax trees -> one checked scene
        result.phase = "sema"
        source_file = source_files[0]
        display_dir = Path(cwd or Path.cwd()).resolve()
        destination = emit.resolve() if emit is not None else display_dir / f".hanok-{uuid4().hex}.usda"
        layer = analyze(programs, Path(assets), destination)
        record("sema", "", f"OK {layer.default_prim}")
        if stop == "sema":
            return result

        # IR: checked scene -> positioned, referenced USDA
        result.phase = "ir"
        generate_ir(layer, destination, write=emit is not None)
        result.output = emit
        record("ir", "", portable_ir(layer, destination.parent, display_dir))
        return result
    except SceneError as error:
        source_file, line, column = locate(programs, error)
        return reject(error.code, error)
    except HanokLexError as error:
        line, column = error.line, error.column
        return reject("LEX001", error.message, invalid_text=isinstance(error, CorruptTextError))
    except HanokSyntaxError as error:
        line, column = error.token.line, error.token.column
        return reject("PAR001", error.message)
    except RecursionError:
        return reject("PAR002", "declaration nesting exceeds the runtime limit")
    except Exception as error:
        return reject("RUN001", f"{type(error).__name__}: {error}", 1)
