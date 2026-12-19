# Compiler Architecture — How the Main Files Work Together

This document explains the role of the six core compiler files and how they form one end-to-end pipeline.

**Pipeline (in order):**

```text
source text (.txt)
   -> lexer.py      (characters  -> tokens)
   -> parser.py     (tokens      -> AST)          uses ast_nodes.py
   -> semantic.py   (AST         -> checked AST)  uses ast_nodes.py
   -> optimizations (AST/MIPS    -> improved)     opt-in, by flag
   -> codegen.py    (AST         -> MIPS32 .asm)  uses ast_nodes.py
```

`compiler.py` is the driver that wires these stages together and exposes the command-line interface.

---

## 1. `lexer.py` — Lexical analysis (source text -> tokens)

**Job:** turn the raw source string into a flat list of `Token(kind, value, line)` values.

**How it contributes:**
- Scans the input one character at a time (`_peek` / `_advance`), tracking the current `line` number.
- Skips whitespace and single-line `//` comments.
- Recognizes the language vocabulary:
  - keywords: `int, if, else, while, for, print, return` (emitted with the keyword kind)
  - integer literals (`NUMBER`), identifiers (`IDENT`)
  - two-char comparison operators `<= >= == !=` (matched before single-char tokens)
  - single-char tokens: `+ - * = < > ? : ; , ( ) { } [ ]`
- Emits a final `EOF` token so the parser has a clean end marker.
- Raises `SyntaxError` with a line number on an unexpected character.

**Why it matters to the whole compiler:** every later stage depends on a correct, line-annotated token stream. The line numbers captured here are carried through the AST and into syntax/semantic error messages.

---

## 2. `ast_nodes.py` — The shared program model (the AST contract)

**Job:** define the data structures that represent a parsed program.

**How it contributes:**
- Declares a small dataclass hierarchy rooted at `ASTNode(line)` so every node carries its source line.
- Node groups:
  - structure: `Program(functions, statements)`, `FuncDef`
  - statements: `VarDecl`, `ArrayDecl`, `Assign`, `IfStmt`, `WhileStmt`, `ForStmt`, `PrintStmt`, `ReturnStmt`
  - expressions: `BinaryOp`, `TernaryOp`, `NumberLit`, `Var`, `ArrayAccess`, `FuncCall`
- Holds *structure only* — no parsing, no checking, no code emission.

**Why it matters to the whole compiler:** this is the common language between stages. The parser *builds* these nodes, the semantic analyzer and AST optimizations *read/transform* them, and the code generator *consumes* them. Because the contract is centralized, each stage can work independently against the same shape.

---

## 3. `parser.py` — Syntax analysis (tokens -> AST)

**Job:** consume the token list and build a `Program` AST that matches the language grammar.

**How it contributes:**
- Uses a hand-written recursive-descent parser (`_cur` / `_peek` / `_eat`).
- `parse()` splits top-level items into function definitions (`int name(...) { ... }`, detected by lookahead) and main-body statements, returning a `Program`.
- Statement parsing: declarations (`int x;` / `int a[5];` / `int x = expr;`), `if/else`, `while`, `for(init; cond; step)`, `print(expr);`, `return expr;`, and assignments (including `a[i] = ...`).
- Expression parsing respects precedence by nesting: `ternary -> comparison -> add/sub -> mul -> primary`.
  - supports unary minus, parentheses, array access, and function calls as primaries.
- `_eat(kind)` enforces grammar and raises `SyntaxError` with line + expected/got token on mismatch.

**Why it matters to the whole compiler:** it gives the program a structured, navigable shape (the AST). Without this, neither semantic checking nor code generation can reason about scopes, control flow, or expression trees.

---

## 4. `semantic.py` — Semantic analysis (validate the AST)

**Job:** verify that a syntactically-correct program is also *meaningful* before any code is emitted.

**How it contributes:**
- Walks the AST (statements and expressions) with a scope-aware symbol table:
  - `globals` maps name -> (`"int"` | `"array"`, size); `functions` maps name -> param count.
- Checks it enforces (raising `SemanticError` with a line number):
  - duplicate function/variable/array declarations; array size must be positive
  - use of undeclared variables/functions; wrong argument count
  - array used without an index / non-array indexed as an array
  - `return` only inside a function
  - only one-level calls (a function body may not call another function)
- Resolves names against the local scope first, then globals (function params are local ints).

**Why it matters to the whole compiler:** it is the safety gate between parsing and codegen. It catches errors the grammar cannot (undeclared names, type/kind misuse, bad calls) so code generation can assume a well-formed program and emit MIPS without defensive guessing.

---

## 5. `codegen.py` — MIPS32 code generation (AST -> assembly)

**Job:** lower a validated `Program` AST into MIPS32 assembly that runs in MARS.

**How it contributes:**
- Produces two buffers: `.data` (globals/arrays) and `.text` (instructions), then returns them joined.
- **Memory model (baseline, intentionally naive):** every variable lives in memory (`var_<name>: .word 0`; arrays as `.space size*4`). An expression loads operands from memory/stack, computes into `$t` registers, and pushes the result on the stack; stores write back to memory. This simplicity is deliberate — it gives optimizations (e.g. peephole, redundant load/store removal) real work to remove.
- **Statements:** `VarDecl/ArrayDecl` allocate storage; `Assign` stores to a var or computes an array address (`index*4 + base`); `If/While/For` emit labels and branches (`beq $t0, $zero, ...`); `PrintStmt` emits syscall 1 (int) + syscall 11 (newline); `main` ends with syscall 10 (exit).
- **Expressions:** literals/vars/array reads push a value; `BinaryOp` implements `+ - *` and comparisons (`slt`/`xori`/`subu`/`sltiu` sequences) and the shift form used by strength reduction; `TernaryOp` lowers to branches; `FuncCall` evaluates args, pops into `$a0..`, `jal func_<name>`, pushes `$v0`.
- **Functions:** label `func_<name>`, save `$ra`, spill params from `$a` regs to memory, emit body, default `return 0` epilogue restoring `$ra`.

**Why it matters to the whole compiler:** it is the back end — the point where the (possibly optimized) AST becomes executable target code. It also defines the baseline instruction shape that the MIPS-level peephole pass rewrites and that the metrics count.

---

## 6. `compiler.py` — Driver / orchestrator (the pipeline + CLI)

**Job:** connect every stage into one runnable tool and provide the user-facing interface.

**How it contributes:**
- `compile_source(source, opt)` is the programmatic entry point that runs the pipeline in order:
  1. `Lexer(source).tokenize()`
  2. `Parser(tokens).parse()` -> `Program` AST
  3. `SemanticAnalyzer().analyze(ast)` (gate before any emit)
  4. **AST optimization hook** (opt-in): `cf/cp/dce/sr` lazily import `optimizations.<flag>.optimize_ast` and may rewrite the AST, returning metrics
  5. `CodeGenerator(opt).generate(ast)` -> MIPS lines
  6. **MIPS optimization hook** (opt-in): `peep` lazily imports `optimizations.peep.optimize_mips` and rewrites the emitted assembly
  Returns `(asm_lines, metrics)`.
- `main(argv)` is the thin CLI wrapper (argparse): reads the input file, calls `compile_source`, writes the `.asm`, and optionally prints `--stats`.
- `count_mips_instructions()` computes the shared benchmark metric: it counts only real instruction lines inside `.text` (ignoring `.data`/`.text` directives, labels, blanks, and `#` comments).
- Handles `SyntaxError`/`SemanticError` by reporting to stderr and exiting with status 1.

**Why it matters to the whole compiler:** it is the single composition point. It enforces stage ordering (you cannot codegen before semantic checks), selects which optimization pass plugs in, and defines the reproducible CLI/metrics contract (`--opt`, `--stats`, instruction count) that the tests, the report, and the performance evaluation all rely on.

---

## End-to-end example (how one program flows)

Source: `int x = 10; int y = 20; print(x + y);`

1. **lexer** -> tokens: `INT, IDENT(x), ASSIGN, NUMBER(10), SEMI, ... , PRINT, ..., EOF`.
2. **parser** -> `Program` with `VarDecl(x,10)`, `VarDecl(y,20)`, `PrintStmt(BinaryOp(+, Var(x), Var(y)))`.
3. **semantic** -> confirms `x`/`y` declared as ints, expression kinds valid.
4. **(opt)** -> e.g. `cf` would fold constant expressions (none here); `none` leaves AST unchanged.
5. **codegen** -> `.data` reserves `var_x/var_y`; `.text` stores 10/20, loads them, `add`, pushes result, prints via syscalls, exits.
6. **compiler** -> writes the `.asm` and, with `--stats`, reports the instruction-line count.

The result is a baseline MIPS program whose printed output is the correctness oracle for every optimization.