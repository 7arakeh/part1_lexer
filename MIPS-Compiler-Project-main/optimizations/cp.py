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
    Var,
    ArrayAccess,
    FuncCall,
)
from optimizations.cf import _eval_binary


def _contains_func_call(expr: ASTNode) -> bool:
    if isinstance(expr, FuncCall):
        return True
    if isinstance(expr, BinaryOp):
        return _contains_func_call(expr.left) or _contains_func_call(expr.right)
    if isinstance(expr, TernaryOp):
        return (
            _contains_func_call(expr.cond)
            or _contains_func_call(expr.true_expr)
            or _contains_func_call(expr.false_expr)
        )
    if isinstance(expr, ArrayAccess):
        return _contains_func_call(expr.index)
    return False


def _propagate_expr(
    expr: ASTNode, const_env: dict[str, int], metrics: dict[str, int]
) -> ASTNode:
    if isinstance(expr, Var):
        if expr.name in const_env:
            metrics["uses_replaced"] += 1
            return NumberLit(line=expr.line, value=const_env[expr.name])
        return expr

    if isinstance(expr, BinaryOp):
        expr.left = _propagate_expr(expr.left, const_env, metrics)
        expr.right = _propagate_expr(expr.right, const_env, metrics)
        if isinstance(expr.left, NumberLit) and isinstance(expr.right, NumberLit):
            metrics["folded_after_prop"] += 1
            return NumberLit(
                line=expr.line,
                value=_eval_binary(expr.op, expr.left.value, expr.right.value),
            )
        return expr

    if isinstance(expr, TernaryOp):
        expr.cond = _propagate_expr(expr.cond, const_env, metrics)
        expr.true_expr = _propagate_expr(expr.true_expr, const_env, metrics)
        expr.false_expr = _propagate_expr(expr.false_expr, const_env, metrics)
        return expr

    if isinstance(expr, ArrayAccess):
        expr.index = _propagate_expr(expr.index, const_env, metrics)
        return expr

    if isinstance(expr, FuncCall):
        expr.args = [_propagate_expr(arg, const_env, metrics) for arg in expr.args]
        return expr

    return expr


def _propagate_block(stmts: list[ASTNode], metrics: dict[str, int]) -> list[ASTNode]:
    const_env: dict[str, int] = {}

    for stmt in stmts:
        if isinstance(stmt, VarDecl):
            if stmt.init is not None:
                stmt.init = _propagate_expr(stmt.init, const_env, metrics)
                if _contains_func_call(stmt.init):
                    const_env.clear()
                if isinstance(stmt.init, NumberLit):
                    const_env[stmt.name] = stmt.init.value
                else:
                    const_env.pop(stmt.name, None)

        elif isinstance(stmt, Assign):
            if isinstance(stmt.target, ArrayAccess):
                stmt.target.index = _propagate_expr(stmt.target.index, const_env, metrics)
            stmt.value = _propagate_expr(stmt.value, const_env, metrics)
            if _contains_func_call(stmt.value):
                const_env.clear()
            if isinstance(stmt.target, Var):
                if isinstance(stmt.value, NumberLit):
                    const_env[stmt.target.name] = stmt.value.value
                else:
                    const_env.pop(stmt.target.name, None)

        elif isinstance(stmt, PrintStmt):
            stmt.expr = _propagate_expr(stmt.expr, const_env, metrics)
            if _contains_func_call(stmt.expr):
                const_env.clear()

        elif isinstance(stmt, ReturnStmt):
            stmt.expr = _propagate_expr(stmt.expr, const_env, metrics)
            const_env.clear()

        elif isinstance(stmt, IfStmt):
            stmt.cond = _propagate_expr(stmt.cond, const_env, metrics)
            const_env.clear()
            stmt.then_body = _propagate_block(stmt.then_body, metrics)
            stmt.else_body = _propagate_block(stmt.else_body, metrics)

        elif isinstance(stmt, WhileStmt):
            const_env.clear()
            stmt.body = _propagate_block(stmt.body, metrics)

        elif isinstance(stmt, ForStmt):
            const_env.clear()
            stmt.body = _propagate_block(stmt.body, metrics)

    return stmts


def optimize_ast(program: Program) -> tuple[Program, dict[str, int]]:
    prog = deepcopy(program)
    metrics = {"uses_replaced": 0, "folded_after_prop": 0}

    for fn in prog.functions:
        fn.body = _propagate_block(fn.body, metrics)
    prog.statements = _propagate_block(prog.statements, metrics)

    return prog, metrics
