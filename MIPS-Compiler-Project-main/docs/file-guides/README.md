# Core Compiler Files — Per-File Guides

This folder contains one guide per core compiler source file. Each guide explains the file's architecture, its functions/methods, how each works, and how they combine to do the file's job.

## Files

- [`lexer.py` guide](file-guides/lexer.md) — tokenization (source text -> tokens)
- [`parser.py` guide](file-guides/parser.md) — parsing (tokens -> AST)
- [`ast_nodes.py` guide](file-guides/ast_nodes.md) — shared AST node contract
- [`semantic.py` guide](file-guides/semantic.md) — semantic validation (checked AST)
- [`codegen.py` guide](file-guides/codegen.md) — MIPS32 code generation (AST -> .asm)
- [`compiler.py` guide](file-guides/compiler.md) — driver/CLI that orchestrates the pipeline

## How they combine (the compiler as a whole)

```text
compiler.py (driver)
  -> lexer.py.tokenize()              source text -> [Token]
  -> parser.py.parse()                tokens      -> Program AST      (built from ast_nodes)
  -> semantic.py.analyze()            AST         -> validated AST   (or error)
  -> optimizations/* (opt-in)         AST/MIPS    -> improved form
  -> codegen.py.generate()            AST         -> MIPS32 lines   (using ast_nodes)
  -> compiler.py write/stats          lines       -> .asm + metrics
```

- `ast_nodes.py` is the shared contract every stage reads/writes.
- `lexer.py` and `parser.py` turn text into structure; `parser.py` depends on lexer tokens.
- `semantic.py` gates correctness before emission.
- `codegen.py` produces the baseline MIPS shape the peephole pass and instruction metric rely on.
- `compiler.py` enforces ordering, selects the optimization hook, and defines the CLI/metric contract.

For the higher-level pipeline view, see [`../COMPILER_ARCHITECTURE.md`](../COMPILER_ARCHITECTURE.md).


