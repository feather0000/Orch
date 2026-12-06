# 派活单：全流程演习 examples/walkthrough

类型：复杂
档位：重

## 背景
要一条命令把 orch 的工作流（方案、派活三条分道、额度交接、返工、自动升档、验收、审查、清空恢复）全部演一遍。
这条命令同时当演示和端到端冒烟测试用，默认用模拟 agent，不花额度。
完整规范在 `plans/2026-12-06-walkthrough-final.md`，**先读它**。终端文案以 `plans/20261206-1645-gemini.md` 第 4 节为底稿，第 1–3 节只当参考。

## 要做什么
新增以下文件，按定稿规范实现：
- `examples/walkthrough/run_demo.py`：导演脚本，负责参数、沙盒、序幕加 7 幕、旁白、看板、清理。
- `examples/walkthrough/mock_agent.py`：演员，协议见规范第 2 节。
- `examples/walkthrough/fixtures/`：
  - `brew.py` 骨架（30 行以内）。
  - 派活单：`brew-card.md`、`brew-card-fix1.md`、`pour-timer.md`、`roast-notes.md`、`recipe-engine.md`、`scale-check.md`、live 用的 `hello-brew.md`。
  - 两份验收说明。
  - 模拟和真跑两份 agents.toml 模板。
- `examples/walkthrough/README.md`：一页速查，写怎么跑、每幕演示什么、参数、覆盖表。
- 根目录 `.gitignore` 追加 `examples/walkthrough/.sandbox/`。

## 接口（必须严格遵守）
```
python examples/walkthrough/run_demo.py
  --mode {mock,live}            默认 mock
  --pace {theater,step,fast}    默认 theater
  --headless                    不开看板、不等按键
  --port PORT                   演示看板端口，默认从 8766 起找空端口
  --workdir DIR                 沙盒，默认 examples/walkthrough/.sandbox（启动时先清空重建）
  --only N[,N...]               只跑指定幕（0=序幕，1..7）
  --keep / --clean              退出后保留 / 删除沙盒（默认保留）
  --yes-spend                   live 模式跳过确认
退出码：0 全部通过；1 某一幕不符合预期（输出里必须有「第 N 幕」）；live 没确认时也是 0

mock_agent.py [--effort low|medium|high] <codex|gemini|deepseek|claude-review> [prompt_file]
  剧本标记 <!-- demo: ok|quota-once|reject-then-pass|blocked-low|slow|fail -->
  环境变量：ORCH_DEMO_DELAY（每行停顿秒数），ORCH_DEMO_BREAK=<幕号>（那一幕的演员改用 fail）
```
- 调用 orch 一律用 `[sys.executable, <repo>/orch.py, "--root", <沙盒>, ...]`，cwd 设为沙盒。
- 子进程环境变量：`ORCH_APP_DIR=<沙盒>/.orch-app`（预先写入 `state.json`：`{"auto_model": true}`）、`CODEX_HOME=<沙盒>/.codex-empty`。
- 沙盒里的 agents.toml：
  - 不写 `quota_probe`，`auto_dashboard = false`，`skills_index = "{builtin_skills}"`。
  - lanes 沿用默认的三条道。
  - 给 codex 配 `[agents.codex.tiers]`：`light = ["--effort","low"]`、`standard = ["--effort","medium"]`、`heavy = ["--effort","high"]`。orch 的 `apply_tier` 会把这些参数插到 cmd 的第 2 个元素后面，也就是 `python mock_agent.py --effort low codex`。
- 第 2 幕的 brew-card 用 `--to codex` 派（前面不能被 quota 影响）。
- 第 3 幕必须按 pour-timer、roast-notes、recipe-engine、quota、quota --clear 的顺序跑。
- 第 4 幕 scale-check 用 `--to codex` 派，派活单写 `档位：轻`。

## 已核实的 orch 行为（不用再去翻代码确认）
- 额度交接：只有 run 失败且日志末尾匹配 `QUOTA_PATTERN`（例如 `You've hit your usage limit`）才会触发。被交接的人收到的任务末尾会附 `HANDOFF_NOTE`。
- 调研道并行时，回执是 `receipts/<单名>.<agent>.json`，产出是 `research/<单名>-<agent>.md`，路径都写在附加给演员的任务里。演员要从任务文本里解析出这些路径，不要写死。
- 自动升档：要同时满足 `auto_model` 为真（来自 `ORCH_APP_DIR/state.json`）、dispatch 有档位、run 失败或回执是 blocked。新 run 的档位高一档，原 run 记 `escalated_to`。`wait` 会跟到新 run。
- `review` 输出里的 `VERDICT: APPROVE|REQUEST_CHANGES` 会被解析成 verdict。每个分支最多 2 轮，第 3 轮退出码 2，加 `--force` 放行。
- `clear --yes` 会打印归档批次号，`clear --restore <批次>` 打印「已恢复 N 条记录」。
- `wait --timeout` 到时间还没完成时退出码是 3；复杂单交还主控时 `dispatch` 退出码 4。
- 看板关闭：`POST /api/shutdown`，请求头带 `X-Orch: 1`，只对网页版看板有效。

## 设计规范
- 遵守 skills 里的 `design-copywriting` 和 `design-typography`：
  - 认真但不严肃，用词克制，说事实，数字优先。
  - 中文和西文之间加空格，标点用全角。
  - 颜文字只在开场和落幕各出现一次。
- 终端只用 4 种语义色。检测到 `NO_COLOR` 或输出不是 TTY 时，退化成纯文本。
- 每幕的标题行带「流程第 N 步」，命令要原样回显（带 `$`）。
- 偏离规范的地方要在回执 notes 里写理由。

## 不要做
- 不改 `orch.py` 和已有的测试。如果发现 orch 的 bug，在回执 notes 里写清楚，不要自己修。
- 不写入仓库根目录的 `plans/ tasks/ receipts/ reviews/ research/ .orch/`，也不读写用户真实的 `ORCH_APP_DIR`。
- 不加第三方依赖，只用 Python 3.11 以上的标准库。
- 不做 hybrid 模式。

## 验收标准
- [ ] 测试命令：`python -m unittest tests.test_example_walkthrough -v`，全部通过（这个测试已经写好，不要改）。
- [ ] `python -m unittest discover -s tests` 里原有的测试没有新增失败。
- [ ] 在回执 notes 里贴一段 `--pace fast --headless` 实际输出的前 40 行。

## 相关文件
- `plans/2026-12-06-walkthrough-final.md`（规范）
- `plans/20261206-1645-gemini.md` 第 4 节（文案底稿）
- `tests/test_example_walkthrough.py`（验收）
- `tests/test_lanes.py`（假 agent 的写法可以参考）
- `orch.py`：`execute`、`cmd_dispatch`、`cmd_review`、`cmd_wait`、`clear_history`
