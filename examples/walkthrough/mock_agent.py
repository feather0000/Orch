"""Deterministic actors for the walkthrough's orch subprocesses."""

import argparse
import json
import os
from pathlib import Path
import re
import sys
import time


ROLES = ("codex", "gemini", "deepseek", "claude-review")
HANDOFF = "## 接手说明（由 orch 自动附加）"
RESEARCH = {
    "gemini": "# 浅烘冲煮起点\n\n从 94 °C、粉水比 1:16 开始，记录酸甜平衡。\n",
    "deepseek": "# 深烘冲煮起点\n\n从 88 °C、粉水比 1:15 开始，记录苦味和余韵。\n",
}


def write_artifact(name, content):
    root = Path.cwd().resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"产物路径超出沙盒：{path}（沙盒 {root}）")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path.relative_to(root).as_posix()


def run_title(prompt):
    run_id = os.environ.get("ORCH_RUN_ID", "")
    if run_id:
        record = Path(".orch/runs") / f"{run_id}.json"
        if record.is_file():
            return json.loads(record.read_text(encoding="utf-8"))["title"]
    return next(iter(prompt.splitlines()), "")


def act(role, effort, prompt):
    delay = float(os.environ.get("ORCH_DEMO_DELAY", "0"))

    def say(line):
        print(line, flush=True)
        if delay > 0:
            time.sleep(delay)

    cue = re.search(r"<!--\s*demo:\s*([\w-]+)\s*-->", prompt)
    cue = cue[1] if cue else "ok"
    broken_act = os.environ.get("ORCH_DEMO_BREAK")
    if broken_act and broken_act == os.environ.get("ORCH_DEMO_ACT"):
        cue = "fail"
    handoff = HANDOFF in prompt

    if cue == "fail":
        say(f"{role}：故障注入，交付中止。")
        return 1
    if cue == "slow":
        run_id = os.environ.get("ORCH_RUN_ID")
        stop = Path(".orch/runs") / f"{run_id}.stop" if run_id else None
        # 上限 120 秒：没有 run id、或导演脚本被硬杀没来得及 stop 时，不留下一直写日志的孤儿进程。
        deadline = time.monotonic() + (120 if stop else 3)
        count = 0
        while (stop is None or not stop.exists()) and time.monotonic() < deadline:
            count += 1
            print(f"扫描配方 · 第 {count} 批", flush=True)
            time.sleep(0.5)
        return 0
    if cue == "quota-once" and role == "codex" and not handoff:
        say("Codex：已读分段注水提示的派活单。")
        say("You've hit your usage limit")
        return 1
    if cue == "reject-then-pass":
        if "复查" in run_title(prompt):
            say("通过：水温单位间距和空配方提示均已修正。")
        else:
            say("退回：水温与 °C 之间缺少空格。")
            say("退回：空配方缺少「请选择配方」提示。")
        return 0
    if role == "claude-review":
        round_match = re.search(r"第\s*(\d+)(?:/\d+)?\s*轮", prompt)
        first = round_match is not None and round_match[1] == "1"
        say("VERDICT: REQUEST_CHANGES" if first else "VERDICT: APPROVE")
        say("brew.py：计时应拒绝 0 秒（中）。" if first else "计时长度的边界检查通过。")
        return 0

    status = "blocked" if cue == "blocked-low" and effort == "low" else "done"
    files = []
    say("已读接手说明，继续交付。" if handoff else f"{role}：已读任务。")
    if status == "done":
        for artifact in re.finditer(
            r"交付文件：\x60([^\x60]+)\x60[^\n]*\n.*?^\x60{3}python\n(.*?)^\x60{3}",
            prompt, re.M | re.S,
        ):
            files.append(write_artifact(artifact[1], artifact[2]))
        research = re.search(r"你的结果写到 \x60([^\x60]+)\x60", prompt)
        if research:
            notes = RESEARCH.get(role, "# 冲煮参数\n\n记录水温、粉水比和注水时间。\n")
            files.append(write_artifact(research[1], notes))
        for name in files:
            say(f"已写入 {name}。")

    receipt = re.search(r"把回执写到 \x60([^\x60]+)\x60", prompt)
    if receipt:
        task = re.search(r'"task":\s*"([^"]+)"', prompt)
        result = {
            "task": task[1] if task else "",
            "status": status,
            "files_changed": files,
            "tests": {"command": "", "passed": status == "done", "summary": "模拟交付"},
            "notes": "轻档未能完成归零检查。" if status == "blocked" else "模拟交付。",
            "handoff": handoff,
        }
        write_artifact(receipt[1], json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        say(f"回执 {receipt[1]} · {status}")
    elif not files:
        say("# brew 并列方案")
        say("先为分段注水加计时提示，再在冲煮卡片显示配方名和水温。")
        say("验收时检查闷蒸结束、空配方、水温单位间距。")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--effort", choices=("low", "medium", "high"))
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("prompt_file", type=Path, nargs="?")
    args = parser.parse_args()
    prompt = (args.prompt_file.read_text(encoding="utf-8")
              if args.prompt_file else sys.stdin.buffer.read().decode("utf-8"))
    return act(args.role, args.effort, prompt)


if __name__ == "__main__":
    raise SystemExit(main())
