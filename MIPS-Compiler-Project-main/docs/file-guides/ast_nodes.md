# `ast_nodes.py` — File Guide

## Role in the compiler
`ast_nodes.py` defines the **shared data model** (the AST contract) used by every other stage. It contains no algorithms — only node types.

- **parser** builds these nodes.
- **semantic** reads them to validate meaning.
- **AST optimizations** read/transform them.
- **codegen** reads them to emit MIPS.

Because all stages agree on these shapes, they can evolve independently.

---

## File architecture

The file is a flat set of `@dataclass` classes, all inheriting (directly or indirectly) from `ASTNode`.

```text
ASTNode (line)
|- Program          (functions, statements)
|- FuncDef          (name, params, body)
|- ReturnStmt       (expr)
|- VarDecl          (name, init)
|- ArrayDecl        (name, size)
|- Assign           (target, value)
|- IfStmt           (cond, then_body, else_body)
|- WhileStmt        (cond, body)
|- ForStmt          (init, cond, step, body)
|- PrintStmt        (expr)
|- TernaryOp        (cond, true_expr, false_expr)
|- BinaryOp         (op, left, right)
|- NumberLit        (value)
|- Var              (name)
|- ArrayAccess      (name, index)
`- FuncCall         (name, args)
```

---

## Nodes (fields and how they are used)

### `ASTNode`
- `line: int` — source line. Base for every node.
**Workflow:** set by the parser when constructing a node; read by semantic/codegen/errors for location reporting.

### `Program(ASTNode)` — root
- `functions: list[FuncDef]` — top-level function definitions.
- `statements: list[ASTNode]` — top-level (main) statements.
**Used by:** parser returns it; semantic/codegen iterate `functions` then `statements`; optimizations walk/replace within it.

### `FuncDef(ASTNode)`
- `name: str`, `params: list[str]`, `body: list[ASTNode]`.
**Used by:** semantic registers param count and checks body; codegen emits `func_<name>:` prologue/epilogue.

### Statement nodes
- `VarDecl(name, init)` — `int x;` or `int x = expr;` (`init` may be `None`).
- `ArrayDecl(name, size)` — `int a[n];`
- `Assign(target, value)` — `target` is a `Var` or `ArrayAccess`.
- `IfStmt(cond, then_body, else_body)`.
- `WhileStmt(cond, body)`.
- `ForStmt(init, cond, step, body)` — each of init/cond/step may be `None`.
- `PrintStmt(expr)` — `print(expr);`
- `ReturnStmt(expr)`.

**Used by:** parser constructs them; semantic checks declarations/uses/control flow; codegen dispatches on type to emit MIPS.

### Expression nodes
- `NumberLit(value:int)` — integer constant.
- `Var(name)` — variable reference.
- `ArrayAccess(name, index)` — `a[i]`.
- `BinaryOp(op, left, right)` — arithmetic/comparison (`+ - * < > <= >= == !=`, and `<<` as used by SR/codegen).
- `TernaryOp(cond, true_expr, false_expr)` — `cond ? a : b`.
- `FuncCall(name, args)` — `f(a,b)`.

**Used by:** parser builds expression trees by precedence; semantic validates operand/arg kinds; codegen evaluates (push/pop) or lowers to branches; optimizations fold/propagate over them.

---

## How the "functions" (nodes) work together

There are no runtime methods — the "workflow" is how other files compose these nodes:

1. **Construction (parser):** creates a `Program` containing `FuncDef`/statements; statements contain expression nodes; nesting encodes precedence and control flow.
2. **Validation (semantic):** pattern-matches node types (`isinstance`) to apply the right rule and recurses into children (`body`, `cond`, `left/right`, etc.).
3. **Transformation (optimizations):** walks the same structure, may replace nodes (e.g. `BinaryOp` of two `NumberLit`s -> `NumberLit`) and returns an updated `Program` plus metrics.
4. **Lowering (codegen):** pattern-matches node types to emit the matching MIPS sequence, recursing into children.

```text
Program
 |- functions[] -> FuncDef -> body[] -> (statements/ReturnStmt) -> (expressions)
 `- statements[] -> If/While/For/Assign/Print/Decl -> (expressions)
          expressions -> BinaryOp/TernaryOp/FuncCall/ArrayAccess/Var/NumberLit
```

This tree is the single source of truth flowing through the compiler: **build once (parser), check once (semantic), optionally rewrite (opts), then lower (codegen).**