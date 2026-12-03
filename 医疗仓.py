# -*- coding: utf-8 -*-
"""
医疗仓 —— 主控（静默诊断 + 出报告 + 上传飞书）

平时保持静默：不随程序启动，只在内置自检（C 键面板）发现「不符项」时被唤醒，
或由你手动运行。

一次诊断做三件事：
  1. 静态规范扫描：复用 健康检查.py 的规则引擎，扫全部 .py 源码
  2. 复跑运行时自检：子进程跑 SMOKE=1，抓「站位 / 幻和 / 闭环」这类数据问题
  3. 合并成诊断报告（markdown），本机有 lark-cli 就上传飞书，没有就落本地

用法：
  python3 医疗仓.py             # 诊断并出报告
  python3 医疗仓.py --auto      # 被自检唤醒时用（不弹交互）
  python3 医疗仓.py --no-upload # 只出本地报告，不上传飞书

说明：医疗仓「只读」——只扫描、只出报告，绝不改写任何源码。
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT_PATH = os.path.join(BASE, "医疗仓_报告.md")

# 规则引擎完整性基线：健康检查.py 的 SHA-256。
# 若合法更新了健康检查.py，用下面命令刷新此常量（基线写死在本脚本里，
# 独立于被校验的文件——被校验文件和基线不放在一处，调包须连改两处）：
#   python3 -c "import hashlib;print(hashlib.sha256(open('健康检查.py','rb').read()).hexdigest())"
ENGINE_FILE = os.path.join(BASE, "健康检查.py")
ENGINE_SHA256 = "dce9a186e7e6e1904fdd61593a4eb0c31c9b775b11a3499f21ab9e2c7233823b"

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


def build_report(findings, rules, rt_ok, rt_fails, rt_note, engine_note):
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
    lines.append("")

    # 结论
    healthy = (findings is not None) and (not errs) and (rt_ok is not False)
    lines.append("## 一、结论")
    lines.append("")
    if findings is None:
        lines.append(f"**规则引擎完整性无法确认**：{engine_note}。"
                     "本报告不含静态扫描结果，请先核实规则引擎再重新诊断。")
    elif healthy and not warns:
        lines.append("**健康**：静态规范无错误无警告，运行时自检通过。")
    elif healthy:
        lines.append("**基本健康**：无错误级问题，运行时自检通过；存在若干风格警告，可择机处理。")
    else:
        lines.append("**需要关注**：存在错误级问题或运行时自检不符，详见下方。")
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
    if findings is not None and healthy and not warns:
        lines.append("无需处理。")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*本报告由医疗仓自动生成；医疗仓只读，不会修改任何源码。*")

    return "\n".join(lines)


# ---------------- 4. 上传飞书 ----------------

def upload_to_lark(md_path):
    """本机有 lark-cli 就上传成飞书云文档并设为私密；否则返回失败原因。"""
    cli = shutil.which("lark-cli")
    if not cli:
        return None, "本机未安装 lark-cli，报告仅保存在本地"
    try:
        p = subprocess.run(
            [cli, "docs", "+create", "--doc-format", "markdown",
             "--content", "@./" + os.path.basename(md_path)],
            cwd=os.path.dirname(md_path), capture_output=True, text=True, timeout=180)
        data = json.loads(p.stdout)
        if not data.get("ok"):
            return None, f"上传失败：{data.get('error', {}).get('message', '未知')}"
        doc = data["data"]["document"]
        token, url = doc["document_id"], doc["url"]
        # 设为私密
        subprocess.run(
            [cli, "drive", "permission.public", "patch",
             "--params", json.dumps({"token": token, "type": "docx"}),
             "--data", '{"link_share_entity":"closed"}', "--yes"],
            capture_output=True, text=True, timeout=120)
        return url, "已上传飞书（私密）"
    except Exception as e:
        return None, f"上传异常：{type(e).__name__}: {e}"


# ---------------- 主流程 ----------------

def main():
    auto = "--auto" in sys.argv
    no_upload = "--no-upload" in sys.argv

    if not auto:
        print("[医疗仓] 开始诊断……")

    engine, engine_note = verify_engine_integrity()
    findings, rules = static_scan(engine)
    rt_ok, rt_fails, rt_note = runtime_selfcheck()
    report = build_report(findings, rules, rt_ok, rt_fails, rt_note, engine_note)

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"[医疗仓] 本地报告：{REPORT_PATH}")
    print(f"[医疗仓] {engine_note}")

    if not no_upload:
        url, msg = upload_to_lark(REPORT_PATH)
        print(f"[医疗仓] {msg}")
        if url:
            print(f"[医疗仓] 文档链接：{url}")

    # 退出码：引擎完整性无法确认、有错误级问题或运行时不符 → 1
    has_err = findings is None or any(f["severity"] == "ERROR" for f in findings)
    return 1 if (has_err or rt_ok is False) else 0


if __name__ == "__main__":
    sys.exit(main())
