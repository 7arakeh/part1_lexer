import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT / "compiler.py"
SAMPLE = ROOT / "tests" / "sample1.txt"

sys.path.insert(0, str(ROOT))
from compiler import count_mips_instructions  # noqa: E402


class TestOptValidation(unittest.TestCase):
    def test_unknown_opt_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.asm"
            proc = subprocess.run(
                [sys.executable, str(COMPILER), str(SAMPLE), "-o", str(out), "--opt", "bogus"],
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("invalid choice", proc.stderr)
        self.assertIn("bogus", proc.stderr)

    def test_valid_opts_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            for opt in ["none", "cf", "cp", "dce", "sr", "peep"]:
                out = Path(tmp) / f"{opt}.asm"
                proc = subprocess.run(
                    [sys.executable, str(COMPILER), str(SAMPLE), "-o", str(out), "--opt", opt, "--stats"],
                    capture_output=True,
                    text=True,
                    cwd=ROOT,
                )
                self.assertEqual(proc.returncode, 0, msg=f"opt={opt} failed: {proc.stderr}")
                self.assertTrue(out.exists(), msg=f"opt={opt} did not produce output")
                self.assertIn(f"[{opt}] Instructions in .asm:", proc.stdout)


class TestCountMipsInstructions(unittest.TestCase):
    def test_counts_only_text_instructions(self):
        asm = [
            ".data",
            "var_x: .word 0",
            "arr: .space 8",
            "",
            ".text",
            ".globl main",
            "main:",
            "li $t0, 10        # load constant",
            "sw $t0, var_x",
            "",
            "loop_1:",
            "add $t2, $t0, $t1",
            "j loop_1",
            "# whole line comment",
            "li $v0, 10",
            "syscall",
        ]
        # counted: li, sw, add, j, li, syscall = 6
        self.assertEqual(count_mips_instructions(asm), 6)

    def test_ignores_data_section_and_blanks(self):
        asm = [
            ".data",
            "x: .word 1",
            ".text",
            "",
            "main:",
            "  ",
            "addi $sp, $sp, -4",
        ]
        self.assertEqual(count_mips_instructions(asm), 1)

    def test_empty_or_data_only(self):
        self.assertEqual(count_mips_instructions([]), 0)
        self.assertEqual(count_mips_instructions([".data", "x: .word 0"]), 0)


if __name__ == "__main__":
    unittest.main()
