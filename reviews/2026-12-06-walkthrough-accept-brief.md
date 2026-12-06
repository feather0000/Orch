# 验收说明：全流程演习的交互和文案

对象：`examples/walkthrough/`（`run_demo.py`、`mock_agent.py`、`fixtures/`、`README.md`）。
规范：`plans/2026-12-06-walkthrough-final.md`。文案底稿是 `plans/20261206-1645-gemini.md` 的第 4 节。
实际输出：`reviews/2026-12-06-walkthrough-transcript.txt`（`--pace fast --headless`，NO_COLOR）。

只做文案和交互验收，不审逻辑（逻辑测试已经通过）。对照 `D:/Agents/skills/design/review-checklist.md` 里和文案、终端有关的条目：

1. 每幕的标题、旁白、`◈ 看板` 提示、落幕回执、报错文案：读者能不能一眼看懂这一幕在演示什么？有没有黑话、空话、感叹号，用词前后是否统一？
2. 中文和西文之间有没有空格，标点是不是全角，颜文字是不是只出现在开场和落幕各一次。
3. 节奏和信息密度：orch 自己的输出和演习旁白混在一起时，读者分不分得清哪句是旁白？
4. README 作为一页速查是否够用。
5. 已知的问题（不用重复报）：命令回显带了完整的 python 和沙盒路径，计划改成 `orch ...`。

输出格式：按严重程度列出问题（必须改 / 建议改），每条写清位置（文件:行，或 transcript 的行号）、原文、建议改成什么。
最后一行写 `VERDICT: APPROVE` 或 `VERDICT: REQUEST_CHANGES`。
