河洛合一 · 代码包（轻量版）
==========================

[![CI: Test & Smoke](https://github.com/Kakao-000/he-luo-he-yi/actions/workflows/test.yml/badge.svg)](https://github.com/Kakao-000/he-luo-he-yi/actions/workflows/test.yml)

运行
  git clone 后进入目录，执行：python 幻方生成动画.py
  依赖：Python 3.8+、pygame-ce（安装：pip install -r requirements.txt）

文件
  幻方生成动画.py   主程序，22 个环节
  幻方扩展.py       示例扩展「星光致意」，F 键开关
  幻方哲思.py       生命哲思字幕，L 键开关
  通信模块.py       通信网络演示
  健康检查.py       8 条 AST 规则的代码静态检查工具（命令行：python 健康检查.py）

按键（按 H 打开帮助面板，全量都在里面）
  空格 暂停 / 继续      → 下一环节        R 重播
  TAB 原理页            H 帮助            D 开发者面板
  G 自检                L 哲思字幕        F 扩展效果
  M 音乐开关            N 下一首          E 中宫倍数（5 / 10 / 15 …）

说明
  · 三个扩展模块均可选：删掉任一，主程序照常运行。
  · 音乐为可选：把「音乐」文件夹放到本目录，支持 mp3 / ogg / wav，
    启动自动播放第一首。仓库里不含音频（.gitignore 已排掉音乐/）。
  · 医疗仓.py 不在仓库里——它依赖飞书 CLI，留在 release 目录。
  · 哲思环节的中英双语映射表见 docs/philosophy-mapping.md。

说明书（91 页，含理论推演与生命哲思映射）
  中宫推演_图文合订本.pdf
  https://my.feishu.cn/file/ZdeMbAleUouObux3xYgc1WuBnve

许可
  GPL-3.0（见 LICENSE）
