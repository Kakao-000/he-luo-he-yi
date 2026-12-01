#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通信模块 —— 通信协议窗口的统一模块（配置 + 节点代码 + 汇聚，三合一）

一个文件就是一张完整的通信网：
  · 配置区：绑定哪些节点、优先级、任务参数；
  · 节点代码区：每个节点干什么活（work 函数）；
  · 汇聚区：所有节点结果如何由主控处理（aggregate 函数）。

用法：与《幻方生成动画.py》放同一目录，按 G 打开通信协议窗口，
按 Enter 即并行运行全部节点，结果自动汇聚。删掉本文件，本体照常运行。

模块化：想加节点就在 NODES 里添一行；想换节点干的活就改 work()；
想换主控怎么处理结果就改 aggregate()。三个区各管各的，互不干扰。
"""

# ================= 配置区 =================
NODES = [
    {"name": "节点甲", "priority": 1},
    {"name": "节点乙", "priority": 2},
]

TASK = {"n": 100}          # 发给每个节点的任务参数

# ================= 节点代码区 =================
def work(n):
    """示例任务：计算 1² + 2² + … + n²。换成你自己的计算即可。"""
    return sum(i * i for i in range(1, n + 1))

# ================= 汇聚区 =================
def aggregate(results):
    """主控处理：results 按节点优先级排序，返回最终结果。"""
    total = sum(r["value"] for r in results if isinstance(r["value"], (int, float)))
    return {
        "节点数": len(results),
        "各节点结果": {r["node"]: r["value"] for r in results},
        "总和": total,
        "说明": "由通信模块的汇聚区按优先级顺序处理",
    }

# ================= 通信入口（本体自动调用，一般不用手动跑） =================
if __name__ == "__main__":
    import sys
    import json

    args = sys.argv[1:]
    if args and args[0] == "--node":
        # 作为节点运行：stdin 收消息，stdout 回消息（JSON 行协议）
        name = args[1] if len(args) > 1 else "节点"
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("type") == "hello":
                print(json.dumps({"type": "hello", "node": name},
                                 ensure_ascii=False), flush=True)
            elif msg.get("type") == "task":
                value = work(int(msg.get("n", 10)))
                print(json.dumps({"type": "result", "node": name, "value": value},
                                 ensure_ascii=False), flush=True)
    elif args and args[0] == "--aggregate":
        # 作为主控汇聚运行（备用入口）
        data = json.loads(sys.stdin.read())
        print(json.dumps(aggregate(data.get("results", [])), ensure_ascii=False))
