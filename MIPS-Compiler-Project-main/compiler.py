import argparse
import sys
from importlib import import_module
from pathlib import Path

from lexer import Lexer
from parser import Parser
from semantic import SemanticAnalyzer, SemanticError
from codegen import CodeGenerator

# flag -> (stage, module, function)
# stage "ast" runs before codegen; "mips" runs after codegen.
OPTIMIZATIONS: dict[str, tuple[str, str, str]] = {
    "cf": ("ast", "optimizations.cf", "optimize_ast"),
    "cp": ("ast", "optimizations.cp", "optimize_ast"),
    "dce": ("ast", "optimizations.dce", "optimize_ast"),
    "sr": ("ast", "optimizations.sr", "optimize_ast"),
    "peep": ("mips", "optimizations.peep", "optimize_mips"),
}
VALID_OPTS = ["none", *OPTIMIZATIONS]


def count_mips_instructions(asm_lines: list[str]) -> int:
    count = 0
    in_text = False
    for raw in asm_lines:
        line = raw.split("#")[0].strip()
        if not line:
            continue
        if line == ".data":
            in_text = False
            continue
        if line == ".text":
            in_text = True
            continue
        if not in_text or line.startswith(".") or line.endswith(":"):
            continue
        count += 1
    return count


def compile_source(source: str, opt: str) -> tuple[list[str], dict[str, int]]:
    tokens = Lexer(source).tokenize()
    ast = Parser(tokens).parse()
    SemanticAnalyzer().analyze(ast)

    metrics: dict[str, int] = {}
    spec = OPTIMIZATIONS.get(opt)

    # --- AST Optimization Hooks (Part 2) ---
    if spec and spec[0] == "ast":
        module = import_module(spec[1])
        ast, metrics = getattr(module, spec[2])(ast)

    # --- MIPS Code Generation ---
    asm_lines = CodeGenerator(opt=opt).generate(ast)

    # --- MIPS Optimization Hooks (Part 2) ---
    if spec and spec[0] == "mips":
        module = import_module(spec[1])
        asm_lines, metrics = getattr(module, spec[2])(asm_lines)

    return asm_lines, metrics


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Compile integer language to MIPS32.")
    parser.add_argument("input_file", help="Source file (e.g., sample1.txt)")
    parser.add_argument("-o", "--output", required=True, help="Output .asm file")
    parser.add_argument(
        "--opt",
        default="none",
        choices=VALID_OPTS,
        help="Optimization flag (default: none)",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print optimization and instruction line counts",
    )
    args = parser.parse_args(argv)

    try:
        source = Path(args.input_file).read_text(encoding="utf-8")
        asm_lines, metrics = compile_source(source, args.opt)

        Path(args.output).write_text("\n".join(asm_lines) + "\n", encoding="utf-8")

        if args.stats:
            instr_count = count_mips_instructions(asm_lines)
            print(f"[{args.opt}] Instructions in .asm: {instr_count}")
            for k, v in metrics.items():
                print(f"[{args.opt}] {k}: {v}")

    except (SyntaxError, SemanticError) as err:
        print(f"Compilation error: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
