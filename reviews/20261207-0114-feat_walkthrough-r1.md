VERDICT: REQUEST_CHANGES

整体质量高：沙盒隔离、路径穿越防护（`mock_agent.write_artifact`）、`--workdir` 的标记/空目录双重保护都做对了，和 orch 的契约（`HANDOFF_NOTE`、`你的结果写到`、`把回执写到`、`quota.json` 结构、`created` 带时区因此 `after()` 的 `.timestamp()` 正确）我逐条核对过，都对得上。问题集中在「删除沙盒」这条唯一有破坏性的路径没有测试覆盖，以及一条验收标准没落地。

## 高

1. **`examples/walkthrough/run_demo.py:100-101` — `shutil.rmtree(onerror=...)` 在 Python 3.14 上可能直接 `TypeError`**
   `onerror` 自 3.12 起废弃，并被列为「Python 3.14 移除」。而 `sample-output.txt:11` 显示开发机就是 **3.14.2**。我在这里没有执行权限，无法实测确认 3.14 是否真的删掉了该参数，但风险点很明确：这是**第二次用同一个沙盒目录重跑**（`setup()` 里 `if self.root.exists(): remove_sandbox(...)`）和 `--clean` 的唯一代码路径，而测试全部使用全新的临时目录（`tests/test_example_walkthrough.py` 的 `run_demo(Path(tmp) / "sb")`），所以这条路径**一次都没被自动化覆盖**。注释「onerror also works on Python 3.11」只说明了下限，没覆盖上限。
   建议改法：按版本选参数，并补一个「同一 workdir 连跑两次」的测试（顺带覆盖 Windows 只读 git 对象）：
   ```python
   key = "onexc" if sys.version_info >= (3, 12) else "onerror"
   shutil.rmtree(root, **{key: remove_readonly})
   ```
   注意 `onexc` 的回调签名是 `(func, path, exc)`，`remove_readonly` 需要同时兼容两种签名（或写两个小包装）。严重程度：高（若参数确已移除，默认沙盒的第二次运行会直接崩）。

## 中

2. **`tests/test_example_walkthrough.py` — 缺少定稿验收标准第 7 条**
   `plans/2026-12-06-walkthrough-final.md` §4.7 要求「用演习结束后的沙盒调用 `orch.start_server(..., port=0)`，`GET /api/runs` 的 threads 至少有 3 条任务线」。测试里只有 `test_rework_thread_has_two_rounds` 里的 `assertGreaterEqual(len(threads), 3)`，走的是 `orch.compute_threads()`，没有起 server、没有打 HTTP 接口。回执 `receipts/walkthrough.json` 里写的是「通过看板 API 核对」，属于人工核对，不等于自动化。
   建议改法：补一个用 `cls.sandbox` 起 `start_server(state, 0)` 的轻量测试，断言 `/api/runs` 的 `threads.threads >= 3`；或经用户同意后把该条验收标准从定稿里划掉。严重程度：中（与验收标准不符）。

3. **删除逻辑缺少正向测试，只测了拒绝分支**
   现有 `test_refuses_to_wipe_foreign_workdir` 只覆盖「非演习目录不动手」。没有测试覆盖：① 带 `.orch-demo` 标记的目录可被重建；② 空目录可被重建；③ `--clean` 退出后沙盒确实被删除。这三条正好是 fix1 返工单第 1 条新增安全逻辑的正向行为，也是问题 1 的触发路径。
   建议改法：加两个用例——在目标目录先放 `.orch-demo` 和一个 dummy 文件，跑 `--only 0`，断言退出码 0 且 dummy 已消失；再跑一次 `--only 0 --clean`，断言目录不存在。严重程度：中。

4. **`examples/walkthrough/mock_agent.py:57-66` — `slow` 剧本的循环没有任何上限**
   `ORCH_RUN_ID` 缺失时 `stop` 为 `None`，`while stop is None or not stop.exists()` 永远为真，进程会无限每 0.5 秒写一行日志；`run_demo.py` 被硬杀（taskkill / SIGKILL，绕过 `cleanup()`）时也会留下一个无限写日志的孤儿进程。
   建议改法：加一个绝对上限（例如 `deadline = time.monotonic() + 120`，或 `count > 600` 就返回 0），`ORCH_RUN_ID` 缺失时直接打印若干行后退出，而不是空转。严重程度：中。

## 低

5. **`run_demo.py:332-337` — 旁白「✓ 环境就绪，试音 4 行通过」是写死的，且不检查 `doctor` 的实际结论**
   `cmd_doctor`（`orch.py:2198-2219`）无论有没有 ✗ 都退出 0。`--mode live --only 0` 在缺 CLI 的机器上会看到满屏 ✗ 紧跟一句「环境就绪」。「4 行」同样是写死的，selftest 输出一改旁白就不实。
   建议改法：序幕里判断 `doctor` 输出含 `全部就绪` 再说「环境就绪」，否则写「环境检查有 N 项未就绪」；行数用实际统计的 selftest 输出行数。

6. **`run_demo.py:626` — live 模式静默丢弃不支持的幕次**
   `--mode live --only 3,6` 会直接只跑第 6 幕，不提示第 3 幕被丢掉；只有筛空时才有提示（`run_demo.py:627-629`）。
   建议改法：筛掉非空时打印一行「真跑模式跳过第 3 幕（只支持第 0、1、2、6、7 幕）」。

7. **`run_demo.py:415` 与 `run_demo.py:296-300` — 直读 JSON 文件，失败信息不可读**
   `quota --clear` 在没有记录时只打印「没有额度记录」并且**不写文件也不返回非 0**（`orch.py:2463-2470`），此时 `json.loads(... .read_text())` 抛 `FileNotFoundError`，最终显示成一句含糊的「第 3 幕失败」。
   建议改法：`lanes()` 里用 `load_quota` 同款的容错读法（`except (OSError, ValueError): {}`），并把断言信息写成「Codex 额度冷却标记未清除」之外的明确上下文。

8. **`run_demo.py:104-113` — `select_port` 探测后立刻释放端口**
   `probe.bind()` 成功即关闭 socket，再交给看板子进程绑定，中间有 TOCTOU 窗口。失败时已经有清晰报错和 `--port` 兜底，所以只是低优。建议改法：绑定失败时自动顺延下一个端口重试一次。

9. **命令回显与 `tasks/walkthrough-fix1.md` 第 2 条的约定不一致（仅提示，不必改）**
   返工单要求回显 `$ orch <参数>` 并在开场写「下面的 orch 指 python orch.py --root <沙盒>」；实现是 `$ python orch.py <参数>`（`run_demo.py:198`）+「下面的 python orch.py 都在沙盒里运行」。`test_command_echo_is_short` 已按新写法断言 `$ python orch.py doctor`，README 和 `sample-output.txt` 也一致。我认为新写法更好（可直接复制），这里只是记录一下偏离，并建议在回执 notes 里补一句理由——回执 `receipts/walkthrough-fix1.json` 的 notes 没提这一处偏离。

10. **`tests/test_example_walkthrough.py` 的 `test_clear_and_restore` 第一个断言恒真**
    `assertTrue(list(glob("archive*")) or "已恢复" in stdout)` 被紧随其后的 `assertIn("已恢复", ...)` 完全覆盖，起不到检查归档目录的作用。建议改法：直接断言 `.orch/archive` 下存在该批次目录（批次号可从 stdout 正则取出）。
