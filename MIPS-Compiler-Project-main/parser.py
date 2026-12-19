from lexer import Token
from ast_nodes import (
    ASTNode,
    Program,
    FuncDef,
    ReturnStmt,
    VarDecl,
    ArrayDecl,
    Assign,
    IfStmt,
    WhileStmt,
    ForStmt,
    PrintStmt,
    TernaryOp,
    BinaryOp,
    NumberLit,
    Var,
    ArrayAccess,
    FuncCall,
)


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    def _cur(self) -> Token:
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1) -> Token:
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def _eat(self, kind: str) -> Token:
        tok = self._cur()
        if tok.kind != kind:
            raise SyntaxError(
                f"Line {tok.line}: Expected {kind}, got {tok.kind} ('{tok.value}')"
            )
        self.pos += 1
        return tok

    def parse(self) -> Program:
        functions: list[FuncDef] = []
        statements: list[ASTNode] = []

        while self._cur().kind != "EOF":
            if (
                self._cur().kind == "INT"
                and self._peek(1).kind == "IDENT"
                and self._peek(2).kind == "LPAREN"
            ):
                functions.append(self._parse_func_def())
            else:
                statements.append(self._parse_stmt())

        return Program(line=1, functions=functions, statements=statements)

    def _parse_func_def(self) -> FuncDef:
        int_tok = self._eat("INT")
        name = self._eat("IDENT").value
        self._eat("LPAREN")
        params: list[str] = []
        if self._cur().kind != "RPAREN":
            self._eat("INT")
            params.append(self._eat("IDENT").value)
            while self._cur().kind == "COMMA":
                self._eat("COMMA")
                self._eat("INT")
                params.append(self._eat("IDENT").value)
        self._eat("RPAREN")
        body = self._parse_block()
        return FuncDef(line=int_tok.line, name=name, params=params, body=body)

    def _parse_block(self) -> list[ASTNode]:
        self._eat("LBRACE")
        stmts: list[ASTNode] = []
        while self._cur().kind not in ("RBRACE", "EOF"):
            stmts.append(self._parse_stmt())
        self._eat("RBRACE")
        return stmts

    def _parse_stmt(self) -> ASTNode:
        tok = self._cur()

        if tok.kind == "INT":
            return self._parse_decl(consume_semi=True)

        if tok.kind == "IF":
            self._eat("IF")
            self._eat("LPAREN")
            cond = self._parse_expr()
            self._eat("RPAREN")
            then_body = self._parse_block()
            else_body: list[ASTNode] = []
            if self._cur().kind == "ELSE":
                self._eat("ELSE")
                else_body = self._parse_block()
            return IfStmt(line=tok.line, cond=cond, then_body=then_body, else_body=else_body)

        if tok.kind == "WHILE":
            self._eat("WHILE")
            self._eat("LPAREN")
            cond = self._parse_expr()
            self._eat("RPAREN")
            body = self._parse_block()
            return WhileStmt(line=tok.line, cond=cond, body=body)

        if tok.kind == "FOR":
            self._eat("FOR")
            self._eat("LPAREN")
            init = None
            if self._cur().kind != "SEMI":
                init = self._parse_assign_no_semi()
            self._eat("SEMI")
            cond = None
            if self._cur().kind != "SEMI":
                cond = self._parse_expr()
            self._eat("SEMI")
            step = None
            if self._cur().kind != "RPAREN":
                step = self._parse_assign_no_semi()
            self._eat("RPAREN")
            body = self._parse_block()
            return ForStmt(line=tok.line, init=init, cond=cond, step=step, body=body)

        if tok.kind == "PRINT":
            self._eat("PRINT")
            self._eat("LPAREN")
            expr = self._parse_expr()
            self._eat("RPAREN")
            self._eat("SEMI")
            return PrintStmt(line=tok.line, expr=expr)

        if tok.kind == "RETURN":
            self._eat("RETURN")
            expr = self._parse_expr()
            self._eat("SEMI")
            return ReturnStmt(line=tok.line, expr=expr)

        if tok.kind == "IDENT":
            assign = self._parse_assign_no_semi()
            self._eat("SEMI")
            return assign

        raise SyntaxError(f"Line {tok.line}: Unexpected token '{tok.value}'")

    def _parse_decl(self, consume_semi: bool) -> ASTNode:
        int_tok = self._eat("INT")
        name_tok = self._eat("IDENT")
        if self._cur().kind == "LBRACKET":
            self._eat("LBRACKET")
            size_tok = self._eat("NUMBER")
            self._eat("RBRACKET")
            if consume_semi:
                self._eat("SEMI")
            return ArrayDecl(line=int_tok.line, name=name_tok.value, size=int(size_tok.value))

        init = None
        if self._cur().kind == "ASSIGN":
            self._eat("ASSIGN")
            init = self._parse_expr()
        if consume_semi:
            self._eat("SEMI")
        return VarDecl(line=int_tok.line, name=name_tok.value, init=init)

    def _parse_assign_no_semi(self) -> Assign:
        ident_tok = self._eat("IDENT")
        target: ASTNode
        if self._cur().kind == "LBRACKET":
            self._eat("LBRACKET")
            idx = self._parse_expr()
            self._eat("RBRACKET")
            target = ArrayAccess(line=ident_tok.line, name=ident_tok.value, index=idx)
        else:
            target = Var(line=ident_tok.line, name=ident_tok.value)
        self._eat("ASSIGN")
        val = self._parse_expr()
        return Assign(line=ident_tok.line, target=target, value=val)

    def _parse_expr(self) -> ASTNode:
        return self._parse_ternary()

    def _parse_ternary(self) -> ASTNode:
        expr = self._parse_comparison()
        if self._cur().kind == "QUESTION":
            q_tok = self._eat("QUESTION")
            true_expr = self._parse_expr()
            self._eat("COLON")
            false_expr = self._parse_expr()
            return TernaryOp(line=q_tok.line, cond=expr, true_expr=true_expr, false_expr=false_expr)
        return expr

    def _parse_comparison(self) -> ASTNode:
        left = self._parse_add_sub()
        while self._cur().kind in ("LT", "GT", "LE", "GE", "EQ", "NE"):
            op_tok = self._eat(self._cur().kind)
            right = self._parse_add_sub()
            left = BinaryOp(line=op_tok.line, op=op_tok.value, left=left, right=right)
        return left

    def _parse_add_sub(self) -> ASTNode:
        left = self._parse_mul()
        while self._cur().kind in ("PLUS", "MINUS"):
            op_tok = self._eat(self._cur().kind)
            right = self._parse_mul()
            left = BinaryOp(line=op_tok.line, op=op_tok.value, left=left, right=right)
        return left

    def _parse_mul(self) -> ASTNode:
        left = self._parse_primary()
        while self._cur().kind == "STAR":
            op_tok = self._eat("STAR")
            right = self._parse_primary()
            left = BinaryOp(line=op_tok.line, op=op_tok.value, left=left, right=right)
        return left

    def _parse_primary(self) -> ASTNode:
        tok = self._cur()

        if tok.kind == "NUMBER":
            self._eat("NUMBER")
            return NumberLit(line=tok.line, value=int(tok.value))

        if tok.kind == "MINUS":
            self._eat("MINUS")
            operand = self._parse_primary()
            return BinaryOp(line=tok.line, op="-", left=NumberLit(tok.line, 0), right=operand)

        if tok.kind == "IDENT":
            self._eat("IDENT")
            if self._cur().kind == "LBRACKET":
                self._eat("LBRACKET")
                idx = self._parse_expr()
                self._eat("RBRACKET")
                return ArrayAccess(line=tok.line, name=tok.value, index=idx)
            if self._cur().kind == "LPAREN":
                self._eat("LPAREN")
                args: list[ASTNode] = []
                if self._cur().kind != "RPAREN":
                    args.append(self._parse_expr())
                    while self._cur().kind == "COMMA":
                        self._eat("COMMA")
                        args.append(self._parse_expr())
                self._eat("RPAREN")
                return FuncCall(line=tok.line, name=tok.value, args=args)
            return Var(line=tok.line, name=tok.value)

        if tok.kind == "LPAREN":
            self._eat("LPAREN")
            expr = self._parse_expr()
            self._eat("RPAREN")
            return expr

        raise SyntaxError(f"Line {tok.line}: Unexpected token '{tok.value}' in expression")
