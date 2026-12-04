#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
幻方生成动画演示 —— 本地 Python 版（pygame 重写）

仅依赖 pygame：pip install pygame
运行：python 幻方生成动画.py

按键：
  空格   暂停 / 继续
  →      跳到下一环节
  R      重播
  E      修改中宫（输入 5 的倍数，如 10、15，回车确认）
  TAB    动画 ↔ 生成原理阅读（十页，← → 翻页）
  C      自检面板（依据理论原文逐项核对）
  D      开发者面板（环节 / 守护层 / 扩展 / 医疗体系一览）
  G      通信协议窗口（通信模块三合一：配置+节点+汇聚，并行运行，
         通信异常自动联动医疗仓只读诊断）
  M      背景音乐 开 / 关
  N      切换下一首背景音乐
  L      哲思字幕 开 / 关（需 幻方哲思.py）
  H      快捷键帮助面板（全部按键分类一览）
  ESC    退出

守护层（内置，单文件自愈）：
  · 崩溃隔离：环节渲染异常先重试，连续三次则隔离并启用安全画面；
  · 位置纠偏：不瞬移（双阈值限幅）、不出界、稳态归位，
    阈值由健康轨迹实测定标；过渡环节只记录不纠偏；
  · 字体缺失自动退回默认字体；亮底数字自动换黑字。
  守护层只修复运行时状态，不改规则、不改代码结构。

扩展层（外置，可选）：
  · 启动时按 EXT_MODULES 列表逐个加载同目录外挂模块（幻方扩展.py、幻方哲思.py），
    各自独立沙箱，互不污染；任一个缺失或出错都不影响本体；
  · 模块通过 register(api) 注册新环节、画面叠加、自定义按键；
  · 安全滤网：注册内容先过结构审查（名称/时长/数量上限/按键冲突），
    再逐环节离屏试渲染，画不了的剔除；拦截项按模块记录，开发者面板可见；
  · 本体隔离：扩展代码在受限命名空间运行（import 仅开放画图与数学类
    模块，无 open/os/sys/eval），加载前后核对本体关键数据，被篡改即恢复；
    边界：白名单模块自身的 IO 能力未限制（如 pygame.image.load 可读
    任意路径文件）——直接系统调用被禁，白名单大对象自带读写原语；
  · 加载失败只隔离并提示，本体照常运行；没有模块文件时单文件即可运行。

通信网络（外置，可选）：
  · 通信模块.py 三合一：配置区（节点与优先级）+ 节点代码区 + 汇聚区；
  · 与扩展同级防线：AST 安检 + 沙箱 + 注册滤网（节点数/名称/优先级/
    任务参数上限，汇聚函数先空跑试运行，跑不了的剔除）；
  · 按 G 打开通信协议窗口，Enter 并行运行全部节点，结果汇聚主控；
  · 通信异常（模块被安检拦截、加载失败、节点启动/回传异常、汇聚失败）
    自动联动医疗仓只读诊断，窗口内留痕；医疗仓照旧只报告、不改码。

医疗体系（外置，可选）：
  · 健康检查.py（规则引擎）+ 医疗仓.py（静默诊断出报告），只读不改码；
  · 每次自检（C 键）后自动联动医疗仓归档——健康也上报，健康记录也是病史；
    异常时按异常级诊断。唤醒前先核对医疗仓.py 的 SHA-256 基线，
    不符即拒绝执行并在面板红字留痕；随后再过一遍 AST 安检（逃逸类零容忍）。
  · 信任链：主程序 ──哈希+AST──▶ 医疗仓 ──哈希+AST──▶ 健康检查。
    链上每一环都能被替换，所以锚不止放在代码里：仓库根的 MANIFEST.sha256
    由 CI 校验，Release 公布哈希——真正的信任根在分发渠道与人工核对。

背景音乐（外置，可选）：
  · 自动查找脚本同目录「音乐」文件夹，里面的 mp3 / ogg / wav 都算曲目，
    可放多首，按文件名排序；文件夹为空或不存在时，回退找
    assets/幻方背景音乐.mp3 或同目录 幻方背景音乐.mp3；
  · 启动播放第一首，按 N 或点击左下角音乐按钮切换下一首，按 M 开 / 关；
  · 找不到任何音乐则静默无音乐，不影响运行。

流程：虚无涟漪 → 红点凝成 → 坐标显现 → 中宫赋值 → 减量生四正 → 增量生四隅
      → 失衡 → 跷跷板配对 → 换位（二七、四九分先后）→ 坐标转移 → 边锚归隅
      → 延伸位枯萎 → 归位验证 → 灵魂闭环（15 条链路）→ 全域互联
      → 回忆（位值灵魂快速重走 15 条链路）→ 收敛归一（八数归一、灰位合一、光晕渐暗）→ 循环
"""
import os
import sys
import math
import json
import heapq
import threading
import subprocess
import pygame

pygame.init()

# ---------------- 基本配置 ----------------
W, H = 900, 960
CELL = 130
OX, OY = W // 2, H // 2 - 30  # 主体上移 60px，底部让出哲思字幕条（字幕条占 H-208～H-146），互不重叠
FPS = 60
SMOKE = os.environ.get("SMOKE") == "1"
TIME_SCALE = 40 if SMOKE else 1

# ---------------- 背景音乐 ----------------
def _find_music_files():
    """收集脚本同目录「音乐」文件夹里的音乐文件；为空时回退旧的单文件位置。"""
    here = os.path.dirname(os.path.abspath(__file__))
    folder = os.path.join(here, "音乐")
    files = []
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder)):
            if name.lower().endswith((".mp3", ".ogg", ".wav")):
                files.append(os.path.join(folder, name))
    if files:
        return files
    for p in (os.path.join(here, "assets", "幻方背景音乐.mp3"),
              os.path.join(here, "幻方背景音乐.mp3")):
        if os.path.isfile(p):
            return [p]
    return []

_music_files = []
_music_idx = 0

def start_music():
    """启动循环播放第一首；返回曲名，无文件或混音器异常返回 None。"""
    global _music_files, _music_idx
    _music_files = _find_music_files()
    if not _music_files:
        return None
    try:
        pygame.mixer.music.load(_music_files[0])
        pygame.mixer.music.play(loops=-1)
        _music_idx = 0
        return os.path.basename(_music_files[0])
    except Exception:
        return None

def toggle_music():
    """M 键：在播放 / 暂停间切换；无音乐文件返回 None。"""
    if not _music_files:
        return None
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.pause()
        else:
            pygame.mixer.music.unpause()
        return True
    except Exception:
        return None

def switch_music():
    """N 键：切换到下一首并循环播放；返回曲名，无音乐文件返回 None。"""
    global _music_idx
    if not _music_files:
        return None
    _music_idx = (_music_idx + 1) % len(_music_files)
    try:
        pygame.mixer.music.load(_music_files[_music_idx])
        pygame.mixer.music.play(loops=-1)
        return os.path.basename(_music_files[_music_idx])
    except Exception:
        return None

_music_btn_rect = None

def draw_music_button(screen):
    """界面左下角音乐按钮：显示当前曲名，点击切换下一首。"""
    global _music_btn_rect
    if _music_files:
        name = os.path.splitext(os.path.basename(_music_files[_music_idx]))[0]
        label = f"♪ {name}"
    else:
        label = "♪ 无音乐"
    f = get_font(18)
    try:
        w = f.size(label)[0] + 26
    except Exception:
        w = 120
    rect = pygame.Rect(24, H - 100, w, 32)
    pygame.draw.rect(screen, (24, 26, 34), rect, border_radius=16)
    pygame.draw.rect(screen, (70, 74, 88) if _music_files else (50, 52, 60),
                     rect, 1, border_radius=16)
    color = (200, 205, 215) if _music_files else (110, 114, 124)
    try:
        screen.blit(f.render(label, True, color), (rect.x + 13, rect.y + 6))
    except Exception:
        pass
    _music_btn_rect = rect
    return rect

# ---------------- 颜色 ----------------
BLACK    = (0, 0, 0)
RED      = (225, 55, 45)
BLUE     = (80, 130, 235)
GREEN    = (70, 195, 120)
GRAY     = (128, 128, 128)
WHITE    = (242, 242, 242)
GOLD     = (232, 185, 70)
YELLOW   = (255, 220, 70)
SOUL     = (205, 242, 255)
DIM_GOLD = (110, 88, 40)
AXIS_C   = (70, 74, 88)
GRID_C   = (92, 96, 112)
TEXT_C   = (200, 204, 214)

# ---------------- 几何 ----------------
def gpos(g):
    gx, gy = g
    return (OX + gx * CELL, OY - gy * CELL)

def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)

def ease_glide(t):
    """水滴式缓动：起止二阶平滑，全程无顿挫，不快不慢"""
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)

def ease_drop(t):
    """水珠式缓动：如荷叶上的水珠，起步果断滑出，末段柔顺滑停，不犹豫"""
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3

def ease_suck(t):
    """露珠归中：如自由落体，重力向内，起步即顺势加速，越坠越快，末段速度最快"""
    t = max(0.0, min(1.0, t))
    return t * t

def absorb_shrink(t, t0=0.6, t1=0.96):
    """归中被吸入：临近中宫时圆盘渐渐缩小，如水滴被吸进去，不在中宫旁堆积拥挤"""
    if t <= t0:
        return 1.0
    if t >= t1:
        return 0.0
    u = (t - t0) / (t1 - t0)
    return 1.0 - u * u * (3 - 2 * u)

def clamp01(t):
    return max(0.0, min(1.0, t))

def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

def mix(c1, c2, t):
    t = clamp01(t)
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))

def dim(c, a):
    a = clamp01(a)
    return (int(c[0] * a), int(c[1] * a), int(c[2] * a))

# ================= 生成原理（全部由规则推导，非查表） =================
# 规则一：虚无生位，中宫位值 5 坐镇 (0,0)
# 规则二：中宫以减量偏移赋值四正位——减 4 落下、减 3 落上、减 2 落左、减 1 落右
# 规则三：中宫以正位值为增量向外延伸——m 在 p，则 5+m 在 2p
# 规则四：跷跷板配对——(5−k, 5+k) 关于中宫对称，和恒为 2×5
# 规则五：换位与转移——1、3 守正位，7、9 转对向正位，边锚 2、4、6、8 归四隅
# 规则六：边锚的隅位 = 其所属两条支点线（行/列）的交点

def _derive():
    # 四正位：减量 4、3、2、1 依次赋值 下、上、左、右
    dirs = {1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0)}
    pos_init = {5: (0, 0)}
    for m in (1, 2, 3, 4):
        pos_init[m] = dirs[m]                                  # 5 − (5−m) = m
        pos_init[5 + m] = (dirs[m][0] * 2, dirs[m][1] * 2)     # 以 m 为增量延伸

    # 终局：1、3 守正位；7、9 转到对向正位（跷跷板对 3-7、1-9）
    pos_final = dict(pos_init)
    pos_final[7] = (1, 0)
    pos_final[9] = (0, 1)

    # 支点组：正位 s 所在行/列的两端角值之和 = 15 − s
    supports = {1: pos_final[1], 3: pos_final[3], 9: pos_final[9], 7: pos_final[7]}
    anchors = (2, 4, 6, 8)
    groups = {}
    for s in supports:
        need = 15 - s
        c1 = next(c for c in anchors if (need - c) in anchors)
        groups[s] = (c1, need - c1)

    # 边锚的隅位 = 所属两条支点线（行/列）的交点
    def line_of(s):
        x, y = supports[s]
        return ('row', y) if y != 0 else ('col', x)

    for c in anchors:
        ss = [s for s, g in groups.items() if c in g]
        l1, l2 = line_of(ss[0]), line_of(ss[1])
        y = l1[1] if l1[0] == 'row' else l2[1]
        x = l1[1] if l1[0] == 'col' else l2[1]
        pos_final[c] = (x, y)

    ext = [pos_init[v] for v in (6, 7, 8, 9)]

    # 15 条灵魂闭环：由四组增量对 (m, 5+m) 按文中路线模板生成
    P = {m: (m, 5 + m) for m in (1, 2, 3, 4)}
    chains = []
    for m in (1, 2, 3, 4):                      # 单对闭环 4 条
        a, A = P[m]
        chains.append([a, 5, A, a, 5, a, A, 5, a])
    for m1, m2 in ((1, 2), (1, 3), (1, 4), (2, 3), (2, 4), (3, 4)):  # 双对 6 条
        a, A = P[m1]
        b, B = P[m2]
        chains.append([A, a, 5, b, B, b, 5, a, A])
    a, A = P[1]
    b, B = P[2]
    chains.append([a, A, B, 5, b, 5, B, A, a])  # 双对第二条路线
    c, C = P[4]
    chains.append([a, A, B, b, 5, c, C, c, 5, b, B, A, a])   # 三对：1-6/2-7/4-9
    c, C = P[3]
    chains.append([a, A, B, b, 5, c, C, c, 5, b, B, A, a])   # 三对：1-6/2-7/3-8
    d, D = P[4]
    chains.append([a, A, B, b, D, 5, d, 5, D, b, B, A, a])   # 三对第二条路线
    c, C = P[3]
    d, D = P[4]
    chains.append([a, A, B, b, D, d, 5, c, C, c, 5, d, D, b, B, A, a])  # 四对全含

    # 全域互联：外环（终局外圈顺次）+ 四条过中宫直线
    inv = {p: v for v, p in pos_final.items()}
    ring = [inv[p] for p in [(0, -1), (1, -1), (1, 0), (1, 1),
                             (0, 1), (-1, 1), (-1, 0), (-1, -1)]]
    center_lines = [(inv[(0, -1)], 5, inv[(0, 1)]), (inv[(-1, 0)], 5, inv[(1, 0)]),
                    (inv[(1, 1)], 5, inv[(-1, -1)]), (inv[(-1, 1)], 5, inv[(1, -1)])]
    return pos_init, pos_final, ext, chains, ring, center_lines, groups

POS_INIT, POS_FINAL, EXT, CHAINS, RING, CENTER_LINES, _GROUPS = _derive()

def build_segments(chains):
    segs = []
    for ch in chains:
        pts = [POS_FINAL[v] for v in ch]
        for i in range(len(pts) - 1):
            segs.append((pts[i], pts[i + 1]))
        segs.append((pts[-1], pts[0]))  # 闭环
    return segs

SEGS = build_segments(CHAINS)
SEG_T_SLOW = 0.38   # 灵魂闭环每段时长

# ---------------- 字体 ----------------
_FONTS = {}

def get_font(size, bold=False):
    key = (size, bold)
    if key not in _FONTS:
        try:
            _FONTS[key] = pygame.font.SysFont(
                "microsoftyahei,msyh,simhei,pingfangsc,notosanscjk,wenquanyimicrohei,arial",
                size, bold=bold)
        except Exception:
            _FONTS[key] = pygame.font.Font(None, size)  # 守护层：字体缺失时退回默认字体
    return _FONTS[key]

def draw_text(surf, text, size, color, center=None, topleft=None, topright=None, bold=False, alpha=1.0):
    f = get_font(size, bold)
    ts = f.render(text, True, color)
    if alpha < 1.0:
        ts.set_alpha(int(255 * clamp01(alpha)))
    if center is not None:
        rect = ts.get_rect(center=center)
    elif topleft is not None:
        rect = ts.get_rect(topleft=topleft)
    elif topright is not None:
        rect = ts.get_rect(topright=topright)
    else:
        rect = ts.get_rect()
    surf.blit(ts, rect)
    return ts


def fit_text(text, size, max_w):
    """按像素宽度截断文本，超出补省略号（面板防溢出用）。"""
    f = get_font(size)
    if f.size(text)[0] <= max_w:
        return text
    while text and f.size(text + "…")[0] > max_w:
        text = text[:-1]
    return text + "…"

# ---------------- 绘制元件 ----------------
def _num_color(disc_color, fallback=WHITE):
    """自愈：圆盘底色亮时数字自动改用黑色，保证对比度可读（根治白字白底）。"""
    if 0.299 * disc_color[0] + 0.587 * disc_color[1] + 0.114 * disc_color[2] > 150:
        return BLACK
    return fallback

_SS = 8  # 圆点抗锯齿：先按 8 倍尺寸绘制，再平滑缩放回原尺寸，边缘柔和无锯齿

def _aa_circle(surf, x, y, r, color, width=0):
    """抗锯齿圆点：超采样绘制后平滑缩小"""
    pad = 3
    size = (2 * r + 2 * pad) * _SS
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(s, color, (size // 2, size // 2), r * _SS, width * _SS if width else 0)
    s = pygame.transform.smoothscale(s, (2 * r + 2 * pad, 2 * r + 2 * pad))
    surf.blit(s, (int(x) - r - pad, int(y) - r - pad))

SEMI = 0.65  # 九宫成立前，除中宫外所有圆点的半透明度

def draw_value(surf, v, g, color, num, alpha=1.0, num_alpha=1.0, edge=None, r=34, num_color=None, num_size=38, track=True):
    if alpha <= 0.01:
        return
    if track and _POS_GUARD is not None and _POS_GUARD.active:
        g = _POS_GUARD.correct(v, g)
    x, y = gpos(g)
    disc = dim(color, alpha)
    _aa_circle(surf, x, y, r, disc)
    if edge is not None and alpha > 0.9:
        _aa_circle(surf, x, y, r, dim(edge, alpha), width=3)
    if num_alpha > 0.01 and num_size >= 2:
        nc = num_color if num_color is not None else _num_color(disc)
        fit_size = _fit_num_size(num_size, num, r)
        draw_text(surf, str(num), fit_size, nc, center=(int(x), int(y) - 1), alpha=num_alpha)

def draw_glow(surf, center, radius, color, alpha):
    """柔和光晕（叠层半透明圆）"""
    if alpha <= 0.01:
        return
    size = radius * 4
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = (color[0], color[1], color[2])
    cx = radius * 2
    steps = 14
    for i in range(steps, 0, -1):
        rr = int(radius * 2 * i / steps)
        a = int(alpha * 46 * (1 - i / steps) * 2)
        pygame.draw.circle(s, (*c, min(a, 255)), (cx, cx), rr)
    surf.blit(s, (int(center[0] - cx), int(center[1] - cx)))

def draw_axes(surf, alpha):
    if alpha <= 0.01:
        return
    c = dim(AXIS_C, alpha)
    pygame.draw.line(surf, c, (20, OY), (W - 20, OY), 2)
    pygame.draw.line(surf, c, (OX, 20), (OX, H - 80), 2)
    # 箭头
    pygame.draw.polygon(surf, c, [(W - 20, OY), (W - 32, OY - 5), (W - 32, OY + 5)])
    pygame.draw.polygon(surf, c, [(OX, 20), (OX - 5, 32), (OX + 5, 32)])
    draw_text(surf, "x", 20, dim(TEXT_C, alpha), center=(W - 34, OY - 16))
    draw_text(surf, "y", 20, dim(TEXT_C, alpha), center=(OX + 18, 34))
    # 刻度值
    tc = dim(TEXT_C, alpha)
    for k in (-2, -1, 1, 2):
        tx, _ = gpos((k, 0))
        pygame.draw.line(surf, c, (tx, OY - 5), (tx, OY + 5), 2)
        draw_text(surf, str(k), 16, tc, center=(tx, OY + 20))
        _, ty = gpos((0, k))
        pygame.draw.line(surf, c, (OX - 5, ty), (OX + 5, ty), 2)
        draw_text(surf, str(k), 16, tc, center=(OX - 20, ty))

def draw_gridbox(surf, alpha):
    """九宫格方框：覆盖内圈 3×3"""
    if alpha <= 0.01:
        return
    c = dim(GRID_C, alpha)
    x1, y1 = gpos((-1.5, 1.5))
    x2, y2 = gpos((1.5, -1.5))
    for k in (-0.5, 0.5):
        px = OX + k * CELL
        pygame.draw.line(surf, c, (px, y1), (px, y2), 2)
        py = OY - k * CELL
        pygame.draw.line(surf, c, (x1, py), (x2, py), 2)

def draw_gray_marker(surf, g, alpha, r=34):
    if alpha <= 0.01:
        return
    x, y = gpos(g)
    _aa_circle(surf, x, y, r, dim(GRAY, alpha))

def draw_line(surf, ga, gb, color, width=2, alpha=1.0):
    if alpha <= 0.01:
        return
    pygame.draw.line(surf, dim(color, alpha), gpos(ga), gpos(gb), width)

def draw_dash_line(surf, ga, gb, color, width=2, alpha=1.0, dash=10, gap=8):
    """动态虚线：短划沿连线不断向外流动"""
    if alpha <= 0.01:
        return
    ax, ay = gpos(ga)
    bx, by = gpos(gb)
    dx, dy = bx - ax, by - ay
    dist = math.hypot(dx, dy)
    if dist < 6:
        return
    ux, uy = dx / dist, dy / dist
    period = dash + gap
    off = (pygame.time.get_ticks() // 40) % period
    c = dim(color, alpha)
    d = off - period
    while d < dist:
        s = max(d, 0.0)
        e = min(d + dash, dist)
        if e > s:
            pygame.draw.line(surf, c, (ax + ux * s, ay + uy * s),
                             (ax + ux * e, ay + uy * e), width)
        d += period

def draw_ripples(surf, p):
    for k in range(3):
        t = (p * 1.1 + k * 0.34) % 1.0
        r = int(t * 400)
        a = (1 - t) * 0.55
        if r < 60:
            continue  # 电波在红雾之下，未荡出雾前不画
        a *= min(1.0, (r - 60) / 50.0)  # 出雾时渐显，像从雾底浮出
        c = (int(150 * a), int(40 * a), int(40 * a))
        if c[0] > 4:
            pygame.draw.circle(surf, c, (OX, OY), r, 2)

def draw_dot(surf, alpha, color=RED, r=34):
    if alpha <= 0.01:
        return  # 透明度为零不画盘，避免红雾里闪出黑盘
    x, y = gpos((0, 0))
    # 真透明度渐显：红雾从圆点背后透出，模糊点红慢慢凝清晰
    _aa_circle(surf, x, y, r, (*color, int(alpha * 255)))

# ---------------- 中宫倍数 ----------------
N = 1  # 中宫 = 5N

# 中宫输入上限：最多 6 位数。上限值取 5 的倍数（999995），保证提示语
# 给出的数字本身就是合法输入；7 位数起弹性字号已压到下限，球内数字
# 会撑出圆点，故在输入层直接挡住。
CENTER_MAX_DIGITS = 6
CENTER_MAX = 5 * (10 ** CENTER_MAX_DIGITS // 5 - 1)   # 999995


def d(v):
    """显示值"""
    return v * N


def _fit_num_size(base_size, num, r=34):
    """弹性字号：数值与圆点保持 2:1 搭配比例。

    圆点直径 : 数值宽度 = 2 : 1，即数值宽度占半径 r。
    一位数显示值保持原比例；两位数起按 2:1 比例缩放——
    位置不动，只有字缩，位置守卫不受影响。

    缩放比例用实际渲染宽度反推，不按 em 估算：不同系统
    （微软雅黑 / 苹方 / Noto）数字宽高比不同，估算法会偏差。
    """
    digits = len(str(num))
    if digits <= 1:
        return base_size
    max_w = r                                  # 2:1：直径 2r，数值宽度占 r
    base_w = get_font(base_size).size(str(num))[0]
    if base_w <= 0:
        return base_size
    size = min(base_size, int(base_size * max_w / base_w))
    while size > 10 and get_font(size).size(str(num))[0] > max_w:
        size -= 1                              # 实测回退，处理取整误差
    return max(10, size)


def _fit_line_size(text, base_size, max_w):
    """长算式行弹性字号：文本超宽时按比例缩小字号，保证不溢出屏幕。"""
    f = get_font(base_size)
    w = f.size(text)[0]
    if w <= max_w:
        return base_size
    return max(11, int(base_size * max_w / w))


# ---------------- 环节标题 ----------------
TITLES = [
    "虚无 · 涟漪", "生位 · 红点凝成", "显现 · 坐标", "中宫 · 赋值 5",
    "减量 · 生四正", "增量 · 生四隅", "失衡 · 四线", "跷跷板 · 配对",
    "换位 · 二七", "换位 · 四九", "坐标转移 · 七九", "坐标转移 · 二四",
    "边锚 · 红晕归隅", "延伸位 · 枯萎", "归位 · 验证", "灵魂 · 闭环",
    "全域 · 互联", "回忆 · 位值灵魂流转", "收敛 · 八数归一",
    "收敛 · 灰位合一", "归无 · 光晕渐暗", "循环 · 再始",
]

# ---------------- 各环节绘制 ----------------
def ph_ripples(surf, p):
    draw_ripples(surf, p)
    draw_glow(surf, gpos((0, 0)), 26, RED, 0.35 + 0.25 * math.sin(p * math.pi))

def ph_sharpen(surf, p):
    draw_ripples(surf, p * 0.4)
    draw_glow(surf, gpos((0, 0)), 26, RED, 0.6 * (1 - p) + 0.15)
    draw_dot(surf, p, RED)

def ph_axes(surf, p):
    draw_axes(surf, p)
    draw_dot(surf, 1.0, RED)

def ph_num5(surf, p):
    draw_axes(surf, 1.0)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1), alpha=p)

def _draw_values_static(surf, visible, colors):
    for v in range(1, 10):
        if v in visible:
            draw_value(surf, v, POS_INIT[v], colors[v], d(v))

INNER = [1, 2, 3, 4]
OUTER = [6, 7, 8, 9]

def ph_gen_inner(surf, p):
    draw_axes(surf, 1.0)
    # 1～4 从五体内分化而出：圆点自中宫滑向正位，途中以蓝色动态虚线连着中宫，生成后虚线即消
    for idx, v in enumerate(INNER):
        t = clamp01(p * 4 - idx)
        if t > 0:
            pos = lerp((0, 0), POS_INIT[v], ease(t))
            if t < 1:
                draw_dash_line(surf, (0, 0), pos, BLUE, 2, 0.8)
            draw_value(surf, v, pos, BLUE, d(v), alpha=SEMI * min(1.0, t * 4))
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    cur = min(int(p * 4), 3)
    v = INNER[cur]
    draw_text(surf, f"{d(5)} − {d(5 - v)} = {d(v)}", 26, TEXT_C, center=(OX, H - 120))
    draw_text(surf, "中宫以减量偏移，分化出四正位", 22, TEXT_C, center=(OX, H - 88))

def ph_gen_outer(surf, p):
    draw_axes(surf, 1.0)
    # 6～9 的生成：5 与正位之间亮起金色加号，新数从正位向外划出，绿色动态虚线随行，生成后加号与虚线即消
    for idx, v in enumerate(OUTER):
        t = clamp01(p * 4 - idx)
        if t > 0:
            base = POS_INIT[v - 5]
            st = clamp01((t - 0.15) / 0.85)
            if st > 0:
                pos = lerp(base, POS_INIT[v], ease(st))
                if st < 1:
                    draw_dash_line(surf, base, pos, GREEN, 2, 0.8)
                draw_value(surf, v, pos, GREEN, d(v), alpha=SEMI * min(1.0, st * 4))
    for v in INNER:
        draw_value(surf, v, POS_INIT[v], BLUE, d(v), alpha=SEMI)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    if int(p * 4) < 4:
        t = clamp01(p * 4 - int(p * 4)) if p < 1 else 1.0
        idx = min(int(p * 4), 3)
        if clamp01(p * 4 - idx) > 0 and clamp01(p * 4 - idx) < 1:
            base = POS_INIT[OUTER[idx] - 5]
            c0, c1 = gpos((0, 0)), gpos(base)
            mid = ((c0[0] + c1[0]) / 2, (c0[1] + c1[1]) / 2)
            draw_text(surf, "+", 34, GOLD, center=(int(mid[0]), int(mid[1])))
    cur = min(int(p * 4), 3)
    v = OUTER[cur]
    draw_text(surf, f"{d(5)} + {d(v - 5)} = {d(v)}", 26, TEXT_C, center=(OX, H - 120))
    draw_text(surf, "中宫以正位值为增量向外延伸", 22, TEXT_C, center=(OX, H - 88))

def ph_imbalance(surf, p):
    draw_axes(surf, 1.0)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    for v in INNER:
        draw_value(surf, v, POS_INIT[v], BLUE, d(v), alpha=SEMI)
    for v in OUTER:
        draw_value(surf, v, POS_INIT[v], GREEN, d(v), alpha=SEMI)
    a = ease(p)
    # 失衡不用连线：在每对 (m, 5+m) 之间标出两数之和，表示四方之和不均衡
    IMB_OFFSET = {1: (0.55, 0), 2: (0.55, 0), 3: (0, 0.45), 4: (0, 0.45)}
    for m in (1, 2, 3, 4):
        mx, my = lerp(POS_INIT[m], POS_INIT[5 + m], 0.5)
        ox_, oy_ = IMB_OFFSET[m]
        draw_text(surf, f"{d(m)}+{d(5 + m)}={d(5 + 2 * m)}", 20, (235, 120, 100),
                  center=(int(OX + (mx + ox_) * CELL), int(OY - (my + oy_) * CELL)), alpha=a)
    # 两数之和由规则算出：m + (5+m) = 5 + 2m
    sums = " · ".join(str(d(5 + 2 * m)) for m in (1, 2, 3, 4))
    draw_text(surf, f"{sums} —— 四方失衡，皆不等于中宫两倍 {d(10)}",
              24, (235, 120, 100), center=(OX, H - 110), alpha=a)
    draw_text(surf, "以中宫为支点，低于中宫必配高于中宫的等量增量", 22, TEXT_C,
              center=(OX, H - 78), alpha=a)

# 跷跷板配对：(5−k, 5+k)，闪光顺序 1-9、2-8、3-7、4-6
SEESAW = [(1, 9), (2, 8), (3, 7), (4, 6)]

def ph_pairing(surf, p):
    draw_axes(surf, 1.0)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    for v in INNER:
        draw_value(surf, v, POS_INIT[v], BLUE, d(v), alpha=SEMI)
    for v in OUTER:
        draw_value(surf, v, POS_INIT[v], GREEN, d(v), alpha=SEMI)
    # 每对：数字闪光三次 → 黄色虚线连接（只触圆盘边缘，不压圆点）→ 停一秒后消失
    n = len(SEESAW)
    r = 34
    for i, (x, y) in enumerate(SEESAW):
        local = clamp01(p * n - i)
        if local <= 0.0 or local >= 1.0:
            continue
        if local < 0.6:
            # 前段：闪光三次，每次明灭约 0.5 秒，起止皆暗
            flash = 0.5 - 0.5 * math.cos(2 * math.pi * 3 * (local / 0.6))
            for v in (x, y):
                draw_glow(surf, gpos(POS_INIT[v]), 52, GOLD, flash * 0.9)
        else:
            # 后半段：黄色虚线连接，从各自圆盘边缘出发，停约一秒即消
            ax, ay = gpos(POS_INIT[x])
            bx, by = gpos(POS_INIT[y])
            dx, dy = bx - ax, by - ay
            dist = math.hypot(dx, dy)
            if dist > 2 * r + 4:
                ux, uy = dx / dist, dy / dist
                pa = (ax + ux * (r + 2), ay + uy * (r + 2))
                pb = (bx - ux * (r + 2), by - uy * (r + 2))
                ga = ((pa[0] - OX) / CELL, (OY - pa[1]) / CELL)
                gb = ((pb[0] - OX) / CELL, (OY - pb[1]) / CELL)
                draw_dash_line(surf, ga, gb, GOLD, 2, 0.9)
    draw_text(surf, "同增量的一对，和恒为中宫两倍：跷跷板原理", 22, TEXT_C,
              center=(OX, H - 88))

def _moving_two(surf, p, va, vb, pa, pb, qa, qb, base_colors, base_pos, easing=ease_glide):
    """两点同时出发、同时滑到对方坐标（水珠式缓动，灵活不犹豫）"""
    draw_axes(surf, 1.0)
    t = easing(p)
    for v in range(1, 10):
        if v in (va, vb):
            continue
        draw_value(surf, v, base_pos[v], base_colors[v], d(v),
                   alpha=1.0 if v == 5 else SEMI)
    draw_value(surf, va, lerp(pa, qa, t), base_colors[va], d(va), alpha=SEMI)
    draw_value(surf, vb, lerp(pb, qb, t), base_colors[vb], d(vb), alpha=SEMI)

def ph_swap27(surf, p):
    colors = {v: (BLUE if v in INNER else GREEN) for v in range(1, 10)}
    colors[5] = RED
    _moving_two(surf, p, 2, 7, POS_INIT[2], POS_INIT[7], POS_INIT[7], POS_INIT[2],
                colors, POS_INIT, easing=ease_drop)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    draw_text(surf, f"{d(2)} 与 {d(7)} 互调坐标", 24, TEXT_C, center=(OX, H - 88))

def ph_swap49(surf, p):
    colors = {v: (BLUE if v in INNER else GREEN) for v in range(1, 10)}
    colors[5] = RED
    pos = dict(POS_INIT)
    pos[2], pos[7] = POS_INIT[7], POS_INIT[2]
    _moving_two(surf, p, 4, 9, pos[4], pos[9], pos[9], pos[4], colors, pos, easing=ease_drop)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    draw_text(surf, f"{d(4)} 与 {d(9)} 互调坐标", 24, TEXT_C, center=(OX, H - 88))

def ph_t79(surf, p):
    colors = {v: (BLUE if v in INNER else GREEN) for v in range(1, 10)}
    colors[5] = RED
    pos = dict(POS_INIT)
    pos[2], pos[7] = POS_INIT[7], POS_INIT[2]
    pos[4], pos[9] = POS_INIT[9], POS_INIT[4]
    _moving_two(surf, p, 7, 9, pos[7], pos[9], POS_FINAL[7], POS_FINAL[9], colors, pos)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    draw_text(surf, f"{d(7)} 转移到 {d(3)} 对应正位，{d(9)} 转移到 {d(1)} 对应正位",
              24, TEXT_C, center=(OX, H - 88))

def ph_t24(surf, p):
    colors = {v: (BLUE if v in INNER else GREEN) for v in range(1, 10)}
    colors[5] = RED
    pos = dict(POS_INIT)
    pos[2], pos[7] = POS_INIT[7], POS_INIT[2]
    pos[4], pos[9] = POS_INIT[9], POS_INIT[4]
    pos[7], pos[9] = POS_FINAL[7], POS_FINAL[9]
    # 2/4 沿对角线转移到对向延伸位，途中路过四隅 (1,1)；anchors 再从延伸位滑入四隅，全程连续无瞬移
    _moving_two(surf, p, 2, 4, pos[2], pos[4], POS_INIT[9], POS_INIT[7], colors, pos)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    draw_text(surf, f"因果相随：{d(2)} 与 {d(4)} 跟随转移", 24, TEXT_C, center=(OX, H - 88))

# 边锚归隅：每轮一对闪光 → 该对绿虚线连出 → 下一轮；四轮后隅位标识 → 四数同时滑入
ANCHOR_FLASH_PAIRS = [(1, 9), (4, 6), (3, 7), (8, 2)]  # 闪光顺序：一九、四六、三七、八二
ANCHOR_LINES = [(1, 9), (4, 6), (3, 7), (8, 2)]  # 虚线顺序：一五九、四五六、三五七、八五二
ANCHOR_FLASH_PER = 2.0  # 每对闪光 2 秒（三次明灭约 0.5 秒一次）
ANCHOR_LINE_PER = 2.5   # 闪光后该对绿虚线连出，停 2.5 秒即消
ANCHOR_CYCLE = ANCHOR_FLASH_PER + ANCHOR_LINE_PER  # 每轮：闪光 → 虚线
ANCHOR_T_PAIRS = ANCHOR_CYCLE * len(ANCHOR_LINES)  # 四轮共 18 秒
# 绿线四轮之后：洛书诸列红线演示——内四数同闪连出两条过中宫红线，再逐列闪光连线
ANCHOR_RED_ROUNDS = [
    ((1, 3, 9, 7), ((3, 5, 7), (1, 5, 9))),
    ((8, 1, 6), ((8, 1, 6),)),
    ((4, 3, 8), ((4, 3, 8),)),
    ((4, 9, 2), ((4, 9, 2),)),
    ((2, 7, 6), ((2, 7, 6),)),
]
ANCHOR_RED_FLASH = 2.0  # 每轮闪光 2 秒（三次明灭约 0.5 秒一次）
ANCHOR_RED_LINE = 3.0   # 红色虚线持续 3 秒
ANCHOR_RED_CYCLE = ANCHOR_RED_FLASH + ANCHOR_RED_LINE
ANCHOR_T_RED = ANCHOR_RED_CYCLE * len(ANCHOR_RED_ROUNDS)  # 五轮共 25 秒
ANCHOR_T_MARK = 3.6    # 隅位坐标文字约 1.5 秒后消失，小红点亮起又隐去，四数才出发
ANCHOR_T_SLIDE = 3.6   # 四二八六同时滑向四隅（水滴式缓动）
ANCHOR_T_WEB = 1.5     # 归隅后洛书八线绿虚线全域互联（画在圆点底下），持续 1.5 秒再交还闪切
ANCHOR_WEB_LINES = [   # 八条洛书线：四条过中宫（一五九、三五七、四五六、二五八），四条周边（四九二、二七六、六一八、八三四）
    (1, 5, 9), (3, 5, 7), (4, 5, 6), (2, 5, 8),
    (4, 9, 2), (2, 7, 6), (6, 1, 8), (8, 3, 4),
]
ANCHOR_DUR = ANCHOR_T_PAIRS + ANCHOR_T_RED + ANCHOR_T_MARK + ANCHOR_T_SLIDE + ANCHOR_T_WEB
ANCHOR_CORNERS = ((-1, -1), (1, -1), (1, 1), (-1, 1))

def _anchor_start_pos():
    """t24 结束时的站位：7、9 已入对向正位，2、4 转移到 9、7 腾出的延伸位"""
    pos = dict(POS_INIT)
    pos[7], pos[9] = POS_FINAL[7], POS_FINAL[9]
    pos[2], pos[4] = POS_INIT[9], POS_INIT[7]
    return pos

def _dash_seg(surf, pa, pb, color, width=4):
    """两圆盘边缘之间的动态虚线段（r=34，两端缩进 r+2），画在圆点底下"""
    dx, dy = pb[0] - pa[0], pb[1] - pa[1]
    dist = math.hypot(dx, dy)
    if dist <= 2 * 34 + 4:
        return
    ux, uy = dx / dist, dy / dist
    pa2 = (pa[0] + ux * 36, pa[1] + uy * 36)
    pb2 = (pb[0] - ux * 36, pb[1] - uy * 36)
    ga = ((pa2[0] - OX) / CELL, (OY - pa2[1]) / CELL)
    gb = ((pb2[0] - OX) / CELL, (OY - pb2[1]) / CELL)
    draw_dash_line(surf, ga, gb, color, width, 0.9)

def ph_anchors(surf, p):
    t = p * ANCHOR_DUR
    apos = _anchor_start_pos()
    moving = (2, 4, 6, 8)
    in_slide = t >= ANCHOR_T_PAIRS + ANCHOR_T_RED + ANCHOR_T_MARK
    draw_axes(surf, 1.0)
    # 绿线四轮：每对闪光 → 该对绿虚线连出，停 2.5 秒即消；画在圆点底下，与轴线重合处加粗易辨
    for i, (x, y) in enumerate(ANCHOR_LINES):
        base = i * ANCHOR_CYCLE
        # 闪光段：三次明灭约 0.5 秒一次
        ft = (t - base) / ANCHOR_FLASH_PER
        if 0.0 < ft < 0.75:
            flash = 0.5 - 0.5 * math.cos(2 * math.pi * 3 * ft)
            for v in (x, y):
                draw_glow(surf, gpos(apos[v]), 52, GOLD, flash * 0.9)
        # 虚线段
        lt = t - base - ANCHOR_FLASH_PER
        if 0.0 <= lt < ANCHOR_LINE_PER:
            _dash_seg(surf, gpos(apos[x]), gpos(apos[y]), GREEN, 4)
    # 红线五轮：绿线之后，洛书诸列逐轮闪光连线（画在圆点底下）
    if ANCHOR_T_PAIRS <= t < ANCHOR_T_PAIRS + ANCHOR_T_RED:
        rt = t - ANCHOR_T_PAIRS
        ri = min(int(rt // ANCHOR_RED_CYCLE), len(ANCHOR_RED_ROUNDS) - 1)
        rsub = rt - ri * ANCHOR_RED_CYCLE
        flash_nums, red_lines = ANCHOR_RED_ROUNDS[ri]
        if rsub < ANCHOR_RED_FLASH:
            fsub = rsub / ANCHOR_RED_FLASH
            if 0.0 < fsub < 0.75:
                flash = 0.5 - 0.5 * math.cos(2 * math.pi * 3 * fsub)
                for v in flash_nums:
                    draw_glow(surf, gpos(apos[v]), 52, GOLD, flash * 0.9)
        else:
            for line in red_lines:
                for a, b in zip(line, line[1:]):
                    _dash_seg(surf, gpos(apos[a]), gpos(apos[b]), RED, 4)
    # 归隅之后：洛书八线绿虚线全域互联（画在圆点底下），持续 1.5 秒后交还闪切
    T_WEB0 = ANCHOR_T_PAIRS + ANCHOR_T_RED + ANCHOR_T_MARK + ANCHOR_T_SLIDE
    if t >= T_WEB0:
        wt = t - T_WEB0
        wf = clamp01(wt / 0.3) * clamp01((ANCHOR_T_WEB - wt) / 0.3)
        if wf > 0.01:
            wpos = dict(apos)
            for v in moving:
                wpos[v] = POS_FINAL[v]  # 滑入已完成，四数已在四隅
            wc = dim(GREEN, wf)
            for line in ANCHOR_WEB_LINES:
                for a, b in zip(line, line[1:]):
                    _dash_seg(surf, gpos(wpos[a]), gpos(wpos[b]), wc, 4)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    # 静态数：滑入阶段边锚离位，由下方滑入分支接手；中宫由上方红点呈现，不在此重复绘制
    for v in range(1, 10):
        if v == 5:
            continue
        if in_slide and v in moving:
            continue
        draw_value(surf, v, apos[v], BLUE if v in INNER else GREEN, d(v), alpha=SEMI)
    if t < ANCHOR_T_PAIRS:
        # 中宫流动红晕：贯穿四轮，首尾渐显渐隐
        ft = t / ANCHOR_T_PAIRS
        fade = clamp01(ft * 8) * clamp01((1.0 - ft) * 8)
        for k in range(3):
            ph = ft * 4 * math.pi + k * 2.09
            rr = 46 + 14 * math.sin(ph)
            aa = (0.26 + 0.16 * math.sin(ph + 1.0)) * fade
            if aa > 0.01:
                draw_glow(surf, gpos((0, 0)), int(rr), RED, aa)
        # 当前轮字幕：闪光段与虚线段各有提示，虚线段亮出算式
        i = min(int(t // ANCHOR_CYCLE), len(ANCHOR_LINES) - 1)
        x, y = ANCHOR_LINES[i]
        sub = t - i * ANCHOR_CYCLE
        if sub < ANCHOR_FLASH_PER:
            draw_text(surf, f"对径之对闪光：{d(x)}·{d(y)}，和皆为中宫两倍", 24, TEXT_C,
                      center=(OX, H - 88))
        else:
            draw_text(surf, f"{d(x)} + {d(5)} + {d(y)} = {d(15)}", 30, GOLD,
                      center=(OX, H - 132))
            draw_text(surf, f"对径绿线相连：{d(x)}·{d(5)}·{d(y)}，过中宫", 24, TEXT_C,
                      center=(OX, H - 88))
    elif t < ANCHOR_T_PAIRS + ANCHOR_T_RED:
        # 红线五轮字幕：闪光段报数，虚线段报列与和
        rt = t - ANCHOR_T_PAIRS
        ri = min(int(rt // ANCHOR_RED_CYCLE), len(ANCHOR_RED_ROUNDS) - 1)
        rsub = rt - ri * ANCHOR_RED_CYCLE
        flash_nums, red_lines = ANCHOR_RED_ROUNDS[ri]
        if rsub < ANCHOR_RED_FLASH:
            nums = "·".join(str(d(v)) for v in flash_nums)
            draw_text(surf, f"{nums} 同时闪光", 24, TEXT_C, center=(OX, H - 88))
        elif ri == 0:
            draw_text(surf, f"红线连出：{d(3)}·{d(5)}·{d(7)} 与 {d(1)}·{d(5)}·{d(9)}，和皆为 {d(15)}",
                      24, TEXT_C, center=(OX, H - 88))
        else:
            ln = red_lines[0]
            draw_text(surf, f"红线相连：{d(ln[0])}·{d(ln[1])}·{d(ln[2])}，和为 {d(15)}",
                      24, TEXT_C, center=(OX, H - 88))
    else:
        mt = t - ANCHOR_T_PAIRS - ANCHOR_T_RED
        if mt < 2.0:
            # 隅位先显示坐标文字：淡入、保持约 1.5 秒、淡出
            ma = clamp01(mt / 0.25) * clamp01((2.0 - mt) / 0.25)
            for cx, cy in ANCHOR_CORNERS:
                px, py = gpos((cx, cy))
                draw_text(surf, f"({cx}, {cy})", 22, dim(GOLD, ma), center=(px, py - 26))
            draw_text(surf, "四隅位亮出各自坐标", 24, TEXT_C, center=(OX, H - 88))
        elif mt < ANCHOR_T_MARK:
            # 坐标文字隐去后小红点亮起又隐去，四数在其消失后才出发
            dt_ = mt - 2.0
            da = clamp01(dt_ / 0.4) * clamp01((ANCHOR_T_MARK - 2.0 - dt_) / 0.4)
            if da > 0.01:
                for cx, cy in ANCHOR_CORNERS:
                    px, py = gpos((cx, cy))
                    _aa_circle(surf, px, py, 10, dim(RED, da))
            draw_text(surf, "隅位小红点亮起，隐去后归隅", 24, TEXT_C, center=(OX, H - 88))
        elif mt < ANCHOR_T_MARK + ANCHOR_T_SLIDE:
            # 四二八六同时滑入四隅：如荷叶上的水珠滑动，颜色不变，原位圆盘不消失、随行渐灰
            e = ease_drop(clamp01((mt - ANCHOR_T_MARK) / ANCHOR_T_SLIDE))
            for v in moving:
                oc = BLUE if v in INNER else GREEN
                draw_value(surf, v, apos[v], mix(oc, GRAY, e), d(v),
                           alpha=SEMI, num_alpha=0.0, track=False)
            for v in moving:
                draw_value(surf, v, lerp(apos[v], POS_FINAL[v], e),
                           BLUE if v in INNER else GREEN, d(v), alpha=SEMI)
            draw_text(surf, "四二八六同时滑入四隅，原位渐灰", 24, TEXT_C, center=(OX, H - 88))
        else:
            # 互连成网：四数已归隅，原位灰盘延续，九数绿虚线互连（线已画在圆点底下）
            for v in moving:
                draw_value(surf, v, apos[v], GRAY, d(v), alpha=SEMI, num_alpha=0.0, track=False)
            for v in moving:
                draw_value(surf, v, POS_FINAL[v],
                           BLUE if v in INNER else GREEN, d(v), alpha=SEMI)
            draw_text(surf, f"八线绿虚线全域互联，和皆为 {d(15)}", 24, TEXT_C, center=(OX, H - 88))

def ph_wither(surf, p):
    draw_axes(surf, 1.0)
    draw_dot(surf, 1.0, RED)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    for v in range(1, 10):
        if v == 5:
            continue  # 中宫由上方红点呈现，不随位值变色
        draw_value(surf, v, POS_FINAL[v], BLUE if v in INNER else GREEN, d(v),
                   alpha=SEMI)
    for g in EXT:
        # 归隅途中原位已开始渐灰，此处由半灰续至全灰，中途不消失
        draw_gray_marker(surf, g, SEMI + (1 - SEMI) * ease(p))
    draw_text(surf, "延伸位化为灰，位值归于无", 24, TEXT_C, center=(OX, H - 88), alpha=p)

def ph_verify(surf, p):
    t = ease(p)
    draw_axes(surf, 1.0)
    # 九宫一成立即整批闪切，无高亮过渡：八盘白底黑字，中宫金底黑字
    draw_dot(surf, 1.0, GOLD)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), BLACK, center=(OX, OY - 1))
    for g in EXT:
        draw_gray_marker(surf, g, 1.0)
    for v in range(1, 10):
        if v == 5:
            continue
        draw_value(surf, v, POS_FINAL[v], WHITE, d(v),
                   edge=BLUE if v in INNER else GREEN, num_color=BLACK)
    # 八条线由终局方阵现场算出：三行、三列、两对角，和皆为 15
    inv = {p: v for v, p in POS_FINAL.items()}
    line_pts = [[(-1, -1), (0, -1), (1, -1)], [(-1, 0), (0, 0), (1, 0)], [(-1, 1), (0, 1), (1, 1)],
                [(-1, -1), (-1, 0), (-1, 1)], [(0, -1), (0, 0), (0, 1)], [(1, -1), (1, 0), (1, 1)],
                [(-1, -1), (0, 0), (1, 1)], [(1, -1), (0, 0), (-1, 1)]]
    expr = " = ".join("+".join(str(d(inv[pt])) for pt in pts) for pts in line_pts)
    full_expr = f"{expr} = {d(15)}"
    fit_size = _fit_line_size(full_expr, 24, W - 48)
    draw_text(surf, full_expr, fit_size, GOLD, center=(OX, H - 120), alpha=t)
    draw_text(surf, "平衡性通过，方阵成立", 22, TEXT_C, center=(OX, H - 88), alpha=t)

def _walker_state(dur, seg_t):
    total = len(SEGS) * seg_t
    t = clamp01(dur / total) if total > 0 else 1.0
    idx = dur / seg_t
    si = int(idx)
    frac = idx - si
    if si >= len(SEGS):
        si = len(SEGS) - 1
        frac = 1.0
    return si, frac, t

def draw_walk(surf, dur, seg_t, trail_color, dot_color, base_alpha=1.0):
    si, frac, _ = _walker_state(dur, seg_t)
    # 跑动时整条链路显示，跑完本段链路才消失，下一段随即出现
    # 轨迹宽度约为小黄点半径的一半，黄点青点一致
    a, b = SEGS[si]
    draw_line(surf, a, b, trail_color, 5, 0.9 * base_alpha)
    pos = lerp(gpos(a), gpos(b), frac)
    draw_glow(surf, pos, 10, dot_color, 0.8 * base_alpha)
    _aa_circle(surf, pos[0], pos[1], 11, dot_color)

def ph_soul(surf, p, dur):
    draw_axes(surf, 1.0)
    # 中宫已随九宫成立闪切为金黄；小黄点与链路画在数字圆点之下，只在圆点之间显形
    draw_walk(surf, dur, SEG_T_SLOW, DIM_GOLD, YELLOW)
    for g in EXT:
        draw_gray_marker(surf, g, 1.0)
    draw_dot(surf, 1.0, GOLD)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), BLACK, center=(OX, OY - 1))
    for v in range(1, 10):
        edge = BLUE if v in INNER else GREEN
        if v == 5:
            draw_value(surf, v, POS_FINAL[v], GOLD, d(v), num_color=BLACK)
        else:
            draw_value(surf, v, POS_FINAL[v], WHITE, d(v), edge=edge)
    draw_text(surf, "位值灵魂沿 15 条闭环流转", 22, TEXT_C, center=(OX, H - 88))

def ph_network(surf, p):
    draw_axes(surf, 1.0)
    flash = 0.45 + 0.55 * abs(math.sin(p * math.pi * 3))
    # 金色米字方格：外环顺次相连 + 四条过中宫直线，画在圆点之下
    ring_pts = [POS_FINAL[v] for v in RING] + [POS_FINAL[RING[0]]]
    for i in range(len(ring_pts) - 1):
        draw_line(surf, ring_pts[i], ring_pts[i + 1], GOLD, 2, flash)
    for a, _mid, b in CENTER_LINES:
        draw_line(surf, POS_FINAL[a], POS_FINAL[b], GOLD, 2, flash)
    for g in EXT:
        draw_gray_marker(surf, g, 1.0)
    draw_dot(surf, 1.0, GOLD)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    for v in range(1, 10):
        edge = BLUE if v in INNER else GREEN
        if v == 5:
            draw_value(surf, v, POS_FINAL[v], GOLD, d(v))
        else:
            draw_value(surf, v, POS_FINAL[v], WHITE, d(v), edge=edge)
    draw_text(surf, "全域互联，中宫运转", 22, TEXT_C, center=(OX, H - 88), alpha=flash)

def ph_memwalk(surf, p, dur):
    draw_axes(surf, 1.0)
    # 小青点与链路同样画在圆点之下：只在圆点之间显形，不遮盖任何圆点
    # 全域互联的外框轨迹不带入本环节：小青点跑时画面只剩九宫与链路
    draw_walk(surf, dur, SEG_T_FAST, SOUL, SOUL)
    for g in EXT:
        draw_gray_marker(surf, g, 1.0)
    draw_dot(surf, 1.0, GOLD)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    for v in range(1, 10):
        edge = BLUE if v in INNER else GREEN
        if v == 5:
            draw_value(surf, v, POS_FINAL[v], GOLD, d(v))
        else:
            draw_value(surf, v, POS_FINAL[v], WHITE, d(v), edge=edge)
    draw_text(surf, "回忆：位值灵魂快速重走 15 条链路", 22, TEXT_C, center=(OX, H - 88))

def ph_conv8(surf, p):
    t = ease_suck(p)
    s = absorb_shrink(t)
    draw_axes(surf, 1 - p)
    for g in EXT:
        draw_gray_marker(surf, g, 1.0)
    for v in range(1, 10):
        if v == 5:
            continue
        pos = lerp(POS_FINAL[v], (0, 0), t)
        # 如露珠滑入中宫：全程不透明不渐隐，临近中宫被吸入缩小，不堆积拥挤
        if s > 0.01:
            draw_value(surf, v, pos, WHITE, d(v), r=max(1, int(34 * s)), num_size=int(38 * s))
    # 八数收敛到中宫圆点下方：圆点最后画，盖在收敛数之上
    draw_dot(surf, 1.0, GOLD)
    draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1))
    draw_text(surf, "八数收敛，如露珠滑入中宫合为一体", 22, TEXT_C, center=(OX, H - 88))

def ph_convgray(surf, p):
    t = ease_suck(p)
    for g in EXT:
        pos = lerp(g, (0, 0), t)
        # 灰位同样如露珠滑入中宫：尺寸不变、全程不渐隐，快速被中宫圆点盖住合一
        draw_gray_marker(surf, pos, 1.0)
    # 灰位同样收敛到中宫圆点下方：圆点画在灰位之上
    draw_dot(surf, 1.0, GOLD)
    # 收敛完毕后，中宫数字五渐渐消失
    five_a = 1.0 if t < 0.6 else clamp01(1 - (t - 0.6) / 0.4)
    if five_a > 0.01:
        draw_text(surf, str(d(5)), _fit_num_size(38, d(5)), WHITE, center=(OX, OY - 1), alpha=five_a)
    draw_text(surf, "四个灰位如水般流入中宫，与中宫合一", 22, TEXT_C, center=(OX, H - 88))

def ph_white(surf, p):
    # 中宫归隅后已是金黄，此处由金黄渐白
    if p < 0.7:
        c = mix(GOLD, WHITE, p / 0.7)
    else:
        c = WHITE
    fade = 1.0 if p < 0.75 else 1 - (p - 0.75) / 0.25
    draw_glow(surf, gpos((0, 0)), 30, c, math.sin(clamp01(p / 0.8) * math.pi) * 0.9 * fade)
    draw_dot(surf, fade, c)
    draw_text(surf, "中宫化为纯白，光晕渐暗，归于虚无", 22, TEXT_C,
              center=(OX, H - 88), alpha=fade)

def ph_rest(surf, p):
    pass

# ---------------- 环节表 ----------------
SOUL_DUR = len(SEGS) * SEG_T_SLOW + 1.0      # 中宫已闪切为金，小黄点环节开始即出发
MEM_DUR = SOUL_DUR * 0.15                    # 小青点用时约为小黄点的 15%
SEG_T_FAST = (MEM_DUR - 0.8) / len(SEGS)     # 速度约为小黄点的数倍，非常快

PHASES = [
    ("ripples", 4.5, ph_ripples),
    ("sharpen", 3.0, ph_sharpen),
    ("axes", 2.0, ph_axes),
    ("num5", 1.5, ph_num5),
    ("gen_inner", 6.0, ph_gen_inner),
    ("gen_outer", 6.0, ph_gen_outer),
    ("imbalance", 5.0, ph_imbalance),
    ("pairing", 10.0, ph_pairing),
    ("swap27", 2.27, ph_swap27),
    ("swap49", 2.27, ph_swap49),
    ("t79", 2.36, ph_t79),
    ("t24", 3.14, ph_t24),
    ("anchors", ANCHOR_DUR, ph_anchors),
    ("wither", 3.0, ph_wither),
    ("verify", 5.0, ph_verify),
    ("soul", SOUL_DUR, None),
    ("network", 3.5, ph_network),
    ("memwalk", MEM_DUR, None),
    ("conv8", 3.8, ph_conv8),
    ("convgray", 3.8, ph_convgray),
    ("white", 7.0, ph_white),
    ("rest", 1.2, ph_rest),
]

# ================= 生成原理阅读模块（TAB 切换） =================
DCELL = 56
DOX, DOY = int(W * 0.70), int(H * 0.44)

def dpos(g):
    return (DOX + g[0] * DCELL, DOY - g[1] * DCELL)

def dvalue(surf, v, g, color, r=22, edge=None):
    x, y = dpos(g)
    _aa_circle(surf, x, y, r, color)
    if edge:
        _aa_circle(surf, x, y, r, edge, width=2)
    draw_text(surf, str(d(v)), 20, WHITE, center=(int(x), int(y)))

def dline(surf, ga, gb, color, width=2):
    pygame.draw.line(surf, color, dpos(ga), dpos(gb), width)

def dgridbox(surf):
    x1, y1 = dpos((-1.5, 1.5))
    x2, y2 = dpos((1.5, -1.5))
    for k in (-0.5, 0.5):
        px = DOX + k * DCELL
        pygame.draw.line(surf, GRID_C, (px, y1), (px, y2), 1)
        py = DOY - k * DCELL
        pygame.draw.line(surf, GRID_C, (x1, py), (x2, py), 1)

def _diag_base(surf, with_outer=False, white=False):
    for v in INNER:
        c = WHITE if white else BLUE
        edge = (BLUE if v in INNER else GREEN) if white else None
        dvalue(surf, v, POS_FINAL[v] if white else POS_INIT[v], c, edge=edge)
    if with_outer:
        for v in OUTER:
            c = WHITE if white else GREEN
            edge = (BLUE if v in INNER else GREEN) if white else None
            dvalue(surf, v, POS_FINAL[v] if white else POS_INIT[v], c, edge=edge)
    dvalue(surf, 5, (0, 0), WHITE if white else RED)

def diag_void(surf):
    x, y = dpos((0, 0))
    draw_glow(surf, (x, y), 18, RED, 0.7)
    pygame.draw.circle(surf, RED, (x, y), 20)
    for k in range(8):
        ang = k * math.pi / 4
        px, py = DOX + 2.2 * math.cos(ang) * DCELL, DOY - 2.2 * math.sin(ang) * DCELL
        pygame.draw.line(surf, (70, 50, 50), (x, y), (int(px), int(py)), 1)
        pygame.draw.circle(surf, (110, 70, 70), (int(px), int(py)), 5)

def diag_cross(surf):
    _diag_base(surf)

def diag_extend(surf):
    _diag_base(surf, with_outer=True)

def diag_imbalance(surf):
    _diag_base(surf, with_outer=True)
    dline(surf, (0, -2), (0, 2), (150, 60, 55))
    dline(surf, (-2, 0), (2, 0), (150, 60, 55))
    for m, g in zip((1, 2, 3, 4), ((0, -2.6), (0, 2.6), (-2.6, 0), (2.6, 0))):
        draw_text(surf, str(d(10 + 2 * m)), 20, (235, 120, 100), center=dpos(g))

def diag_seesaw(surf):
    _diag_base(surf, with_outer=True)
    for x, y in SEESAW:
        dline(surf, POS_INIT[x], POS_INIT[y], GOLD)
        mx, my = dpos(lerp(POS_INIT[x], POS_INIT[y], 0.5))
        draw_text(surf, f"{d(x)}↔{d(y)}", 18, GOLD, center=(int(mx), int(my) - 14))

def diag_swap(surf):
    _diag_base(surf, with_outer=True)
    for va, vb in ((2, 7), (4, 9)):
        dline(surf, POS_INIT[va], POS_INIT[vb], GOLD, 2)
    draw_text(surf, "2↔7 先 · 4↔9 后", 18, GOLD, center=(DOX, DOY + int(DCELL * 3.1)))

def diag_corners(surf):
    dgridbox(surf)
    for v in range(1, 10):
        if v in (2, 4, 6, 8):
            c = GOLD
        elif v in INNER:
            c = BLUE
        elif v in OUTER:
            c = GREEN
        else:
            c = RED
        dvalue(surf, v, POS_FINAL[v], c)

def diag_verify(surf):
    dgridbox(surf)
    for v in range(1, 10):
        dvalue(surf, v, POS_FINAL[v], WHITE, edge=BLUE if v in INNER else GREEN)
    dline(surf, (-1, -1), (1, 1), DIM_GOLD, 1)
    dline(surf, (1, -1), (-1, 1), DIM_GOLD, 1)

def diag_chains(surf):
    diag_verify(surf)
    for ga, gb in SEGS[::9]:
        dline(surf, ga, gb, DIM_GOLD, 1)
    draw_text(surf, "15 条闭环", 18, GOLD, center=(DOX, DOY + int(DCELL * 3.1)))

def diag_seed(surf):
    x, y = dpos((0, 0))
    draw_glow(surf, (x, y), 26, WHITE, 0.8)
    pygame.draw.circle(surf, WHITE, (x, y), 20)

PAGES = [
    ("序 · 虚无生位", [
        "万物之前，唯有虚无。",
        "虚无中诞生一个能影响八方的中心——位。",
        "它生于虚无，故又称「零」，",
        "坐标 (0,0)，居于中心。",
        "位要覆盖八方，值的覆盖范围",
        "靠增减偏移反求，",
        "因而中宫最小位值只能是 5。",
    ], diag_void),
    ("减量 · 生四正", [
        "中宫以自身减量偏移，",
        "优先赋值四正位：",
        "5−4=1 落 (0,−1)",
        "5−3=2 落 (0,1)",
        "5−2=3 落 (−1,0)",
        "5−1=4 落 (1,0)",
        "注意：偏移量不能 ≥ 本位值。",
    ], diag_cross),
    ("增量 · 生四隅", [
        "中宫再以正位值为增量向外延伸：",
        "m 在 p，则 5+m 在 2p。",
        "1 生 6，2 生 7，",
        "3 生 8，4 生 9。",
        "一半减量、一半增量，",
        "所生之数才能成对契合，",
        "形成稳定的平衡结构。",
    ], diag_extend),
    ("失衡", [
        "八数初成，四线失衡：",
        "1+5+6=12   2+5+7=14",
        "3+5+8=16   4+5+9=18",
        "皆不等于 15。",
        "总量是够的，",
        "只是偏得不对称——",
        "需要重新排布。",
    ], diag_imbalance),
    ("跷跷板 · 配对", [
        "以中宫为支点：",
        "低于中宫的减量，",
        "必配高于中宫的等量增量。",
        "1↔9  3↔7  6↔4  8↔2",
        "每对之和恒为 2×5。",
    ], diag_seesaw),
    ("换位 · 转移", [
        "二七先换，四九后换，",
        "双方同时滑到对方坐标。",
        "7、9 转入对向正位，",
        "2、4 因果相随转移。",
    ], diag_swap),
    ("边锚 · 红晕归隅", [
        "四组平衡数中重复的",
        "2、4、6、8 是四个边锚。",
        "边锚的隅位 =",
        "所属两条支点线的交点。",
        "红晕闪光后，四数同时滑入四隅。",
    ], diag_corners),
    ("归位 · 验证", [
        "八数归位，方阵成立。",
        "三行、三列、两对角，",
        "八线之和皆为 15。",
        "位值转白表示稳固，",
        "蓝绿边缘保留生成的起源。",
    ], diag_verify),
    ("灵魂 · 闭环", [
        "值本体稳固，含义如灵魂",
        "离体踩跳：c = a ± b。",
        "基础闭环共 15 条，",
        "由四组增量对组合而成。",
        "每条链路蓝边数 = 绿边数，",
        "平衡贯穿始终。",
    ], diag_chains),
    ("收敛 · 归一", [
        "流转完成，位值收敛归中宫，",
        "四个延伸位随之合一。",
        "中宫化为纯白，光晕渐暗，",
        "归于虚无——",
        "成为虚空中的种子，",
        "等待下一次循环。",
    ], diag_seed),
]

def render_principle(surf, page_idx):
    surf.fill(BLACK)
    title, body, diag = PAGES[page_idx]
    draw_text(surf, "生成原理", 26, GOLD, topleft=(40, 36), bold=True)
    draw_text(surf, f"第 {page_idx + 1}/{len(PAGES)} 页", 20, TEXT_C, topright=(W - 40, 40))
    draw_text(surf, title, 30, WHITE, topleft=(40, 104), bold=True)
    y = 176
    for line in body:
        draw_text(surf, line, 22, TEXT_C, topleft=(48, y))
        y += 38
    diag(surf)
    pygame.draw.line(surf, (40, 42, 52), (0, H - 56), (W, H - 56), 1)
    draw_text(surf, "模块：生成原理", 24, WHITE, topleft=(24, H - 46))
    draw_text(surf, "TAB 返回动画 · ← → 翻页 · C 自检", 18, (120, 124, 136), topright=(W - 24, H - 44))

# ---------------- 自检模块 ----------------
def run_selfcheck():
    """依据理论原文逐项自检。返回 (结果行列表, 是否全部通过)，每行为 (通过?, 文本)。"""
    rows = []
    def add(ok, text):
        rows.append((bool(ok), text))

    n = N
    # 一、初局九数站位：中宫减量生四正，以正位为增量延伸生四隅
    exp_init = {5: (0, 0), 1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0),
                6: (0, -2), 7: (0, 2), 8: (-2, 0), 9: (2, 0)}
    bad = [v for v in sorted(exp_init) if POS_INIT[v] != exp_init[v]]
    add(not bad, "初局站位：中宫减量生四正、增量延伸生四隅"
        + ("" if not bad else f"　不符：{bad}"))

    # 二、终局九数站位：跷跷板换位（二七先、四九后）+ 边锚归隅
    exp_final = dict(exp_init)
    exp_final.update({7: (1, 0), 9: (0, 1),
                      2: (1, 1), 4: (-1, 1), 6: (1, -1), 8: (-1, -1)})
    bad = [v for v in sorted(exp_final) if POS_FINAL[v] != exp_final[v]]
    add(not bad, "终局站位：二七先换、四九后换、边锚归隅"
        + ("" if not bad else f"　不符：{bad}"))

    # 三、八线幻和 = 15n（三横三纵两对角，按显示值）
    inv = {p: d(v) for v, p in POS_FINAL.items()}
    lines = [[inv[(x, y)] for x in (-1, 0, 1)] for y in (-1, 0, 1)]
    lines += [[inv[(x, y)] for y in (-1, 0, 1)] for x in (-1, 0, 1)]
    lines.append([inv[(-1, -1)], inv[(0, 0)], inv[(1, 1)]])
    lines.append([inv[(-1, 1)], inv[(0, 0)], inv[(1, -1)]])
    bad = [s for s in lines if sum(s) != 15 * n]
    add(not bad, f"八线幻和 = {15 * n}（三横三纵两对角）"
        + ("" if not bad else f"　不符：{bad}"))

    # 四、对径和 = 10n（过中宫四组）
    bad = [p for p in ((0, -1), (-1, 0), (1, 1), (-1, 1))
           if inv[p] + inv[(-p[0], -p[1])] != 10 * n]
    add(not bad, f"对径和 = {10 * n}（过中宫四组）"
        + ("" if not bad else f"　不符：{bad}"))

    # 五、15 条灵魂闭环：逐跳 c = a ± b（踩点为增减量），首尾闭合
    add(len(CHAINS) == 15, f"基础闭环共 {len(CHAINS)} 条（应为 15）")
    for idx, ch in enumerate(CHAINS, 1):
        errs = []
        if len(ch) % 2 == 0:
            errs.append("长度为偶数")
        else:
            if ch[0] != ch[-1]:
                errs.append(f"未闭合（尾 {ch[-1]} ≠ 头 {ch[0]}）")
            for i in range(0, len(ch) - 2, 2):
                a, b, c = ch[i], ch[i + 1], ch[i + 2]
                if c != a + b and c != a - b:
                    errs.append(f"第 {i // 2 + 1} 跳 {a}→{c}（踩 {b}）不满足 c = a ± b")
                    break
        add(not errs, f"闭环{idx:>2}：{'→'.join(str(v) for v in ch[::2])}"
            + ("" if not errs else f"　{errs[0]}"))
    return rows, all(ok for ok, _ in rows)


_MEDICAL_WOKEN = ""   # 已唤醒过的最高级别：""=未唤醒 / "healthy"=健康上报 / "alert"=异常诊断
_MEDICAL_NOTE = ""       # 最近一次唤醒的真实结果——拦截也要留痕，面板如实显示
_MEDICAL_DIR = os.path.dirname(os.path.abspath(__file__))
MEDICAL_SCRIPT = os.path.join(_MEDICAL_DIR, "医疗仓.py")
MEDICAL_ENGINE_FILE = os.path.join(_MEDICAL_DIR, "健康检查.py")

# 医疗仓.py 的 SHA-256 基线：信任链的第一环。唤醒前先核对它，
# 不符就拒绝执行——否则被调包的诊断脚本照样能写出「健康」报告。
# 规范化：计算时先把本文件里的医疗仓哈希常量清空，避免改基线改变自己的哈希。
# 合法修改医疗仓后运行 `python3 刷新基线.py` 重算，不要手改。
MEDICAL_SHA256 = "e41964e7f896f1e59c2c30a58a8e22e7287c01ccbe1b9eef556a97843e89fb47"
_MEDICAL_VERIFIED = None   # None=未核对 / True=一致 / False=不一致（拒绝执行）
_MEDICAL_VERIFY_NOTE = ""

# 诊断脚本的 AST 安检：医疗仓.py 会以真进程跑、健康检查.py 会被医疗仓
# 普通 import——它们和扩展一样是同目录可替换的 .py，信任等级相同，
# 逃逸类模式（dunder 属性/下标、动态执行、命名空间抓取）必须过同一道安检。
# 与扩展滤网的差别：open / subprocess 对诊断者是本职工具，不在禁止之列。
_DIAG_FORBIDDEN_CALLS = {"compile", "eval", "exec", "__import__",
                         "globals", "vars", "locals"}


def _diag_ast_check(src):
    """诊断脚本静态安检。返回 None 或 (行号, 原因)。

    __name__ 放行：type(e).__name__ 取异常名是诊断报告的常规写法，
    结果是字符串，不构成逃逸跳板；其余双下划线属性一律拦。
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
            if name in _DIAG_FORBIDDEN_CALLS:
                return (getattr(node, "lineno", 0), f"禁止调用 {name!r}")
    return None


def _sha256_redacted(path, own_const):
    """算文件哈希，但先把该文件自身的基线常量值清空。

    主程序内嵌医疗仓哈希、医疗仓内嵌主程序哈希，互为锚点。若不规范化，
    改一个哈希常量就会改变另一个文件算出的哈希，永远对不上。
    只清空常量值，不删行——行数、结构仍参与哈希。
    """
    import hashlib
    import re
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    src = re.sub(r'^(' + own_const + r'\s*=\s*)"[0-9a-f]*"', r'\1""',
                 src, flags=re.M)
    return hashlib.sha256(src.encode("utf-8")).hexdigest()


def verify_medical_integrity():
    """核对医疗仓.py 是否与内置基线一致。返回 (是否一致, 说明)。"""
    global _MEDICAL_VERIFIED, _MEDICAL_VERIFY_NOTE
    if _MEDICAL_VERIFIED is not None:
        return _MEDICAL_VERIFIED, _MEDICAL_VERIFY_NOTE
    if not os.path.exists(MEDICAL_SCRIPT):
        _MEDICAL_VERIFIED, _MEDICAL_VERIFY_NOTE = False, "医疗仓脚本未找到"
        return _MEDICAL_VERIFIED, _MEDICAL_VERIFY_NOTE
    try:
        digest = _sha256_redacted(MEDICAL_SCRIPT, "MAIN_SHA256")
    except Exception as e:
        _MEDICAL_VERIFIED = False
        _MEDICAL_VERIFY_NOTE = f"医疗仓哈希无法计算（{type(e).__name__}）"
        return _MEDICAL_VERIFIED, _MEDICAL_VERIFY_NOTE
    _MEDICAL_VERIFIED = (digest == MEDICAL_SHA256)
    _MEDICAL_VERIFY_NOTE = ("" if _MEDICAL_VERIFIED else
                            "医疗仓哈希与基线不符，诊断已拒绝执行；"
                            "若刚合法修改过，请运行 python3 刷新基线.py")
    return _MEDICAL_VERIFIED, _MEDICAL_VERIFY_NOTE


def wake_medical(alert=False):
    """自检或通信层联动医疗仓：健康上报归档，异常静默诊断（后台扫描 + 出报告）。

    分区巡检的每一次自检都上报——健康记录也是病史，时间树要能看出
    「一直健康」还是「时好时坏」。唤醒分两级：healthy（健康上报）只
    唤醒一次；alert（异常诊断）可覆盖 healthy 再唤醒一次——健康归档后
    若出了事，医疗仓必须知道。alert 之后不再重复，避免反复起子进程。

    只读诊断，绝不改写源码；脚本缺失、依赖缺失、子进程失败一律吞掉，
    本体照常运行——这是「本体不被外挂拖垮」原则的延伸。
    但「吞掉」不等于「装作没发生」：每种结局都写进 _MEDICAL_NOTE，
    自检面板与通信窗口如实显示——拦截不留痕，用户会以为诊断在照常跑。
    """
    global _MEDICAL_WOKEN, _MEDICAL_NOTE
    level = "alert" if alert else "healthy"
    if _MEDICAL_WOKEN == "alert" or (level == "healthy" and _MEDICAL_WOKEN):
        return
    _MEDICAL_WOKEN = level
    try:
        script = MEDICAL_SCRIPT
        if not os.path.exists(script):
            _MEDICAL_NOTE = "医疗仓脚本未找到，本次诊断未执行"
            return
        ok, why = verify_medical_integrity()   # 先核对哈希：信任链第一环
        if not ok:
            _MEDICAL_NOTE = why[:60]
            return
        with open(script, "r", encoding="utf-8") as f:
            diag_err = _diag_ast_check(f.read())
        if diag_err:   # 哈希对得上仍过一遍安检：防同源但结构异常的脚本
            _lineno, _reason = diag_err
            _MEDICAL_NOTE = (f"医疗仓未通过安检（第 {_lineno} 行：{_reason}），"
                             "诊断已拒绝执行")[:60]
            return
        kw = ({"creationflags": 0x08000000} if os.name == "nt"
              else {"start_new_session": True})
        subprocess.Popen([sys.executable, script, "--auto"],
                         cwd=os.path.dirname(script),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        if level == "healthy":
            _MEDICAL_NOTE = "健康记录已上报归档（医疗仓归档/ 下按日留痕）"
        else:
            _MEDICAL_NOTE = "已静默唤醒医疗仓诊断（报告：医疗仓_报告.md，另存归档）"
    except Exception as e:
        _MEDICAL_NOTE = f"医疗仓唤醒失败（{type(e).__name__}），本次诊断未执行"


def render_selfcheck(surf, rows, ok_all):
    panel = pygame.Rect(40, 46, W - 80, H - 120)
    pygame.draw.rect(surf, (14, 16, 22), panel)
    pygame.draw.rect(surf, GREEN if ok_all else RED, panel, 2)
    draw_text(surf, "自检 · 依据理论原文逐项核对", 26, GOLD,
              topleft=(panel.x + 24, panel.y + 16), bold=True)
    verdict = "全部通过" if ok_all else "存在不符项"
    draw_text(surf, verdict, 26, GREEN if ok_all else RED,
              topright=(panel.right - 24, panel.y + 18), bold=True)
    if not ok_all:
        note = _MEDICAL_NOTE or "已静默唤醒医疗仓诊断（报告：医疗仓_报告.md）"
        note_color = (235, 180, 110) if note.startswith("已静默唤醒") else RED
        draw_text(surf, note, 17, note_color,
                  topleft=(panel.x + 24, panel.y + 48))
    elif _MEDICAL_VERIFIED is False:
        draw_text(surf, _MEDICAL_VERIFY_NOTE, 17, RED,
                  topleft=(panel.x + 24, panel.y + 48))
    elif _MEDICAL_WOKEN == "healthy":
        draw_text(surf, "健康记录已上报医疗仓归档（时间树留痕）", 17, (110, 190, 140),
                  topleft=(panel.x + 24, panel.y + 48))
    y = panel.y + 66
    for ok, text in rows:
        draw_text(surf, "√" if ok else "×", 20, GREEN if ok else RED,
                  topleft=(panel.x + 24, y))
        draw_text(surf, text, 19, TEXT_C if ok else RED,
                  topleft=(panel.x + 56, y))
        y += 27
    draw_text(surf, "C / ESC 关闭", 18, (120, 124, 136),
              topright=(panel.right - 24, panel.bottom - 34))

# ---------------- 守护层（自愈模块） ----------------
# 不改动任何理论代码：运行中若某环节渲染出错，先重置重试；
# 连续出错则将该环节隔离、换上安全画面，动画整体继续运行。
class Guardian:
    def __init__(self):
        self.repairs = 0          # 累计修复次数
        self.quarantine = set()   # 已隔离的环节
        self.fail_counts = {}
        self.last_msg = ""
        self.msg_t = 0.0

    def note(self, msg):
        self.repairs += 1
        self.last_msg = msg
        self.msg_t = 4.0

    def on_error(self, key):
        """环节出错时调用：返回 True 表示已隔离。"""
        self.fail_counts[key] = self.fail_counts.get(key, 0) + 1
        if self.fail_counts[key] >= 3:
            self.quarantine.add(key)
            self.note(f"「{TITLES[PHASE_KEYS.index(key)]}」连续异常，已隔离并启用安全画面")
            return True
        self.note(f"「{TITLES[PHASE_KEYS.index(key)]}」出现异常，已重置重试（{self.fail_counts[key]}/3）")
        return False


PHASE_KEYS = [ph[0] for ph in PHASES]


class PositionGuard:
    """位置纠偏守卫（守护层第二道防线）：只守硬不变量，不自造规则。

    阈值由健康代码实测定标（SMOKE=1，40 倍速）：
      健康中段最大位移 0.9676（t24 ease 峰值）、边界最大 0.4298（t79→t24）；
      真瞬移 ≈1.20（t24→anchors 边界）。
    硬不变量：不瞬移（双阈值限幅）、不出界（钳回安全范围）、
    稳态环节归位（偏离终位则吸附）。过渡环节只记录、不纠偏——
    中间轨迹是理论设计，缺权威预期就不擅自判断。
    """

    TELEPORT_MAX = 1.15
    BOUNDARY_MAX = 0.70
    GRID_BOUND = 2.6
    FINAL_TOL = 0.4
    STABLE_PHASES = {"verify", "soul", "network", "memwalk"}

    def __init__(self, pos_final, phase_keys):
        self.pos_final = pos_final
        self.phase_keys = phase_keys
        self.last = {}
        self.last_phase = {}
        self.phase = None
        self.repairs = 0
        self.violations = []
        self.active = False

    def set_phase(self, key):
        if key == self.phase:
            return
        try:
            new_idx = self.phase_keys.index(key)
            old_idx = self.phase_keys.index(self.phase) if self.phase is not None else -1
            if new_idx <= old_idx:      # 循环 wrap 或 R 重播：清空历史防误报
                self.last.clear()
                self.last_phase.clear()
        except ValueError:              # 非动画环节（原理页等）：清空历史
            self.last.clear()
            self.last_phase.clear()
        self.phase = key

    def _report(self, kind, v, frm, to):
        self.violations.append((self.phase, kind, v, frm, to))
        if len(self.violations) > 200:
            self.violations.pop(0)

    def correct(self, v, g):
        gx, gy = float(g[0]), float(g[1])
        # 1) 出界钳制
        cx = max(-self.GRID_BOUND, min(self.GRID_BOUND, gx))
        cy = max(-self.GRID_BOUND, min(self.GRID_BOUND, gy))
        if (cx, cy) != (gx, gy):
            self._report("out_of_bounds", v, (gx, gy), (cx, cy))
            self.repairs += 1
        gx, gy = cx, cy
        # 2) 瞬移限幅（边界首帧紧阈值，中段松阈值）
        if v in self.last:
            lx, ly = self.last[v]
            dx, dy = gx - lx, gy - ly
            dist = math.hypot(dx, dy)
            limit = self.BOUNDARY_MAX if self.last_phase.get(v) != self.phase else self.TELEPORT_MAX
            if dist > limit:
                k = limit / dist
                gx, gy = lx + dx * k, ly + dy * k
                self._report("teleport_clamped", v, (lx, ly), (gx, gy))
                self.repairs += 1
        # 3) 稳态环节归位
        if self.phase in self.STABLE_PHASES and v in self.pos_final:
            fx, fy = self.pos_final[v]
            if math.hypot(gx - fx, gy - fy) > self.FINAL_TOL:
                self._report("final_snap", v, (gx, gy), (fx, fy))
                gx, gy = float(fx), float(fy)
                self.repairs += 1
        self.last[v] = (gx, gy)
        self.last_phase[v] = self.phase
        return (gx, gy)


_POS_GUARD = None   # main() 启动时创建：PositionGuard(POS_FINAL, PHASE_KEYS)


def render_safe(surf, key):
    """被隔离环节的安全画面。"""
    surf.fill(BLACK)
    draw_text(surf, "守护层 · 安全画面", 30, GOLD, center=(W // 2, H // 2 - 40), bold=True)
    draw_text(surf, f"环节「{TITLES[PHASE_KEYS.index(key)]}」出现异常，已自动隔离", 22, TEXT_C,
              center=(W // 2, H // 2 + 10))
    draw_text(surf, "动画将继续运行，其余环节不受影响", 20, (120, 124, 136),
              center=(W // 2, H // 2 + 50))


def guardian_status(g):
    total = g.repairs + (_POS_GUARD.repairs if _POS_GUARD else 0)
    if total == 0:
        return "守护层：正常", (110, 190, 140)
    return f"守护层：已修复 {total} 次", GOLD


# ---------------- 扩展层（外置拓展模块，可选） ----------------
# 同目录下的可选外挂模块，逐个独立沙箱加载；任一个缺失/出错都不影响本体。
EXT_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXT_MODULES = ["幻方扩展.py", "幻方哲思.py"]
EXT_STATUS = []          # 每个模块一条状态记录，供开发者面板展示
_ext_current = None      # 正在加载的模块记录：滤网拦截写入这里

# ---------------- 安全滤网 ----------------
# 扩展是外来代码，注册内容先过安检再进门：
#   1) 结构审查：环节名格式、时长范围、数量上限；
#   2) 试渲染：每个新环节离屏画一帧，画不了的剔除；
#   3) 全程记录：拦截项写入 _ext_current["blocked"]，开发者面板可见。
EXT_LIMITS = {
    "max_phases": 8,      # 扩展环节总数上限
    "max_overlays": 4,    # 画面叠加上限
    "max_keys": 8,        # 自定义按键上限
    "max_nodes": 8,       # 通信节点总数上限
    "max_task_keys": 16,  # 通信任务参数键数上限
    "dur_min": 0.1,       # 环节时长下限（秒）
    "dur_max": 120.0,     # 环节时长上限（秒）
}

# 本体已占用的快捷键：扩展再绑定同一个键会被拦下，
# 否则同一个键要么被本体先吃掉、要么互相抢事件，静默失灵。
RESERVED_KEYS = {
    pygame.K_ESCAPE: "ESC", pygame.K_TAB: "TAB", pygame.K_SPACE: "空格",
    pygame.K_RETURN: "回车", pygame.K_BACKSPACE: "退格",
    pygame.K_LEFT: "←", pygame.K_RIGHT: "→",
    pygame.K_c: "C", pygame.K_d: "D", pygame.K_e: "E", pygame.K_g: "G",
    pygame.K_h: "H", pygame.K_m: "M", pygame.K_n: "N", pygame.K_r: "R",
}


def ext_safety_check_phase(api, key, duration):
    """环节注册前的安检。返回 None 表示放行，返回字符串表示拦截原因。"""
    if not (isinstance(key, str) and key and key.replace("_", "").isalnum()):
        return f"环节名 {key!r} 格式不合规（仅限字母数字下划线）"
    if not isinstance(duration, (int, float)) or not (
            EXT_LIMITS["dur_min"] <= duration <= EXT_LIMITS["dur_max"]):
        return (f"环节 {key} 时长 {duration} 超出 "
                f"[{EXT_LIMITS['dur_min']}, {EXT_LIMITS['dur_max']}] 秒")
    if len(api.phases_added) >= EXT_LIMITS["max_phases"]:
        return f"扩展环节数已达上限 {EXT_LIMITS['max_phases']} 个"
    return None


def ext_safety_try_render(key, fn):
    """离屏试渲染一帧，画不了就拦下。返回 None 或错误摘要。"""
    try:
        surf = pygame.Surface((W, H))
        fn(surf, 0.5)
        return None
    except Exception as e:
        return f"环节 {key} 试渲染失败：{type(e).__name__}: {e}"


# ---------------- 本体隔离（防扩展伸手碰本体） ----------------
# 三层防护：
# 1) AST 静态安检：exec 之前先 parse AST，禁止访问任何双下划线属性
#    （__class__ / __bases__ / __globals__ 等逃逸跳板），禁止显式调用
#    compile / eval / exec / __import__ / globals / vars / locals，并拦截
#    以字符串常量下标取双下划线键的写法（如 globals()["__builtins__"]——
#    下标访问不是属性访问，AST 的 Attribute 检查抓不到，须单独拦）。
#    这是第一道门，写得再绕的逃逸代码在语法层面就被拦下。
# 2) 受限执行命名空间：扩展在隔离的 __builtins__ 里运行，只开放画图与
#    数学类模块；内建白名单不含 getattr / setattr / compile / exec / eval /
#    open / __import__（__import__ 被替换成下面的白名单函数）。
# 3) 完整性巡检：加载前后给本体关键数据拍快照，核对理论环节、站位表
#    是否被调包；发现篡改立即恢复原样并记录在案。
#
# 已知边界（AST 层做不到的，诚实记下）：
# · 装饰器、类体内经字符串构造的代码路径、函数默认参数里的表达式，
#   AST 遍历覆盖不全；扩展若定义 __getattr__ 之类的魔法方法名，
#   「定义名字」不算属性访问，安检看不到。
# · 白名单模块自身的 IO 能力未限制：如 pygame.image.load 可读任意
#   路径文件——直接系统调用（open/os/sys）被禁，但白名单大对象
#   自带读写原语，等于门上贴了告示而非没有门。
# · Python 的 exec 沙箱没有绝对安全上限——恶意作者总有办法绕过。
# 这三层是把"防误不防恶意"提升到"防常规恶意代码"的级别；若要硬防，
# 得用 subprocess 进程隔离 + 消息接口，代价很大。
_EXT_SAFE_MODULES = {"math", "pygame", "random", "time", "json", "colorsys",
                     "statistics", "decimal", "fractions"}

# AST 安检禁止的节点名（双下划线属性访问）
_EXT_DUNDER_PREFIX = "__"
# 显式禁止调用的函数名（即使白名单里没有也双保险）。
# globals/vars/locals 拿到的是真实命名空间字典，可经下标取 __builtins__ 逃逸。
_EXT_FORBIDDEN_CALLS = {"compile", "eval", "exec", "__import__", "open",
                        "input", "__build_class__",
                        "globals", "vars", "locals"}


def _ext_safe_import(name, *args, **kwargs):
    if name.split(".")[0] in _EXT_SAFE_MODULES:
        return __import__(name, *args, **kwargs)
    raise ImportError(f"安全滤网：扩展不允许导入 {name!r}（仅开放画图与数学类模块）")


def _ext_ast_check(src):
    """exec 前静态安检：禁止 dunder 属性访问 + 禁止危险内建调用。

    返回 None 表示通过，否则返回 (行号, 原因) 元组。
    """
    import ast as _ast
    try:
        tree = _ast.parse(src)
    except SyntaxError as e:
        return (e.lineno or 0, f"语法错误：{e.msg}")

    for node in _ast.walk(tree):
        # 禁止任何 obj.__xxx__ 属性访问（封闭 __class__/__globals__ 等跳板）
        if isinstance(node, _ast.Attribute):
            attr = node.attr
            if attr.startswith(_EXT_DUNDER_PREFIX) and attr.endswith(_EXT_DUNDER_PREFIX):
                return (getattr(node, "lineno", 0),
                        f"禁止访问双下划线属性 {attr!r}（安全滤网）")
        # 禁止字符串常量下标取双下划线键：globals()["__builtins__"] 这类
        # 下标访问不是属性访问，Attribute 检查抓不到，须单独拦
        if isinstance(node, _ast.Subscript):
            sl = node.slice
            if (isinstance(sl, _ast.Constant) and isinstance(sl.value, str)
                    and sl.value.startswith(_EXT_DUNDER_PREFIX)
                    and sl.value.endswith(_EXT_DUNDER_PREFIX)):
                return (getattr(node, "lineno", 0),
                        f"禁止以下标访问双下划线键 {sl.value!r}（安全滤网）")
        # 禁止显式调用 compile / eval / exec / open / __import__ 等
        if isinstance(node, _ast.Call):
            fn = node.func
            name = None
            if isinstance(fn, _ast.Name):
                name = fn.id
            elif isinstance(fn, _ast.Attribute):
                name = fn.attr
            if name in _EXT_FORBIDDEN_CALLS:
                return (getattr(node, "lineno", 0),
                        f"禁止调用 {name!r}（安全滤网）")
            # 链式 getattr() 调用：getattr(x, '__class__') → 同样拦截
            if name == "getattr":
                # 检查位置参数里有没有以 __ 开头的字符串常量
                for arg in node.args[1:]:  # 跳过第一个参数（对象本身）
                    if isinstance(arg, _ast.Constant) and isinstance(arg.value, str):
                        if (arg.value.startswith(_EXT_DUNDER_PREFIX)
                                and arg.value.endswith(_EXT_DUNDER_PREFIX)):
                            return (getattr(node, "lineno", 0),
                                    f"禁止通过 getattr 访问双下划线属性 {arg.value!r}")
            if name == "setattr":
                for arg in node.args[1:]:
                    if isinstance(arg, _ast.Constant) and isinstance(arg.value, str):
                        if (arg.value.startswith(_EXT_DUNDER_PREFIX)
                                and arg.value.endswith(_EXT_DUNDER_PREFIX)):
                            return (getattr(node, "lineno", 0),
                                    f"禁止通过 setattr 操作双下划线属性 {arg.value!r}")
    return None


_SAFE_BUILTIN_NAMES = (
    "__build_class__", "abs", "all", "any", "bool", "bytes", "callable", "chr",
    "dict", "divmod", "enumerate", "filter", "float", "format", "frozenset",
    # 注意：不包含 getattr / setattr —— 这俩是逃逸跳板，AST 层也禁
    "hasattr", "hash", "hex", "int", "isinstance", "issubclass",
    "iter", "len", "list", "map", "max", "min", "next", "oct", "ord", "pow",
    "range", "repr", "reversed", "round", "set", "slice", "sorted",
    "str", "sum", "tuple", "type", "zip", "print",
    "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
    "ZeroDivisionError", "ArithmeticError", "RuntimeError", "StopIteration",
    "AttributeError", "NameError", "ImportError", "OSError",
)


def _ext_make_sandbox():
    """构造扩展的隔离命名空间：受限内建 + 白名单 import。"""
    import builtins as _b
    safe = {n: getattr(_b, n) for n in _SAFE_BUILTIN_NAMES if hasattr(_b, n)}
    safe["__import__"] = _ext_safe_import
    return {"__builtins__": safe, "__name__": "huanfang_extension"}


def _ext_snapshot():
    """本体关键数据快照（加载扩展前拍）。"""
    return {
        "phases": list(PHASES),
        "titles": dict(zip(PHASE_KEYS, TITLES)),
        "pos_init": dict(POS_INIT),
        "pos_final": dict(POS_FINAL),
    }


def _ext_restore(snap, api):
    """发现篡改后恢复本体原样，并记录在案。"""
    title_map = dict(snap["titles"])
    title_map.update(dict(api.phases_added))
    for key, dur, fn in snap["phases"]:
        cur = next((p for p in PHASES if p[0] == key), None)
        if cur is None or cur[2] is not fn or cur[1] != dur:
            if cur is not None:
                PHASES[PHASES.index(cur)] = (key, dur, fn)
            else:
                PHASES.append((key, dur, fn))
            _ext_current["blocked"].append((f"环节 {key}", "检测到扩展篡改，已恢复本体原样"))
    PHASE_KEYS[:] = [p[0] for p in PHASES]
    TITLES[:] = [title_map.get(p[0], p[0]) for p in PHASES]
    for name, snapd in (("POS_INIT", snap["pos_init"]), ("POS_FINAL", snap["pos_final"])):
        d = globals()[name]
        if d != snapd:
            d.clear()
            d.update(snapd)
            _ext_current["blocked"].append((name, "检测到扩展篡改，已恢复本体原样"))


def _ext_verify_integrity(snap, api):
    """加载后巡检：本体关键数据是否被调包。"""
    for key, dur, fn in snap["phases"]:
        cur = next((p for p in PHASES if p[0] == key), None)
        if cur is None or cur[2] is not fn or cur[1] != dur:
            _ext_restore(snap, api)
            return
    for name, snapd in (("POS_INIT", snap["pos_init"]), ("POS_FINAL", snap["pos_final"])):
        if globals()[name] != snapd:
            _ext_restore(snap, api)
            return


class ExtensionAPI:
    """交给扩展文件的接口。扩展在 register(api) 里用它注册内容。

    - api.add_phase(key, 标题, 时长秒, 绘制函数, index=None)
      新增一个动画环节；绘制函数签名为 fn(surf, p)，p 为 0→1 的进度。
      index 省略时追加到流程末尾。理论环节一个都不许覆盖，重名即报错。
    - api.add_overlay(fn)：每帧叠加绘制 fn(surf, info)，info 含当前环节等。
    - api.bind_key(keycode, fn)：注册自定义按键，fn() 在按下时被调用；
      与本体快捷键冲突、或同一模块重复绑定同一个键，会被拦下并记录。
    - api.notify(text)：在底部提示区显示一条状态（可选，2 秒自动消失）。
    - 只读工具：api.W/H/OX/OY、api.gpos、api.draw_text、api.draw_glow、
      api.d(v)（显示值换算）、api.get_n()（当前倍数 N）。
    """

    def __init__(self):
        self.phases_added = []   # (key, title)
        self.overlays = []       # [fn(surf, info)]
        self.extra_keys = {}     # {keycode: (fn(), modes_tuple)}
        self.notice = None       # 待显示的状态提示，由主循环取走

    def add_phase(self, key, title, duration, fn, index=None):
        # 安全滤网：结构审查
        reason = ext_safety_check_phase(self, key, duration)
        if reason:
            _ext_current["blocked"].append((f"环节 {key}", reason))
            return False
        if key in PHASE_KEYS:
            _ext_current["blocked"].append(
                (f"环节 {key}", "与本体环节重名，禁止覆盖"))
            return False
        if not callable(fn):
            _ext_current["blocked"].append((f"环节 {key}", "绘制函数不是可调用对象"))
            return False
        idx = len(PHASES) if index is None else max(0, min(int(index), len(PHASES)))
        PHASES.insert(idx, (key, float(duration), fn))
        PHASE_KEYS.insert(idx, key)
        TITLES.insert(idx, str(title))
        self.phases_added.append((key, str(title)))
        return True

    def add_overlay(self, fn):
        if not callable(fn):
            _ext_current["blocked"].append(("画面叠加", "不是可调用对象"))
            return False
        if len(self.overlays) >= EXT_LIMITS["max_overlays"]:
            _ext_current["blocked"].append(
                ("画面叠加", f"数量已达上限 {EXT_LIMITS['max_overlays']} 个"))
            return False
        self.overlays.append(fn)
        return True

    def bind_key(self, keycode, fn, modes=None, desc=None):
        """注册自定义按键。

        modes 可选：指定此按键在哪些显示模式下生效。
          - None（默认）→ 仅 "anim" 动画模式
          - "anim" / "principle" → 单模式
          - ("anim", "principle") → 多模式
        扩展不应在面板模式（自检/通信/开发/输入）下抢事件。
        desc 可选：按键功能描述文字，帮助面板用它替代通用兜底文案。
        """
        try:
            kc = int(keycode)
        except (TypeError, ValueError):
            _ext_current["blocked"].append((f"按键 {keycode}", "键值不是整数"))
            return False
        if kc in RESERVED_KEYS:
            _ext_current["blocked"].append(
                (f"按键 {RESERVED_KEYS[kc]}", "与本体快捷键冲突，已忽略"))
            return False
        if not callable(fn):
            _ext_current["blocked"].append((f"按键 {keycode}", "处理函数不是可调用对象"))
            return False
        if kc in self.extra_keys:
            _ext_current["blocked"].append((f"按键 {keycode}", "同一模块重复绑定，已忽略"))
            return False
        if len(self.extra_keys) >= EXT_LIMITS["max_keys"]:
            _ext_current["blocked"].append(
                (f"按键 {keycode}", f"数量已达上限 {EXT_LIMITS['max_keys']} 个"))
            return False
        # 规范化 modes：None → ("anim",)；字符串 → 单元素元组
        if modes is None:
            _modes = ("anim",)
        elif isinstance(modes, str):
            _modes = (modes,)
        else:
            _modes = tuple(modes)
        self.extra_keys[kc] = (fn, _modes, str(desc) if desc else None)
        return True

    def notify(self, text):
        """在底部提示区显示一条状态消息（可选）。"""
        self.notice = str(text)

    # 只读工具 ------------------------------------------------
    def gpos(self, g):
        return gpos(g)

    def draw_text(self, surf, text, size, color, **kw):
        draw_text(surf, text, size, color, **kw)

    def draw_glow(self, surf, pos, radius, color, alpha):
        draw_glow(surf, pos, radius, color, alpha)

    def d(self, v):
        return d(v)

    def get_n(self):
        return N


ExtensionAPI.W, ExtensionAPI.H = W, H
ExtensionAPI.OX, ExtensionAPI.OY = OX, OY


def _load_one_module(path):
    """加载单个外挂模块，返回状态 dict。任何失败只记录、不中断本体。"""
    global _ext_current
    name = os.path.basename(path)
    rec = {"file": name, "state": "未检测到", "name": name, "desc": "",
           "error": "", "api": None, "blocked": []}
    _ext_current = rec  # 滤网拦截与篡改记录写入当前模块
    if not os.path.exists(path):
        return rec
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
    except Exception as e:
        rec["state"] = "加载失败（已隔离，本体照常运行）"
        rec["error"] = f"读取失败：{type(e).__name__}: {e}"
        return rec
    # 安全滤网第零道：AST 静态安检（在 exec 之前）
    ast_err = _ext_ast_check(src)
    if ast_err:
        _lineno, _reason = ast_err
        rec["state"] = "被安全滤网拦截"
        rec["blocked"].append((f"第 {_lineno} 行", _reason))
        return rec
    snap = _ext_snapshot()          # 加载前给本体拍快照
    api = ExtensionAPI()
    sandbox = _ext_make_sandbox()   # 受限命名空间：白名单 import、无 open/os/sys
    try:
        exec(compile(src, path, "exec"), sandbox)
        reg = sandbox.get("register", None)
        if callable(reg):
            reg(api)
        else:  # 兼容写法：模块级 EXT_PHASES = [(key, 标题, 时长, fn), ...]
            for item in sandbox.get("EXT_PHASES", []):
                api.add_phase(*item)
    except Exception as e:  # 扩展出错绝不拖垮本体
        _ext_restore(snap, api)
        rec["state"] = "加载失败（已隔离，本体照常运行）"
        rec["error"] = f"{type(e).__name__}: {e}"
        return rec
    # 安全滤网第二道：逐环节离屏试渲染，画不了的剔除
    for key, _title in list(api.phases_added):
        fn = next((p[2] for p in PHASES if p[0] == key), None)
        err = ext_safety_try_render(key, fn) if fn else "内部错误：环节丢失"
        if err:
            i = PHASE_KEYS.index(key)
            PHASES.pop(i); PHASE_KEYS.pop(i); TITLES.pop(i)
            api.phases_added = [p for p in api.phases_added if p[0] != key]
            rec["blocked"].append((f"环节 {key}", err))
    # 安全滤网第三道：完整性巡检，本体被调包立即恢复
    _ext_verify_integrity(snap, api)
    rec["state"] = "已加载"
    rec["name"] = str(sandbox.get("EXT_NAME", name))
    rec["desc"] = str(sandbox.get("EXT_DESC", ""))
    rec["api"] = api
    return rec


def load_extension():
    """启动时按列表逐个加载外挂模块。全部隔离，互不污染。"""
    global _ext_current
    EXT_STATUS.clear()
    for fn in EXT_MODULES:
        EXT_STATUS.append(_load_one_module(os.path.join(EXT_BASE_DIR, fn)))
    _ext_current = None  # 加载完毕，滤网不再写入


def render_dev_panel(surf, info):
    """开发者面板（D 键）：环节、守护层、扩展、医疗体系状态一览。"""
    box = pygame.Rect(W // 2 - 330, H // 2 - 360, 660, 720)
    surf.fill((10, 12, 18), box)
    pygame.draw.rect(surf, (90, 150, 220), box, 2)
    draw_text(surf, "开发者面板", 28, (120, 180, 255), center=(W // 2, box.y + 36), bold=True)

    text_w = box.w - 110      # 右侧留白：长文本按像素截断，避免越出面板
    y = box.y + 84
    draw_text(surf, "—— 运行状态 ——", 20, GOLD, topleft=(box.x + 30, y)); y += 34
    draw_text(surf, fit_text(f"环节 {info['phase_idx'] + 1}/{len(PHASES)}：{TITLES[info['phase_idx']]}    "
                             f"循环 {info['cycles']} 次    实际帧率 {info['fps']:.0f} FPS", 20, text_w),
              20, TEXT_C, topleft=(box.x + 48, y)); y += 30
    draw_text(surf, f"中宫 = {5 * N}（倍数 N = {N}）    暂停：{'是' if info['paused'] else '否'}",
              20, TEXT_C, topleft=(box.x + 48, y)); y += 48

    draw_text(surf, "—— 守护层 ——", 20, GOLD, topleft=(box.x + 30, y)); y += 34
    g = info["guardian"]; pg = _POS_GUARD
    draw_text(surf, fit_text(f"崩溃修复 {g.repairs} 次    隔离环节 {len(g.quarantine)} 个"
                             f"{'：' + '、'.join(sorted(g.quarantine)) if g.quarantine else ''}", 20, text_w),
              20, TEXT_C, topleft=(box.x + 48, y)); y += 30
    draw_text(surf, f"位置纠偏 {pg.repairs if pg else 0} 次    轨迹记录 {len(pg.violations) if pg else 0} 条",
              20, TEXT_C, topleft=(box.x + 48, y)); y += 48

    draw_text(surf, "—— 扩展层 ——", 20, GOLD, topleft=(box.x + 30, y)); y += 34
    for st in EXT_STATUS:
        col = (110, 190, 140) if st["state"] == "已加载" else (
            (235, 120, 100) if st["state"].startswith("加载失败") else (120, 124, 136))
        draw_text(surf, f"{st['file']}：{st['state']}", 20, col,
                  topleft=(box.x + 48, y)); y += 28
        if st["state"] == "已加载":
            api = st["api"]
            draw_text(surf, fit_text(f"  {st['name']}  {st['desc']}", 19, text_w), 19, TEXT_C,
                      topleft=(box.x + 60, y)); y += 26
            if api.phases_added:
                draw_text(surf, fit_text("  环节：" + "、".join(t for _, t in api.phases_added),
                                         18, text_w), 18, TEXT_C,
                          topleft=(box.x + 60, y)); y += 24
            draw_text(surf, f"  叠加 {len(api.overlays)}  按键 {len(api.extra_keys)}"
                            f"  滤网 {'拦截 ' + str(len(st['blocked'])) if st['blocked'] else '放行'}",
                      18, TEXT_C, topleft=(box.x + 60, y)); y += 24
            # 拦截明细（按键冲突等）：最多两条，写清原因
            for bname, breason in st["blocked"][:2]:
                draw_text(surf, fit_text(f"  拦截 {bname}：{breason}", 17, text_w),
                          17, (235, 140, 110), topleft=(box.x + 60, y)); y += 22
        elif st["error"]:
            draw_text(surf, fit_text("  " + st["error"], 18, text_w),
                      18, (235, 120, 100), topleft=(box.x + 60, y)); y += 26
    # 医疗体系状态：静默部件也要在家底总览里占一行
    draw_text(surf, "—— 医疗体系 ——", 20, GOLD, topleft=(box.x + 30, y)); y += 34
    if not os.path.exists(MEDICAL_SCRIPT):
        draw_text(surf, "医疗仓：脚本未找到，诊断不可用", 20, (235, 120, 100),
                  topleft=(box.x + 48, y))
    elif not os.path.exists(MEDICAL_ENGINE_FILE):
        draw_text(surf, "规则引擎：脚本未找到，诊断不可用", 20, (235, 120, 100),
                  topleft=(box.x + 48, y))
    elif _MEDICAL_VERIFIED is False:
        draw_text(surf, fit_text(f"医疗仓：{_MEDICAL_VERIFY_NOTE}", 20, text_w), 20,
                  (235, 120, 100), topleft=(box.x + 48, y))
    elif _MEDICAL_NOTE:
        col = (235, 180, 110) if _MEDICAL_NOTE.startswith(("已静默唤醒", "健康记录")) \
            else (235, 120, 100)
        draw_text(surf, fit_text(f"医疗仓：{_MEDICAL_NOTE}", 20, text_w), 20, col,
                  topleft=(box.x + 48, y))
    else:
        draw_text(surf, "医疗仓：待命（每次自检后自动归档，健康也上报）", 20, (110, 190, 140),
                  topleft=(box.x + 48, y))
    y += 40

    draw_text(surf, "外挂模块与本文件同目录，均为可选", 18, (120, 124, 136),
              topleft=(box.x + 48, y))

    draw_text(surf, "D / ESC 关闭", 18, (120, 124, 136), center=(W // 2, box.y + box.h - 30))


def render_help(surf):
    """帮助面板（H 键）：全部快捷键分类一览。

    外挂模块段动态生成——根据 EXT_STATUS 里实际加载成功、且注册了按键
    的模块来展示；哲思字幕模块未加载时，L 键条目灰掉。
    """
    box = pygame.Rect(W // 2 - 330, H // 2 - 350, 660, 700)
    surf.fill((10, 12, 18), box)
    pygame.draw.rect(surf, (200, 170, 90), box, 2)
    draw_text(surf, "快捷键帮助", 28, (232, 200, 110), center=(W // 2, box.y + 36), bold=True)

    # 静态分组
    groups = [
        ("—— 动画 ——", [
            "空格   暂停 / 继续",
            "→      跳到下一环节",
            "R      重播",
        ]),
        ("—— 设置与阅读 ——", [
            "E      修改中宫（输入 5 的倍数，回车确认）",
            "TAB    动画 ↔ 生成原理阅读（← / → 翻页）",
        ]),
        ("—— 面板 ——", [
            "C      自检面板（理论原文逐项核对）",
            "D      开发者面板（环节 / 守护层 / 模块状态）",
            "G      通信协议窗口（Enter 并行运行 · B 重绑定）",
            "H      本帮助面板",
        ]),
        ("—— 背景音乐 ——", [
            "M      音乐 开 / 关",
            "N      切换下一首（也可点左下角 ♪ 按钮）",
        ]),
    ]

    # 外挂模块段：动态检测 EXT_STATUS，按键描述由模块自己声明
    ext_items = []
    for st in EXT_STATUS:
        api = st.get("api")
        if not api:
            continue
        if st.get("state") != "已加载":
            continue
        for kc, (_fn, _modes, _desc) in api.extra_keys.items():
            label = pygame.key.name(kc).upper() if kc >= 0 else f"#{kc}"
            if _desc:
                line = f"{label}    {_desc}（来自 {st['file']}）"
            else:
                line = f"{label}    自定义按键（来自 {st['file']}）"
            ext_items.append((False, line))
    if not ext_items:
        ext_items.append((True, "（未检测到外挂模块，扩展按键不可用）"))

    groups.append(("—— 外挂模块 ——", ext_items))

    groups.append(("—— 通用 ——", [
        "ESC    退出 / 关闭当前面板",
    ]))

    # 绘制：外挂模块里标记了 (True, ...) 的是灰/提示行
    y = box.y + 84
    for title, items in groups:
        draw_text(surf, title, 20, GOLD, topleft=(box.x + 40, y)); y += 32
        for item in items:
            if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], bool):
                _dim, _line = item
                _color = (100, 104, 118) if _dim else (210, 214, 224)
            else:
                _line = item
                _color = (210, 214, 224)
            draw_text(surf, _line, 19, _color, topleft=(box.x + 64, y)); y += 27
        y += 6
    draw_text(surf, "H / ESC 关闭", 18, (120, 124, 136), center=(W // 2, box.y + box.h - 28))


# ---------------- 通信协议窗口（G 键）：节点并行 · 协议优先级 · 结果汇聚 ----------------
# 本体担任主控（汇聚节点）：绑定的代码作为节点并行运行，消息按协议优先级
# 排队处理，节点按自身优先级排序，全部完成后结果汇集给主控代码统一处理。
# 通信模块（通信模块.py）三合一：配置区 + 节点代码区 + 汇聚区。
COMM_MODULE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "通信模块.py")

PROTOCOLS = [          # 协议表：(名称, 优先级)，数字越小越优先处理
    ("通名", 1),
    ("任务", 2),
    ("结果", 3),
    ("汇聚", 4),
    ("退出", 5),       # 节点进程结束的通知（内部协议）：排在结果之后，避免误判
]


class CommHub:
    """通信枢纽：管理绑定节点、按优先级处理消息、汇聚最终结果。"""

    def __init__(self):
        self.nodes = []        # [{"name","file","priority","proc","state","result"}]
        self.queue = []        # 消息队列 [(协议优先级, 序号, 协议, 节点名, 摘要, 数据)]
        self.seq = 0
        self.running = False
        self.final = None      # 汇聚最终结果
        self.agg_note = ""
        self.task = {}         # 发给每个节点的任务参数
        self.agg_fn = None     # 通信模块的汇聚函数（可选）
        self.log = []          # 最近消息 [(协议, 文本)]
        self.note = ""
        self.medical = ""      # 医疗体系联动留痕（通信层异常 → 只读诊断）
        self._medical_done = False  # 每次绑定/运行至多联动一次，避免刷屏

    # ---- 医疗体系联动（只读） ----
    def _medical(self, reason):
        """通信层异常 → 留痕 + 唤醒医疗仓诊断。只报告，不动代码。"""
        if self._medical_done:
            return
        self._medical_done = True
        if _MEDICAL_WOKEN == "alert":   # 已按异常级唤醒过；健康上报可被异常覆盖
            self.medical = f"通信异常（{reason}）；医疗仓已按异常级唤醒过，未重复诊断"
            return
        wake_medical(alert=True)
        self.medical = (f"通信异常（{reason}）→ "
                        + (_MEDICAL_NOTE or "已静默唤醒医疗仓诊断（报告：医疗仓_报告.md）"))

    # ---- 绑定 ----
    def _check_config(self, sandbox):
        """通信模块注册滤网：与扩展同级——结构审查 + 汇聚函数试运行。

        返回 (nodes, task, agg_fn, 拦截原因列表)。aggregate 会先空跑一遍，
        跑不了的剔除——它影响的是真子进程，待遇必须和扩展环节一样。
        """
        blocked = []
        raw_nodes = sandbox.get("NODES", [])
        nodes = []
        if not isinstance(raw_nodes, list):
            blocked.append(("NODES", "必须是列表，已整体剔除"))
            raw_nodes = []
        if len(raw_nodes) > EXT_LIMITS["max_nodes"]:
            blocked.append(("NODES", f"节点数超过上限 {EXT_LIMITS['max_nodes']}，已整体剔除"))
            raw_nodes = []
        for item in raw_nodes:
            if not isinstance(item, dict):
                blocked.append(("NODES", "存在非字典节点项，已剔除"))
                continue
            name = str(item.get("name", "未命名节点"))
            if not name.strip() or len(name) > 20:
                blocked.append((name[:12], "节点名不合规，已剔除"))
                continue
            try:
                prio = int(item.get("priority", 99))
            except (TypeError, ValueError):
                blocked.append((name[:12], "优先级不是整数，已剔除"))
                continue
            nodes.append({"name": name, "priority": prio,
                          "proc": None, "state": "待命", "result": None})
        task = sandbox.get("TASK", {})
        if not isinstance(task, dict):
            blocked.append(("TASK", "必须是字典，已整体剔除"))
            task = {}
        elif len(task) > EXT_LIMITS["max_task_keys"]:
            blocked.append(("TASK", f"参数键数超过上限 {EXT_LIMITS['max_task_keys']}，已整体剔除"))
            task = {}
        agg = sandbox.get("aggregate")
        agg_fn = None
        if callable(agg):
            try:   # 试运行：空结果先过一遍，跑不了的汇聚函数不准上岗
                agg([])
                agg_fn = agg
            except Exception as e:
                blocked.append(("aggregate", f"试运行失败（{type(e).__name__}），已剔除"))
        elif agg is not None:
            blocked.append(("aggregate", "不是可调用函数，已剔除"))
        return nodes, task, agg_fn, blocked

    def load_config(self):
        """读取 通信模块.py（可选，同样过安全滤网的沙箱）。"""
        self.nodes, self.queue, self.log = [], [], []
        self.final, self.agg_note, self.note = None, "", ""
        self.medical, self._medical_done = "", False
        self.running = False
        self.agg_fn = None
        if not os.path.exists(COMM_MODULE_FILE):
            self.note = "未找到通信模块（通信模块.py，可选）"
            return
        try:
            with open(COMM_MODULE_FILE, "r", encoding="utf-8") as f:
                src = f.read()
            ast_err = _ext_ast_check(src)
            if ast_err:
                self.nodes = []
                _lineno, _reason = ast_err
                self.note = f"通信模块被安全滤网拦截（第 {_lineno} 行：{_reason}）"[:70]
                self._medical(f"模块被安检拦截，第 {_lineno} 行")
                return
            sandbox = _ext_make_sandbox()
            exec(compile(src, COMM_MODULE_FILE, "exec"), sandbox)
            self.nodes, self.task, self.agg_fn, blocked = self._check_config(sandbox)
            self.nodes.sort(key=lambda x: x["priority"])
            if blocked:
                detail = "；".join(f"{w}：{r}" for w, r in blocked[:3])
                self.note = f"已绑定 {len(self.nodes)} 个节点（拦截 {len(blocked)} 项：{detail}）"[:70]
            else:
                self.note = f"已绑定 {len(self.nodes)} 个节点" if self.nodes else "模块里没有节点"
        except Exception as e:
            self.nodes = []
            self.note = f"模块加载失败（已隔离）：{type(e).__name__}: {e}"[:70]
            self._medical(f"模块加载失败（{type(e).__name__}）")

    # ---- 收发 ----
    def _log(self, proto, text):
        self.log.append((proto, text))
        if len(self.log) > 8:
            self.log.pop(0)

    def _prio(self, proto):
        return dict(PROTOCOLS).get(proto, 99)

    def _enqueue(self, proto, node_name, summary, data=None):
        self.seq += 1
        heapq.heappush(self.queue, (self._prio(proto), self.seq, proto, node_name, summary, data))

    def _send(self, nd, msg):
        try:
            nd["proc"].stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
            nd["proc"].stdin.flush()
            proto = {"hello": "通名", "task": "任务"}.get(msg.get("type"), "任务")
            self._log(proto, f"主控 → {nd['name']}：{json.dumps(msg, ensure_ascii=False)[:44]}")
        except Exception:
            nd["state"] = "发送失败"

    def _reader(self, nd):
        """后台线程：读节点回信，按协议优先级入队。"""
        try:
            for line in nd["proc"].stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                proto = "结果" if msg.get("type") == "result" else "通名"
                self._enqueue(proto, nd["name"],
                              json.dumps(msg, ensure_ascii=False)[:44], msg)
        except Exception:
            pass
        # 输出流结束 = 节点进程退出。排在结果之后入队：正常节点先出结果再退出，
        # 崩溃节点没有结果，凭这条通知把「运行中」落成「失败」，运行才收得了尾。
        self._enqueue("退出", nd["name"], "节点进程已退出", {"type": "exit"})

    # ---- 并行运行 ----
    def start(self):
        if self.running or not self.nodes:
            return
        self.final, self.queue = None, []
        ok = 0
        for nd in self.nodes:   # 已按优先级排序：高优先级节点先领任务
            try:
                nd["proc"] = subprocess.Popen(
                    [sys.executable, COMM_MODULE_FILE, "--node", nd["name"]],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
                nd["state"], nd["result"] = "运行中", None
                self._send(nd, {"type": "hello"})
                self._send(nd, {"type": "task", "node": nd["name"], **self.task})
                threading.Thread(target=self._reader, args=(nd,), daemon=True).start()
                ok += 1
            except Exception:
                nd["state"] = "启动失败"
        self.running = ok > 0
        if self.running:
            self._log("通名", f"并行运行启动：{ok} 个节点（按优先级领任务）")
        if ok < len(self.nodes):
            self._medical("节点启动失败")

    def stop(self):
        for nd in self.nodes:
            if nd.get("proc") and nd["proc"].poll() is None:
                try:
                    nd["proc"].kill()
                except Exception:
                    pass
            nd["state"], nd["result"] = "待命", None
        self.running = False
        self.queue = []
        self._log("通名", "并行运行已停止")

    def poll(self):
        """每帧调用：按协议优先级处理消息，全部完成后汇聚。"""
        while self.queue:
            prio, _seq, proto, node_name, summary, data = heapq.heappop(self.queue)
            self._log(proto, f"{node_name} → 主控：{summary}")
            if proto == "退出":
                nd = next((n for n in self.nodes if n["name"] == node_name), None)
                if nd is not None and nd["state"] == "运行中":
                    nd["state"] = "失败"   # 进程退了却没回传结果：按异常退出处理
            elif proto == "结果" and isinstance(data, dict):
                nd = next((n for n in self.nodes if n["name"] == node_name), None)
                if nd is not None:
                    nd["result"] = data.get("value", data)
                    nd["state"] = "已完成"
        done = all(nd["state"] in ("已完成", "失败", "启动失败", "发送失败") for nd in self.nodes)
        if done and self.running:
            for nd in self.nodes:
                if nd["state"] == "运行中":
                    nd["state"] = "失败"
            self.running = False
            bad = [nd["name"] for nd in self.nodes
                   if nd["state"] in ("失败", "发送失败")]
            if bad:
                self._medical(f"节点异常退出：{'、'.join(bad[:3])}")
            self._aggregate()

    def _aggregate(self):
        """汇聚：结果按节点优先级排序，交给通信模块的汇聚区处理。"""
        results = [{"node": nd["name"], "priority": nd["priority"], "value": nd["result"]}
                   for nd in self.nodes]
        if self.agg_fn is not None:
            try:
                self.final = self.agg_fn(results)
                self.agg_note = "由通信模块的汇聚区处理"
            except Exception:
                self.final = {"results": results}
                self.agg_note = "汇聚函数执行失败，保留原始结果"
                self._medical("汇聚函数执行失败")
        else:
            total = sum(r["value"] for r in results if isinstance(r["value"], (int, float)))
            self.final = {"results": results, "sum": total}
            self.agg_note = "内置汇聚：按优先级顺序合并，数值求和"
        self._log("汇聚", f"最终结果：{json.dumps(self.final, ensure_ascii=False)[:52]}")


def render_comm_panel(surf, hub):
    """通信协议窗口（G 键）：节点表、协议表、消息流、汇聚区。"""
    surf.fill((6, 8, 14))
    draw_text(surf, "通信协议窗口", 30, (120, 180, 255), topleft=(40, 32), bold=True)
    draw_text(surf, "本体 = 主控（汇聚节点）", 20, GOLD, topright=(W - 40, 40))

    y = 100
    draw_text(surf, "—— 节点表（按优先级排序）——", 22, GOLD, topleft=(48, y)); y += 36
    if hub.nodes:
        for i, nd in enumerate(hub.nodes):
            col = {"待命": (120, 124, 136), "运行中": (110, 190, 140),
                   "已完成": (110, 190, 140)}.get(nd["state"], (235, 120, 100))
            draw_text(surf, f"{i + 1}. {nd['name']}    优先级 {nd['priority']}    {nd['state']}",
                      20, col, topleft=(64, y)); y += 30
    else:
        draw_text(surf, hub.note or "尚未绑定节点", 20, (120, 124, 136), topleft=(64, y)); y += 30
    y += 16

    draw_text(surf, "—— 协议表（数字越小越优先处理）——", 22, GOLD, topleft=(48, y)); y += 36
    draw_text(surf, "  " + "  →  ".join(f"{n}({p})" for n, p in PROTOCOLS),
              20, TEXT_C, topleft=(64, y)); y += 46

    draw_text(surf, "—— 消息流（按协议优先级排队）——", 22, GOLD, topleft=(48, y)); y += 36
    if hub.log:
        for proto, text in hub.log[-6:]:
            draw_text(surf, f"[{proto}] {text}"[:72], 18, TEXT_C, topleft=(64, y)); y += 27
    else:
        draw_text(surf, "（暂无消息）", 18, (120, 124, 136), topleft=(64, y)); y += 27
    y += 16

    draw_text(surf, "—— 汇聚区 ——", 22, GOLD, topleft=(48, y)); y += 36
    if hub.final is not None:
        draw_text(surf, json.dumps(hub.final, ensure_ascii=False)[:80], 20,
                  (110, 190, 140), topleft=(64, y)); y += 30
        draw_text(surf, hub.agg_note, 18, (120, 124, 136), topleft=(64, y)); y += 30
    else:
        state = "并行运行中，等待各节点回传…" if hub.running else "等待启动并行运行"
        draw_text(surf, state, 20, (120, 124, 136), topleft=(64, y)); y += 30
    y += 8

    if hub.medical:   # 医疗体系联动留痕：琥珀=已联动，红=联动本身出了状况
        col = (235, 180, 110) if ("已静默唤醒" in hub.medical
                                  or "健康记录" in hub.medical) else (235, 120, 100)
        draw_text(surf, fit_text(f"医疗体系：{hub.medical}", 18, W - 128),
                  18, col, topleft=(48, y)); y += 26

    hint = "Enter 启动/停止并行运行 · B 重新绑定 · G/ESC 关闭"
    if hub.note and not hub.nodes:
        hint = hub.note + " · G/ESC 关闭"
    draw_text(surf, hint, 18, (120, 124, 136), topleft=(48, H - 60))


# ---------------- 主程序 ----------------
def main():
    global N, _POS_GUARD
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("幻方生成动画演示")
    clock = pygame.time.Clock()

    phase_idx = 0
    t_phase = 0.0
    paused = False
    cycles = 0
    input_mode = False
    input_text = ""
    msg, msg_t = "", 0.0
    mode = "anim"          # "anim" 动画 / "principle" 原理阅读
    page = 0
    check = None           # None 或 (rows, ok_all) 自检面板
    dev = False            # 开发者面板开关
    help_panel = False     # 帮助面板开关
    comm = CommHub()       # 通信枢纽：节点并行 · 协议优先级 · 结果汇聚
    comm.load_config()
    comm_mode = False      # 通信协议窗口开关
    guardian = Guardian()  # 守护层：运行时自愈，不改动理论代码
    load_extension()       # 扩展层：加载外置拓展模块（可选）
    _POS_GUARD = PositionGuard(POS_FINAL, PHASE_KEYS)  # 位置纠偏守卫
    verify_medical_integrity()   # 启动即核对信任链第一环，面板无需等到唤醒才显示
    _ext_apis = [s["api"] for s in EXT_STATUS if s.get("api")]
    ext_overlays = [ov for _a in _ext_apis for ov in _a.overlays]  # 渲染段每帧遍历的叠加清单
    # 按键合并：本体快捷键与模块间同名键都只保留先注册的，并记录冲突
    # extra_keys 现存 {kc: (fn, modes, desc)}
    # ext_keys 现存 {kc: (api, fn, st_rec, modes, desc)}
    ext_keys = {}
    for _st in EXT_STATUS:
        _a = _st.get("api")
        if not _a:
            continue
        for _k, (_fn, _modes, _desc) in _a.extra_keys.items():
            if _k in RESERVED_KEYS:
                _st["blocked"].append((f"按键 {RESERVED_KEYS[_k]}", "与本体快捷键冲突，已忽略"))
            elif _k in ext_keys:
                _st["blocked"].append((f"按键 {_k}", f"与 {ext_keys[_k][2]['file']} 冲突，已忽略"))
            else:
                ext_keys[_k] = (_a, _fn, _st, _modes, _desc)

    def fire_ext_key(kc, cur_mode=None):
        """触发扩展按键，并展示模块给出的提示（若有）。"""
        nonlocal msg, msg_t
        api, fn, _st_rec, allowed_modes, _desc = ext_keys[kc]
        _m = cur_mode if cur_mode is not None else mode
        if _m not in allowed_modes:
            return  # 当前模式不在允许列表，静默忽略
        try:
            fn()
        except Exception:
            guardian.note("扩展按键执行异常，已忽略")
            return
        if api.notice:
            msg, msg_t = api.notice, 2.0
            api.notice = None

    if SMOKE:
        rows, ok = run_selfcheck()
        print("SELFCHECK:", "ALL PASS" if ok else "FAIL")
        for okr, text in rows:
            if not okr:
                print("  FAIL:", text)
        print("SMOKE 模式：自检完毕，退出")   # 供医疗仓/CI 采集，不在无头下空转
        return
    else:
        start_music()  # 背景音乐：找到文件即循环播放，M 键开关

    running = True
    # ---- 按键事件分派：5 个面板 handler + 2 个 mode handler，互不嵌套 ----
    # 每个 handler 是 main() 内部闭包，直接 nonlocal 共享状态，返回 True
    # 表示事件已被消费（不再往后派发），False 表示继续路由。
    def _h_check(ev):
        nonlocal check
        if check is not None and ev.key in (pygame.K_c, pygame.K_ESCAPE):
            check = None
            return True
        return False

    def _h_help(ev):
        nonlocal help_panel
        if help_panel and ev.key in (pygame.K_h, pygame.K_ESCAPE):
            help_panel = False
            return True
        return False

    def _h_comm(ev):
        nonlocal comm_mode
        if not comm_mode:
            return False
        if ev.key in (pygame.K_g, pygame.K_ESCAPE):
            comm_mode = False
        elif ev.key == pygame.K_RETURN:
            if comm.running:
                comm.stop()
            else:
                comm.start()
        elif ev.key == pygame.K_b:
            comm.load_config()
        return True  # comm_mode 里按键都吃掉

    def _h_dev(ev):
        nonlocal dev
        if dev and ev.key in (pygame.K_d, pygame.K_ESCAPE):
            dev = False
            return True
        return False

    def _h_input(ev):
        nonlocal input_mode, input_text, msg, msg_t, phase_idx, t_phase
        global N
        if not input_mode:
            return False
        if ev.key == pygame.K_RETURN:
            try:
                n = int(input_text)
                if n > CENTER_MAX:
                    msg, msg_t = f"中宫须为 5 的倍数，最多 {CENTER_MAX_DIGITS} 位数（≤ {CENTER_MAX}）", 3.5
                elif n >= 5 and n % 5 == 0:
                    N = n // 5
                    msg, msg_t = f"中宫已设为 {n}", 3.0
                    phase_idx, t_phase = 0, 0.0
                else:
                    msg, msg_t = "需输入 5 的倍数（如 10、15）", 3.0
            except ValueError:
                msg, msg_t = "输入无效", 2.0
            input_mode, input_text = False, ""
        elif ev.key == pygame.K_ESCAPE:
            input_mode, input_text = False, ""
        elif ev.key == pygame.K_BACKSPACE:
            input_text = input_text[:-1]
        elif ev.unicode and ev.unicode.isdigit() and ev.unicode.isascii():
            if len(input_text) < CENTER_MAX_DIGITS:
                input_text += ev.unicode
        return True

    def _h_principle(ev):
        nonlocal mode, page, check
        if ev.key == pygame.K_ESCAPE or ev.key == pygame.K_TAB:
            mode = "anim"
        elif ev.key == pygame.K_RIGHT:
            page = (page + 1) % len(PAGES)
        elif ev.key == pygame.K_LEFT:
            page = (page - 1) % len(PAGES)
        elif ev.key == pygame.K_c:
            check = run_selfcheck()
            wake_medical(alert=not check[1])   # 通过→健康上报；不符→异常诊断
        elif ev.key in ext_keys:
            fire_ext_key(ev.key)
        return True

    def _h_anim(ev):
        nonlocal running, mode, page, check, dev, help_panel, comm_mode
        nonlocal input_mode, input_text, paused, phase_idx, t_phase
        nonlocal msg, msg_t
        if ev.key == pygame.K_ESCAPE:
            running = False
        elif ev.key == pygame.K_TAB:
            mode, page = "principle", 0
        elif ev.key == pygame.K_c:
            check = run_selfcheck()
            wake_medical(alert=not check[1])   # 通过→健康上报；不符→异常诊断
        elif ev.key == pygame.K_d:
            dev = not dev
        elif ev.key == pygame.K_h:
            help_panel = True
        elif ev.key == pygame.K_g:
            comm_mode = True
            comm.load_config()
        elif ev.key == pygame.K_SPACE:
            paused = not paused
        elif ev.key == pygame.K_RIGHT:
            t_phase = PHASES[phase_idx][1]
        elif ev.key == pygame.K_r:
            phase_idx, t_phase = 0, 0.0
        elif ev.key == pygame.K_e:
            input_mode, input_text = True, ""
        elif ev.key == pygame.K_m:
            if toggle_music() is None:
                msg, msg_t = "音乐文件夹里没有音乐文件", 2.0
        elif ev.key == pygame.K_n:
            name = switch_music()
            if name is None:
                msg, msg_t = "音乐文件夹里没有音乐文件", 2.0
            else:
                msg, msg_t = f"背景音乐：{name}", 2.5
        elif ev.key in ext_keys:
            fire_ext_key(ev.key)
        return True  # 动画模式独占路由，吃掉所有未被面板层消费的键

    # 分派顺序：面板优先级 > mode 路由（top-most 先处理）
    _PANEL_HANDLERS = (_h_check, _h_help, _h_comm, _h_dev, _h_input)

    while running:
        dt = clock.tick(FPS) / 1000.0 * TIME_SCALE
        try:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.KEYDOWN:
                    # 先让面板 handler 尝试消费事件（返回 True 则停止）
                    handled = False
                    for _h in _PANEL_HANDLERS:
                        if _h(ev):
                            handled = True
                            break
                    if not handled:
                        # 面板都没拦，按 mode 路由
                        if mode == "principle":
                            _h_principle(ev)
                        else:
                            _h_anim(ev)
                elif ev.type == pygame.MOUSEBUTTONDOWN:
                    # 左下角音乐按钮：点击切换下一首
                    if (mode == "anim" and not input_mode and not comm_mode
                            and _music_btn_rect
                            and _music_btn_rect.collidepoint(ev.pos)):
                        name = switch_music()
                        if name is None:
                            msg, msg_t = "音乐文件夹里没有音乐文件", 2.0
                        else:
                            msg, msg_t = f"背景音乐：{name}", 2.5

        except Exception:
            guardian.note("输入事件处理异常，已忽略")

        if mode == "anim" and not paused and not input_mode and not comm_mode:
            t_phase += dt
        if comm_mode and comm.running:
            comm.poll()

        key, dur, fn = PHASES[phase_idx]
        # 位置纠偏守卫：只在动画模式生效；原理页布局不同，不参与轨迹比对
        _POS_GUARD.active = (mode == "anim")
        _POS_GUARD.set_phase(PHASE_KEYS[phase_idx] if mode == "anim" else "principle")
        frame_ok = True
        try:
            if mode == "principle":
                render_principle(screen, page)
                gtext, gcol = guardian_status(guardian)
                draw_text(screen, gtext, 16, gcol, topleft=(40, 72))
            else:
                p = clamp01(t_phase / dur)

                screen.fill(BLACK)
                if key in guardian.quarantine:
                    render_safe(screen, key)
                elif key == "soul":
                    ph_soul(screen, p, t_phase)
                elif key == "memwalk":
                    ph_memwalk(screen, p, t_phase)
                else:
                    fn(screen, p)

                # 顶部信息
                draw_text(screen, "幻方生成动画演示", 22, TEXT_C, topleft=(24, 18), bold=True)
                draw_text(screen, f"中宫 = {5 * N}", 24, GOLD, topright=(W - 24, 18))
                gtext, gcol = guardian_status(guardian)
                draw_text(screen, gtext, 16, gcol, topleft=(24, 50))
                # 底部环节栏
                pygame.draw.line(screen, (40, 42, 52), (0, H - 56), (W, H - 56), 1)
                draw_text(screen, f"环节 {phase_idx + 1}/{len(PHASES)}：{TITLES[phase_idx]}",
                          22, WHITE, topleft=(24, H - 52))
                hint = "空格暂停 · → 下一环节 · R 重播 · E 改中宫 · TAB 原理 · L 哲思 · C 自检 · D 开发者 · G 通信 · H 帮助 · ESC 退出"
                draw_text(screen, hint, 15, (120, 124, 136), topleft=(24, H - 24))
                draw_music_button(screen)  # 左下角音乐按钮：点击切歌
                if msg_t > 0:
                    draw_text(screen, msg, 22, GOLD, center=(OX, H - 110), alpha=min(1.0, msg_t))
                    msg_t -= dt / TIME_SCALE
                if guardian.msg_t > 0:
                    draw_text(screen, f"守护层：{guardian.last_msg}", 18, (110, 190, 140),
                              center=(OX, H - 140), alpha=min(1.0, guardian.msg_t))
                    guardian.msg_t -= dt / TIME_SCALE

                # 扩展层：每帧叠加绘制
                for ov in ext_overlays:
                    try:
                        ov(screen, {"phase": key, "phase_idx": phase_idx, "p": p})
                    except Exception:
                        guardian.note("扩展叠加绘制异常，本帧已跳过")

                if input_mode:
                    box = pygame.Rect(W // 2 - 180, H // 2 - 40, 360, 80)
                    pygame.draw.rect(screen, (24, 26, 34), box)
                    pygame.draw.rect(screen, GOLD, box, 2)
                    draw_text(screen, "输入中宫值（5 的倍数），回车确认", 20, TEXT_C,
                              center=(W // 2, H // 2 - 16))
                    draw_text(screen, input_text + "|", 30, WHITE, center=(W // 2, H // 2 + 14))

            if check is not None:
                render_selfcheck(screen, *check)
            if dev:
                render_dev_panel(screen, {
                    "phase_idx": phase_idx, "cycles": cycles, "paused": paused,
                    "fps": clock.get_fps(), "guardian": guardian,
                })
            if help_panel:
                render_help(screen)
            if comm_mode:
                render_comm_panel(screen, comm)
        except Exception:
            frame_ok = False
            if mode == "anim":
                render_safe(screen, key)
                if not guardian.on_error(key):
                    t_phase = 0.0  # 重置本环节重试
            else:
                guardian.note("原理页渲染异常，已重绘本页")
                try:
                    render_principle(screen, page)
                except Exception:
                    pass

        pygame.display.flip()

        # 环节推进
        if frame_ok and t_phase >= dur:
            phase_idx += 1
            t_phase = 0.0
            if phase_idx >= len(PHASES):
                phase_idx = 0
                cycles += 1
                if SMOKE and cycles >= 1:
                    print("SMOKE OK: full cycle completed")
                    for st in EXT_STATUS:
                        extra = (f" ({st['name']}, 环节 {len(st['api'].phases_added)} 个, "
                                 f"滤网拦截 {len(st['blocked'])} 项)" if st["state"] == "已加载" else "")
                        print(f"MODULE {st['file']}: {st['state']}{extra}")
                    if guardian.repairs or _POS_GUARD.repairs:
                        print(f"GUARDIAN: crash={guardian.repairs} repairs, "
                              f"quarantined={sorted(guardian.quarantine)}; "
                              f"position={_POS_GUARD.repairs} corrections, "
                              f"violations={len(_POS_GUARD.violations)}")
                    running = False

    pygame.quit()
    sys.exit(0)

if __name__ == "__main__":
    main()
