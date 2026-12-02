"""交叉算式谜题生成器（数学思维小游戏）。

结构仿照纸质练习册：13×13 网格上横、纵各若干条算式交叉，
相邻算式共享数字格。每道算式形如 a + b = c（或 a - b = c），
所有数字都落在 1~top 之间（默认 50 以内加减法）。

生成流程：先随机确定每道算式的运算符，并让多数交叉格统一归入
小值区或大值区（加减法天然是“两个小数→一个大数”），再用带回溯的
链式搜索为所有数字格赋值（保证每条算式都成立），挖空后补足提示，
保证所有空格都能由已知数字逐步推导，得到有且仅有一个解的谜题。
"""
import random

SIZE = 13  # 网格边长

# 18 道算式的锚点（方向, 行, 列），即每道算式第一个数字所在格。
# 与纸质练习册版式一致：横向算式在第 0/4/8/12 行，纵向算式在第 0/4/8/12 列。
ANCHORS = (
    ("h", 0, 0), ("h", 0, 8),
    ("h", 4, 0), ("h", 4, 4), ("h", 4, 8),
    ("h", 8, 4), ("h", 8, 8),
    ("h", 12, 0), ("h", 12, 4),
    ("v", 0, 0), ("v", 4, 0),
    ("v", 0, 4), ("v", 8, 4),
    ("v", 0, 8), ("v", 4, 8), ("v", 8, 8),
    ("v", 4, 12), ("v", 8, 12),
)


def _number_cells(direction, row, col):
    """一道算式三个数字格的坐标，依次为 a、b、c。"""
    if direction == "h":
        return (row, col), (row, col + 2), (row, col + 4)
    return (row, col), (row + 2, col), (row + 4, col)


# 每个数字格出现在哪些算式中，记录 (算式下标, 角色)。
_ROLES = {}
for _index, (_direction, _row, _col) in enumerate(ANCHORS):
    for _role, _cell in zip(("a", "b", "c"), _number_cells(_direction, _row, _col)):
        _ROLES.setdefault(_cell, []).append((_index, _role))
_SHARED_CELLS = tuple(cell for cell, roles in _ROLES.items() if len(roles) > 1)


def _build_ops(rng, max_free=9):
    """随机生成运算符，使多数交叉格统一落在小值区或大值区。

    记 x=1 表示“+”。角色 a 在大值区的要求是 not x，角色 c 是 x，
    角色 b 永远在小值区，因此每个交叉格都给出一个关于运算符的奇偶
    约束。用带奇偶的并查集求出一组一致赋值，再随机放开一部分交叉格，
    保留运算符组合的多样性。
    """
    const = len(ANCHORS)
    parent = list(range(const + 1))
    parity = [0] * (const + 1)  # 与父节点之间“取值是否相反”

    def find(node):
        if parent[node] != node:
            root, diff = find(parent[node])
            parity[node] ^= diff
            parent[node] = root
        return parent[node], parity[node]

    def union(a, b, diff):
        root_a, pa = find(a)
        root_b, pb = find(b)
        if root_a == root_b:
            return
        parent[root_a] = root_b
        parity[root_a] = pa ^ pb ^ diff

    free = set(rng.sample(_SHARED_CELLS, rng.randint(0, max_free)))
    for cell, roles in _ROLES.items():
        if cell in free or len(roles) < 2:
            continue
        # 角色的大值表达式为 x XOR e：a 的 e=1，c 的 e=0。
        expressions = [(index, 1 if role == "a" else 0) for index, role in roles if role != "b"]
        if len(expressions) < len(roles):
            # 有 b 角色时，其它角色必须落在小值区：x XOR e = 0。
            for index, e in expressions:
                union(index, const, e)
        elif expressions:
            index, e = expressions[0]
            for other_index, other_e in expressions[1:]:
                union(index, other_index, e ^ other_e)

    values, root_values = {}, {}
    const_root, _ = find(const)
    for index in range(len(ANCHORS)):
        root, diff = find(index)
        if root not in root_values:
            root_values[root] = 0 if root == const_root else rng.randint(0, 1)
        values[index] = root_values[root] ^ diff
    return ["+" if values[index] else "-" for index in range(len(ANCHORS))]


def _classes(ops):
    """每个格子应落在的小/大值区；交叉格归属冲突时返回 None。"""
    classes = {}
    for cell, roles in _ROLES.items():
        highs = set()
        for index, role in roles:
            plus = ops[index] == "+"
            if role == "b":
                highs.add(False)
            elif role == "a":
                highs.add(not plus)
            else:
                highs.add(plus)
        classes[cell] = highs.pop() if len(highs) == 1 else None
    return classes


def _options(op, fixed, top):
    """枚举一道算式在已知数字约束下的全部可行解 (a, b, c)。"""
    a, b, c = fixed.get("a"), fixed.get("b"), fixed.get("c")
    result = []
    if a is not None and b is not None:
        value = a + b if op == "+" else a - b
        if c is None:
            if 1 <= value <= top:
                result.append((a, b, value))
        elif value == c:
            result.append((a, b, c))
    elif a is not None and c is not None:
        other = c - a if op == "+" else a - c
        if 1 <= other <= top:
            result.append((a, other, c))
    elif b is not None and c is not None:
        other = c - b if op == "+" else b + c
        if 1 <= other <= top:
            result.append((other, b, c))
    elif a is not None:
        for other in range(1, top + 1):
            value = a + other if op == "+" else a - other
            if 1 <= value <= top:
                result.append((a, other, value))
    elif b is not None:
        for other in range(1, top + 1):
            value = other + b if op == "+" else other - b
            if 1 <= value <= top:
                result.append((other, b, value))
    elif c is not None:
        for other in range(1, top + 1):
            rest = c - other if op == "+" else other - c
            if 1 <= rest <= top:
                result.append((other, rest, c))
    else:
        for x in range(1, top + 1):
            for y in range(1, top + 1):
                value = x + y if op == "+" else x - y
                if 1 <= value <= top:
                    result.append((x, y, value))
    return result


def _order(anchors, rng):
    """把算式排成一条链：尽量让每道算式与前面已确定的共享数字格。"""
    equations = [{"index": i, "cells": _number_cells(d, r, c)} for i, (d, r, c) in enumerate(anchors)]
    placed, order, pending = set(), [], equations[:]
    while pending:
        pending.sort(key=lambda item: (-len(set(item["cells"]) & placed), rng.random()))
        chosen = pending.pop(0)
        order.append(chosen)
        placed.update(chosen["cells"])
    return order


def _solve(order, ops, top, rng, classes=None, low_max=None, max_steps=100_000):
    """链式回溯求解：给所有数字格赋值，使每道算式都成立。"""
    values, steps = {}, 0

    def assign(position):
        nonlocal steps
        if position == len(order):
            return True
        equation = order[position]
        a_cell, b_cell, c_cell = equation["cells"]
        fixed, fixed_cells = {}, set()
        for name, cell in (("a", a_cell), ("b", b_cell), ("c", c_cell)):
            if cell in values:
                fixed[name] = values[cell]
                fixed_cells.add(cell)
        options = _options(ops[equation["index"]], fixed, top)
        if classes is not None:
            options = [
                option
                for option in options
                if all(
                    classes[cell] is None
                    or (low_max < value <= top if classes[cell] else value <= low_max)
                    for role, cell, value in zip(
                        ("a", "b", "c"), (a_cell, b_cell, c_cell), option
                    )
                    if role not in fixed
                )
            ]
        rng.shuffle(options)
        for a, b, c in options:
            values[a_cell], values[b_cell], values[c_cell] = a, b, c
            steps += 1
            if steps > max_steps:
                return False
            if assign(position + 1):
                return True
            for cell in (a_cell, b_cell, c_cell):
                if cell not in fixed_cells:
                    del values[cell]
        return False

    return values if assign(0) else None


def build_puzzle(top=50):
    """生成一题完整谜题，返回可直接交给前端的字典。"""
    if top not in (50, 100):
        top = 50
    rng = random.Random()
    order = _order(ANCHORS, rng)
    # 每道算式天然“两个小数、一个大数”，小值区占 4/5 时整体均值最接近均匀。
    low_max = top * 4 // 5
    ops = values = None
    for _ in range(80):
        ops = _build_ops(rng)
        values = _solve(order, ops, top, rng, _classes(ops), low_max, max_steps=20_000)
        if values is not None:
            break
    if values is None:
        # 范围约束下极端失败时回退到无约束逻辑，保证一定能出题。
        for _ in range(80):
            ops = [rng.choice("+-") for _ in ANCHORS]
            values = _solve(order, ops, top, rng)
            if values is not None:
                break
        else:
            raise RuntimeError("无法生成有效谜题")

    # 挖空：先保证每道算式至少露出一个数字，再随机多露出一些
    revealed = set()
    equation_cells = [_number_cells(d, r, c) for d, r, c in ANCHORS]
    for cells in rng.sample(equation_cells, len(equation_cells)):
        if not set(cells) & revealed:
            revealed.add(rng.choice(cells))
    for cell in values:
        if cell not in revealed and rng.random() < 0.2:
            revealed.add(cell)

    # 两个已知数唯一确定第三个数；推导停滞时补一个提示，直到全部可解。
    # 已有完整合法答案保证存在解，这条推导链保证不存在其他解。
    known = revealed.copy()
    while len(known) < len(values):
        before = len(known)
        for cells in equation_cells:
            missing = set(cells) - known
            if len(missing) == 1:
                known.update(missing)
        if len(known) == before:
            cell = rng.choice(sorted(set(values) - known))
            revealed.add(cell)
            known.add(cell)

    numbers, marks, equations = [], [], []
    for index, (direction, row, col) in enumerate(ANCHORS):
        a, b, c = _number_cells(direction, row, col)
        op_row, op_col = (row, col + 1) if direction == "h" else (row + 1, col)
        eq_row, eq_col = (row, col + 3) if direction == "h" else (row + 3, col)
        marks.append({"r": op_row, "c": op_col, "text": ops[index]})
        marks.append({"r": eq_row, "c": eq_col, "text": "="})
        equations.append({"op": ops[index], "cells": [list(cell) for cell in (a, b, c)]})
    for (row, col), answer in sorted(values.items()):
        given = (row, col) in revealed
        numbers.append({"r": row, "c": col, "answer": answer, "given": given, "value": answer if given else None})
    return {"size": SIZE, "top": top, "count": len(ANCHORS), "numbers": numbers, "marks": marks, "equations": equations}
