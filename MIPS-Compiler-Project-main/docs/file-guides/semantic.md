# `semantic.py` — File Guide

## Role in the compiler
`semantic.py` is **Stage 3** — the correctness gate between parsing and code generation. It walks the AST and rejects programs that are syntactically valid but meaningless (undeclared names, type/kind misuse, bad calls, invalid returns).

Called by: `compiler.compile_source()` as `SemanticAnalyzer().analyze(ast)`.

Input: `Program` AST.  
Output: `None` on success (the AST is accepted for codegen).  
Errors: raises `SemanticError` (with line number) on the first violation found.

---

## File architecture

| Part | Purpose |
|---|---|
| Imports | AST node types to dispatch on. |
| `SemanticError(Exception)` | Distinct error type so the driver can report it cleanly. |
| `SemanticAnalyzer` | Stateful checker holding symbol tables. |

State:
- `globals: dict[str, tuple[str, int]]` — name -> (`"int" | "array"`, size/1). Tracks top-level declarations.
- `functions: dict[str, int]` — function name -> parameter count.

Scope model: function bodies check against a local scope (params + local decls) with fallback to `globals`. Top-level statements check against `globals`.

---

## Functions / methods

### `SemanticError`
Simple exception subclass; message carries the `Line N: ...` text.

### `__init__(self)`
Initializes empty `globals` and `functions` tables.

### `analyze(self, program: Program) -> None`
**Entry point.** Two-pass over top-level structure:
1. **Register functions:** for each `FuncDef`, error on duplicate name; record param count.
2. **Check function bodies:** build a local scope seeded with params (`name -> ("int", 1)`), then check each body statement with `in_func=True`.
3. **Check top-level statements:** check each with scope = `self.globals`, `in_func=False`.

This ordering means functions are known before bodies are checked (so calls can be validated), and globals accumulate as top-level decls are visited.

### `_lookup(self, name, scope, line) -> tuple[str, int]`
**Name resolution.**
- return `scope[name]` if present, else `self.globals[name]`, else raise `SemanticError` undeclared variable.
Centralizes the "declared?" rule used by both statement and expression checking.

### `_check_stmt(self, stmt, scope, in_func) -> None`
**Statement validator (dispatch by node type).**

- `VarDecl`: reject redeclaration in same scope; if has initializer, check the initializer expr; register as `("int", 1)`.
- `ArrayDecl`: reject redeclaration; require `size > 0`; register as `("array", size)`.
- `Assign`: 
  - target `Var`: must exist and must not be an array used without index.
  - target `ArrayAccess`: base must exist and be an array; check index expr.
  - check the value expr.
- `IfStmt`: check condition; recurse into then/else bodies.
- `WhileStmt`: check condition; recurse into body.
- `ForStmt`: check init/cond/step (when present) and recurse into body.
- `PrintStmt`: check expr.
- `ReturnStmt`: error if not inside a function; check expr.

### `_check_expr(self, expr, scope, in_func) -> None`
**Expression validator (dispatch by node type).**

- `NumberLit`: always ok.
- `Var`: must be declared; error if it's an array used without index.
- `ArrayAccess`: base must be declared and be an array; check index expr.
- `BinaryOp`: check left and right.
- `TernaryOp`: check cond, true_expr, false_expr.
- `FuncCall`: reject if inside a function (enforces one-level calls only); function must be declared; arg count must match; check each arg expr.

---

## How the functions work together

```text
analyze(program)
  |- register function names/arity -> self.functions
  |- for each FuncDef:
  |     local scope = {params}
  |     _check_stmt(...) for each body stmt
  |        |- _lookup() for name resolution
  |        |- _check_expr() for contained expressions
  |        `- _check_stmt() recursion for nested blocks
  `- for each top-level stmt:
        _check_stmt(..., scope=self.globals, in_func=False)

_check_expr()
  |- _lookup() for Var/ArrayAccess
  |- recurses into BinaryOp/TernaryOp/ArrayAccess index/FuncCall args
  `- validates FuncCall against self.functions
```

`analyze()` orchestrates; `_check_stmt()` and `_check_expr()` are mutually recursive through nested structures (a for-loop body contains statements which contain expressions which may contain calls). `_lookup()` is the single name-resolution point. The net effect: after `analyze()` returns without error, codegen can assume every name resolves, kinds match (int vs array), calls are well-formed, and returns are in legal positions.