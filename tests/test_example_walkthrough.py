"""全流程演习 examples/walkthrough 的端到端验收（规范见 plans/2026-12-06-walkthrough-final.md）。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import orch  # noqa: E402

DEMO = ROOT / "examples" / "walkthrough" / "run_demo.py"
WATCHED = ("plans", "tasks", "receipts", "reviews", "research", ".orch/runs")
LIMIT = 60


def snapshot() -> dict[str, set[str]]:
    out = {}
    for name in WATCHED:
        d = ROOT / name
        out[name] = {str(p.relative_to(d)) for p in d.rglob("*")} if d.exists() else set()
    return out


def run_demo(workdir: Path, *args: str, env_extra: dict | None = None, stdin: str = "",
             timeout: int = LIMIT * 3) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.update(env_extra or {})
    env["PYTHONIOENCODING"] = "utf-8"
    env["NO_COLOR"] = "1"
    return subprocess.run(
        [sys.executable, str(DEMO), "--pace", "fast", "--headless", "--workdir", str(workdir), *args],
        input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=timeout, cwd=ROOT)


def load_runs(sandbox: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in (sandbox / ".orch" / "runs").glob("*.json")]


class FullMockRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert DEMO.exists(), f"缺少 {DEMO}"
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.sandbox = base / "sandbox"
        cls.real_app = base / "real-app"
        cls.real_app.mkdir()
        cls.before = snapshot()
        t0 = time.monotonic()
        cls.proc = run_demo(cls.sandbox, "--mode", "mock",
                            env_extra={"ORCH_APP_DIR": str(cls.real_app)})
        cls.elapsed = time.monotonic() - t0
        cls.after = snapshot()
        cls.runs = load_runs(cls.sandbox) if cls.sandbox.exists() else []

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def by(self, **match) -> list[dict]:
        return [r for r in self.runs if all(r.get(k) == v for k, v in match.items())]

    def test_exit_and_time(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout[-3000:] + self.proc.stderr[-2000:])
        self.assertLess(self.elapsed, LIMIT)

    def test_plan(self):
        plans = self.by(kind="plan", agent="gemini", status="done")
        self.assertTrue(plans)
        self.assertTrue(list((self.sandbox / "plans").glob("*gemini*.md")))

    def test_rework_thread_has_two_rounds(self):
        threads = {t["id"]: t for t in orch.compute_threads(self.runs)["threads"]}
        self.assertIn("brew-card", threads)
        self.assertEqual(threads["brew-card"]["rounds"], 2)
        self.assertGreaterEqual(len(threads["brew-card"]["steps"]), 4)
        self.assertGreaterEqual(len(threads), 3)

    def test_quota_handoff_to_deepseek(self):
        codex = [r for r in self.by(agent="codex") if (r.get("task") or "").endswith("pour-timer.md")]
        self.assertTrue(any(r.get("quota_exhausted") and r.get("handed_to_agent") == "deepseek" for r in codex))
        ds = [r for r in self.by(agent="deepseek", status="done") if (r.get("task") or "").endswith("pour-timer.md")]
        self.assertTrue(ds)

    def test_research_parallel(self):
        for ag in ("gemini", "deepseek"):
            self.assertTrue((self.sandbox / "research" / f"roast-notes-{ag}.md").exists(), ag)
            self.assertTrue((self.sandbox / "receipts" / f"roast-notes.{ag}.json").exists(), ag)

    def test_complex_returns_to_commander_and_quota_cleared(self):
        self.assertIn("交还主控", self.proc.stdout)
        ctx = orch.Ctx(self.sandbox)
        self.assertIsNone(orch.quota_block(ctx, "codex"))

    def test_auto_escalation(self):
        first = [r for r in self.runs if r.get("escalated_to")]
        self.assertTrue(first)
        nxt = next(r for r in self.runs if r["id"] == first[0]["escalated_to"])
        self.assertEqual(nxt.get("tier"), "standard")
        self.assertEqual(nxt.get("status"), "done")

    def test_stop(self):
        self.assertTrue(self.by(status="stopped"))

    def test_review_rounds(self):
        reviews = sorted(self.by(kind="review"), key=lambda r: r.get("created") or "")
        self.assertEqual([r.get("verdict") for r in reviews], ["REQUEST_CHANGES", "APPROVE", "APPROVE"])

    def test_clear_and_restore(self):
        self.assertTrue(list((self.sandbox / ".orch").glob("archive*")) or "已恢复" in self.proc.stdout)
        self.assertIn("已恢复", self.proc.stdout)

    def test_no_pollution(self):
        self.assertEqual(self.before, self.after)
        self.assertEqual(list(self.real_app.iterdir()), [])


class PartialAndFailure(unittest.TestCase):
    def test_only_review_act(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = run_demo(Path(tmp) / "sb", "--only", "6")
            self.assertEqual(p.returncode, 0, p.stdout[-3000:] + p.stderr[-2000:])

    def test_broken_actor_reports_act(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = run_demo(Path(tmp) / "sb", env_extra={"ORCH_DEMO_BREAK": "3"})
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("第 3 幕", p.stdout + p.stderr)

    def test_refuses_to_wipe_foreign_workdir(self):
        with tempfile.TemporaryDirectory() as tmp:
            foreign = Path(tmp) / "photos"
            foreign.mkdir()
            keep = foreign / "keep.txt"
            keep.write_text("用户自己的文件", encoding="utf-8")
            p = run_demo(foreign, "--only", "0")
            self.assertNotEqual(p.returncode, 0)
            self.assertTrue(keep.exists(), "--workdir 指向非演习目录时不应删除其中的文件")

    def test_rebuilds_own_sandbox_and_clean_removes_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            sb = Path(tmp) / "sb"
            first = run_demo(sb, "--only", "0")
            self.assertEqual(first.returncode, 0, first.stdout[-2000:])
            leftover = sb / "leftover.txt"
            leftover.write_text("上一次留下的", encoding="utf-8")
            # 第二次跑同一个沙盒：带 .orch-demo 标记，要能清掉重建（含只读的 git 对象）
            second = run_demo(sb, "--only", "0", "--clean")
            self.assertEqual(second.returncode, 0, second.stdout[-2000:] + second.stderr[-2000:])
            self.assertFalse(sb.exists(), "--clean 退出后应删除沙盒")

    def test_command_echo_is_short(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = run_demo(Path(tmp) / "sb", "--only", "0")
            self.assertEqual(p.returncode, 0, p.stdout[-2000:])
            echoes = [l for l in p.stdout.splitlines() if l.lstrip().startswith("$ ")]
            self.assertTrue(echoes)
            for line in echoes:
                self.assertNotIn(sys.executable, line)
                self.assertNotIn(tmp, line)
            self.assertIn("$ python orch.py doctor", p.stdout)
            self.assertNotIn("git init", p.stdout)

    def test_live_without_consent_spends_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            sb = Path(tmp) / "sb"
            p = run_demo(sb, "--mode", "live", stdin="n\n")
            self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
            self.assertFalse(sb.exists() and load_runs(sb))


if __name__ == "__main__":
    unittest.main()
