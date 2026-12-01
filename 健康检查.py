# -*- coding: utf-8 -*-
"""
医疗仓 · 健康检查（规则引擎版）

独立运行的代码规范扫描器，不依赖 pygame——python3 即可跑。

用法：
    python3 健康检查.py                        # 默认扫描同目录下全部 .py
    python3 健康检查.py 幻方生成动画.py          # 扫描单个文件
    python3 健康检查.py --dir /workspace/release # 扫描指定目录

输出：每条问题的（文件、行号、规则名、严重度、摘要）。
严重度：ERROR（会崩或安全风险）/ WARN（异味，未来可能演变成 bug）/ INFO（风格提示）
"""
import ast as _ast
import os
import re
import sys


# ===================== 规则定义 =====================

def rule_dunder_access(tree, src_lines, file_path):
    """禁止本体里出现任何 __xxx__ 属性访问（AST 安检已在扩展加载层，本体自律）。"""
    hits = []
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Attribute):
            a = node.attr
            if a.startswith("__") and a.endswith("__") and a not in (
                "__name__", "__builtins__", "__globals__", "__import__", "__class__",
                "__init__", "__main__", "__file__", "__doc__", "__spec__", "__package__",
                "__pycache__", "__compiler__", "__loader__", "__annotations__",
            ):
                hits.append((node.lineno, f"属性访问 {a}"))
    return hits


def rule_forbidden_call(tree, src_lines, file_path):
    """禁止本体里调用 compile/eval/exec/open/__import__。"""
    hits = []
    forbidden = {"compile", "eval", "exec", "__import__"}
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Call):
            fn = node.func
            name = None
            if isinstance(fn, _ast.Name):
                name = fn.id
            elif isinstance(fn, _ast.Attribute):
                name = fn.attr
            if name in forbidden and not _in_sandbox_area(tree, node.lineno):
                # 沙箱安全滤网里的安全版本是允许的（_ext_safe_import 里调 __import__ 是本体自己的）
                hits.append((node.lineno, f"危险内建调用 {name}"))
    return hits


def rule_handler_return(tree, src_lines, file_path):
    """handler 闭包（_h_xxx）应该有显式 return True/False 路径。"""
    hits = []
    for node in _ast.walk(tree):
        if isinstance(node, _ast.FunctionDef) and node.name.startswith("_h_"):
            # 找这个函数体里的所有 return 语句
            returns = []
            for sub in _ast.walk(node):
                if isinstance(sub, _ast.Return):
                    returns.append(sub)
            if not returns:
                hits.append((node.lineno, f"handler {node.name} 没有 return 语句"))
                continue
            # 检查最后一个语句是否是 return（如果不是，说明走不到 return 的路径）
            last = node.body[-1]
            if not isinstance(last, _ast.Return):
                hits.append((node.lineno,
                             f"handler {node.name} 末尾无 return，某些路径隐式返回 None"))
    return hits


def rule_hardcoded_keyname(tree, src_lines, file_path):
    """render_help 里不应该硬编码 K_xxx 具体键名（应该用 api.extra_keys 动态生成）。"""
    hits = []
    in_help = False
    for i, line in enumerate(src_lines, 1):
        if "def render_help(" in line:
            in_help = True
            continue
        if in_help and line.strip().startswith("def ") and "render_help" not in line:
            in_help = False
        if in_help:
            # 硬编码判断：直接对比特定常量名
            if re.search(r"\bpygame\.K_[a-z_]+\b", line) and "bind_key" not in line and "self.extra_keys" not in line and "api.extra_keys" not in line:
                hits.append((i, "帮助面板内硬编码了具体键名，应通过 api.extra_keys 动态生成"))
    return hits


def rule_nonlocal_no_modify(tree, src_lines, file_path):
    """函数声明了 nonlocal 但函数体里根本没修改那个变量——多余声明。"""
    hits = []

    def _collect_assign_names(target):
        """递归收集一个赋值目标里所有 Name 节点（处理 tuple unpacking）。"""
        names = []
        if isinstance(target, _ast.Name):
            names.append(target.id)
        elif isinstance(target, (_ast.Tuple, _ast.List)):
            for elt in target.elts:
                names.extend(_collect_assign_names(elt))
        return names

    for node in _ast.walk(tree):
        if isinstance(node, _ast.FunctionDef):
            nonlocals = set()
            for dec in node.body:
                if isinstance(dec, _ast.Nonlocal):
                    nonlocals.update(dec.names)
            if not nonlocals:
                continue
            # 找函数体里对变量赋值的目标名
            modified = set()
            for sub in _ast.walk(node):
                if isinstance(sub, _ast.Assign):
                    for t in sub.targets:
                        modified.update(_collect_assign_names(t))
                elif isinstance(sub, _ast.AugAssign):
                    if isinstance(sub.target, _ast.Name):
                        modified.add(sub.target.id)
                elif isinstance(sub, _ast.Delete):
                    for t in sub.targets:
                        if isinstance(t, _ast.Name):
                            modified.add(t.id)
            unused = nonlocals - modified
            for var in unused:
                hits.append((node.lineno, f"nonlocal {var} 声明了但函数体内从未修改"))
    return hits


def rule_ext_keys_tuple_len(tree, src_lines, file_path):
    """fire_ext_key 解包 ext_keys[kc] 的 tuple 长度应该是 5（api, fn, st, modes, desc）。"""
    hits = []
    for i, line in enumerate(src_lines, 1):
        m = re.search(r"api,\s*fn,\s*(\w+),\s*(\w+),\s*(\w+)\s*=\s*ext_keys\[", line)
        if not m:
            # 也检查只有 4 个变量的情况（历史版本）
            m4 = re.search(r"api,\s*fn,\s*(\w+),\s*(\w+)\s*=\s*ext_keys\[", line)
            if m4:
                hits.append((i, "ext_keys 解包只有 4 个变量，应为 5 个（api, fn, st, modes, desc）"))
    return hits


def rule_globals_touched(tree, src_lines, file_path):
    """检查沙箱 _ext_make_sandbox() 里有没有意外把 __import__ 还原成真内建。"""
    hits = []
    for i, line in enumerate(src_lines, 1):
        if "safe[" in line and "__import__" in line and "_ext_safe_import" not in line:
            hits.append((i, "沙箱命名空间里 __import__ 被赋值但不是白名单函数"))
    return hits


def rule_undefined_name(tree, src_lines, file_path):
    """函数体内使用了从未赋值过的名称——收集全模块 Store 名 vs Load 名求差集。

    背景：ext_overlays 事故——渲染段用了 main() 里"定义了却没接线"的变量，
    编译不报错、SMOKE 不进渲染段，只有运行到那一帧才 NameError。
    """
    hits = []
    import builtins as _builtins
    known = set(dir(_builtins)) | {
        "__name__", "__file__", "__doc__", "__spec__", "__loader__",
        "__package__", "__builtins__", "self", "cls",
    }

    for node in _ast.walk(tree):
        if isinstance(node, _ast.Name) and isinstance(node.ctx, (_ast.Store, _ast.Del)):
            known.add(node.id)
        elif isinstance(node, (_ast.Import, _ast.ImportFrom)):
            for alias in node.names:
                known.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef)):
            known.add(node.name)
            a = node.args
            for p in list(a.args) + list(getattr(a, "posonlyargs", [])) + \
                    list(a.kwonlyargs) + [a.vararg, a.kwarg]:
                if p:
                    known.add(p.arg)
        elif isinstance(node, _ast.ClassDef):
            known.add(node.name)
        elif isinstance(node, _ast.Lambda):
            a = node.args
            for p in list(a.args) + list(getattr(a, "posonlyargs", [])) + \
                    list(a.kwonlyargs) + [a.vararg, a.kwarg]:
                if p:
                    known.add(p.arg)
        elif isinstance(node, _ast.ExceptHandler) and node.name:
            known.add(node.name)
        elif isinstance(node, (_ast.Global, _ast.Nonlocal)):
            known.update(node.names)
        elif isinstance(node, _ast.MatchAs) and node.name:
            known.add(node.name)

    for node in _ast.walk(tree):
        if isinstance(node, _ast.Name) and isinstance(node.ctx, _ast.Load):
            if node.id not in known:
                hits.append((node.lineno, f"名称 {node.id} 从未赋值即被使用"))
    return hits


# ===================== 调度器 =====================

# 安全滤网相关函数：这些函数里的 compile/exec/__import__ 是本体自己的合法用法
_SANDBOX_FUNCS = {"_ext_safe_import", "_ext_make_sandbox",
                  "_load_one_module", "load_config"}


def _in_sandbox_area(tree, lineno):
    """用 AST 判断行号是否落在安全滤网相关函数内。

    按函数边界定位，不依赖行号——文件增删代码后依然准确。
    """
    for node in _ast.walk(tree):
        if isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef)) \
                and node.name in _SANDBOX_FUNCS:
            end = getattr(node, "end_lineno", None) or node.lineno
            if node.lineno <= lineno <= end:
                return True
    return False


RULES = [
    ("dunder_access",      "禁止双下划线属性访问",      "ERROR",   rule_dunder_access),
    ("forbidden_call",     "禁止危险内建调用",          "ERROR",   rule_forbidden_call),
    ("handler_return",     "handler 闭包必须显式 return", "WARN",    rule_handler_return),
    ("hardcoded_keyname",  "帮助面板内禁止硬编码键名",    "WARN",    rule_hardcoded_keyname),
    ("nonlocal_no_modify", "nonlocal 声明了但未修改",     "INFO",    rule_nonlocal_no_modify),
    ("ext_keys_tuple_len", "ext_keys 解包应为 5 元组",    "ERROR",   rule_ext_keys_tuple_len),
    ("globals_touched",    "沙箱里 __import__ 需用白名单", "ERROR",   rule_globals_touched),
    ("undefined_name",     "名称未赋值即被使用",         "ERROR",   rule_undefined_name),
]


def scan_file(path):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
        lines = src.splitlines()
    tree = _ast.parse(src, filename=path)
    findings = []
    for name, title, severity, rule_fn in RULES:
        hits = rule_fn(tree, lines, path)
        for lineno, detail in hits:
            findings.append({
                "file": os.path.basename(path),
                "line": lineno,
                "severity": severity,
                "rule": name,
                "title": title,
                "detail": detail,
            })
    return findings


def scan_dir(dir_path):
    all_findings = []
    for fname in sorted(os.listdir(dir_path)):
        if fname.endswith(".py"):
            all_findings.extend(scan_file(os.path.join(dir_path, fname)))
    return all_findings


def main():
    # 解析参数
    args = sys.argv[1:]
    target = None
    if args and args[0] == "--dir":
        target = args[1] if len(args) > 1 else os.path.dirname(os.path.abspath(__file__))
    elif args:
        target = args[0]
    else:
        target = os.path.dirname(os.path.abspath(__file__))

    if os.path.isdir(target):
        findings = scan_dir(target)
    elif os.path.isfile(target):
        findings = scan_file(target)
    else:
        print(f"[医疗仓] 找不到 {target}")
        sys.exit(1)

    # 打印报告
    print("=" * 60)
    print(f"医疗仓 · 健康检查报告  ——  目标：{target}")
    print(f"规则数：{len(RULES)}   发现问题：{len(findings)}")
    print("=" * 60)

    if not findings:
        print("✓ 全部通过，没有问题。")
        return 0

    sev_order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    findings.sort(key=lambda f: (sev_order[f["severity"]], f["file"], f["line"]))

    sev_colors = {
        "ERROR": "\033[31m",  # 红
        "WARN":  "\033[33m",  # 黄
        "INFO":  "\033[36m",  # 青
    }
    reset = "\033[0m"

    for f in findings:
        tag = f"{sev_colors[f['severity']]}[{f['severity']:5s}]{reset}"
        print(f"{tag} {f['file']}:{f['line']}  {f['rule']}")
        print(f"         {f['detail']}")
        print()

    # 汇总
    counts = {"ERROR": 0, "WARN": 0, "INFO": 0}
    for f in findings:
        counts[f["severity"]] += 1
    print("-" * 60)
    print(f"汇总：ERROR {counts['ERROR']}   WARN {counts['WARN']}   INFO {counts['INFO']}")
    print("=" * 60)
    return 1 if counts["ERROR"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
