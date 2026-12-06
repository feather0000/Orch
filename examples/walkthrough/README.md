# orch 全流程演习

用虚拟项目 brew 演练从并列方案到归档恢复的流程。默认模式为模拟（mock · 0 费用），使用模拟 agent。需要 Python 3.11 或以上版本和 Git。

```sh
python examples/walkthrough/run_demo.py  # 打开看板，按演出节奏运行全部幕次
python examples/walkthrough/run_demo.py --pace fast --headless  # 跳过看板和演出停顿
python examples/walkthrough/run_demo.py --only 6 --pace step  # 只演示分支审查
```

不想跑也可以先看一遍：[sample-output.txt](sample-output.txt) 是 `--pace fast --headless` 的完整输出，本机路径已换成 `<仓库>`、`<沙盒>` 等占位符。

默认从 8766 起选空端口并打开演示看板。切到「按任务」，点卡片看「回执」和「输出」。演习结束时按 Enter 关闭看板。

默认沙盒目录为 `examples/walkthrough/.sandbox/`。指定 `--workdir` 时可使用新目录、空目录或带 `.orch-demo` 标记的演习沙盒。启动时重建沙盒，退出后默认保留，可回看 `.orch/runs/`、`logs/` 和交付物。

| 幕 | 演示 | 覆盖命令 |
| --- | --- | --- |
| 序幕（0） | 初始化、诊断与试音 | `init`、`doctor`、`run selftest` |
| 1 | Gemini 并列方案落盘 | `plan --bg`、`wait` |
| 2 | 冲煮卡片交付、验收退回、返工复查 | `dispatch --to`、`dispatch`、`run -f --task --title` |
| 3 | 简单单交接、调研单并行、复杂单交还主控 | `dispatch`、`wait`、`quota`、`quota --clear` |
| 4 | 轻档受阻，自动升到中档 | `dispatch --to`、`wait` |
| 5 | 后台日志、等待超时和停止 | `run --bg --no-skills`、`logs`、`wait --timeout`、`stop`、`status` |
| 6 | 分支审查、工作区复查、两轮护栏与强制放行 | `review`、`review --working`、`review --force` |
| 7 | 归档和恢复，核对运行记录 | `status -a`、`clear --yes`、`clear --restore` |

| 参数 | 用法 |
| --- | --- |
| `--mode mock\|live` | 默认使用模拟（mock · 0 费用）。真跑（live · 真实额度）支持第 0、1、2、6、7 幕，启动前列出真实调用，输入 `y` 继续。 |
| `--pace theater\|step\|fast` | 默认 `theater`，模拟 agent 逐行停 0.35 秒，4 处停 2 秒。`step` 在两幕之间等待确认，`fast` 跳过演出停顿。 |
| `--headless` | 关闭看板和按键等待。真跑的额度确认仍有效。 |
| `--port PORT` | 指定演示看板端口。 |
| `--workdir DIR` | 指定沙盒目录。已有目录须为空或带 `.orch-demo` 标记。 |
| `--only N[,N...]` | 按幕次运行，例如 `--only 3,5`。 |
| `--keep` / `--clean` | 退出后保留沙盒（默认）或删除沙盒。 |
| `--yes-spend` | 跳过真跑的额度确认。 |

真跑需要 `agy`、`codex` 和 `claude` 可用，并为所选 CLI 配好认证。运行 `python orch.py doctor` 查看安装提示。Codex 使用沙盒内独立的 `CODEX_HOME`，可从环境提供 API 凭据。

退出码 `0` 表示演习通过、取消真跑或所选幕次没有真跑内容，`1` 表示启动或演习失败。失败时会显示失败阶段，有可用信息时还会显示完整命令和日志末尾。设置 `ORCH_DEMO_BREAK=3` 可注入第 3 幕故障。
