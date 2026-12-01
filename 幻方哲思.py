# -*- coding: utf-8 -*-
"""
幻方哲思 —— 独立外挂模块
把每一个动画环节映射到一条「生命隐喻」字幕，叠加在画面底部。
纯用公开 API：add_overlay（字幕叠加）+ bind_key（L 键开关）+ notify（开关提示）。
不读文件、不碰系统、不改本体——删掉它，主程序照常运行。
"""
import pygame

EXT_NAME = "幻方哲思"
EXT_DESC = "相位 → 生命隐喻字幕（L 键开关）"

# 环节 key -> (阶段标签, 一句释义)
# 释义忠于作者原意：生长 → 成年 → 经历 → 清算 → 轮回
MEANING = {
    "ripples":   ("虚无", "未始之始，一切尚未分化"),
    "sharpen":   ("种子", "一点希望着床，凝实如新生命诞生"),
    "axes":      ("立轴", "坐标显现，自我之轴确立"),
    "num5":      ("中宫", "中心立定——我是谁，由此而始"),
    "gen_inner": ("少年", "四正初立，一个人开始成形"),
    "gen_outer": ("青春", "向外延伸，世界在眼前展开"),
    "imbalance": ("骚动", "内在失衡——青春期的不安"),
    "pairing":   ("寻衡", "跷跷板配对，在失衡中找平衡"),
    "swap27":    ("情窦", "关系错位互换——青春萌动"),
    "swap49":    ("情窦", "继续换位——情感的重新排列"),
    "t79":       ("过渡", "从少年走向成年"),
    "t24":       ("过渡", "因果相随，完成成年的转身"),
    "anchors":   ("归位", "各就各位，尘埃落定"),
    "wither":    ("收敛", "收起外扩的余量，走向定型"),
    "verify":    ("成年", "九宫成立——人，长成了（河图转洛书）"),
    "soul":      ("人生", "灵魂展开，经历全部遭遇：善恶光谱"),
    "network":   ("圆满", "关系全然连通，生命达到圆满"),
    "memwalk":   ("临终", "最后一次，一口气读完全部记忆"),
    "conv8":     ("结账", "生命走到尽头，八数归一"),
    "convgray":  ("余留", "灰位亦收——把希望带入下一轮"),
    "white":     ("虚无", "归于白，一切消散"),
    "rest":      ("轮回", "种子再萌，下一个循环开始"),
}

GOLD = (232, 200, 110)
SOFT = (200, 204, 216)

_show = True          # 字幕开关，默认开
_strip = None         # 缓存的半透明底条（首次绘制时创建）
_api = None           # 由 register 注入，借用主程序的中文字体 draw_text


def _get_strip(w, h):
    global _strip
    if _strip is None or _strip.get_width() != w or _strip.get_height() != h:
        _strip = pygame.Surface((w, h), pygame.SRCALPHA)
        _strip.fill((8, 10, 16, 165))
    return _strip


def _draw(surf, info):
    if not _show or _api is None:
        return
    key = info.get("phase")
    meaning = MEANING.get(key)
    if not meaning:
        return
    label, caption = meaning
    ox = surf.get_width() // 2
    W = surf.get_width()
    y_base = surf.get_height() - 208
    # 半透明底条 + 细框，避开底部环节栏与临时提示
    strip = _get_strip(W - 160, 62)
    surf.blit(strip, (80, y_base))
    pygame.draw.rect(surf, (72, 62, 32), (80, y_base, W - 160, 62), 1)
    _api.draw_text(surf, "【" + label + "】 " + caption, 22, GOLD,
                   center=(ox, y_base + 22), bold=True)
    _api.draw_text(surf, "幻方 · 哲思  （L 键关闭/开启）", 16, SOFT,
                   center=(ox, y_base + 48))


def _toggle():
    global _show
    _show = not _show
    if _api is not None:
        _api.notify("哲思字幕：" + ("开" if _show else "关"))


def register(api):
    global _api
    _api = api
    api.add_overlay(_draw)
    api.bind_key(pygame.K_l, _toggle, desc="哲思字幕 开 / 关")
