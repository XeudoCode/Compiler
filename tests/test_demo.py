"""Regression tests for the public phase driver and the Bash runtime selector."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COTTAGE = ROOT / "hanok_usd" / "examples" / "02_hip_cottage"


class DemoRegressionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def phase(self, phase, source, *extra):
        return subprocess.run(
            [sys.executable, "-B", "-m", "miniusd", "--phase", phase, str(source), *extra],
            cwd=ROOT, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )

    def make_partition(self, size):
        for layer in COTTAGE.glob("*.usd"):
            text = layer.read_text(encoding="utf-8").replace("@../../assets/", "@assets/")
            if layer.stem == "inner_wall":
                child = (
                    '            def Xform "Window" (references = @assets/window_grid_lattice.usda@</Root>) {\n'
                    f'                {size}\n'
                    '                float2 position_offset = (0, 0)\n'
                    '                bool is_open = true\n'
                    '            }'
                )
                text = text.replace("            float thickness = 0.12", "            float thickness = 0.12\n" + child)
            if layer.stem == "wall":
                text = text.replace("float thickness = 0.18", "float thickness = 0.18\n            custom bool compiler:occludes_interior = true")
            (self.folder / layer.name).write_text(text, encoding="utf-8")

    def test_partition_opening_type_is_an_input_error(self):
        self.make_partition('string size = "abc"')
        for phase in ("sema", "ir"):
            with self.subTest(phase=phase):
                result = self.phase(phase, self.folder)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertRegex(result.stderr.strip(), r"inner_wall\.usd:\d+:\d+: error\[SEM001\]: .*expected type float2")

    def test_partition_window_must_fit(self):
        self.make_partition("float2 size = (99, 1)")
        result = self.phase("ir", self.folder)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("error[SEM003]", result.stderr)

    def test_open_partition_does_not_open_exterior_enclosure(self):
        self.make_partition("float2 size = (1, 1)")
        result = self.phase("ir", self.folder)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('def Xform "Window"', result.stdout)
        self.assertEqual(result.stdout.count('visibility = "invisible"'), 2)

    def test_diagnostic_prints_its_source_path_once(self):
        source = self.folder / "single.usd"
        for body, code in [
            ('def Xform "A" { string a = "x" string a = "y" }', "SEM001"),
            ('def Xform "bad name" {}', "SEM001"),
            ('def Xform "A" (references = @missing.usda@</Root>) {}', "SEM005"),
        ]:
            with self.subTest(body=body):
                source.write_text("#usda 1.0\n" + body, encoding="utf-8")
                result = self.phase("sema", source)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(f"error[{code}]", result.stderr)
                self.assertEqual(result.stderr.count(source.name), 1, result.stderr)

    def test_missing_source_names_the_path_once(self):
        source = self.folder / "missing.usd"
        result = self.phase("lex", source)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("error[SRC001]", result.stderr)
        self.assertEqual(result.stderr.count(source.name), 1, result.stderr)

    def test_bash_skips_a_broken_python_on_path(self):
        bash = Path(os.environ.get("ProgramFiles", "")) / "Git/bin/bash.exe"
        shell = str(bash) if os.name == "nt" and bash.is_file() else shutil.which("bash")
        if not shell:
            self.skipTest("Bash is unavailable")
        # Put a broken python before a working python with the same command name.
        for directory, body in [("stub", "exit 49"), ("real", 'exec "$REAL_PYTHON" "$@"')]:
            shim = self.folder / directory / "python"
            shim.parent.mkdir()
            shim.write_text("#!/usr/bin/env bash\n" + body + "\n", encoding="utf-8", newline="\n")
            shim.chmod(0o755)
        command = 'unset HANOK_PYTHON; export PATH="$PWD/stub:$PWD/real:$PATH"; exec bash "$1" --phase lex "$2"'
        result = subprocess.run(
            [shell, "-c", command, "demo", (ROOT / "run.sh").as_posix(), (COTTAGE / "roof.usd").as_posix()],
            cwd=self.folder, capture_output=True, encoding="utf-8",
            env={**os.environ, "REAL_PYTHON": Path(sys.executable).as_posix()},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("HEADER\t"))
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
