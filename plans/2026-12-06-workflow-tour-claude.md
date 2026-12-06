# 方案 A（Claude）：工作流巡游样例 `examples/workflow-tour`

用到的 skill：`design-copywriting`（终端旁白）。验收对照 `D:/Agents/skills/design/review-checklist.md` 的文案部分。
背景：Nowledge Mem 不可用，没查记忆。

## 1. 目标

一条命令把 orch 的工作流从头到尾跑一遍：

```powershell
python examples/workflow-tour/tour.py            # 模拟模式，默认，不花额度，约 1 分钟
python examples/workflow-tour/tour.py --live     # 真跑模式，调用真实 agent，花少量额度
```

它有三个用途：
1. **演示**：新用户看一遍就知道 CLAUDE.md 里的 7 步各对应哪个命令。
2. **冒烟测试**：改了 orch.py 以后跑一遍，能确认分道、交接、回执、审查这些都没坏。
3. **看板素材**：跑的过程中看板上有真实的任务线，截图和录屏都可以直接用。

不做的事：不产出真正的应用，不改 orch.py 的行为，不碰仓库自己的 `plans/`、`tasks/`、`.orch/`。

## 2. 架构

```
examples/workflow-tour/
  README.md            怎么跑、每一幕演示了什么、覆盖表
  tour.py              导演脚本：搭沙盒，按幕调用 orch，检查结果，打印旁白
  mock_agent.py        假 agent：按角色和剧本输出、写方案、写回执、模拟额度用完
  template/            沙盒模板（会被复制，不在这里直接跑）
    agents.toml        模拟模式：codex/gemini/deepseek/claude-review 都指向 mock_agent.py
    agents.live.toml   真跑模式：就是仓库默认配置
    tasks/
      tour-api.md      类型：复杂
      tour-copy.md     类型：简单
      tour-survey.md   类型：调研
    src/hello.py       给 review 用的一点点代码
  .run/                运行时沙盒（gitignore）
tests/test_workflow_tour.py
```

**沙盒**：每次运行先清空 `.run/`，把 `template/` 复制进去，`git init` 并提交一次作为 `main`。
之后的所有命令都是 `python orch.py --root examples/workflow-tour/.run ...`，记录都写在沙盒里。

**假 agent**：`mock_agent.py <角色>`，从 stdin 或 `{prompt_file}` 读任务。读环境变量 `ORCH_RUN_ID`，
加上派活单里的剧本标记（比如 `<!-- tour: quota -->`），决定这次怎么表现：
- `ok`：分几行慢慢输出（每行间隔 0.3–0.8 秒，看板上能看到「工作中」），按提示写回执，退出码 0。
- `quota`：输出一行 `You've hit your usage limit`，退出码 1，触发 orch 的额度交接。
- `slow`：一直输出到被 stop。
- `review`：输出审查意见，最后一行是 `VERDICT: REQUEST_CHANGES` 或 `APPROVE`（按轮次）。

模拟用的 agent 名字沿用 `codex`、`gemini`、`deepseek`，看板上的头像和颜色和平时一样。
不配 `quota_probe`，避免读本机真实的 `~/.codex` 额度。

**导演脚本**：每一幕是一个小函数，包括要跑的命令、预期的退出码和要检查的产物（文件或 run 记录里的字段）。
任何一幕不符合预期，就停下来打印 `orch logs <id>` 的末尾，退出码非 0。`--only 4,5` 只跑指定的幕，`--keep` 保留沙盒，`--pace fast|normal` 控制节奏（测试用 fast）。

## 3. 剧本（按 CLAUDE.md 的 7 步走）

| 幕 | 对应流程 | 命令 | 检查 |
|---|---|---|---|
| 0 开场 | 准备 | `init`、`doctor`、`run selftest` | doctor 全 ✓；selftest done |
| 1 出方案 | 第 1–2 步 | `plan --bg` → `wait` | `plans/` 里多一份 gemini 方案 |
| 2 裁定 | 第 3 步 | 脚本暂停，展示方案路径（`--yes` 时跳过） | — |
| 3 简单单 | 第 5 步 | `dispatch tour-copy.md`，codex 中途额度用完 → `wait` | 交给 deepseek；回执 done |
| 4 调研单 | 第 5 步 | `dispatch tour-survey.md` → `wait` | 两份 research 文件 + 两份回执 |
| 5 复杂单 | 第 5 步 | `dispatch tour-api.md` | 退出码 4，打印「交还主控」 |
| 6 指定和前台 | 第 5 步 | `dispatch --to codex --fg`、`--lane simple` | 正常完成 |
| 7 额度 | 第 5 步 | `quota` → `quota --clear codex` | 记录出现，然后被清掉 |
| 8 验收 | 第 6 步 | `run gemini -f ... --out reviews/... --task tasks/tour-api.md --title "验收：交互和文案"` | 看板把它归到 tour-api 名下 |
| 9 审查 | 第 7 步 | 建分支改 `src/hello.py` → `review` ×2 → 第 3 次被拒 → `--force` | 第 1 轮 REQUEST_CHANGES，第 2 轮 APPROVE，第 3 次退出码 2 |
| 10 管理 | 日常 | `status -a`、`logs <id>`、后台跑 slow → `stop`、`wait --timeout 2` | stopped；wait 退出码 3 |
| 11 收尾 | 日常 | `clear --yes` → `clear --restore <批次>` | 记录先清掉，再恢复 |
| 结尾 | — | 打印覆盖表 | — |

不演示的：`dashboard` 只打印地址（自动拉起由 `auto_dashboard` 负责）；自动升档依赖全局设置 `auto_model`，
脚本不去改用户的全局设置，所以只在 README 里说明。

**真跑模式**：只跑第 0、1、3、8、9 幕，每个 prompt 压到一两句话（比如「用一句话回答：1+1 等于几」）。
额度交接这类没法故意触发的剧情不跑。开始前先打印要调用哪几个 agent、大约多少次，需要按 y 确认（`--yes` 跳过）。

## 4. 终端旁白（视觉和文案）

每幕的格式统一：

```
━━ 第 3 幕 · 简单单：Codex 额度用完，DeepSeek 接手 ━━━━━━━━━━━━━━━━  流程第 5 步
  这张单写的是「类型：简单」。Codex 跑到一半报额度用完，orch 会把同一张单交给 DeepSeek。

  $ orch dispatch tasks/tour-copy.md
  ✓ 已在后台启动  id=1206-...  agent=codex
  $ orch wait 1206-...
  ↪ codex 额度用完，已交给 deepseek
  ✓ 回执 receipts/tour-copy.json：done

  ✓ 第 3 幕通过（6.2 秒）    看板：http://127.0.0.1:8765
```

- 标题行写「发生了什么」，不写命令名；说明只写一两句，告诉读者这一幕要看什么。
- 命令照原样显示，带 `$`，方便读者照着敲。输出原样转印，只缩进不改写。
- 用 ✓ ✗ ↪ ↩ 表示状态，和 orch 自己的输出用同一套符号。颜色只用三种：标题加粗，通过绿色，失败红色。没有颜色的终端（`NO_COLOR`）照样能读。
- 默认节奏：每幕之间停 1 秒；`--pace fast` 不停。
- 结尾的覆盖表：一行一个命令或功能，后面写在第几幕演示过。

## 5. 验收标准

自动化（先写成会失败的测试 `tests/test_workflow_tour.py`）：
1. 模拟模式 `tour.py --pace fast --yes` 退出码 0，在 90 秒内完成，期间不访问网络（假 agent 不联网，`PATH` 里不需要 codex/agy/dsh）。
2. 跑完以后，沙盒里有第 3 节表格「检查」列要求的所有产物。
3. 仓库根目录的 `.orch/`、`plans/`、`tasks/`、`receipts/` 没有新增文件。
4. `--only 3` 只跑第 3 幕，也能通过（它会自己准备好需要的前置条件）。
5. 故意把假 agent 改坏一处（测试里用环境变量注入），tour.py 退出码非 0，并打印出出问题那一幕的编号。

人工：
6. 开着看板跑一遍：能看到 codex → deepseek 的交接、gemini+deepseek 并行、审查结论，任务线按派活单归好组。
7. 旁白对照 review-checklist 的文案部分：没有黑话，每幕一看就知道在演示什么。

## 6. 取舍

- **默认用模拟模式**：能演示额度交接、交还主控这些平时很难碰到的路径，不花钱，结果稳定，可以放进测试。缺点是看不到真实模型的输出，所以另留一个最小的 `--live`。
- **沙盒放在仓库里的 `.run/`**（而不是系统临时目录）：看板和用户都容易找到；用 gitignore 挡住，不会被提交。
- **一个脚本串到底，不拆成多个小样例**：故事连贯，覆盖表一目了然；`--only` 解决单独调试某一幕的需求。
