# 定稿：全流程演习 `examples/walkthrough`

裁定（2026-12-06，用户）：按推荐合并。以方案 B（Gemini）为主体，加入方案 A 的几项，再补上自动升档。
混合模式（hybrid）以后再做；目录名用 `examples/walkthrough`。
用到的 skill：`design-copywriting`、`design-typography`（终端旁白）。验收对照 `D:/Agents/skills/design/review-checklist.md` 的文案部分。

## 1. 定下来的

- 入口是 `python examples/walkthrough/run_demo.py`，默认用模拟模式，不花额度。主题是虚拟项目 **brew**（手冲咖啡计时器），由序幕和 7 幕组成（见第 3 节）。
- 演员脚本是 `mock_agent.py`，只用标准库。agents.toml 里的 codex、gemini、deepseek、claude-review 都指向它。
  codex 和 claude-review 从 stdin 读任务，gemini 和 deepseek 用 `{prompt_file}` 读任务，这样两种传参方式都能覆盖到。
- 只当外部调用者，所有命令都是 `python <repo>/orch.py --root <沙盒> ...`，**子进程的 cwd 设为沙盒**（因为 dispatch 和 `run -f` 按 cwd 找文件）。不改 `orch.py`。
- 隔离：
  - 沙盒默认放在 `examples/walkthrough/.sandbox/`（被 gitignore 忽略），每次运行先清空。
  - 沙盒里执行 `git init -b main`，git 身份只写在沙盒仓库里。
  - 设 `ORCH_APP_DIR=<沙盒>/.orch-app`，在里面预先写好 `state.json`：`{"auto_model": true}`。
  - 设 `CODEX_HOME=<沙盒>/.codex-empty`。
  - agents.toml 里不写 `quota_probe`。`auto_dashboard = false`，看板由脚本自己管。`skills_index = "{builtin_skills}"`。
- 看板：默认从 8766 起找空端口，单独开一个 `orch dashboard --root <沙盒> --port P --no-open`，然后由脚本打开浏览器。
  结束时等用户按 Enter，再 `POST /api/shutdown`（带 `X-Orch: 1`）把它关掉，失败就直接 terminate。`--headless` 不开看板。
- 节奏有三档：
  - `theater`（默认）：演员每行停 0.35 秒，4 个高潮处停 2 秒。
  - `step`：每幕结束后提示 `[Enter] 下一幕 · [a] 跑完剩下的 · [q] 退出`。
  - `fast`：不停顿，演员也不停顿。
- 真跑模式 `--mode live`：只跑序幕、第 1 幕、一张极简派活单、`review --working`、`status`、`clear` 和 `restore`。
  开始前先列出预计调用清单，要输入 y 才执行；`--yes-spend` 可以跳过确认。没确认就干净退出，不调用任何 agent。
- `--only 3,5`：只跑指定的幕，每幕自己准备好前置条件。任何一幕不符合预期，就打印幕号、失败的命令和 `orch logs` 的末尾，然后以非 0 退出。

## 2. 演员协议（`mock_agent.py`）

```
python mock_agent.py [--effort low|medium|high] <role> [prompt_file]
  role: codex | gemini | deepseek | claude-review
  任务内容：有 prompt_file 参数就读文件，否则读 stdin
  节奏：环境变量 ORCH_DEMO_DELAY（秒，默认 0）
  剧本：读任务里的 <!-- demo: <cue> --> 标记（没有就按 ok 处理）
```

| cue | 表现 |
|---|---|
| `ok` | 分几行输出；如果任务里有「把回执写到 `<路径>`」，就写一份合法回执，`status=done`；如果任务要求写 research 或其他文件，也一并写出；退出码 0 |
| `quota-once` | 第一次被 codex 接到时，输出 `You've hit your usage limit` 并以 1 退出。之后由接手的人照 `ok` 完成 |
| `reject-then-pass` | 验收用：任务标题里没有「复查」就输出两处问题；有就输出「通过」 |
| `blocked-low` | `--effort low` 时写 `status=blocked` 的回执；更高档位时写 `done` |
| `slow` | 每 0.5 秒输出一行，一直输出到被 stop |
| `fail` | 退出码 1，不写回执（只给故障注入测试用） |
| 审查 | role 是 claude-review 时，按 prompt 里的「第 N 轮」决定结论：第 1 轮输出 `VERDICT: REQUEST_CHANGES`，其他轮输出 `VERDICT: APPROVE` |

额度交接只能用 codex 跑一次就报错来模拟（日志里出现 quota 字样，orch 才会交接）。
演员靠 `ORCH_RUN_ID` 和接手说明来判断：任务里出现 orch 附加的接手说明，就说明已经交接过，这次照 `ok` 完成。

故障注入：环境变量 `ORCH_DEMO_BREAK=<幕号>` 会让那一幕的演员改用 `fail`，供测试检查脚本能不能报出失败的幕。

## 3. 剧本

| 幕 | 流程 | 内容 | 必须满足 |
|---|---|---|---|
| 序幕 | 准备 | `init`、`doctor`、`run selftest` | 都以 0 退出 |
| 1 并列方案 | 第 1–3 步 | `plan --bg` → `wait` | `plans/` 里有 gemini 方案，对应 run 的状态是 done |
| 2 派活、验收、返工 | 第 4–6 步 | `dispatch brew-card.md`（简单，`--to codex`）→ `run gemini --task tasks/brew-card.md --title "验收：格式与文案"`（退回）→ `dispatch brew-card-fix1.md` → `run gemini ... --title "验收：复查"`（通过） | `compute_threads` 里 brew-card 这条线有 2 轮 |
| 3 额度与分道 | 第 5 步 | `pour-timer`（简单，quota-once）→ 交给 deepseek；`roast-notes`（调研）→ gemini 和 deepseek 并行；`recipe-engine`（复杂）→ 退出码 4；`quota` → `quota --clear codex` | codex 的 run 记录有 `quota_exhausted` 和 `handed_to_agent=deepseek`；两份 research 文件和两份回执；clear 之后 `quota_block` 为 None |
| 4 自动升档 | 第 5 步 | `scale-check`（`档位：轻`，blocked-low）→ `wait` | 原 run 有 `escalated_to`；新 run 的 tier 是 standard，状态 done |
| 5 跟踪与喊停 | 日常 | `run deepseek --bg --no-skills`（slow）→ `logs <id>` → `wait <id> --timeout 2`（退出码 3）→ `stop` → `status` | 状态是 stopped |
| 6 审查 | 第 7 步 | 切到 `feat/brew-card` 分支并提交 → `review`（REQUEST_CHANGES）→ 在工作区修改 → `review --working`（APPROVE）→ `review`（退出码 2）→ `review --force` | 3 份审查记录的 verdict 依次是 REQUEST_CHANGES、APPROVE、APPROVE |
| 7 清空与恢复 | 日常 | `status -a` → `clear --yes` → `clear --restore <批次>` | 恢复后 run 的数量和清空前一样 |

每幕的标题行带「流程第 N 步」。终端文案以方案 B 第 4 节的成品文案为准，做以下修改：
- 第 3 幕调研单的说明改成「Codex 额度冷却中，跳过」。
- 新增第 4 幕的文案：「这张单标了『档位：轻』，低档跑不动就自动换高一档重跑」。
- 落幕的覆盖统计按实际数据生成，不写死数字。

## 4. 验收标准

自动化：`python -m unittest tests.test_example_walkthrough -v`
1. `--mode mock --pace fast --headless --workdir <tmp>`：退出码 0，60 秒内完成。
2. 第 3 节「必须满足」那一列全部成立，直接读沙盒里的 `.orch/runs/*.json` 和产物文件来检查。
3. 主仓库的 `plans/ tasks/ receipts/ reviews/ research/ .orch/runs/` 文件列表在跑之前和跑之后一样；真实的 `ORCH_APP_DIR` 没有被写入。
4. `--only 6` 单独跑也能通过。
5. 设 `ORCH_DEMO_BREAK=3` 时，退出码非 0，输出里有「第 3 幕」。
6. `--mode live` 没有确认（stdin 输入 n）时，退出码 0 且不调用任何 agent：沙盒里没有 run 记录，或者根本没建沙盒。
7. 用演习结束后的沙盒调用 `orch.start_server(..., port=0)`，`GET /api/runs` 的 threads 至少有 3 条任务线。

人工（Claude + Gemini）：
8. 用 theater 节奏开着看板跑一遍，交接、并行、返工线、升档、审查结论都能在看板上看到。
9. 旁白对照 review-checklist 的文案部分检查。
