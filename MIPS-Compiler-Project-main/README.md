# MIPS Compiler Project

A Python compiler for a small integer language targeting **MIPS32** assembly (runs in MARS), with opt-in AST/MIPS optimization passes and a characterization test harness.

## Project Structure

```text
.
├── ast_nodes.py          # AST node definitions (shared contract)
├── lexer.py              # Tokenizer
├── parser.py             # Recursive-descent parser -> AST
├── semantic.py           # Semantic checks (line-numbered errors)
├── codegen.py            # Naive MIPS32 code generator (baseline)
├── compiler.py           # CLI / driver (pass registry + metrics)
├── optimizations/        # One pass per file, selected by --opt
│   ├── cf.py             # Constant Folding (AST)
│   ├── cp.py             # Local Constant Propagation (AST)
│   ├── dce.py            # Dead Code Elimination (AST)
│   ├── sr.py             # Strength Reduction (AST)
│   └── peep.py           # Peephole Optimization (MIPS)
├── tests/
│   ├── sample1.txt .. sample10.txt
│   ├── run_checks.py     # characterization harness (10 samples x 6 configs)
│   ├── baseline_manifest.json
│   └── test_compiler.py
└── docs/
```

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
```

No third-party runtime dependencies; the compiler uses the Python standard library.

## Usage

Run from the project root:

```bash
python compiler.py tests/sample1.txt -o output.asm --opt none --stats
```

- `input_file`  source program (`.txt`)
- `-o/--output` output MIPS assembly (`.asm`)
- `--opt`        optimization to apply (default: `none`)
- `--stats`      print the shared instruction-line count and the pass's own metrics

### Supported `--opt` flags

| Flag   | Pass                              | Stage |
|--------|-----------------------------------|-------|
| `none` | Baseline (no optimization)        | -     |
| `cf`   | Constant Folding                  | AST   |
| `cp`   | Local Constant Propagation        | AST   |
| `dce`  | Dead Code Elimination             | AST   |
| `sr`   | Strength Reduction                | AST   |
| `peep` | Peephole Optimization             | MIPS  |

An unknown `--opt` value is rejected with a clear error (it does not silently fall back to baseline).

## Language Grammar

The compiler accepts a small integer-only language. Grammar (EBNF, as implemented by `lexer.py`/`parser.py`):

```ebnf
program        = { func_def | statement } EOF ;

func_def       = "int" IDENT "(" [ param_list ] ")" block ;
param_list     = "int" IDENT { "," "int" IDENT } ;

block          = "{" { statement } "}" ;

statement      = var_decl
               | array_decl
               | if_stmt
               | while_stmt
               | for_stmt
               | print_stmt
               | return_stmt
               | assign_stmt ;

var_decl       = "int" IDENT [ "=" expr ] ";" ;
array_decl     = "int" IDENT "[" NUMBER "]" ";" ;
if_stmt        = "if" "(" expr ")" block [ "else" block ] ;
while_stmt     = "while" "(" expr ")" block ;
for_stmt       = "for" "(" [ assignment ] ";" [ expr ] ";" [ assignment ] ")" block ;
print_stmt     = "print" "(" expr ")" ";" ;
return_stmt    = "return" expr ";" ;
assign_stmt    = assignment ";" ;

assignment     = IDENT [ "[" expr "]" ] "=" expr ;

expr           = ternary ;
ternary        = comparison [ "?" expr ":" expr ] ;
comparison     = add_sub { ("<" | ">" | "<=" | ">=" | "==" | "!=") add_sub } ;
add_sub        = mul { ("+" | "-") mul } ;
mul            = primary { "*" primary } ;
primary        = NUMBER
               | IDENT
               | IDENT "[" expr "]"
               | IDENT "(" [ arg_list ] ")"
               | "(" expr ")"
               | "-" primary ;

arg_list       = expr { "," expr } ;
```

Notes:
- `NUMBER` is a non-negative integer literal; `IDENT` is `[A-Za-z_][A-Za-z0-9_]*`.
- Single-line comments start with `//`.
- `print(expr)` outputs the integer value followed by a newline (MARS syscalls 1 and 11).
- Functions are one level only: `main` (top-level statements) may call defined functions; functions may not call functions. Parameters/returns are integers passed via `$a0-$a3` / `$v0`.
- Conditions and comparisons evaluate to integers (`0` = false, non-zero = true).

## How optimization passes plug in

`compiler.py` defines a single declarative registry (`OPTIMIZATIONS`) mapping each flag to `(stage, module, function)` and dispatches via lazy import:

1. lex -> parse -> semantic analysis (gate)
2. **AST pass** (`cf/cp/dce/sr`) rewrites the AST and returns metrics (if selected)
3. codegen emits baseline MIPS
4. **MIPS pass** (`peep`) rewrites the emitted assembly and returns metrics (if selected)

This keeps the driver stable: adding a pass means adding one module + one registry entry.

## Metrics / reproducing results

The shared metric is the number of real instruction lines in `.text` (labels, directives, blanks, and `#` comments are excluded), reported by `--stats` as `Instructions in .asm`.

Example (baseline vs. peephole on `sample1`):

```bash
python compiler.py tests/sample1.txt -o /tmp/s1_none.asm --opt none --stats
python compiler.py tests/sample1.txt -o /tmp/s1_peep.asm --opt peep --stats
```

To verify compiler output against the recorded baseline (all 10 samples x 6 configs):

```bash
python tests/run_checks.py           # compare (exits 1 on drift)
python tests/run_checks.py --update  # re-record manifest
```

Unit tests:

```bash
python -m unittest tests.test_compiler -v
```

## Team Roles

- **Repository Management & Integration**: Repository setup, branch workflow, and integration
- **Lexer & Parser**: Tokenization and AST construction
- **AST & Semantic Analysis**: AST node definitions and semantic validation
- **Baseline Codegen & Driver**: MIPS32 code generation and CLI driver (`compiler.py`)
- **Optimization Passes & Testing**: Optimization modules (`optimizations/`) and test suite (`tests/`)
