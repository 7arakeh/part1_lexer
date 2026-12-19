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


class CodeGenerator:
    def __init__(self, opt: str = "none"):
        self.opt = opt
        self.data_lines: list[str] = [".data"]
        self.text_lines: list[str] = [".text", ".globl main"]
        self.declared_globals: set[str] = set()
        self.label_counter = 0

    def _new_label(self, prefix: str) -> str:
        self.label_counter += 1
        return f"{prefix}_{self.label_counter}"

    def _emit(self, line: str) -> None:
        self.text_lines.append(line)

    def _push(self, reg: str) -> None:
        self._emit("addi $sp, $sp, -4")
        self._emit(f"sw {reg}, 0($sp)")

    def _pop(self, reg: str) -> None:
        self._emit(f"lw {reg}, 0($sp)")
        self._emit("addi $sp, $sp, 4")

    def _ensure_var(self, name: str) -> None:
        if name not in self.declared_globals:
            self.declared_globals.add(name)
            self.data_lines.append(f"var_{name}: .word 0")

    def _ensure_array(self, name: str, size: int) -> None:
        if name not in self.declared_globals:
            self.declared_globals.add(name)
            self.data_lines.append(f"var_{name}: .space {size * 4}")

    def generate(self, program: Program) -> list[str]:
        for fn in program.functions:
            self._gen_func(fn)

        self._emit("main:")
        for stmt in program.statements:
            self._gen_stmt(stmt)

        self._emit("li $v0, 10")
        self._emit("syscall")

        return self.data_lines + [""] + self.text_lines

    def _gen_func(self, fn: FuncDef) -> None:
        for param in fn.params:
            self._ensure_var(param)

        self._emit(f"func_{fn.name}:")
        self._push("$ra")
        for idx, param in enumerate(fn.params):
            self._emit(f"sw $a{idx}, var_{param}")

        for stmt in fn.body:
            self._gen_stmt(stmt)

        self._emit("li $v0, 0")
        self._pop("$ra")
        self._emit("jr $ra")

    def _gen_stmt(self, stmt: ASTNode) -> None:
        if isinstance(stmt, VarDecl):
            self._ensure_var(stmt.name)
            if stmt.init is not None:
                self._gen_expr(stmt.init)
                self._pop("$t0")
                self._emit(f"sw $t0, var_{stmt.name}")

        elif isinstance(stmt, ArrayDecl):
            self._ensure_array(stmt.name, stmt.size)

        elif isinstance(stmt, Assign):
            if isinstance(stmt.target, Var):
                self._gen_expr(stmt.value)
                self._pop("$t0")
                self._emit(f"sw $t0, var_{stmt.target.name}")
            elif isinstance(stmt.target, ArrayAccess):
                self._gen_expr(stmt.target.index)
                self._gen_expr(stmt.value)
                self._pop("$t1")
                self._pop("$t0")
                self._emit("sll $t0, $t0, 2")
                self._emit(f"la $t2, var_{stmt.target.name}")
                self._emit("add $t2, $t2, $t0")
                self._emit("sw $t1, 0($t2)")

        elif isinstance(stmt, IfStmt):
            else_lbl = self._new_label("else")
            end_lbl = self._new_label("endif")
            self._gen_expr(stmt.cond)
            self._pop("$t0")
            self._emit(f"beq $t0, $zero, {else_lbl}")
            for s in stmt.then_body:
                self._gen_stmt(s)
            self._emit(f"j {end_lbl}")
            self._emit(f"{else_lbl}:")
            for s in stmt.else_body:
                self._gen_stmt(s)
            self._emit(f"{end_lbl}:")

        elif isinstance(stmt, WhileStmt):
            start_lbl = self._new_label("while_start")
            end_lbl = self._new_label("while_end")
            self._emit(f"{start_lbl}:")
            self._gen_expr(stmt.cond)
            self._pop("$t0")
            self._emit(f"beq $t0, $zero, {end_lbl}")
            for s in stmt.body:
                self._gen_stmt(s)
            self._emit(f"j {start_lbl}")
            self._emit(f"{end_lbl}:")

        elif isinstance(stmt, ForStmt):
            start_lbl = self._new_label("for_start")
            end_lbl = self._new_label("for_end")
            if stmt.init:
                self._gen_stmt(stmt.init)
            self._emit(f"{start_lbl}:")
            if stmt.cond:
                self._gen_expr(stmt.cond)
                self._pop("$t0")
                self._emit(f"beq $t0, $zero, {end_lbl}")
            for s in stmt.body:
                self._gen_stmt(s)
            if stmt.step:
                self._gen_stmt(stmt.step)
            self._emit(f"j {start_lbl}")
            self._emit(f"{end_lbl}:")

        elif isinstance(stmt, PrintStmt):
            self._gen_expr(stmt.expr)
            self._pop("$a0")
            self._emit("li $v0, 1")
            self._emit("syscall")
            self._emit("li $a0, 10")
            self._emit("li $v0, 11")
            self._emit("syscall")

        elif isinstance(stmt, ReturnStmt):
            self._gen_expr(stmt.expr)
            self._pop("$v0")
            self._pop("$ra")
            self._emit("jr $ra")

    def _gen_expr(self, expr: ASTNode) -> None:
        if isinstance(expr, NumberLit):
            self._emit(f"li $t0, {expr.value}")
            self._push("$t0")

        elif isinstance(expr, Var):
            self._emit(f"lw $t0, var_{expr.name}")
            self._push("$t0")

        elif isinstance(expr, ArrayAccess):
            self._gen_expr(expr.index)
            self._pop("$t0")
            self._emit("sll $t0, $t0, 2")
            self._emit(f"la $t1, var_{expr.name}")
            self._emit("add $t1, $t1, $t0")
            self._emit("lw $t2, 0($t1)")
            self._push("$t2")

        elif isinstance(expr, BinaryOp):
            self._gen_expr(expr.left)
            self._gen_expr(expr.right)
            self._pop("$t1")
            self._pop("$t0")
            op = expr.op
            if op == "+":
                self._emit("add $t2, $t0, $t1")
            elif op == "-":
                self._emit("sub $t2, $t0, $t1")
            elif op == "*":
                self._emit("mul $t2, $t0, $t1")
            elif op == "<<":
                self._emit("sllv $t2, $t0, $t1")
            elif op == "<":
                self._emit("slt $t2, $t0, $t1")
            elif op == ">":
                self._emit("slt $t2, $t1, $t0")
            elif op == "<=":
                self._emit("slt $t2, $t1, $t0")
                self._emit("xori $t2, $t2, 1")
            elif op == ">=":
                self._emit("slt $t2, $t0, $t1")
                self._emit("xori $t2, $t2, 1")
            elif op == "==":
                self._emit("subu $t2, $t0, $t1")
                self._emit("sltiu $t2, $t2, 1")
            elif op == "!=":
                self._emit("subu $t2, $t0, $t1")
                self._emit("sltu $t2, $zero, $t2")
            self._push("$t2")

        elif isinstance(expr, TernaryOp):
            false_lbl = self._new_label("tern_false")
            end_lbl = self._new_label("tern_end")
            self._gen_expr(expr.cond)
            self._pop("$t0")
            self._emit(f"beq $t0, $zero, {false_lbl}")
            self._gen_expr(expr.true_expr)
            self._emit(f"j {end_lbl}")
            self._emit(f"{false_lbl}:")
            self._gen_expr(expr.false_expr)
            self._emit(f"{end_lbl}:")

        elif isinstance(expr, FuncCall):
            for arg in expr.args:
                self._gen_expr(arg)
            for idx in range(len(expr.args) - 1, -1, -1):
                self._pop(f"$a{idx}")
            self._emit(f"jal func_{expr.name}")
            self._push("$v0")
