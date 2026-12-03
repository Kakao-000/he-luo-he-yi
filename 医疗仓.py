# -*- coding: utf-8 -*-
"""
医疗仓 —— 主控（静默诊断 + 出本地报告）

平时保持静默：不随程序启动。主程序每次自检（C 键）后都会联动它——
健康也上报归档，异常则按异常级诊断；也可手动运行。

一次诊断做四件事：
  1. 静态规范扫描：复用 健康检查.py 的规则引擎，扫全部 .py 源码
  2. 复跑运行时自检：子进程跑 SMOKE=1，抓「站位 / 幻和 / 闭环」这类数据问题
  3. 合并成诊断报告（markdown），只写本地，不上传任何地方
  4. 归档：每次诊断在 `医疗仓归档/年/月/` 留一份带时间戳的报告，永不覆盖，
     并重建 `医疗仓归档/时间树.md`——按年/月/日锚定，供综合会诊对比

信任链（重要）：
  主程序 ──哈希+AST──▶ 医疗仓 ──哈希+AST──▶ 健康检查
  本文件内嵌主程序的 SHA-256，主程序内嵌本文件的 SHA-256，互为锚点；
  再加仓库根的 MANIFEST.sha256（CI 校验）。但代码里的锚都能被同一只手改掉，
  能防的是「分发环节被改」与「悄悄改一处」，防不了本地全量替换。
  真正的根在 Release 公布的哈希与你的核对动作。

用法：
  python3 医疗仓.py             # 诊断并出报告
  python3 医疗仓.py --auto      # 被自检唤醒时用（不弹交互）

说明：医疗仓「只读」——只扫描、只出报告，绝不改写任何源码。
本仓库公开分发，任何人 clone 后运行也只在自己机器上生成报告，
不会向飞书或任何外部服务发送数据。
"""
import hashlib
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_PATH = os.path.join(BASE, "医疗仓_报告.md")

# 归档区：每次诊断留一份不可覆盖的历史，按年月落盘，并维护一棵时间树索引。
# 只写本地，不上传任何外部服务；目录已在 .gitignore 中排除。
ARCHIVE_DIR = os.path.join(BASE, "医疗仓归档")
INDEX_PATH = os.path.join(ARCHIVE_DIR, "索引.jsonl")
TREE_PATH = os.path.join(ARCHIVE_DIR, "时间树.md")

# 规则引擎完整性基线：健康检查.py 的 SHA-256。
# 若合法更新了健康检查.py，用下面命令刷新此常量（基线写死在本脚本里，
# 独立于被校验的文件——被校验文件和基线不放在一处，调包须连改两处）：
#   python3 -c "import hashlib;print(hashlib.sha256(open('健康检查.py','rb').read()).hexdigest())"
ENGINE_FILE = os.path.join(BASE, "健康检查.py")
ENGINE_SHA256 = "dce9a186e7e6e1904fdd61593a4eb0c31c9b775b11a3499f21ab9e2c7233823b"

# 主程序 幻方生成动画.py 的 SHA-256 基线：信任链的反向锚点。
# 主程序校验本文件，本文件校验主程序，两条锚互为制约——只改一个就会在另一侧露馅。
# 计算时先清空被算文件里的哈希常量，避免改基线反过来改变自己的哈希。
# 合法修改主程序后运行 `python3 刷新基线.py` 重算，不要手改。
MAIN_FILE = os.path.join(BASE, "幻方生成动画.py")
MAIN_SHA256 = "af6bbe26ee826781cc1ac5a980300e13b2a7361e2385b31fa3dd02a279e842a2"


def _sha256_redacted(path, own_const):
    """算文件哈希，但先把该文件自身的基线常量值清空（与主程序同一规则）。"""
    import re
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    src = re.sub(r'^(' + own_const + r'\s*=\s*)"[0-9a-f]*"', r'\1""',
                 src, flags=re.M)
    return hashlib.sha256(src.encode("utf-8")).hexdigest()


def verify_main_integrity():
    """核对主程序是否与内置基线一致。返回 (是否一致, 说明)。

    不一致不代表一定是恶意——也可能是合法更新后忘了刷新基线。
    但报告必须如实写出来：诊断结论依赖主程序的自检，本体可疑时不能假装健康。
    """
    if not os.path.exists(MAIN_FILE):
        return False, "未找到主程序 幻方生成动画.py"
    try:
        digest = _sha256_redacted(MAIN_FILE, "MEDICAL_SHA256")
    except Exception as e:
        return False, f"主程序哈希无法计算（{type(e).__name__}）"
    if digest != MAIN_SHA256:
        return False, ("主程序哈希与基线不符（可能被替换或已合法更新，"
                       "请核对后运行 python3 刷新基线.py）")
    return True, "主程序完整性校验通过（哈希与基线一致）"

# 规则引擎静态安检：引擎会被普通 import（无沙箱），逃逸类模式必须先拦。
# open 不在禁止之列——扫描器读源码是本职。
_ENGINE_FORBIDDEN_CALLS = {"compile", "eval", "exec", "__import__",
                           "globals", "vars", "locals"}


def _engine_ast_check(src):
    """引擎静态安检。返回 None 或 (行号, 原因)。

    __name__ 放行：type(e).__name__ 取异常名是常规写法，结果是字符串，
    不构成逃逸跳板；其余双下划线属性一律拦。
    """
    import ast as _ast
    try:
        tree = _ast.parse(src)
    except SyntaxError as e:
        return (e.lineno or 0, f"语法错误：{e.msg}")
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Attribute):
            a = node.attr
            if a.startswith("__") and a.endswith("__") and a != "__name__":
                return (getattr(node, "lineno", 0), f"禁止访问双下划线属性 {a!r}")
        if isinstance(node, _ast.Subscript):
            sl = node.slice
            if (isinstance(sl, _ast.Constant) and isinstance(sl.value, str)
                    and sl.value.startswith("__") and sl.value.endswith("__")):
                return (getattr(node, "lineno", 0),
                        f"禁止以下标访问双下划线键 {sl.value!r}")
        if isinstance(node, _ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, _ast.Name) else (
                fn.attr if isinstance(fn, _ast.Attribute) else None)
            if name in _ENGINE_FORBIDDEN_CALLS:
                return (getattr(node, "lineno", 0), f"禁止调用 {name!r}")
    return None


def verify_engine_integrity():
    """校验规则引擎完整性：AST 安检 + 文件哈希。

    返回 (引擎模块或 None, 完整性说明)。哈希不符或安检不过时，
    报告会声明「规则引擎完整性无法确认」——让医生说谎是最高级的攻击，
    宁可出一份带声明的报告，也不默默采信一个可疑的引擎。
    """
    if not os.path.exists(ENGINE_FILE):
        return None, "未找到规则引擎 健康检查.py，本次诊断缺少静态扫描"
    try:
        with open(ENGINE_FILE, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
    except Exception as e:
        return None, f"规则引擎完整性无法确认（读取失败：{type(e).__name__}）"
    if digest != ENGINE_SHA256:
        return None, ("规则引擎完整性无法确认（文件哈希与基线不符，"
                      "可能被调包或已合法更新——请核对后刷新基线）")
    try:
        with open(ENGINE_FILE, "r", encoding="utf-8") as f:
            ast_err = _engine_ast_check(f.read())
    except Exception as e:
        return None, f"规则引擎完整性无法确认（安检失败：{type(e).__name__}）"
    if ast_err:
        _lineno, _reason = ast_err
        return None, (f"规则引擎未通过静态安检（第 {_lineno} 行：{_reason}），"
                      "本次诊断拒绝采信该引擎")
    sys.path.insert(0, BASE)
    import 健康检查 as engine  # noqa: N813 —— 中文模块名
    return engine, "规则引擎完整性校验通过（哈希一致，静态安检无逃逸模式）"


# ---------------- 1. 静态规范扫描（复用规则引擎） ----------------

def static_scan(engine):
    if engine is None:
        return None, None
    findings = engine.scan_dir(BASE)
    rules = engine.RULES
    return findings, rules


# ---------------- 2. 复跑运行时自检 ----------------

def runtime_selfcheck():
    """子进程跑主程序自检，返回 (是否通过, 失败项列表, 说明)。

    这一步补上「静态规则扫不到数据错」的缝：站位、幻和、闭环这些是运行时
    算出来的，只有真跑一遍才知道对不对。
    """
    main_py = os.path.join(BASE, "幻方生成动画.py")
    if not os.path.exists(main_py):
        return None, [], "未找到主程序 幻方生成动画.py"
    env = dict(os.environ)
    env["SMOKE"] = "1"
    env["SDL_VIDEODRIVER"] = "dummy"
    env["SDL_AUDIODRIVER"] = "dummy"
    try:
        p = subprocess.run([sys.executable, main_py], cwd=BASE, env=env,
                           capture_output=True, text=True, timeout=180)
    except Exception as e:
        return None, [], f"自检子进程启动失败：{type(e).__name__}: {e}"
    out = (p.stdout or "") + "\n" + (p.stderr or "")
    if "SELFCHECK: ALL PASS" in out:
        return True, [], "运行时自检全部通过"
    fails = [ln.strip()[len("FAIL:"):].strip()
             for ln in out.splitlines() if ln.strip().startswith("FAIL:")]
    if "SELFCHECK: FAIL" in out:
        return False, fails, f"运行时自检存在 {len(fails)} 项不符"
    if "ModuleNotFoundError" in out:
        return None, [], "运行时自检无法执行（缺 pygame 等依赖），仅做静态扫描"
    return None, [], "运行时自检输出无法识别"


# ---------------- 3. 生成报告 ----------------

SEV_LABEL = {"ERROR": "错误", "WARN": "警告", "INFO": "提示"}


def build_report(findings, rules, rt_ok, rt_fails, rt_note, engine_note,
                 main_ok=True, main_note="未校验"):
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    errs = [f for f in (findings or []) if f["severity"] == "ERROR"]
    warns = [f for f in (findings or []) if f["severity"] == "WARN"]
    infos = [f for f in (findings or []) if f["severity"] == "INFO"]

    lines = []
    lines.append("# 医疗仓 · 诊断报告")
    lines.append("")
    lines.append(f"- 生成时间：{now}")
    lines.append(f"- 扫描目录：`{BASE}`")
    if findings is None:
        lines.append(f"- 规则数：不可用（{engine_note}）　静态问题：未执行")
    else:
        lines.append(f"- 规则数：{len(rules)}　静态问题：{len(findings)} 条"
                     f"（错误 {len(errs)} / 警告 {len(warns)} / 提示 {len(infos)}）")
    lines.append(f"- 规则引擎完整性：{engine_note}")
    lines.append(f"- 主程序完整性：{main_note}")
    lines.append("")

    # 结论：与归档标记用同一套词，避免「基本健康」和「警告」两种说法打架
    healthy = (findings is not None) and (not errs) and (rt_ok is not False)
    lines.append("## 一、结论")
    lines.append("")
    if not main_ok:
        lines.append(f"**本体异常**：{main_note}。诊断所依赖的自检结果可能不可信，"
                     "本次结论不作为健康判据。")
    elif findings is None:
        lines.append(f"**引擎异常**：{engine_note}。"
                     "本报告不含静态扫描结果，请先核实规则引擎再重新诊断。")
    elif healthy and rt_ok is not True:
        lines.append("**未验证**：静态扫描无错误级问题，但运行时自检未执行"
                     "（多为缺少 pygame 等依赖），不能视为全绿。")
    elif healthy and not warns:
        lines.append("**健康**：静态规范无错误无警告，运行时自检通过。")
    elif healthy:
        lines.append("**警告**：无错误级问题，运行时自检通过；存在若干风格警告，可择机处理。")
    else:
        lines.append("**错误**：存在错误级问题或运行时自检不符，详见下方。")
    lines.append("")

    # 运行时自检
    lines.append("## 二、运行时自检（站位 / 幻和 / 闭环）")
    lines.append("")
    lines.append(f"- 状态：{rt_note}")
    if rt_fails:
        lines.append("")
        lines.append("不符项：")
        for t in rt_fails:
            lines.append(f"- {t}")
    lines.append("")

    # 静态扫描
    lines.append("## 三、代码规范扫描")
    lines.append("")
    if findings is None:
        lines.append(f"未执行——{engine_note}")
    elif not findings:
        lines.append("全部通过，未发现问题。")
    else:
        lines.append("| 级别 | 位置 | 规则 | 说明 |")
        lines.append("|---|---|---|---|")
        order = {"ERROR": 0, "WARN": 1, "INFO": 2}
        for f in sorted(findings, key=lambda x: (order[x["severity"]], x["file"], x["line"])):
            lines.append(f"| {SEV_LABEL[f['severity']]} | {f['file']}:{f['line']} "
                         f"| {f['rule']} | {f['detail']} |")
    lines.append("")

    # 建议
    lines.append("## 四、建议")
    lines.append("")
    if findings is None:
        lines.append(f"1. 规则引擎完整性无法确认——{engine_note}。"
                     "核实引擎后重新诊断；若引擎被调包，这是最高级的安全事件。")
    if rt_fails:
        lines.append("2. 运行时自检不符——优先核对 `_derive()` 推导出的站位表、幻和与闭环，"
                     "问题在「数据算错」，不是代码风格。")
    if errs:
        lines.append("3. 错误级规范问题——多为沙箱逃逸路径或危险内建调用，建议尽快修。")
    if warns:
        lines.append("4. 警告级问题——属于代码异味，不影响运行，可择机整理。")
    if findings is not None and healthy and not warns and rt_ok is True:
        lines.append("无需处理。")
    elif findings is not None and healthy and rt_ok is not True:
        lines.append("5. 运行时未验证——装好依赖后复跑"
                     "（`pip install -r requirements.txt`），才能确认站位与幻和无误。")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*本报告由医疗仓自动生成；医疗仓只读，不会修改任何源码。*")

    return "\n".join(lines)


# ---------------- 4. 归档与时间树 ----------------

STATUS_ORDER = ["本体异常", "引擎异常", "错误", "警告", "未验证", "健康"]


def _status_of(findings, rt_ok, main_ok=True):
    """把一次诊断归一成六种结论之一，用于归档标记。

    运行时自检没跑成（缺依赖等）记为「未验证」，不冒充「健康」——
    没测过就说没测过，是这份工具的可信前提。
    主程序哈希对不上时记「本体异常」：诊断依赖本体自检，本体可疑则结论不作数。
    """
    if not main_ok:
        return "本体异常"
    if findings is None:
        return "引擎异常"
    if rt_ok is False or any(f["severity"] == "ERROR" for f in findings):
        return "错误"
    if any(f["severity"] == "WARN" for f in findings):
        return "警告"
    if rt_ok is not True:
        return "未验证"
    return "健康"


def _index_prev_hash():
    """取索引最后一条的摘要，作为新记录的 prev；空索引则以 GENESIS 起链。"""
    if not os.path.exists(INDEX_PATH):
        return "GENESIS"
    last = ""
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                last = line.rstrip("\n")
    if not last:
        return "GENESIS"
    return hashlib.sha256(last.encode("utf-8")).hexdigest()


def archive_report(report, findings, rules, rt_ok, rt_fails, engine_note,
                   main_ok=True, main_note="未校验"):
    """把本次报告写进归档区（永不覆盖），并追加一行带前序摘要的索引。"""
    now = time.localtime()
    sub = os.path.join(ARCHIVE_DIR, time.strftime("%Y", now), time.strftime("%m", now))
    os.makedirs(sub, exist_ok=True)

    stamp = time.strftime("%Y-%m-%d_%H%M%S", now)
    status = _status_of(findings, rt_ok, main_ok)
    name = f"{stamp}_{status}.md"
    path = os.path.join(sub, name)
    seq = 2
    while os.path.exists(path):          # 同一秒重复运行不覆盖
        name = f"{stamp}_{status}_{seq}.md"
        path = os.path.join(sub, name)
        seq += 1

    with open(path, "w", encoding="utf-8") as f:
        f.write(report)

    errs = 0 if findings is None else sum(1 for f in findings if f["severity"] == "ERROR")
    warns = 0 if findings is None else sum(1 for f in findings if f["severity"] == "WARN")
    meta = {
        "time": stamp,
        "status": status,
        "rules": len(rules) if rules else 0,
        "findings": None if findings is None else len(findings),
        "errors": errs,
        "warns": warns,
        "rt_ok": rt_ok,
        "rt_fails": len(rt_fails or []),
        "engine": engine_note,
        "main_ok": main_ok,
        "main": main_note,
        "file": os.path.relpath(path, ARCHIVE_DIR).replace(os.sep, "/"),
        "prev": _index_prev_hash(),
    }
    with open(INDEX_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(meta, ensure_ascii=False) + "\n")
    return path, meta


def verify_index_chain():
    """校验索引哈希链。返回 (是否完整, 断链位置说明)。

    早期索引没有 prev 字段（本功能上线前写下的旧记录），遇到时不算断链，
    而是从该条起重新建立链——历史无法补摘要，但此后的每一条都可校验。
    """
    if not os.path.exists(INDEX_PATH):
        return True, ""
    prev_digest = "GENESIS"
    legacy_from = None
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                return False, f"第 {i} 行不是合法 JSON，链在此中断"
            if "prev" not in m:
                legacy_from = legacy_from or i
                prev_digest = hashlib.sha256(line.rstrip("\n").encode("utf-8")).hexdigest()
                continue
            if m.get("prev") != prev_digest:
                return False, (f"第 {i} 行的前序摘要与上一条不符，链在此中断"
                               "（历史被插入、删除或改写）")
            prev_digest = hashlib.sha256(line.rstrip("\n").encode("utf-8")).hexdigest()
    if legacy_from:
        return True, f"早期记录（第 {legacy_from} 行起）无前序摘要，链自之后建立"
    return True, ""


def rebuild_tree():
    """按年 / 月 / 日重排时间树。索引是唯一数据源，树每次整棵重建。"""
    entries, seen = [], set()
    if os.path.exists(INDEX_PATH):
        with open(INDEX_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    m = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if m.get("file") in seen:     # 同一条记录只上一次树
                    continue
                seen.add(m.get("file"))
                entries.append(m)
    if not entries:
        return None

    counts = {s: 0 for s in STATUS_ORDER}
    for m in entries:
        counts[m["status"]] = counts.get(m["status"], 0) + 1

    chain_ok, chain_note = verify_index_chain()
    lines = ["# 医疗仓 · 时间树", "",
             f"- 累计诊断：{len(entries)} 次",
             "- 结论分布：" + "　".join(f"{s} {counts.get(s, 0)} 次" for s in STATUS_ORDER),
             f"- 最新一次：{entries[-1]['time']}（{entries[-1]['status']}）",
             (("- 索引链：完整" + (f"（{chain_note}）" if chain_note else
                                 "（每条带前序摘要，插入/改写/删除都会断链）"))
              if chain_ok else f"- 索引链：**已断**——{chain_note}"),
             "- 说明：每份报告写入后不再改动，任意两个时间点可直接对比，作为综合会诊的判据。",
             ""]

    tree = {}
    for m in entries:
        y, mo, d = m["time"][:4], m["time"][5:7], m["time"][8:10]
        tree.setdefault(y, {}).setdefault(mo, {}).setdefault(d, []).append(m)

    for y in sorted(tree, reverse=True):
        lines += [f"## {y} 年", ""]
        for mo in sorted(tree[y], reverse=True):
            lines += [f"### {y}-{mo}", ""]
            for d in sorted(tree[y][mo], reverse=True):
                lines += [f"**{d}**", "",
                          "| 时间 | 结论 | 静态问题 | 运行时自检 | 报告 |",
                          "|---|---|---|---|---|"]
                for m in sorted(tree[y][mo][d],
                                key=lambda x: (x["time"], x.get("file", "")),
                                reverse=True):
                    rt = {True: "通过", False: f"不符 {m['rt_fails']} 项",
                          None: "未执行"}.get(m["rt_ok"], "未知")
                    stat = "—" if m["findings"] is None else f"{m['findings']} 条"
                    hm = m["time"][11:]
                    clock = f"{hm[:2]}:{hm[2:4]}:{hm[4:6]}"
                    lines.append(f"| {clock} | {m['status']} | {stat} | {rt} "
                                 f"| [查看]({m['file']}) |")
                lines.append("")
    lines += ["---", "",
              "*时间树由医疗仓自动重建；报告只存本地，不上传任何外部服务。*", ""]

    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    with open(TREE_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return TREE_PATH


# ---------------- 主流程 ----------------

def main():
    auto = "--auto" in sys.argv

    if not auto:
        print("[医疗仓] 开始诊断……")

    main_ok, main_note = verify_main_integrity()
    engine, engine_note = verify_engine_integrity()
    findings, rules = static_scan(engine)
    rt_ok, rt_fails, rt_note = runtime_selfcheck()
    report = build_report(findings, rules, rt_ok, rt_fails, rt_note, engine_note,
                          main_ok, main_note)

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    # 归档：无论健康还是异常都留一份，永不覆盖；再重建时间树索引
    try:
        arc_path, _meta = archive_report(report, findings, rules, rt_ok, rt_fails,
                                         engine_note, main_ok, main_note)
        tree_path = rebuild_tree()
    except Exception as e:
        print(f"[医疗仓] 归档失败（{type(e).__name__}: {e}），本次仅有临时报告")
        arc_path, tree_path = None, None

    print(f"[医疗仓] 本地报告：{REPORT_PATH}")
    if arc_path:
        print(f"[医疗仓] 已归档：{arc_path}")
    if tree_path:
        print(f"[医疗仓] 时间树：{tree_path}")
    print(f"[医疗仓] {main_note}")
    print(f"[医疗仓] {engine_note}")
    print("[医疗仓] 报告仅保存在本地，不上传任何外部服务")

    # 退出码：本体/引擎完整性无法确认、有错误级问题或运行时不符 → 1
    has_err = findings is None or any(f["severity"] == "ERROR" for f in findings)
    return 1 if (has_err or rt_ok is False or not main_ok) else 0


if __name__ == "__main__":
    sys.exit(main())
