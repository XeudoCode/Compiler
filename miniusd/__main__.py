"""Command-line entry point for the Hanok MiniUSD compiler."""

import argparse
import sys
from pathlib import Path

# Allow both python -m miniusd and direct execution of this file.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from miniusd.shared_project import ASSETS, DEFAULT_OUTPUT, DEMO
from miniusd.stage_00_pipeline import compile_phases


def print_frontend_section(stage, filename, text):
    if stage in ("lex", "parse"):
        print(f"[{stage.upper()}] {filename}\n{text}", flush=True)


class CompilerOptions(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def build_cli(argv):
    cli = CompilerOptions(
        description="Compile a referenced Hanok USDA scene with the RE/LL(1) front end",
        epilog="For individual stages: --phase {lex,parse,sema,ir} SOURCE [--emit OUTPUT.usda]",
    )
    cli.add_argument(
        "action",
        nargs="?",
        choices=("build", "merge"),
        default="build",
    )
    group = cli.add_mutually_exclusive_group()
    group.add_argument(
        "--input-dir", type=Path, default=DEMO, help="directory containing the nine class files"
    )
    group.add_argument("--scene", type=Path, help="single-file MiniUSD scene")
    cli.add_argument(
        "--assets", type=Path, default=ASSETS, help="directory used to resolve assets/ paths"
    )
    cli.add_argument("--out", type=Path, default=DEFAULT_OUTPUT, help="output directory")
    try:
        args = cli.parse_args(argv)
    except ValueError as error:
        print(f"miniusd:1:1: error[CLI001]: {error}", file=sys.stderr)
        return 2
    source = args.scene if args.scene is not None else args.input_dir
    if args.scene is not None and source.is_dir():
        print(f"{source}:1:1: error[SRC001]: expected a scene file", file=sys.stderr)
        return 2
    if args.scene is None and not source.is_dir():
        print(f"{source}:1:1: error[SRC001]: input directory was not found", file=sys.stderr)
        return 2
    result = compile_phases(
        source, emit=args.out.resolve() / "01_merged.usda", assets=args.assets,
        on_section=print_frontend_section,
    )
    if result.diagnostic:
        print(result.diagnostic, file=sys.stderr)
    else:
        print(result.output)
    return result.status


def phase_cli(argv):
    cli = CompilerOptions(description="Hanok MiniUSD phase driver")
    cli.add_argument("--phase", choices=("lex", "parse", "sema", "ir"), required=True)
    cli.add_argument("--emit", type=Path, help="save the merged USDA with links relative to its output location")
    cli.add_argument("source", type=Path)
    try:
        args = cli.parse_args(argv)
    except ValueError as error:
        print(f"run.sh:1:1: error[CLI001]: {error}", file=sys.stderr)
        return 2
    result = compile_phases(args.source, args.phase, args.emit)
    if result.diagnostic:
        print(result.diagnostic, file=sys.stderr)
    else:
        for stage, _, text in result.sections:
            if stage == args.phase:
                print(text.rstrip("\n"))
    return result.status


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["phase"]:
        return phase_cli(argv[1:])
    if any(arg == "--phase" or arg.startswith("--phase=") for arg in argv):
        return phase_cli(argv)
    return build_cli(argv)


if __name__ == "__main__":
    sys.exit(main())
