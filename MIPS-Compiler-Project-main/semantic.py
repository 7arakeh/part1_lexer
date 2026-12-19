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


class SemanticError(Exception):
    pass


class SemanticAnalyzer:
    def __init__(self):
        self.globals: dict[str, tuple[str, int]] = {}  # name -> ("int" | "array", size)
        self.functions: dict[str, int] = {}  # func_name -> param_count

    def analyze(self, program: Program) -> None:
        for fn in program.functions:
            if fn.name in self.functions:
                raise SemanticError(f"Line {fn.line}: Duplicate function '{fn.name}'")
            self.functions[fn.name] = len(fn.params)

        for fn in program.functions:
            local_vars: dict[str, tuple[str, int]] = {
                p: ("int", 1) for p in fn.params
            }
            for stmt in fn.body:
                self._check_stmt(stmt, local_vars, in_func=True)

        for stmt in program.statements:
            self._check_stmt(stmt, self.globals, in_func=False)

    def _lookup(self, name: str, scope: dict[str, tuple[str, int]], line: int) -> tuple[str, int]:
        if name in scope:
            return scope[name]
        if name in self.globals:
            return self.globals[name]
        raise SemanticError(f"Line {line}: Undeclared variable '{name}'")

    def _check_stmt(
        self, stmt: ASTNode, scope: dict[str, tuple[str, int]], in_func: bool
    ) -> None:
        if isinstance(stmt, VarDecl):
            if stmt.name in scope:
                raise SemanticError(f"Line {stmt.line}: Redeclaration of '{stmt.name}'")
            if stmt.init is not None:
                self._check_expr(stmt.init, scope, in_func)
            scope[stmt.name] = ("int", 1)

        elif isinstance(stmt, ArrayDecl):
            if stmt.name in scope:
                raise SemanticError(f"Line {stmt.line}: Redeclaration of '{stmt.name}'")
            if stmt.size <= 0:
                raise SemanticError(f"Line {stmt.line}: Array size must be positive")
            scope[stmt.name] = ("array", stmt.size)

        elif isinstance(stmt, Assign):
            if isinstance(stmt.target, Var):
                kind, _ = self._lookup(stmt.target.name, scope, stmt.line)
                if kind == "array":
                    raise SemanticError(
                        f"Line {stmt.line}: Array '{stmt.target.name}' used without an index"
                    )
            elif isinstance(stmt.target, ArrayAccess):
                kind, _ = self._lookup(stmt.target.name, scope, stmt.line)
                if kind != "array":
                    raise SemanticError(
                        f"Line {stmt.line}: Variable '{stmt.target.name}' is not an array"
                    )
                self._check_expr(stmt.target.index, scope, in_func)
            self._check_expr(stmt.value, scope, in_func)

        elif isinstance(stmt, IfStmt):
            self._check_expr(stmt.cond, scope, in_func)
            for s in stmt.then_body:
                self._check_stmt(s, scope, in_func)
            for s in stmt.else_body:
                self._check_stmt(s, scope, in_func)

        elif isinstance(stmt, WhileStmt):
            self._check_expr(stmt.cond, scope, in_func)
            for s in stmt.body:
                self._check_stmt(s, scope, in_func)

        elif isinstance(stmt, ForStmt):
            if stmt.init:
                self._check_stmt(stmt.init, scope, in_func)
            if stmt.cond:
                self._check_expr(stmt.cond, scope, in_func)
            if stmt.step:
                self._check_stmt(stmt.step, scope, in_func)
            for s in stmt.body:
                self._check_stmt(s, scope, in_func)

        elif isinstance(stmt, PrintStmt):
            self._check_expr(stmt.expr, scope, in_func)

        elif isinstance(stmt, ReturnStmt):
            if not in_func:
                raise SemanticError(f"Line {stmt.line}: 'return' outside of function")
            self._check_expr(stmt.expr, scope, in_func)

    def _check_expr(
        self, expr: ASTNode, scope: dict[str, tuple[str, int]], in_func: bool
    ) -> None:
        if isinstance(expr, NumberLit):
            return
        if isinstance(expr, Var):
            kind, _ = self._lookup(expr.name, scope, expr.line)
            if kind == "array":
                raise SemanticError(
                    f"Line {expr.line}: Array '{expr.name}' used without an index"
                )
        elif isinstance(expr, ArrayAccess):
            kind, _ = self._lookup(expr.name, scope, expr.line)
            if kind != "array":
                raise SemanticError(f"Line {expr.line}: '{expr.name}' is not an array")
            self._check_expr(expr.index, scope, in_func)
        elif isinstance(expr, BinaryOp):
            self._check_expr(expr.left, scope, in_func)
            self._check_expr(expr.right, scope, in_func)
        elif isinstance(expr, TernaryOp):
            self._check_expr(expr.cond, scope, in_func)
            self._check_expr(expr.true_expr, scope, in_func)
            self._check_expr(expr.false_expr, scope, in_func)
        elif isinstance(expr, FuncCall):
            if in_func:
                raise SemanticError(
                    f"Line {expr.line}: Only one-level calls from main are supported"
                )
            if expr.name not in self.functions:
                raise SemanticError(f"Line {expr.line}: Undeclared function '{expr.name}'")
            expected = self.functions[expr.name]
            if len(expr.args) != expected:
                raise SemanticError(
                    f"Line {expr.line}: Function '{expr.name}' expects {expected} args, got {len(expr.args)}"
                )
            for arg in expr.args:
                self._check_expr(arg, scope, in_func)
