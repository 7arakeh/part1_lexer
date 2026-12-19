from copy import deepcopy
from ast_nodes import (
    ASTNode,
    Program,
    ReturnStmt,
    VarDecl,
    Assign,
    IfStmt,
    WhileStmt,
    ForStmt,
    PrintStmt,
    TernaryOp,
    BinaryOp,
    NumberLit,
    ArrayAccess,
    FuncCall,
)


def _is_power_of_two(n: int) -> int | None:
    if n <= 0:
        return None
    if (n & (n - 1)) == 0:
        shift = 0
        val = n
        while val > 1:
            val >>= 1
            shift += 1
        return shift
    return None


def _reduce_expr(expr: ASTNode, metrics: dict[str, int]) -> ASTNode:
    if isinstance(expr, BinaryOp):
        expr.left = _reduce_expr(expr.left, metrics)
        expr.right = _reduce_expr(expr.right, metrics)

        if expr.op == "*":
            # var * 2^k
            if isinstance(expr.right, NumberLit):
                shift = _is_power_of_two(expr.right.value)
                if shift is not None:
                    metrics["multiplications_reduced"] += 1
                    return BinaryOp(
                        line=expr.line,
                        op="<<",
                        left=expr.left,
                        right=NumberLit(line=expr.line, value=shift),
                    )
            # 2^k * var
            if isinstance(expr.left, NumberLit):
                shift = _is_power_of_two(expr.left.value)
                if shift is not None:
                    metrics["multiplications_reduced"] += 1
                    return BinaryOp(
                        line=expr.line,
                        op="<<",
                        left=expr.right,
                        right=NumberLit(line=expr.line, value=shift),
                    )
        return expr

    if isinstance(expr, TernaryOp):
        expr.cond = _reduce_expr(expr.cond, metrics)
        expr.true_expr = _reduce_expr(expr.true_expr, metrics)
        expr.false_expr = _reduce_expr(expr.false_expr, metrics)
        return expr

    if isinstance(expr, ArrayAccess):
        expr.index = _reduce_expr(expr.index, metrics)
        return expr

    if isinstance(expr, FuncCall):
        expr.args = [_reduce_expr(arg, metrics) for arg in expr.args]
        return expr

    return expr


def _reduce_stmts(stmts: list[ASTNode], metrics: dict[str, int]) -> list[ASTNode]:
    for stmt in stmts:
        if isinstance(stmt, VarDecl) and stmt.init is not None:
            stmt.init = _reduce_expr(stmt.init, metrics)
        elif isinstance(stmt, Assign):
            if isinstance(stmt.target, ArrayAccess):
                stmt.target.index = _reduce_expr(stmt.target.index, metrics)
            stmt.value = _reduce_expr(stmt.value, metrics)
        elif isinstance(stmt, IfStmt):
            stmt.cond = _reduce_expr(stmt.cond, metrics)
            stmt.then_body = _reduce_stmts(stmt.then_body, metrics)
            stmt.else_body = _reduce_stmts(stmt.else_body, metrics)
        elif isinstance(stmt, WhileStmt):
            stmt.cond = _reduce_expr(stmt.cond, metrics)
            stmt.body = _reduce_stmts(stmt.body, metrics)
        elif isinstance(stmt, ForStmt):
            if stmt.init:
                _reduce_stmts([stmt.init], metrics)
            if stmt.cond:
                stmt.cond = _reduce_expr(stmt.cond, metrics)
            if stmt.step:
                _reduce_stmts([stmt.step], metrics)
            stmt.body = _reduce_stmts(stmt.body, metrics)
        elif isinstance(stmt, PrintStmt):
            stmt.expr = _reduce_expr(stmt.expr, metrics)
        elif isinstance(stmt, ReturnStmt):
            stmt.expr = _reduce_expr(stmt.expr, metrics)
    return stmts


def optimize_ast(program: Program) -> tuple[Program, dict[str, int]]:
    prog = deepcopy(program)
    metrics = {"multiplications_reduced": 0}

    for fn in prog.functions:
        fn.body = _reduce_stmts(fn.body, metrics)
    prog.statements = _reduce_stmts(prog.statements, metrics)

    return prog, metrics
