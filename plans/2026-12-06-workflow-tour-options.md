# 工作流演示脚本：方案对比

- 方案 A（Claude）：`plans/2026-12-06-workflow-tour-claude.md`
- 方案 B（Gemini）：`plans/20261206-1645-gemini.md`

两份的大方向一致：
- 都放在 `examples/` 下，沙盒被 gitignore 挡住，自带一个独立的 git 仓库。
- 默认用 `mock_agent.py` 扮演 codex、gemini、deepseek、claude-review，不花额度。真跑模式要先确认才开始。
- 都不改 `orch.py`，只当外部调用者，通过 `python orch.py --root <沙盒>` 调用。
- 都覆盖了 init、doctor、run、plan、dispatch 的三条分道、quota、review 的轮数上限、stop、status、logs、clear 和 restore。
- 都配一个端到端测试，检查生成的文件和仓库没有被弄脏。

## 关键差异

| 维度 | A（Claude） | B（Gemini） |
|---|---|---|
| 故事 | 没有主题。12 幕直接对着 CLAUDE.md 的 7 步，一幕演示一个功能 | 虚拟项目 **brew**（手冲咖啡计时器），序幕加 6 幕，像真实开发的一天 |
| 返工闭环 | **没有** | **有**：派活 → Gemini 验收退回 → 派 `brew-card-fix1` 返工单 → 复查通过，看板的「按任务」视图里会出现 2 轮任务线 |
| 审查 | 两次都审分支 diff | 第 2 轮用 `--working` 审工作区，多覆盖一个参数 |
| 节奏 | `normal` / `fast` | `theater`（高潮处停 2 秒左右）/ `step`（每幕按 Enter 继续，适合录屏和现场讲解）/ `fast` |
| 看板 | 用你平时的看板，只打印地址 | **单独开一个看板**（8766 起），开演时自动打开，结束时按 Enter 关掉；终端里每幕提示「去看板上看哪里」 |
| 隔离 | 沙盒目录、不配 `quota_probe` | 再多三层：`ORCH_APP_DIR` 隔离全局设置和最近项目，`CODEX_HOME` 指向空目录，git 身份只设在沙盒里 |
| 运行模式 | mock / live | mock / live / **hybrid**（只把指定的 1 个 agent 接真 CLI） |
| 坑 | — | 指出 `dispatch` 和 `run -f` 按当前目录找文件，所以子进程的 cwd 要设成沙盒；假 agent 的 stdin 和 `{prompt_file}` 两种传参都覆盖到 |
| 验收 | 90 秒以内；`--only` 单幕可跑；**故意弄坏假 agent，脚本要报出是哪一幕失败** | 20 秒以内；用沙盒起看板，断言 API 返回的角色状态、任务线条数和阶段；在源码里扫描隐私信息和空话 |
| 命名 | `examples/workflow-tour/tour.py` | `examples/walkthrough/run_demo.py` |

## 各自的取舍

- **A** 和流程文档一一对应，读起来像一张对照表，实现也简单。缺点是不像在讲故事，少了返工这条常见路径，看板上的画面也比较散。
- **B** 演起来更好看，返工线、独立看板、看板提示都是给观众设计的。隔离也做得更彻底。代价是代码多：要多开一个看板进程，退出时要清理，节奏有三档，还有 hybrid 模式。20 秒的上限在 Windows 上启动这么多进程，可能偏紧。

## Claude 的推荐

以 **B 为主体**：用 brew 的故事、返工闭环、`--working`、独立看板、`step` 节奏和三层隔离，以及 B 指出的 cwd 问题。

从 A 带过来：
- 每幕标出「流程第 N 步」，让观众把它和 CLAUDE.md 对上。
- `--only` 单独跑某一幕。
- 故障注入测试：故意弄坏假 agent，脚本要报出是哪一幕失败。

再补一处两份都没做到的：**自动升档**。B 已经用 `ORCH_APP_DIR` 把全局设置隔离开了，所以可以在沙盒里打开 `auto_model`，演示一张单先 blocked、再自动换高一档重跑，不会碰到你的真实设置。

建议先不做 **hybrid**，以后需要再加。耗时上限定为 **60 秒**。

## 需要你裁定

1. 选 A、B，还是按上面的推荐合并？
2. hybrid 模式现在做，还是以后再说？
3. 目录名用 `examples/walkthrough`（B），还是 `examples/workflow-tour`（A）？
