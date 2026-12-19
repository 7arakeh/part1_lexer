# `lexer.py` — File Guide

## Role in the compiler
`lexer.py` is **Stage 1** of the pipeline. It converts raw source text into a flat token stream that the parser can consume. It also attaches a source **line number** to every token so later syntax/semantic errors can point to the right place.

Called by: `compiler.compile_source()` as `Lexer(source).tokenize()`.

Input: source code string.  
Output: `list[Token]` ending with an `EOF` token.

---

## File architecture

| Part | Purpose |
|---|---|
| `KEYWORDS` set | Names reserved by the language (`int, if, else, while, for, print, return`). |
| `TWO_CHAR_OPS` / `SINGLE_CHAR_TOKENS` | Tokenization tables mapping lexemes to token kinds. |
| `Token` dataclass | The token record: `kind`, `value`, `line`. |
| `Lexer` class | Stateful scanner over the source string. |

State held by `Lexer`:
- `source` — the full input text.
- `pos` — current character index (cursor).
- `line` — current line number (starts at 1, incremented on `\n`).
- `length` — cached `len(source)`.

---

## Functions / methods

### `Token` (dataclass)
A data container, not a behavior method.
- `kind: str` — token category (e.g. `INT`, `IDENT`, `NUMBER`, `PLUS`, `LE`, `EOF`).
- `value: str` — the original lexeme/text.
- `line: int` — source line where the token started.

**Workflow:** created by `tokenize()` whenever a lexeme is recognized; consumed by `Parser` via `kind/value/line`.

### `Lexer.__init__(self, source: str)`
**What it does:** stores the source and initializes scanner state.
**Workflow:** sets `pos=0`, `line=1`, `length=len(source)`. No scanning happens here.

### `Lexer._peek(self, offset: int = 0) -> str`
**What it does:** looks at a character without consuming it.
**Workflow:** computes `idx = pos + offset`; returns `source[idx]` if in range, else `""` (sentinel for end-of-input). Used for decisions (whitespace? comment? two-char operator?).

### `Lexer._advance(self) -> str`
**What it does:** consumes one character and moves the cursor forward.
**Workflow:** reads `source[pos]`, increments `pos`, increments `line` if the char is `\n`, then returns the char. This is the only place that advances position/line, so line tracking stays consistent.

### `Lexer.tokenize(self) -> list[Token]`
**What it does:** the main scanning loop; produces the complete token list.

**Workflow (per iteration):**
1. Read current char with `_peek()`.
2. **Whitespace** (`space/tab/CR/LF`): `_advance()` and continue (no token).
3. **Line comment** (`//`): consume chars until newline/end; continue.
4. **Integer literal** (digit): record `start_line`, consume consecutive digits with `_advance()`, emit `Token("NUMBER", num_str, start_line)`.
5. **Identifier / keyword** (letter or `_`): consume `[A-Za-z0-9_]*`, classify as keyword (`kind = ident.upper()`) or `IDENT`, emit token.
6. **Two-char operator** (`<= >= == !=`): check `ch + peek(1)` first; consume two chars; map to `LE/GE/EQ/NE`; emit. (Checked before single-char so `<` in `<=` is not misread.)
7. **Single-char token** (`+ - * = < > ? : ; , ( ) { } [ ]`): consume one char; emit mapped kind.
8. **Unknown character**: raise `SyntaxError(f"Line {self.line}: Unexpected character '{ch}'")`.
9. After the loop, append `Token("EOF", "", self.line)` and return the list.

---

## How the functions work together

```text
tokenize()  --main loop-->
    _peek()          decide what the next lexeme is
    _advance()       consume characters (updates pos/line)
    Token(...)       package each recognized lexeme
    -> [Token, ..., Token(EOF)]
```

`tokenize()` is the only public entry point. It repeatedly uses `_peek()` for lookahead decisions and `_advance()` for consumption, constructing `Token` records in source order. The `EOF` sentinel lets the parser detect the end of input without special-case bounds checks. Because every token carries `line` (captured at lexeme start), downstream stages can report precise error locations.
