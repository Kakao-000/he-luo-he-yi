#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
幻方扩展 —— 外置拓展模块示例 / 模板

用法：把本文件与《幻方生成动画.py》放在同一目录，启动本体即自动加载；
删掉或改名本文件，本体照常单文件运行，互不影响。

可用的注册接口（在 register(api) 里调用）：
  api.add_phase(key, 标题, 时长秒, 绘制函数, index=None)
      新增动画环节；绘制函数 fn(surf, p)，p 从 0 走到 1。
      index 省略时追加到流程末尾；理论环节禁止覆盖，重名会被滤网拦截。
  api.add_overlay(fn)      每帧叠加绘制 fn(surf, info)
  api.bind_key(keycode, fn) 注册自定义按键
  只读工具：api.W/H/OX/OY、api.gpos(格)、api.draw_text(...)、
            api.draw_glow(...)、api.d(v)（显示值）、api.get_n()（倍数 N）

安全滤网：
  · 结构审查：环节名格式、时长 0.1～120 秒、数量上限，重名禁覆盖；
  · 试渲染：每个新环节离屏画一帧，画不了的自动剔除；
  · 本体隔离：扩展在受限命名空间运行，import 仅开放画图与数学类模块
    （math、pygame、random、time、json 等），无 open/os/sys/eval——
    想读文件、碰系统、反抓本体，连门都没有；加载前后核对本体关键
    数据，被篡改立即恢复原样并记录在案。
  被拦截的内容在开发者面板（D 键）里可见。
"""
import math
import pygame

EXT_NAME = "星光致意（示例扩展）"
EXT_DESC = "循环末尾追加一个星光环节，并叠加扩展标识"


def _phase_stars(surf, p, api):
    """示例环节：星幕渐亮 → 星光闪烁致意 → 渐暗交还循环。"""
    W, H = api.W, api.H
    fade = min(1.0, p * 4) * min(1.0, (1 - p) * 4)   # 两端淡入淡出
    # 星幕：固定种子的随机星点，亮度按各自相位闪烁
    rng = 1234567
    for _ in range(90):
        rng = (rng * 1103515245 + 12345) % (1 << 31)
        x = rng % W
        rng = (rng * 1103515245 + 12345) % (1 << 31)
        y = rng % (H - 120)
        rng = (rng * 1103515245 + 12345) % (1 << 31)
        ph = (rng % 1000) / 1000.0
        tw = 0.5 + 0.5 * math.sin((p * 6 + ph) * 2 * math.pi)
        r = 1 + int(2 * tw)
        c = (int(90 + 140 * tw * fade), int(95 + 140 * tw * fade), int(120 + 120 * tw * fade))
        pygame.draw.circle(surf, c, (x, y), r)
    # 中央致意文字
    api.draw_glow(surf, (W // 2, H // 2 - 60), 60, (232, 185, 70), 0.25 * fade)
    api.draw_text(surf, "扩展模块已接入", 34, (232, 185, 70), center=(W // 2, H // 2 - 80), alpha=fade)
    api.draw_text(surf, f"当前中宫 = {api.d(5)}    倍数 N = {api.get_n()}", 22,
                  (200, 204, 214), center=(W // 2, H // 2 - 20), alpha=fade)


def _overlay_badge(surf, info, api):
    """示例叠加：左下角一枚小小的扩展标识。"""
    api.draw_text(surf, "◆ 扩展运行中", 16, (110, 190, 140), topleft=(24, 72))


def register(api):
    # 1) 新环节：追加到流程末尾（循环 · 再始 之后），4.5 秒
    api.add_phase("ext_stars", "扩展 · 星光致意", 4.5,
                  lambda surf, p: _phase_stars(surf, p, api))
    # 2) 每帧叠加：扩展标识
    api.add_overlay(lambda surf, info: _overlay_badge(surf, info, api))
    # 3) 自定义按键示例：动画模式下按 F，在终端打印一行
    api.bind_key(pygame.K_f, lambda: print("[扩展] F 键触发：你好，理论！"),
                 desc="扩展：F 键打印一行（示例）")
