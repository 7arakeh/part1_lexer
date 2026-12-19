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


def _eval_binary(op: str, left: int, right: int) -> int:
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if op == "<":
        return 1 if left < right else 0
    if op == ">":
        return 1 if left > right else 0
    if op == "<=":
        return 1 if left <= right else 0
    if op == ">=":
        return 1 if left >= right else 0
    if op == "==":
        return 1 if left == right else 0
    if op == "!=":
        return 1 if left != right else 0
    raise ValueError(f"Unsupported binary operator: {op}")


def _fold_expr(expr: ASTNode, metrics: dict[str, int]) -> ASTNode:
    if isinstance(expr, BinaryOp):
        expr.left = _fold_expr(expr.left, metrics)
        expr.right = _fold_expr(expr.right, metrics)
        if isinstance(expr.left, NumberLit) and isinstance(expr.right, NumberLit):
            val = _eval_binary(expr.op, expr.left.value, expr.right.value)
            metrics["expressions_folded"] += 1
            return NumberLit(line=expr.line, value=val)
        return expr

    if isinstance(expr, TernaryOp):
        expr.cond = _fold_expr(expr.cond, metrics)
        expr.true_expr = _fold_expr(expr.true_expr, metrics)
        expr.false_expr = _fold_expr(expr.false_expr, metrics)
        if isinstance(expr.cond, NumberLit):
            metrics["expressions_folded"] += 1
            return expr.true_expr if expr.cond.value != 0 else expr.false_expr
        return expr

    if isinstance(expr, ArrayAccess):
        expr.index = _fold_expr(expr.index, metrics)
        return expr

    if isinstance(expr, FuncCall):
        expr.args = [_fold_expr(arg, metrics) for arg in expr.args]
        return expr

    return expr


def _fold_stmts(stmts: list[ASTNode], metrics: dict[str, int]) -> list[ASTNode]:
    for stmt in stmts:
        if isinstance(stmt, VarDecl) and stmt.init is not None:
            stmt.init = _fold_expr(stmt.init, metrics)
        elif isinstance(stmt, Assign):
            if isinstance(stmt.target, ArrayAccess):
                stmt.target.index = _fold_expr(stmt.target.index, metrics)
            stmt.value = _fold_expr(stmt.value, metrics)
        elif isinstance(stmt, IfStmt):
            stmt.cond = _fold_expr(stmt.cond, metrics)
            stmt.then_body = _fold_stmts(stmt.then_body, metrics)
            stmt.else_body = _fold_stmts(stmt.else_body, metrics)
        elif isinstance(stmt, WhileStmt):
            stmt.cond = _fold_expr(stmt.cond, metrics)
            stmt.body = _fold_stmts(stmt.body, metrics)
        elif isinstance(stmt, ForStmt):
            if stmt.init:
                _fold_stmts([stmt.init], metrics)
            if stmt.cond:
                stmt.cond = _fold_expr(stmt.cond, metrics)
            if stmt.step:
                _fold_stmts([stmt.step], metrics)
            stmt.body = _fold_stmts(stmt.body, metrics)
        elif isinstance(stmt, PrintStmt):
            stmt.expr = _fold_expr(stmt.expr, metrics)
        elif isinstance(stmt, ReturnStmt):
            stmt.expr = _fold_expr(stmt.expr, metrics)
    return stmts


def optimize_ast(program: Program) -> tuple[Program, dict[str, int]]:
    prog = deepcopy(program)
    metrics = {"expressions_folded": 0}

    for fn in prog.functions:
        fn.body = _fold_stmts(fn.body, metrics)
    prog.statements = _fold_stmts(prog.statements, metrics)

    return prog, metrics
