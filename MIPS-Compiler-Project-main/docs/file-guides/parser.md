# `parser.py` — File Guide

## Role in the compiler
`parser.py` is **Stage 2**. It consumes the token list from the lexer and builds an Abstract Syntax Tree (`Program`) that represents the structure of the source program.

Called by: `compiler.compile_source()` as `Parser(tokens).parse()`.

Input: `list[Token]`.  
Output: `ast_nodes.Program`.  
Errors: `SyntaxError` with line/expected/got token on grammar mismatch.

---

## File architecture

| Part | Purpose |
|---|---|
| Imports | `Token` (input type) and all AST node classes (output types). |
| `Parser` class | Recursive-descent parser with a token cursor. |

State:
- `tokens` — the full token list.
- `pos` — index of the current token.

Design: one method family per grammar level. Expression methods are nested by precedence (lowest to highest): ternary -> comparison -> add/sub -> mul -> primary.

---

## Functions / methods

### Cursor helpers

#### `__init__(self, tokens)`
Stores tokens and sets `pos = 0`.

#### `_cur(self) -> Token`
Returns `tokens[pos]` — the token currently being examined.

#### `_peek(self, offset=1) -> Token`
Lookahead without consuming. Clamps to the last token (EOF) so lookahead past end is safe.

#### `_eat(self, kind: str) -> Token`
**The grammar enforcer.**
- If current token kind matches: advance `pos` and return the token.
- Else: raise `SyntaxError` with line, expected kind, and actual kind/value.
Used everywhere a specific token is required.

### Top-level / structure

#### `parse(self) -> Program`
**Entry point.**
Workflow:
1. Loop until `_cur().kind == "EOF"`.
2. Distinguish a function definition from a normal statement by lookahead: `INT IDENT LPAREN` => function def.
3. Collect into `functions` or `statements` lists.
4. Return `Program(line=1, functions=functions, statements=statements)`.

#### `_parse_func_def(self) -> FuncDef`
Parses `int name ( int p1, int p2, ... ) { body }`.
Workflow: eat `INT` + name + `(`; parse comma-separated typed params (`int ident`); eat `)`; parse block; return `FuncDef`.

#### `_parse_block(self) -> list[ASTNode]`
Parses `{ stmt* }`. Eats `{`, repeatedly parses statements until `}` or `EOF`, eats `}`.

### Statements

#### `_parse_stmt(self) -> ASTNode`
Dispatches by current token kind:
- `INT` -> `_parse_decl(consume_semi=True)`
- `IF` -> parse condition + then-block + optional `else` block -> `IfStmt`
- `WHILE` -> condition + block -> `WhileStmt`
- `FOR` -> `( init? ; cond? ; step? )` + block -> `ForStmt` (init/step parsed as assignments without consuming `;`/`)` in the wrong place)
- `PRINT` -> `print(expr);` -> `PrintStmt`
- `RETURN` -> `return expr;` -> `ReturnStmt`
- `IDENT` -> assignment statement (`_parse_assign_no_semi()` then eat `;`)
- otherwise -> `SyntaxError` unexpected token.

#### `_parse_decl(self, consume_semi: bool) -> ASTNode`
Parses `int name ...` after `INT` is seen.
- If next is `[` : array decl `int name[NUMBER];` -> `ArrayDecl`.
- Else optional `= expr` initializer -> `VarDecl`.
`consume_semi` controls whether the trailing `;` is eaten (true for normal statements).

#### `_parse_assign_no_semi(self) -> Assign`
Parses `target = expr` where target is `Var` or `ArrayAccess(name[index])`.
Does **not** eat the semicolon (so `for` can reuse it for init/step). Returns `Assign`.

### Expressions (precedence climbing by recursion)

#### `_parse_expr(self) -> ASTNode`
Entry for expressions; delegates to `_parse_ternary()`.

#### `_parse_ternary(self) -> ASTNode`
Parses `cond ? true_expr : false_expr` (right side uses `_parse_expr()` to allow nesting). If no `?`, returns the comparison node.

#### `_parse_comparison(self) -> ASTNode`
Parses `left ( (<|>|<=|>=|==|!=) right )*` as a left-associative `BinaryOp` chain.

#### `_parse_add_sub(self) -> ASTNode`
Parses `left ( (+|-) right )*` (left-associative).

#### `_parse_mul(self) -> ASTNode`
Parses `left (* right)*` (left-associative).

#### `_parse_primary(self) -> ASTNode`
Handles the highest-precedence atoms:
- `NUMBER` -> `NumberLit`
- unary `-` -> `BinaryOp('-', NumberLit(0), operand)` (desugars negation)
- `IDENT` -> `ArrayAccess` if followed by `[`, else `FuncCall` if followed by `(` (with arg list), else `Var`
- `(` expr `)` -> grouped expression
- otherwise syntax error.

---

## How the functions work together

```text
parse()
  |- _parse_func_def() -> _parse_block() -> _parse_stmt()*
  `- _parse_stmt()*
        |- _parse_decl()
        |- _parse_assign_no_semi() -> _parse_expr()
        |- (control flow) -> _parse_expr() + _parse_block()
        `- _parse_expr()
              -> _parse_ternary()
                   -> _parse_comparison()
                        -> _parse_add_sub()
                             -> _parse_mul()
                                  -> _parse_primary()  (may recurse into _parse_expr)
```

`parse()` drives the top level. `_parse_stmt()` dispatches by token kind. Statement parsers call into the expression chain for conditions/values; the expression chain enforces precedence by call depth. `_eat()`/`_cur()`/`_peek()` are the shared cursor mechanism every method relies on. The result is a single `Program` AST whose nodes (from `ast_nodes.py`) carry line numbers for later stages.