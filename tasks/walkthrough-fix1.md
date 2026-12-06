# 派活单：全流程演习返工（安全、命令回显、旁白排版）

类型：简单
档位：标准

## 背景
`examples/walkthrough` 第 1 版的功能和测试都通过了。验收发现 1 个安全问题和一批文案、排版问题，这张单只处理这些。
Gemini 的完整验收意见在 `reviews/2026-12-06-walkthrough-gemini.md`，下面已经逐条摘出要做的，不用整读。

## 要做什么
只改 `examples/walkthrough/run_demo.py` 和 `examples/walkthrough/README.md`。

1. **安全（必须）**
   - 问题：`--workdir` 指向一个已经存在的普通目录时，`setup()` 会把它整个删掉。
   - 改法：目录已存在时，只有在里面有 `.orch-demo` 标记、或者目录是空的，才允许清空重建；否则报错 `目录已存在且不是演习沙盒：<路径>。请另选 --workdir，或先手动清空。`，退出码 1，不碰里面的任何文件。`--clean` 也遵守同样的规则。

2. **命令回显（必须）**
   - 实际执行的 argv 不变，回显改成 `$ orch <参数>`，去掉 python 路径、`orch.py` 路径和 `--root <沙盒>`。
   - 开场在「沙盒目录」那一行下面加一句：`下面的 orch 指 python orch.py --root <沙盒>。`
   - 回显里的路径参数一律写成相对沙盒的路径。
   - 失败诊断里「失败命令」那一行保留完整 argv，方便复制排查。
   - `setup()` 里的 git 建仓和初始提交改成静默执行，不回显也不转印输出；只有失败时才把命令和输出打印出来。

3. **旁白和 orch 输出要分得开（必须）**
   - orch 子进程的每一行输出前加 `  │ `（两个空格、竖线、一个空格）。
   - 演习旁白顶格。每段旁白前空一行，`$` 回显也顶格。
   - 没有颜色时（`NO_COLOR`）也必须一眼分得清。
   - 不要和 orch 的原话重复。例如 `quota --clear` 之后不要再写一句一样的；clear 之后写成 `✓ 已归档 N 条运行记录（plans/、receipts/、reviews/ 原样保留）。`

4. **剧情补白（必须）**
   - 第 3 幕调研单之前：`↷ 调研单（类型：调研）：Codex 额度冷却中，跳过，交给 Gemini 和 DeepSeek 并行。`
   - 第 4 幕开场那句改用旁白样式：前面加 `▸ `。
   - 第 5 幕：
     - 慢任务的剧本标记不要出现在回显里。新增 fixture `fixtures/scan.md`（内容带 `<!-- demo: slow -->`，复制到沙盒的 `tasks/`），改用 `run deepseek -f tasks/scan.md --title 扫描全部历史配方 --bg --no-skills`。
     - `wait --timeout 2` 之后补一句：`▸ 等待超时（退出码 3），任务还在跑，下面手动喊停。`
   - 第 6 幕：改完工作区之后、`review --working` 之前补一句：`▸ 已在工作区修正 brew.py（拒绝 0 秒），用 --working 复查未提交的改动。`

5. **幕标题（必须）**
   - 序幕、第 5 幕、第 7 幕不写「流程第 N 步」，分别写成 `· 准备`、`· 日常`、`· 日常`。
   - 真跑模式的第 2 幕写 `流程第 4–5 步`。

6. **标点和交互细节（必须）**
   - `确认继续？［y/N］` 改成 `确认继续？[y/N] `（半角方括号，结尾留一个空格）。
   - live 模式下，如果所选幕里没有可真跑的，要在列出调用清单和询问之前就退出，提示 `所选幕次没有真跑内容。真跑模式只支持第 0、1、2、6、7 幕，请调整 --only 或改用 --mode mock。`
   - 端口报错：用户没指定端口时写成 `8766 起没有可用的演示端口。请通过 --port 指定空端口。`
   - 拼接 `{error}` 前先去掉末尾的「。」，不能出现「。。」。
   - 启动前就失败时写 `✗ 启动失败：…`；序幕失败时写 `✗ 序幕失败：…`。不出现「第 0 幕」。

7. **建议（顺手做）**
   - 旁白：
     - 第 2 幕退回改成 `↩ Gemini 退回第 1 版，指出 2 处问题：水温单位缺空格，空配方缺提示。`
     - 升档改成 `✓ 轻档回执 blocked，自动升到中档重跑后交付。`
     - 第 3 轮审查改成 `✓ 用 --force 放行第 3 轮，审查结论为 APPROVE。`
   - 用词：「两条运行记录」改成「2 条运行记录」；模式名统一写 `模拟（mock · 0 费用）` / `真跑（live · 真实额度）`；`orch doctor` 改成 `python orch.py doctor`。
   - `--help`：description 和每个参数都写中文说明。
   - README：
     - 示例命令加行尾注释。
     - 补一句怎么看看板：切到「按任务」，点卡片看「回执」和「输出」；结束时按 Enter 关闭。
     - 「演员」统一改成「模拟 agent」。

## 接口（必须严格遵守）
参数、退出码、沙盒布局、agents.toml 模板都不变；`mock_agent.py` 不改。

## 设计规范
- 遵守 `design-copywriting` 和 `design-typography`：中文和西文之间加空格，标点用全角；命令里的方括号保持半角。
- 偏离的地方在回执 notes 里写理由。

## 不要做
- 不改 `orch.py`、`mock_agent.py` 和 `tests/` 下的任何文件。
- 不重构和这张单无关的逻辑。

## 验收标准
- [ ] `python -m unittest tests.test_example_walkthrough -v` 全部通过。测试新增了 `test_refuses_to_wipe_foreign_workdir` 和 `test_command_echo_is_short`，现在会失败。
- [ ] 在回执 notes 里贴一段 `NO_COLOR=1`、`--pace fast --headless` 输出的第 3 幕全文。

## 相关文件
- `examples/walkthrough/run_demo.py`
- `examples/walkthrough/README.md`
- `reviews/2026-12-06-walkthrough-gemini.md`（只在需要原文时查）
