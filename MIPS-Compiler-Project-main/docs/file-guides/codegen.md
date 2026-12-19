# `codegen.py` — File Guide

## Role in the compiler
`codegen.py` is the **back end** (Stage 5). It lowers a validated (and optionally optimized) `Program` AST into MIPS32 assembly text that runs in MARS.

Called by: `compiler.compile_source()` as `CodeGenerator(opt=opt).generate(ast)`.

Input: `Program` AST (+ `opt` label, stored for context).  
Output: `list[str]` of assembly lines (`.data` section, blank line, `.text` section).

---

## File architecture

| Part | Purpose |
|---|---|
| Imports | AST node types to dispatch on. |
| `CodeGenerator` class | Stateful emitter that walks the AST and accumulates assembly. |

State:
- `opt` — the selected optimization flag (recorded; emission logic is baseline).
- `data_lines` — lines for the `.data` segment (starts with `.data`).
- `text_lines` — lines for the `.text` segment (starts with `.text`, `.globl main`).
- `declared_globals: set[str]` — guards against duplicate storage emission.
- `label_counter` — monotonic counter for unique labels.

### Baseline memory/execution model (important)
The codegen is intentionally **naive**:
- Every variable is a memory word: `var_<name>: .word 0` (arrays: `.space size*4`).
- Expressions evaluate via a stack discipline: compute into `$t` regs, `_push` result onto `$sp`; consumers `_pop` operands.
- This produces redundant load/store/push/pop sequences on purpose — giving the peephole (and related) optimizations measurable work.

---

## Functions / methods

### Construction / utilities

#### `__init__(self, opt="none")`
Initializes buffers, globals set, label counter.

#### `_new_label(self, prefix) -> str`
Returns a unique label like `else_1` by incrementing `label_counter`. Keeps control-flow labels non-colliding.

#### `_emit(self, line)`
Appends one instruction/directive/label to `text_lines`.

#### `_push(self, reg)` / `_pop(self, reg)`
Stack helpers (the core of the expression convention).
- push: `addi $sp,$sp,-4` ; `sw reg, 0($sp)`
- pop:  `lw reg, 0($sp)`  ; `addi $sp,$sp,4`

#### `_ensure_var(self, name)` / `_ensure_array(self, name, size)`
Emit `.data` storage once per name (guarded by `declared_globals`). Vars -> `.word 0`; arrays -> `.space size*4`.

### Generation

#### `generate(self, program: Program) -> list[str]`
**Entry point.**
Workflow:
1. Emit each function (`_gen_func`).
2. Emit `main:` label.
3. Emit each top-level statement (`_gen_stmt`).
4. Emit program exit (`li $v0, 10` / `syscall`).
5. Return `data_lines + [""] + text_lines`.

#### `_gen_func(self, fn: FuncDef)`
Lowers a function:
1. Ensure storage for each param.
2. Emit `func_<name>:` label and push `$ra`.
3. Store incoming `$a0..$an` into param memory cells.
4. Emit body statements.
5. Default epilogue: `li $v0,0`, pop `$ra`, `jr $ra` (used when no explicit return is hit).

#### `_gen_stmt(self, stmt: ASTNode)`
Dispatches by statement type:
- `VarDecl`: ensure storage; if initialized, eval init expr -> pop `$t0` -> `sw` to `var_`.
- `ArrayDecl`: reserve `.space`.
- `Assign` (Var): eval value, pop, store to `var_`.
- `Assign` (ArrayAccess): eval index then value; pop value/index; compute address `base + index*4` (`sll` + `la` + `add`); `sw` value.
- `IfStmt`: eval cond, pop; `beq $zero -> else`; emit then; jump to end; emit else; end label.
- `WhileStmt`: start label; eval cond; branch to end on false; body; jump to start; end label.
- `ForStmt`: emit init; start label; eval cond (if any) branch to end; body; emit step; jump to start; end label.
- `PrintStmt`: eval expr, pop to `$a0`; syscall 1 (print int); print `\n` via syscall 11.
- `ReturnStmt`: eval expr, pop to `$v0`; pop `$ra`; `jr $ra`.

#### `_gen_expr(self, expr: ASTNode)`
Dispatches by expression type (stack-based: leaves push a value, operators pop operands and push result):
- `NumberLit`: `li $t0, imm` + push.
- `Var`: `lw $t0, var_` + push.
- `ArrayAccess`: eval index; compute address (`*4` + base); `lw` element; push.
- `BinaryOp`: eval left, eval right; pop right into `$t1`, left into `$t0`; emit op:
  - `+/-/*` -> `add/sub/mul $t2,$t0,$t1`
  - `<<` -> `sllv` (used by strength reduction)
  - `<` -> `slt`; `>` -> `slt` with swapped operands
  - `<=` -> `slt` (swapped) + `xori` invert; `>=` -> symmetric
  - `==` -> `subu` + `sltiu` against 1; `!=` -> `subu` + `sltu $zero,...`
  then push `$t2`.
- `TernaryOp`: eval cond; branch to false label; eval true; jump end; false label; eval false; end. (leaves the chosen value on the stack.)
- `FuncCall`: eval each arg (pushed); pop args into `$aN..$a0` (reverse); `jal func_name`; push `$v0`.

---

## How the functions work together

```text
generate(program)
  |- _gen_func(fn) for each function
  |     _ensure_var(params) + _push/_pop($ra) + _gen_stmt()* for body
  |- _gen_stmt() for each main statement
  |     |- _gen_expr() to compute values/conditions
  |     |- _ensure_var/_ensure_array for declarations
  |     |- _new_label() + _emit() for control flow / storage / syscalls
  |     `- _push/_pop around expression evaluation
  `- return data_lines + text_lines

_gen_expr()
  |- recurses into subexpressions (post-order: left, right, then op)
  |- _push/_pop to move values through the stack
  `- _emit() for the concrete MIPS instruction(s)
```

The key invariant: **every expression leaves exactly one value on the stack**, and every statement consumes exactly the values it needs. Control-flow statements structure labels/branches around that convention. This uniformity keeps codegen simple and predictable, which is exactly what makes optimization passes (and instruction counting) meaningful.