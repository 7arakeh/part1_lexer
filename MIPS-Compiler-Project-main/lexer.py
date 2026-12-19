from dataclasses import dataclass

KEYWORDS = {"int", "if", "else", "while", "for", "print", "return"}

TWO_CHAR_OPS = {"<=", ">=", "==", "!="}
SINGLE_CHAR_TOKENS = {
    "+": "PLUS",
    "-": "MINUS",
    "*": "STAR",
    "=": "ASSIGN",
    "<": "LT",
    ">": "GT",
    "?": "QUESTION",
    ":": "COLON",
    ";": "SEMI",
    ",": "COMMA",
    "(": "LPAREN",
    ")": "RPAREN",
    "{": "LBRACE",
    "}": "RBRACE",
    "[": "LBRACKET",
    "]": "RBRACKET",
}


@dataclass
class Token:
    kind: str
    value: str
    line: int


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.length = len(source)

    def _peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        return self.source[idx] if idx < self.length else ""

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
        return ch

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []

        while self.pos < self.length:
            ch = self._peek()

            # Whitespace
            if ch in " \t\r\n":
                self._advance()
                continue

            # Single-line comments (// ...)
            if ch == "/" and self._peek(1) == "/":
                while self.pos < self.length and self._peek() != "\n":
                    self._advance()
                continue

            # Integer literals
            if ch.isdigit():
                start_line = self.line
                num_str = ""
                while self._peek().isdigit():
                    num_str += self._advance()
                tokens.append(Token("NUMBER", num_str, start_line))
                continue

            # Identifiers & keywords
            if ch.isalpha() or ch == "_":
                start_line = self.line
                ident = ""
                while self._peek().isalnum() or self._peek() == "_":
                    ident += self._advance()
                kind = ident.upper() if ident in KEYWORDS else "IDENT"
                tokens.append(Token(kind, ident, start_line))
                continue

            # Two-character comparison operators
            two = ch + self._peek(1)
            if two in TWO_CHAR_OPS:
                start_line = self.line
                self._advance()
                self._advance()
                op_map = {"<=": "LE", ">=": "GE", "==": "EQ", "!=": "NE"}
                tokens.append(Token(op_map[two], two, start_line))
                continue

            # Single-character tokens
            if ch in SINGLE_CHAR_TOKENS:
                start_line = self.line
                self._advance()
                tokens.append(Token(SINGLE_CHAR_TOKENS[ch], ch, start_line))
                continue

            raise SyntaxError(f"Line {self.line}: Unexpected character '{ch}'")

        tokens.append(Token("EOF", "", self.line))
        return tokens
