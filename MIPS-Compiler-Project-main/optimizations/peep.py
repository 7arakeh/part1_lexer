import re


def _parse_push_pop(lines: list[str], idx: int) -> tuple[str, str, int] | None:
    """
    Matches a push followed immediately by a pop:
      addi $sp, $sp, -4
      sw <reg1>, 0($sp)
      lw <reg2>, 0($sp)
      addi $sp, $sp, 4
    Returns (reg1, reg2, next_index) if matched, else None.
    """
    if idx + 3 >= len(lines):
        return None
    l0 = lines[idx].strip()
    l1 = lines[idx + 1].strip()
    l2 = lines[idx + 2].strip()
    l3 = lines[idx + 3].strip()

    if l0 != "addi $sp, $sp, -4" or l3 != "addi $sp, $sp, 4":
        return None

    m_sw = re.fullmatch(r"sw\s+(\$\w+),\s*0\(\$sp\)", l1)
    m_lw = re.fullmatch(r"lw\s+(\$\w+),\s*0\(\$sp\)", l2)
    if not m_sw or not m_lw:
        return None

    return m_sw.group(1), m_lw.group(1), idx + 4


def optimize_mips(asm_lines: list[str]) -> tuple[list[str], dict[str, int]]:
    metrics = {
        "redundant_push_pops_eliminated": 0,
        "redundant_jumps_eliminated": 0,
        "zero_ops_eliminated": 0,
    }

    # Pass 1: Eliminate push/pop pairs and redundant jumps
    pass1: list[str] = []
    i = 0
    while i < len(asm_lines):
        push_pop = _parse_push_pop(asm_lines, i)
        if push_pop is not None:
            reg_src, reg_dst, next_i = push_pop
            metrics["redundant_push_pops_eliminated"] += 1
            if reg_src != reg_dst:
                pass1.append(f"move {reg_dst}, {reg_src}")
            i = next_i
            continue

        # Redundant jump to immediately following label: `j L1` followed by `L1:`
        cur = asm_lines[i].strip()
        m_jump = re.fullmatch(r"j\s+(\w+)", cur)
        if m_jump and i + 1 < len(asm_lines):
            target_label = m_jump.group(1)
            next_line = asm_lines[i + 1].strip()
            if next_line == f"{target_label}:":
                metrics["redundant_jumps_eliminated"] += 1
                i += 1
                continue

        pass1.append(asm_lines[i])
        i += 1

    # Pass 2: Eliminate no-op zero additions/shifts (e.g., `addi $x, $y, 0` or `sll $x, $y, 0`)
    pass2: list[str] = []
    for line in pass1:
        stripped = line.strip()

        m_addi_zero = re.fullmatch(r"addi\s+(\$\w+),\s*(\$\w+),\s*0", stripped)
        if m_addi_zero:
            dst, src = m_addi_zero.group(1), m_addi_zero.group(2)
            metrics["zero_ops_eliminated"] += 1
            if dst != src:
                pass2.append(f"move {dst}, {src}")
            continue

        m_sll_zero = re.fullmatch(r"sll\s+(\$\w+),\s*(\$\w+),\s*0", stripped)
        if m_sll_zero:
            dst, src = m_sll_zero.group(1), m_sll_zero.group(2)
            metrics["zero_ops_eliminated"] += 1
            if dst != src:
                pass2.append(f"move {dst}, {src}")
            continue

        pass2.append(line)

    return pass2, metrics
