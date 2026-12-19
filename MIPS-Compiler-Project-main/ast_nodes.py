from dataclasses import dataclass


@dataclass
class ASTNode:
    line: int


@dataclass
class Program(ASTNode):
    functions: list["FuncDef"]
    statements: list[ASTNode]


@dataclass
class FuncDef(ASTNode):
    name: str
    params: list[str]
    body: list[ASTNode]


@dataclass
class ReturnStmt(ASTNode):
    expr: ASTNode


@dataclass
class VarDecl(ASTNode):
    name: str
    init: ASTNode | None = None


@dataclass
class ArrayDecl(ASTNode):
    name: str
    size: int


@dataclass
class Assign(ASTNode):
    target: ASTNode  # Var or ArrayAccess
    value: ASTNode


@dataclass
class IfStmt(ASTNode):
    cond: ASTNode
    then_body: list[ASTNode]
    else_body: list[ASTNode]


@dataclass
class WhileStmt(ASTNode):
    cond: ASTNode
    body: list[ASTNode]


@dataclass
class ForStmt(ASTNode):
    init: ASTNode | None
    cond: ASTNode | None
    step: ASTNode | None
    body: list[ASTNode]


@dataclass
class PrintStmt(ASTNode):
    expr: ASTNode


@dataclass
class TernaryOp(ASTNode):
    cond: ASTNode
    true_expr: ASTNode
    false_expr: ASTNode


@dataclass
class BinaryOp(ASTNode):
    op: str
    left: ASTNode
    right: ASTNode


@dataclass
class NumberLit(ASTNode):
    value: int


@dataclass
class Var(ASTNode):
    name: str


@dataclass
class ArrayAccess(ASTNode):
    name: str
    index: ASTNode


@dataclass
class FuncCall(ASTNode):
    name: str
    args: list[ASTNode]
