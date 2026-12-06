"""Run the orch walkthrough in a disposable Git repository."""

import argparse
from datetime import datetime
import http.client
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import time
import tomllib
import webbrowser


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FIXTURES = HERE / "fixtures"
ACTS = (
    ("准备", "序幕 · 通电与试音"),
    ("流程第 1–3 步", "副指挥独立出方案"),
    ("流程第 4–6 步", "派活、验收与返工"),
    ("流程第 5 步", "额度告急，三条分道自动分流"),
    ("流程第 5 步", "自动升档"),
    ("日常", "跟踪日志与中途喊停"),
    ("流程第 7 步", "分支审查与两轮护栏"),
    ("日常", "清空归档与恢复"),
)
MODES = {"mock": "模拟（mock · 0 费用）", "live": "真跑（live · 真实额度）"}
LIVE_AGENTS = {1: "gemini", 2: "codex", 6: "claude-review"}
ACTIVE = {"queued", "running"}
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


class DemoError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise DemoError(message)


def ask(prompt):
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return ""


def command_line(argv):
    return subprocess.list2cmdline(argv) if os.name == "nt" else shlex.join(argv)


def workdir(path):
    absolute = path.absolute()
    root = path.resolve()
    home = Path.home()
    anchors = [REPO, HERE, Path.cwd(), home]
    protected = [FIXTURES, home / ".codex", home / ".claude"]
    protected += [REPO / p for p in (
        ".git", ".agents", ".codex", ".aws", ".orch", "plans", "tasks", "receipts",
        "research", "reviews", "tests", "skills",
    )]
    app_home = (Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
                if os.name == "nt" else home / ".local/share")
    protected.append(app_home / "orch")
    for name in ("ORCH_APP_DIR", "CODEX_HOME"):
        if os.environ.get(name):
            protected.append(Path(os.environ[name]).absolute())
    actual = Path(os.path.normpath(absolute))
    require(root == actual and not actual.is_symlink(), f"沙盒不能经由符号链接或目录联接：{path}")
    require(not any(p.is_relative_to(root) for p in anchors + protected)
            and not any(root.is_relative_to(p) for p in protected),
            f"沙盒路径与现有工作目录冲突：{path}。请另选 --workdir。")
    if root.exists():
        require(root.is_dir(), f"沙盒路径不是目录：{root}。请另选 --workdir。")
        marker = root / ".orch-demo"
        require((marker.is_file() and not marker.is_symlink()) or next(root.iterdir(), None) is None,
                f"目录已存在且不是演习沙盒：{root}。请另选 --workdir，或先手动清空。")
    return root


def remove_sandbox(root):
    root = workdir(root)

    def remove_readonly(action, name, exc):
        if isinstance(exc, tuple):  # onerror 传 exc_info 三元组，onexc 直接传异常
            exc = exc[1]
        if (os.name != "nt" or not isinstance(exc, PermissionError)
                or not Path(name).resolve().is_relative_to(root)):
            raise exc
        os.chmod(name, stat.S_IREAD | stat.S_IWRITE)
        action(name)

    # Windows 上 git 对象是只读的。3.12 起用 onexc，onerror 已弃用。
    key = "onexc" if sys.version_info >= (3, 12) else "onerror"
    shutil.rmtree(root, **{key: remove_readonly})


def select_port(requested):
    for port in (range(8766, 65536) if requested is None else (requested,)):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
        return port
    detail = "8766 起没有可用的演示端口" if requested is None else f"演示端口 {requested} 不可用"
    raise DemoError(f"{detail}。请通过 --port 指定空端口。")


class Demo:
    def __init__(self, args):
        self.args = args
        self.act = None
        self.root = workdir(args.workdir)
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(
            ORCH_APP_DIR=str(self.root / ".orch-app"),
            CODEX_HOME=str(self.root / ".codex-empty"),
            ORCH_NO_DASHBOARD="1",
            ORCH_DEMO_DELAY="0.35" if args.pace == "theater" else "0",
            PYTHONIOENCODING="utf-8",
            PYTHONUNBUFFERED="1",
            PYTHONUTF8="1",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
        )
        self.color = sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"
        self.last_command = None
        self.dashboard = None
        self.port = None
        self.url = None
        self.created = False
        self.commands = 0
        self.completed = 0

    def say(self, line, color=None):
        # Four semantic colors: terminal default, commands, actor accents, and status.
        print(f"\x1b[{color}m{line}\x1b[0m" if self.color and color else line, flush=True)

    def narrate(self, line, color=None):
        self.say(f"\n{line}", color)

    def mark(self, line):
        self.narrate(line, "33")

    def child_line(self, line):
        self.say("  │ " + line.replace(" (๑•̀ㅂ•́)و✧", "").replace(" (；´Д｀)", ""))

    def beat(self):
        if self.args.pace == "theater":
            time.sleep(2)

    def orch_argv(self, args):
        return [sys.executable, str(REPO / "orch.py"), "--root", str(self.root), *args]

    def echo(self, argv):
        self.say(f"$ {command_line(argv)}", "90")

    def command(self, argv, expected=0, *, display=None, diagnostic=False, quiet=False):
        self.last_command = command_line(argv)
        if not quiet:
            self.echo(argv if display is None else display)
        lines = []
        env = dict(self.env, ORCH_DEMO_ACT=str(self.act or 0))
        with subprocess.Popen(argv, cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding="utf-8", errors="replace") as proc:
            try:
                for raw in proc.stdout:
                    line = raw.rstrip("\r\n")
                    if not self.color:
                        line = ANSI.sub("", line)
                    lines.append(line)
                    if not diagnostic and not quiet:
                        self.child_line(line)
                code = proc.wait()
            except BaseException:
                if proc.poll() is None:
                    proc.terminate()
                raise
        if not diagnostic:
            if quiet and code != expected:
                for line in lines:
                    self.child_line(line)
            require(code == expected, f"退出码 {code}，预期 {expected}。")
        return "\n".join(lines)

    def git(self, *args, quiet=False):
        return self.command(["git", *args], quiet=quiet)

    def orch(self, *args, expected=0, diagnostic=False):
        output = self.command(self.orch_argv(args), expected, display=("python", "orch.py", *args), diagnostic=diagnostic)
        if not diagnostic:
            self.commands += 1
        return output

    def setup(self, selected):
        require(shutil.which("git", path=self.env.get("PATH")), "找不到 Git。请安装 Git 后重跑。")
        if self.root.exists():
            remove_sandbox(self.root)
        self.root.mkdir(parents=True)
        self.created = True
        (self.root / ".orch-demo").touch()
        (self.root / ".orch-app").mkdir()
        (self.root / ".orch-app/state.json").write_text('{"auto_model": true}\n', encoding="utf-8")
        (self.root / ".codex-empty").mkdir()
        shutil.copyfile(FIXTURES / "brew.py", self.root / "brew.py")
        for folder in ("tasks", "reviews", "research"):
            (self.root / folder).mkdir()
        for fixture in FIXTURES.glob("*.md"):
            folder = "reviews" if fixture.name in ("check.md", "recheck.md") else "tasks"
            shutil.copyfile(fixture, self.root / folder / fixture.name)

        template = (FIXTURES / f"agents.{self.args.mode}.toml").read_text(encoding="utf-8")
        config = template.replace("@PYTHON@", json.dumps(sys.executable, ensure_ascii=False))
        config = config.replace("@MOCK_AGENT@", json.dumps(str(HERE / "mock_agent.py"), ensure_ascii=False))
        self.agents = tomllib.loads(config)["agents"]
        (self.root / "agents.toml").write_text(config, encoding="utf-8")
        if self.args.mode == "live":
            for number in selected:
                if name := LIVE_AGENTS.get(number):
                    exe = self.agents[name]["cmd"][0]
                    require(shutil.which(exe, path=self.env.get("PATH")),
                            f"真跑缺少 {name}（{exe}）。请运行 python orch.py doctor 查看安装提示，"
                            f"或改用{MODES['mock']}。")

        self.git("init", "-b", "main", "--template=", quiet=True)
        self.git("config", "--local", "user.name", "orch walkthrough", quiet=True)
        self.git("config", "--local", "user.email", "walkthrough@example.invalid", quiet=True)
        self.git("add", "--", "brew.py", quiet=True)
        self.git("commit", "-m", "Seed brew timer", quiet=True)
        self.last_command = None

    def http(self, method, path, *, port=None):
        connection = http.client.HTTPConnection("127.0.0.1", port or self.port, timeout=1)
        try:
            connection.request(method, path, headers={"X-Orch": "1"})
            response = connection.getresponse()
            return json.loads(response.read()) if response.status == 200 else {}
        finally:
            connection.close()

    def start_dashboard(self):
        port = select_port(self.args.port)
        args = ("dashboard", "--port", str(port), "--no-open")
        argv = self.orch_argv(args)
        self.last_command = command_line(argv)
        self.echo(("python", "orch.py", *args))
        log_path = self.root / ".dashboard.log"
        with log_path.open("w", encoding="utf-8") as log:
            self.dashboard = subprocess.Popen(argv, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
                                              stdout=log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline and self.dashboard.poll() is None:
            try:
                runtime = self.http("GET", "/api/runtime", port=port)
                project = runtime.get("active_project") or {}
                if self.dashboard.poll() is None and project.get("path") == str(self.root):
                    self.port = port
                    self.url = runtime["url"]
                    break
            except (OSError, http.client.HTTPException, ValueError):
                pass
            time.sleep(0.1)
        require(self.url, f"看板启动失败。请查看 {log_path}，或加 --headless 重跑。")
        self.commands += 1
        self.narrate(f"演习看板  {self.url}（独立端口）")
        webbrowser.open(self.url)
        if self.args.pace == "theater":
            self.say("3 秒后开演。按 Ctrl+C 可随时中止。")
            time.sleep(3)

    def close_dashboard(self):
        if self.dashboard is None or self.dashboard.poll() is not None:
            return
        if self.url:
            try:
                self.http("POST", "/api/shutdown")
                self.dashboard.wait(timeout=3)
                return
            except (OSError, ValueError, http.client.HTTPException, subprocess.TimeoutExpired):
                pass
        self.dashboard.terminate()
        try:
            self.dashboard.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.dashboard.kill()
            self.dashboard.wait()

    def records(self):
        records = (
            json.loads(path.read_text(encoding="utf-8"))
            for path in (self.root / ".orch/runs").glob("*.json")
        )
        return {record["id"]: record for record in records}

    def start(self, *args, count=1):
        before = self.records()
        self.orch(*args)
        ids = [rid for rid, rec in self.records().items()
               if rid not in before and not rec.get("handed_from") and not rec.get("tier_from")]
        require(len(ids) == count, f"得到 {len(ids)} 条新运行记录，预期 {count} 条。")
        return sorted(ids)

    def wait(self, *ids):
        self.orch("wait", *ids, "--timeout", "120" if self.args.mode == "mock" else "540")

    def delivered(self, rid):
        record = self.records()[rid]
        require(record["status"] == "done" and record.get("receipt_status") == "done",
                f"{rid} 缺少完成的交付回执。")
        return record

    def after(self, rid):
        # Dashboard task steps and test consumers sort by orch's second-resolution created field.
        created = datetime.fromisoformat(self.records()[rid]["created"]).timestamp()
        delay = created + 1 - time.time()
        if delay > 0:
            time.sleep(delay)

    def actor(self, name, line):
        color = self.agents[name]["color"].removeprefix("#")
        rgb = [int(color[i:i + 2], 16) for i in (0, 2, 4)]
        self.narrate(line, "38;2;" + ";".join(map(str, rgb)))

    def prologue(self):
        start = time.monotonic()
        self.orch("init")
        doctor = self.orch("doctor")
        self.orch("run", "selftest", "演习试音")
        elapsed = f"耗时 {time.monotonic() - start:.1f} 秒"
        if "全部就绪" in doctor:
            self.mark(f"✓ 环境就绪，试音通过（{elapsed}）。")
        else:
            missing = sum(line.lstrip().startswith("✗") for line in doctor.splitlines())
            self.mark(f"⚠ 环境检查有 {missing} 项未就绪，见上面的 ✗；试音通过（{elapsed}）。")

    def plan(self):
        prompt = "给 brew 加上分段注水提示和冲煮卡片"
        self.narrate("▸ 真实流程里，总指挥 Claude 先写方案 A，同时让 Gemini 独立出方案 B。这里只演 Gemini 这一份。")
        if self.args.mode == "live":
            prompt += "。只给约 200 字的方案，不改文件。"
        rid, = self.start("plan", prompt, "--bg")
        self.wait(rid)
        record = self.records()[rid]
        path = self.root / record["out"]
        require(record["agent"] == "gemini" and record["status"] == "done"
                and path.is_file() and path.stat().st_size > 0, "Gemini 方案未写入 plans/。")
        self.mark(f"✓ 方案已写入 {record['out']}。")
        self.narrate("▸ 接着两份方案并排对比，写进 plans/<日期>-options.md，停下来等你裁定。演习假定你已经选好，直接进入派活。")
        self.look("流转图指向「你 · 等待裁定」，可打开方案全文。")

    def rework(self):
        first, = self.start("dispatch", "tasks/brew-card.md", "--to", "codex")
        self.wait(first)
        self.delivered(first)
        self.actor("codex", "✓ Codex 交付第 1 版，回执 receipts/brew-card.json。")
        self.after(first)
        rejected, = self.acceptance("check", "验收：格式与文案", reject=True)
        self.actor("gemini", "↩ Gemini 退回第 1 版，指出 2 处问题：水温单位缺空格，空配方缺提示。")
        self.beat()
        self.after(rejected)
        fix, = self.start("dispatch", "tasks/brew-card-fix1.md")
        self.wait(fix)
        self.delivered(fix)
        self.after(fix)
        self.acceptance("recheck", "验收：复查")
        card = (self.root / "brew_card.py").read_text(encoding="utf-8")
        require(" °C" in card and "请选择配方" in card, "卡片仍缺少单位间距或空配方提示。")
        self.mark("✓ 返工通过。")
        self.look("切到「按任务」，brew-card 的 2 轮任务线共有 4 步。")

    def acceptance(self, fixture, title, *, reject=False):
        ids = self.start("run", "gemini", "-f", f"reviews/{fixture}.md", "--task", "tasks/brew-card.md",
                         "--title", title)
        record = self.records()[ids[0]]
        log = (self.root / record["log"]).read_text(encoding="utf-8")
        require(record["task"] == "tasks/brew-card.md"
                and (log.count("退回：") == 2 if reject else "通过：" in log),
                f"{title}未给出预期结论。")
        return ids

    def lanes(self):
        first, = self.start("dispatch", "tasks/pour-timer.md")
        self.wait(first)
        original = self.records()[first]
        require(original["agent"] == "codex" and original.get("quota_exhausted")
                and original.get("handed_to_agent") == "deepseek" and original.get("handed_to"),
                "Codex 未触发额度交接。")
        handoff = self.delivered(original["handed_to"])
        receipt = json.loads((self.root / handoff["receipt"]).read_text(encoding="utf-8"))
        require(handoff["agent"] == "deepseek" and receipt.get("handoff"), "接手回执缺少接手说明。")
        self.mark("↪ 这张单只派了 1 次：Codex 额度用完，orch 自动把它交给 DeepSeek，不用手动重派。")
        self.actor("deepseek", "✓ DeepSeek 按接手说明完成了剩余工作。")
        self.look("Codex 标为「额度用完」，任务线显示 DeepSeek 接手。")
        self.beat()

        self.mark("↷ 调研单（类型：调研）：Codex 额度冷却中，跳过，交给 Gemini 和 DeepSeek 并行。")
        parallel = self.start("dispatch", "tasks/roast-notes.md", count=2)
        self.look("Gemini 和 DeepSeek 各有一条并行调研记录。")
        self.wait(*parallel)
        research = {self.delivered(rid)["agent"] for rid in parallel}
        require(research == {"gemini", "deepseek"}, "调研未分给 Gemini 和 DeepSeek。")
        for agent in sorted(research):
            require((self.root / f"research/roast-notes-{agent}.md").is_file()
                    and (self.root / f"receipts/roast-notes.{agent}.json").is_file(),
                    f"{agent} 的并行调研产物或回执缺失。")
        self.mark("✓ Gemini 和 DeepSeek 已各交付 1 份调研和 1 份回执。")

        self.orch("dispatch", "tasks/recipe-engine.md", expected=4)
        self.mark("↩ 复杂单到此停止分派（退出码 4），由主控接着处理。")
        self.orch("quota")
        self.orch("quota", "--clear", "codex")
        try:
            quota = json.loads((self.root / ".orch/quota.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise DemoError(f"读不到额度记录 .orch/quota.json（{error}）。前面的 Codex 交接可能没有写下冷却标记。")
        require("codex" not in quota, "quota --clear codex 之后，额度记录里仍有 codex 的冷却标记。")

    def escalation(self):
        self.mark("▸ 这张单标了「档位：轻」，低档跑不动就自动换高一档重跑。")
        first, = self.start("dispatch", "tasks/scale-check.md", "--to", "codex")
        self.wait(first)
        original = self.records()[first]
        require(original["tier"] == "light" and original.get("receipt_status") == "blocked"
                and original.get("escalated_to"), "轻档的 blocked 回执未触发升档。")
        second = self.delivered(original["escalated_to"])
        require(second["tier"] == "standard", "升档后的运行记录应为中档。")
        self.mark("✓ 轻档回执 blocked，自动升到中档重跑后交付。")
        self.look("scale-check 任务线上可查看 2 条运行记录和档位。")
        self.beat()

    def stop(self):
        rid, = self.start("run", "deepseek", "-f", "tasks/scan.md",
                          "--title", "扫描全部历史配方", "--bg", "--no-skills")
        log = self.root / self.records()[rid]["log"]
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if log.is_file() and "扫描配方 · " in log.read_text(encoding="utf-8", errors="replace"):
                break
            if self.records()[rid]["status"] not in ACTIVE:
                break
            time.sleep(0.1)
        self.orch("logs", rid)
        self.orch("wait", rid, "--timeout", "2", expected=3)
        self.mark("▸ 等待超时（退出码 3），任务还在跑，下面手动喊停。")
        self.orch("stop", rid)
        self.orch("status")
        require(self.records()[rid]["status"] == "stopped", "任务尚未停止。")
        self.mark(f"■ 已停止 {rid}，状态为 stopped。")

    def review(self):
        self.git("switch", "-c", "feat/brew-card")
        path = self.root / "brew.py"
        base = path.read_text(encoding="utf-8")
        draft = base.replace("    return range", '    if seconds < 0:\n        raise ValueError("计时必须大于 0 秒")\n    return range')
        path.write_text(draft, encoding="utf-8")
        self.git("add", "--", "brew.py")
        self.git("commit", "-m", "Validate brew card duration")
        first, = self.start("review")
        self.check_review(first, 1, "REQUEST_CHANGES")
        self.look("Claude 标为「需要返工」，可打开第 1 轮的审查结论。")
        self.beat()
        path.write_text(draft.replace("seconds < 0", "seconds <= 0"), encoding="utf-8")
        self.after(first)
        self.mark("▸ 已在工作区修正 brew.py（拒绝 0 秒），用 --working 复查未提交的改动。")
        second, = self.start("review", "--working")
        self.check_review(second, 2, "APPROVE")
        before = self.records().keys()
        self.orch("review", expected=2)
        require(self.records().keys() == before, "轮次护栏拦截时不应创建审查记录。")
        self.mark("✓ 两轮护栏已拦截第 3 轮（退出码 2）。")
        self.after(second)
        final, = self.start("review", "--force")
        self.check_review(final, 3, "APPROVE")

    def check_review(self, rid, number, verdict):
        record = self.records()[rid]
        require(record["round"] == number and record["verdict"] == verdict,
                f"第 {number} 轮审查应为 {verdict}。")
        if number == 3:
            self.mark(f"✓ 用 --force 放行第 3 轮，审查结论为 {verdict}。")
        else:
            self.mark(f"✓ 第 {number} 轮审查结论为 {verdict}。")

    def history(self):
        if not self.records():
            self.orch("run", "selftest", "生成一条可归档的试音记录")
        before = self.records()
        self.orch("status", "-a")
        output = self.orch("clear", "--yes")
        match = re.search(r"归档 (\d{8}-\d{6}-[a-f0-9]{3})", output)
        require(match is not None and not self.records(), "历史未完整归档或缺少归档批次号。")
        self.mark(f"✓ 已归档 {len(before)} 条运行记录（plans/、receipts/、reviews/ 原样保留）。")
        restored = self.orch("clear", "--restore", match[1])
        require(f"已恢复 {len(before)} 条记录" in restored and self.records() == before,
                "恢复后的记录与归档前不一致。")
        self.mark(f"✓ 已从批次 {match[1]} 恢复 {len(before)} 条运行记录。")

    def live_delivery(self):
        rid, = self.start("dispatch", "tasks/hello-brew.md", "--to", "codex")
        self.wait(rid)
        self.delivered(rid)
        require((self.root / "hello_brew.py").is_file(), "Codex 未交付 hello_brew.py。")
        self.mark("✓ Codex 已交付 hello_brew.py。")

    def live_review(self):
        path = self.root / "hello_brew.py"
        if not path.exists():
            path.write_text('print("Hello, brew!")\n', encoding="utf-8")
        self.git("add", "-N", "--", path.name)
        rid, = self.start("review", "--working")
        verdict = self.records()[rid].get("verdict")
        require(verdict in ("APPROVE", "REQUEST_CHANGES"), "审查缺少可解析的结论。")
        self.mark(f"✓ 工作区审查结论为 {verdict}。")

    def look(self, line):
        if self.url:
            self.mark(f"◈ 看板：{line}")

    def play(self, selected):
        acts = [self.prologue, self.plan, self.rework, self.lanes,
                self.escalation, self.stop, self.review, self.history]
        if self.args.mode == "live":
            acts[2], acts[6] = self.live_delivery, self.live_review
        stepping = self.args.pace == "step" and not self.args.headless
        for index, self.act in enumerate(selected):
            step, title = ACTS[self.act]
            if self.args.mode == "live" and self.act == 2:
                step, title = "流程第 4–5 步", "派出极简任务"
            if self.args.mode == "live" and self.act == 6:
                title = "工作区审查"
            label = f"第 {self.act} 幕 · " if self.act else ""
            self.narrate(f"── {label}{title} · {step} ──")
            self.last_command = None
            acts[self.act]()
            self.completed += 1
            if stepping and index < len(selected) - 1:
                action = ask("\n[Enter] 下一幕 · [a] 跑完剩下的 · [q] 退出 ")
                if action == "q":
                    break
                stepping = action != "a"

    def curtain(self, total, start):
        records = self.records().values()
        tasks = {re.sub(r"-fix\d+$", "", Path(r["task"]).stem) for r in records if r.get("task")}
        rounds = sum(r["kind"] == "review" and r["status"] == "done" for r in records)
        title = "演习完成" if self.completed == total else "演习已结束"
        self.mark(f"━━ {title} (๑•̀ㅂ•́)و✧ ━━")
        self.say(f"模式  {MODES[self.args.mode]} · 总耗时 {time.monotonic() - start:.1f} 秒")
        self.say(f"覆盖  {self.completed} / {total} 幕 · {self.commands} 次 orch 调用 · "
                 f"{len(records)} 条运行记录 · {len(tasks)} 条任务线 · {rounds} 轮审查")
        disposition = "退出时删除" if self.args.clean else "退出后保留"
        self.say(f"沙盒  {self.root}（{disposition}）")
        if self.url and self.completed == total:
            self.narrate(f"看板停在 {self.url}。切到「按任务」，点卡片看「回执」和「输出」。")
            ask("按 Enter 关闭演示看板并退出。")

    def stage(self):
        if self.act is None:
            return "启动"
        return f"第 {self.act} 幕" if self.act else "序幕"

    def report_error(self, error):
        self.mark(f"✗ {self.stage()}失败：{str(error).rstrip('。')}。")
        if self.last_command:
            self.say(f"失败命令  $ {self.last_command}")
        records = self.records() if self.created else {}
        failed = [r for r in records.values() if r["status"] == "failed" and not r.get("handed_to")]
        latest = max(failed or list(records.values()), key=lambda r: (r["created"], r["id"]), default=None)
        if latest:
            tail = self.orch("logs", latest["id"], diagnostic=True)
            for line in tail.splitlines()[-12:]:
                self.child_line(line)
        else:
            self.say("当前没有运行日志。")
        self.say("查看以上命令输出，或用 --only 重跑对应幕次。")

    def cleanup(self):
        try:
            if self.created:
                for rid, record in self.records().items():
                    if record["status"] in ACTIVE:
                        self.orch("stop", rid, diagnostic=True)
        finally:
            self.close_dashboard()
            if self.args.clean and self.created:
                remove_sandbox(self.root)


def parse_acts(value):
    items = value.split(",")
    if any(part not in "01234567" or len(part) != 1 for part in items):
        raise argparse.ArgumentTypeError("幕次应为 0–7，例如 --only 3,5")
    return sorted({int(part) for part in items})


def parse_port(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("端口应在 1–65535 之间")
    return port


def main():
    parser = argparse.ArgumentParser(description="在独立的 Git 沙盒里运行 orch 全流程演习。", add_help=False)
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("--mode", choices=("mock", "live"), default="mock",
                        help=f"默认使用{MODES['mock']}，也可选择{MODES['live']}")
    parser.add_argument("--pace", choices=("theater", "step", "fast"), default="theater",
                        help="theater 按演出节奏播放（默认），step 逐幕确认，fast 跳过演出停顿")
    parser.add_argument("--headless", action="store_true", help="关闭看板和按键等待，仍保留真跑的额度确认")
    parser.add_argument("--port", type=parse_port, metavar="PORT", help="指定看板端口，默认从 8766 起找空端口")
    parser.add_argument("--workdir", type=Path, default=HERE / ".sandbox", metavar="DIR",
                        help="指定沙盒目录，默认使用 examples/walkthrough/.sandbox/")
    parser.add_argument("--only", type=parse_acts, default=list(range(len(ACTS))), metavar="N[,N...]",
                        help="只运行指定幕次，例如 --only 3,5")
    files = parser.add_mutually_exclusive_group()
    files.add_argument("--clean", action="store_true", help="退出后删除沙盒")
    files.add_argument("--keep", dest="clean", action="store_false", help="退出后保留沙盒（默认）")
    parser.set_defaults(clean=False)
    parser.add_argument("--yes-spend", action="store_true", help="跳过真跑的额度确认")
    args = parser.parse_args()

    selected = args.only
    live = args.mode == "live"
    if live:
        dropped = [act for act in selected if act not in (0, 1, 2, 6, 7)]
        selected = [act for act in selected if act in (0, 1, 2, 6, 7)]
        if dropped and selected:
            print(f"真跑模式跳过第 {'、'.join(map(str, dropped))} 幕（只支持第 0、1、2、6、7 幕）。")
        if not selected:
            print("所选幕次没有真跑内容。真跑模式只支持第 0、1、2、6、7 幕，请调整 --only 或改用 --mode mock。")
            return 0
        calls = {
            1: "plan → Gemini（agy），约 200 字方案",
            2: "dispatch → Codex，最多 15 行代码及回执",
            6: "review --working → Claude Review，只读审查",
        }
        billable = [calls[act] for act in selected if act in calls]
        print(f"{MODES['live']}预计发起 {len(billable)} 次真实 agent 调用，可能消耗账号额度或 API 余额。")
        for call in billable:
            print(f"  {call}")
        if not args.yes_spend and ask("确认继续？[y/N] ") != "y":
            print("已退出，未调用 agent。")
            return 0

    start = time.monotonic()
    try:
        demo = Demo(args)
    except (DemoError, OSError) as error:
        print(f"✗ 启动失败：{str(error).rstrip('。')}。", file=sys.stderr)
        return 1
    demo.say(f"orch 自动化演习 · 虚拟项目 brew · {MODES[args.mode]} (ง •̀_•́)ง")
    demo.say(f"沙盒目录  {demo.root}")
    demo.say("下面的 python orch.py 都在沙盒里运行，实际命令还带 --root <沙盒>。")
    result = 0
    try:
        demo.setup(selected)
        if not args.headless:
            demo.start_dashboard()
        demo.play(selected)
        demo.curtain(len(selected), start)
    except (DemoError, OSError, ValueError, KeyError) as error:
        demo.report_error(error)
        result = 1
    except KeyboardInterrupt:
        demo.mark(f"■ {demo.stage()}已中止。")
        result = 1
    finally:
        try:
            demo.cleanup()
        except (DemoError, OSError, ValueError) as error:
            demo.mark(f"✗ {demo.stage()}清理失败：{str(error).rstrip('。')}。请检查沙盒是否仍被占用。")
            result = 1
    return result


if __name__ == "__main__":
    # Windows redirected output may otherwise use the active ANSI codepage.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
