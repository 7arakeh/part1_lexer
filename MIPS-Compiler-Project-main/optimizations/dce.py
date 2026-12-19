from copy import deepcopy
from ast_nodes import (
    ASTNode,
    Program,
    FuncDef,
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


def _has_side_effect(expr: ASTNode) -> bool:
    if isinstance(expr, FuncCall):
        return True
    if isinstance(expr, BinaryOp):
        return _has_side_effect(expr.left) or _has_side_effect(expr.right)
    if isinstance(expr, TernaryOp):
        return (
            _has_side_effect(expr.cond)
            or _has_side_effect(expr.true_expr)
            or _has_side_effect(expr.false_expr)
        )
    if isinstance(expr, ArrayAccess):
        return _has_side_effect(expr.index)
    return False


def _collect_used_vars_expr(expr: ASTNode, used: set[str]) -> None:
    if isinstance(expr, Var):
        used.add(expr.name)
    elif isinstance(expr, ArrayAccess):
        used.add(expr.name)
        _collect_used_vars_expr(expr.index, used)
    elif isinstance(expr, BinaryOp):
        _collect_used_vars_expr(expr.left, used)
        _collect_used_vars_expr(expr.right, used)
    elif isinstance(expr, TernaryOp):
        _collect_used_vars_expr(expr.cond, used)
        _collect_used_vars_expr(expr.true_expr, used)
        _collect_used_vars_expr(expr.false_expr, used)
    elif isinstance(expr, FuncCall):
        for arg in expr.args:
            _collect_used_vars_expr(arg, used)


def _collect_used_vars_stmts(stmts: list[ASTNode], used: set[str]) -> None:
    for stmt in stmts:
        if isinstance(stmt, VarDecl):
            if stmt.init is not None:
                _collect_used_vars_expr(stmt.init, used)
        elif isinstance(stmt, Assign):
            if isinstance(stmt.target, ArrayAccess):
                used.add(stmt.target.name)
                _collect_used_vars_expr(stmt.target.index, used)
            _collect_used_vars_expr(stmt.value, used)
        elif isinstance(stmt, IfStmt):
            _collect_used_vars_expr(stmt.cond, used)
            _collect_used_vars_stmts(stmt.then_body, used)
            _collect_used_vars_stmts(stmt.else_body, used)
        elif isinstance(stmt, WhileStmt):
            _collect_used_vars_expr(stmt.cond, used)
            _collect_used_vars_stmts(stmt.body, used)
        elif isinstance(stmt, ForStmt):
            if stmt.init:
                _collect_used_vars_stmts([stmt.init], used)
            if stmt.cond:
                _collect_used_vars_expr(stmt.cond, used)
            if stmt.step:
                _collect_used_vars_stmts([stmt.step], used)
            _collect_used_vars_stmts(stmt.body, used)
        elif isinstance(stmt, PrintStmt):
            _collect_used_vars_expr(stmt.expr, used)
        elif isinstance(stmt, ReturnStmt):
            _collect_used_vars_expr(stmt.expr, used)


def _dce_block(stmts: list[ASTNode], used_vars: set[str], metrics: dict[str, int]) -> list[ASTNode]:
    out: list[ASTNode] = []
    for stmt in stmts:
        if isinstance(stmt, IfStmt):
            stmt.then_body = _dce_block(stmt.then_body, used_vars, metrics)
            stmt.else_body = _dce_block(stmt.else_body, used_vars, metrics)
            if isinstance(stmt.cond, NumberLit):
                metrics["dead_branches_eliminated"] += 1
                if stmt.cond.value != 0:
                    out.extend(stmt.then_body)
                else:
                    out.extend(stmt.else_body)
                continue
            out.append(stmt)

        elif isinstance(stmt, WhileStmt):
            stmt.body = _dce_block(stmt.body, used_vars, metrics)
            if isinstance(stmt.cond, NumberLit) and stmt.cond.value == 0:
                metrics["dead_branches_eliminated"] += 1
                continue
            out.append(stmt)

        elif isinstance(stmt, ForStmt):
            stmt.body = _dce_block(stmt.body, used_vars, metrics)
            if isinstance(stmt.cond, NumberLit) and stmt.cond.value == 0:
                metrics["dead_branches_eliminated"] += 1
                continue
            out.append(stmt)

        elif isinstance(stmt, Assign) and isinstance(stmt.target, Var):
            if stmt.target.name not in used_vars and not _has_side_effect(stmt.value):
                metrics["dead_stores_eliminated"] += 1
                continue
            out.append(stmt)

        elif isinstance(stmt, VarDecl):
            if stmt.name not in used_vars and (stmt.init is None or not _has_side_effect(stmt.init)):
                metrics["dead_stores_eliminated"] += 1
                continue
            out.append(stmt)

        else:
            out.append(stmt)

    return out


def optimize_ast(program: Program) -> tuple[Program, dict[str, int]]:
    prog = deepcopy(program)
    metrics = {"dead_stores_eliminated": 0, "dead_branches_eliminated": 0}

    used_vars: set[str] = set()
    for fn in prog.functions:
        _collect_used_vars_stmts(fn.body, used_vars)
    _collect_used_vars_stmts(prog.statements, used_vars)

    for fn in prog.functions:
        fn.body = _dce_block(fn.body, used_vars, metrics)
    prog.statements = _dce_block(prog.statements, used_vars, metrics)

    return prog, metrics
