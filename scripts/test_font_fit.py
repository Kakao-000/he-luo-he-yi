"""字宽回归测试：中宫取多位数时，球内数字不得撑出圆点。

CI 用。失败返回 1。
判据两层：
  1. 硬约束：数字宽度 ≤ 圆点直径（2r），即绝对不能出球；
  2. 软约束：两位数及以上时，字号回退到上限 10 的人也必须在球内。
"""
import importlib.util
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "anim", os.path.join(BASE, "幻方生成动画.py"))
anim = importlib.util.module_from_spec(_spec)
sys.modules["anim"] = anim
_spec.loader.exec_module(anim)

import pygame  # noqa: E402  （必须在 SDL dummy 设定之后导入）

pygame.init()

R = 34                      # 圆点半径
DIAMETER = 2 * R
BASE_SIZE = 38              # 中宫直绘原字号
CASES = [5, 10, 55, 100, 1000, 5000, 10000, 50000, 100000, 999999]

failures = []
print(f"{'中宫':>8} {'位数':>3} {'字号':>4} {'宽度':>4} {'直径':>4}  结果")
for center in CASES:
    size = anim._fit_num_size(BASE_SIZE, center, R)
    width = anim.get_font(size).size(str(center))[0]
    ok = width <= DIAMETER
    if not ok:
        failures.append(f"中宫 {center}：宽 {width} > 直径 {DIAMETER}")
    print(f"{center:>8} {len(str(center)):>3} {size:>4} {width:>4} "
          f"{DIAMETER:>4}  {'OK' if ok else '溢出'}")

# 输入上限必须与字宽能力匹配：6 位数封顶，且上限本身须是 5 的倍数
if anim.CENTER_MAX_DIGITS != 6:
    failures.append(f"CENTER_MAX_DIGITS 应为 6，实际 {anim.CENTER_MAX_DIGITS}")
if anim.CENTER_MAX != 999995:
    failures.append(f"CENTER_MAX 应为 999995，实际 {anim.CENTER_MAX}")
if anim.CENTER_MAX % 5 != 0:
    failures.append(f"CENTER_MAX 必须是 5 的倍数，实际 {anim.CENTER_MAX}")

if failures:
    print("\n".join(failures))
    sys.exit(1)

print("字宽回归：全部通过")
