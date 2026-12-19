# `compiler.py` — File Guide

## Role in the compiler
`compiler.py` is the **driver/orchestrator**. It wires the pipeline stages in the correct order, applies the selected optimization pass at the right point, and exposes the command-line interface (`input`, `-o`, `--opt`, `--stats`).

It is the single composition point: every other stage is invoked through it.

---

## File architecture

| Part | Purpose |
|---|---|
| Imports | `argparse/sys/pathlib` for CLI+I/O; the four stage classes (`Lexer`, `Parser`, `SemanticAnalyzer`, `CodeGenerator`) and `SemanticError`. |
| `count_mips_instructions()` | Shared metric helper (pure function). |
| `compile_source()` | Programmatic pipeline entry point. |
| `main()` | CLI wrapper around `compile_source()`. |
| `__main__` guard | Runs `main()` when executed as a script. |

Dependency direction: `compiler.py` depends on the stages; **no stage depends on `compiler.py`** (important for safe refactoring).

---

## Functions

### `count_mips_instructions(asm_lines: list[str]) -> int`
**What it does:** counts real executable instruction lines in generated MIPS — the shared group metric.

**Workflow:**
1. Walk lines with an `in_text` flag (False until `.text` is seen).
2. Strip `#` comments and whitespace; skip empty lines.
3. Toggle sections on `.data` / `.text`.
4. Skip anything outside `.text`, plus directives (`.`-prefixed) and labels (ending with `:`).
5. Count everything else. Return the total.

This definition deliberately excludes labels/directives/comments/blanks so the number reflects actual instructions.

### `compile_source(source: str, opt: str) -> tuple[list[str], dict[str, int]]`
**What it does:** runs the full compilation pipeline for a source string under one optimization flag.

**Workflow (in order):**
1. **Lex:** `Lexer(source).tokenize()` -> tokens.
2. **Parse:** `Parser(tokens).parse()` -> `Program` AST.
3. **Semantic gate:** `SemanticAnalyzer().analyze(ast)` -> raises on invalid program (nothing after this runs on bad input).
4. **AST optimization (opt-in):** if `opt` is `cf/cp/dce/sr`, lazily import that module's `optimize_ast` and replace `(ast, metrics)`. (`none`/`peep` skip this.)
5. **Codegen:** `CodeGenerator(opt=opt).generate(ast)` -> `asm_lines`.
6. **MIPS optimization (opt-in):** if `opt` is `peep`, lazily import `optimize_mips` and replace `(asm_lines, metrics)`.
7. Return `(asm_lines, metrics)`.

Notes:
- Lazy imports mean a pass is loaded only when requested.
- `metrics` is the pass's self-reported counters (empty when `none`).
- The ordering enforces: no codegen before semantic checks; AST passes run before codegen; MIPS pass runs after codegen.

### `main(argv: list[str] | None = None) -> None`
**What it does:** CLI entry point; handles arguments, file I/O, reporting, and error-to-exit conversion.

**Workflow:**
1. Build an `argparse` parser with:
   - positional `input_file`
   - `-o/--output` (required)
   - `--opt` (default `none`, e.g. `cf/cp/dce/sr/peep`)
   - `--stats` (flag)
2. Parse `argv` (defaults to `sys.argv`).
3. Read source (`Path(...).read_text(utf-8)`).
4. Call `compile_source(source, args.opt)`.
5. Write the `.asm` (`"\n".join(asm_lines) + "\n"`).
6. If `--stats`: print instruction count via `count_mips_instructions()` and each metric as `[opt] key: value`.
7. On `SyntaxError`/`SemanticError`: print `Compilation error: ...` to stderr and `sys.exit(1)`.

### `if __name__ == "__main__": main()`
Runs the CLI when the file is executed directly; importing the module does nothing (so tests/harness can call `compile_source`/`main(argv)`).

---

## How the functions work together

```text
main(argv)                          [CLI / I/O boundary]
  |- argparse -> args
  |- read source file
  |- compile_source(source, opt)    [pipeline]
  |     Lexer.tokenize()
  |     Parser.parse()
  |     SemanticAnalyzer.analyze()
  |     (opt ast pass)  -> optimize_ast()   [cf/cp/dce/sr]
  |     CodeGenerator.generate()
  |     (opt mips pass) -> optimize_mips()  [peep]
  |     return (asm_lines, metrics)
  |- write .asm
  |- if --stats: count_mips_instructions() + print metrics
  `- catch SyntaxError/SemanticError -> stderr + exit 1
```

`main()` owns the outside world (args, files, console, exit code). `compile_source()` owns the pure compilation pipeline. `count_mips_instructions()` owns the metric definition. This separation is what makes the driver testable and is the basis for the Step-2/3 refactor (extracting the API, then the pass registry) without changing behavior.