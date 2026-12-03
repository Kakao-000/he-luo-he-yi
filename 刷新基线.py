# -*- coding: utf-8 -*-
"""刷新 / 校验完整性基线。

信任链：主程序 ──哈希+AST──▶ 医疗仓 ──哈希+AST──▶ 健康检查。
两侧各内嵌对方文件的一个 SHA-256，互为锚点。改过任一文件后必须重算，
否则另一侧会判「哈希不符」并拒绝执行。

用法：
  python3 刷新基线.py               # 重算并写入两个互校哈希
  python3 刷新基线.py --check       # 只校验，不一致返回 1（CI 用）
  python3 刷新基线.py --manifest    # 重写仓库根的 MANIFEST.sha256
  python3 刷新基线.py --check-manifest  # 校验清单是否与文件一致（CI 用）

规范化规则（两侧程序与脚本必须一致）：
  算某个文件的哈希时，先把该文件自身的基线常量值清空，再算。
  否则「改 A 的哈希 → A 内容变 → B 里记的 A 哈希又失效」，永远追不上。
"""
import hashlib
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(BASE, "幻方生成动画.py")
MEDICAL = os.path.join(BASE, "医疗仓.py")
MANIFEST = os.path.join(BASE, "MANIFEST.sha256")

# 被清空的常量名：算主程序哈希时清 MEDICAL_SHA256；算医疗仓哈希时清 MAIN_SHA256
MAIN_OWN_CONST = "MEDICAL_SHA256"
MED_OWN_CONST = "MAIN_SHA256"


def sha256_redacted(path, own_const):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    src = re.sub(r'^(' + own_const + r'\s*=\s*)"[0-9a-f]*"', r'\1""',
                 src, flags=re.M)
    return hashlib.sha256(src.encode("utf-8")).hexdigest()


def read_const(path, name):
    with open(path, "r", encoding="utf-8") as f:
        m = re.search(r'^' + name + r'\s*=\s*"([0-9a-f]*)"', f.read(), flags=re.M)
    return m.group(1) if m else None


def write_const(path, name, value):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    src = re.sub(r'^(' + name + r'\s*=\s*")[0-9a-f]*(")',
                 r'\g<1>' + value + r'\2', src, flags=re.M)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)


def py_files():
    out = []
    for name in sorted(os.listdir(BASE)):
        if name.endswith(".py") and os.path.isfile(os.path.join(BASE, name)):
            out.append(name)
    scripts = os.path.join(BASE, "scripts")
    if os.path.isdir(scripts):
        for name in sorted(os.listdir(scripts)):
            if name.endswith(".py"):
                out.append("scripts/" + name)
    return out


def build_manifest():
    lines = []
    for rel in py_files():
        with open(os.path.join(BASE, rel), "rb") as f:
            lines.append(f"{hashlib.sha256(f.read()).hexdigest()}  {rel}")
    return "\n".join(lines) + "\n"


def cmd_refresh():
    main_hash = sha256_redacted(MAIN, MAIN_OWN_CONST)      # 主程序自身哈希（清 MEDICAL_SHA256）
    med_hash = sha256_redacted(MEDICAL, MED_OWN_CONST)     # 医疗仓自身哈希（清 MAIN_SHA256）
    old_med = read_const(MAIN, "MEDICAL_SHA256")
    old_main = read_const(MEDICAL, "MAIN_SHA256")
    write_const(MAIN, "MEDICAL_SHA256", med_hash)          # 主程序记医疗仓的哈希
    write_const(MEDICAL, "MAIN_SHA256", main_hash)         # 医疗仓记主程序的哈希
    print(f"[基线] 医疗仓  ：{old_med} → {med_hash}")
    print(f"[基线] 主程序  ：{old_main} → {main_hash}")
    print("[基线] 已写入。记得随后执行：python3 刷新基线.py --manifest")


def cmd_check():
    problems = []
    med_hash = sha256_redacted(MEDICAL, MED_OWN_CONST)
    main_hash = sha256_redacted(MAIN, MAIN_OWN_CONST)
    if read_const(MAIN, "MEDICAL_SHA256") != med_hash:
        problems.append("主程序内嵌的医疗仓哈希已过期（医疗仓被改过？）")
    if read_const(MEDICAL, "MAIN_SHA256") != main_hash:
        problems.append("医疗仓内嵌的主程序哈希已过期（主程序被改过？）")
    if problems:
        for p in problems:
            print("✗", p)
        print("修复：python3 刷新基线.py && python3 刷新基线.py --manifest")
        return 1
    print("✓ 互校基线一致")
    return 0


def cmd_manifest():
    text = build_manifest()
    with open(MANIFEST, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"[清单] 已写入 {MANIFEST}（{len(py_files())} 个文件）")


def cmd_check_manifest():
    if not os.path.exists(MANIFEST):
        print("✗ 未找到 MANIFEST.sha256，请先运行 python3 刷新基线.py --manifest")
        return 1
    with open(MANIFEST, "r", encoding="utf-8") as f:
        expected = f.read()
    if expected != build_manifest():
        print("✗ MANIFEST.sha256 与仓库文件不一致——有 .py 被改动但未刷新清单")
        print("修复：python3 刷新基线.py --manifest")
        return 1
    print("✓ 清单与仓库文件一致")
    return 0


def main(argv):
    if "--check-manifest" in argv:
        return cmd_check_manifest()
    if "--manifest" in argv:
        cmd_manifest()
        return 0
    if "--check" in argv:
        return cmd_check()
    cmd_refresh()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
