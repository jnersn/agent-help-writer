import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
loader = importlib.machinery.SourceFileLoader("help_next", str(HERE.parent / "help-next"))
spec = importlib.util.spec_from_loader("help_next", loader)
hn = importlib.util.module_from_spec(spec)
loader.exec_module(hn)
# Site locks go to STATE_HOME: keep them out of the real one.
hn.STATE_HOME = Path(tempfile.mkdtemp(prefix="help-next-state-"))


class ParsingTests(unittest.TestCase):
    def test_article_with_front_matter_and_notes(self):
        meta, body, notes = hn.parse_article(
            "Intro\n=== ARTICLE ===\n---\ntitle: Add laps\nsummary: 'Record laps.'\nsources:\n  - A.swift:1\n---\n"
            "1. Tap **Add**.\n=== END ===\nKept step 2.")
        self.assertEqual(meta, {"title": "Add laps", "summary": "Record laps.", "sources": ["A.swift:1"]})
        self.assertEqual(body, "1. Tap **Add**.")
        self.assertEqual(notes, "Kept step 2.")

    def test_article_without_sources_is_unusable(self):
        meta, _, reason = hn.parse_article("=== ARTICLE ===\n---\ntitle: T\nsummary: S\n---\nBody\n=== END ===\n")
        self.assertIsNone(meta)
        self.assertIn("sources", reason)

    def test_reply_without_markers_is_unusable(self):
        meta, _, reason = hn.parse_article("just prose")
        self.assertIsNone(meta)
        self.assertIn("=== ARTICLE ===", reason)

    def test_a_pass_with_blocking_findings_counts_as_revise(self):
        reply = '```json\n{"verdict": "pass", "findings": [{"severity": "blocking", "problem": "x"}]}\n```'
        self.assertEqual(hn.review_verdict(reply)[0], "revise")
        reply = '```json\n{"verdict": "pass", "findings": [{"severity": "minor", "problem": "x"}]}\n```'
        self.assertEqual(hn.review_verdict(reply)[0], "pass")

    def test_reviewer_without_json_fails(self):
        with self.assertRaises(hn.AgentFailed):
            hn.review_verdict("Looks fine to me.")

    def test_last_json_block_wins(self):
        self.assertEqual(hn.last_json_block('```json\n{"a": 1}\n```\n```json\n{"a": 2}\n```'), {"a": 2})

    def test_merge_skips_known_and_invalid_topics_and_clamps_impact(self):
        topics = [{"id": "known", "status": "rejected"}]
        added = hn.merge_topics(topics, [{"id": "known", "title": "Again"}, {"id": "No Spaces", "title": "x"},
                                         {"id": "new-one", "title": "New", "impact": 9, "kind": "odd"}], "abc")
        self.assertEqual([t["id"] for t in added], ["new-one"])
        self.assertEqual((added[0]["impact"], added[0]["kind"], added[0]["status"]), (5, "flow", "proposed"))

    def test_next_topic_is_highest_impact_then_oldest(self):
        topics = [{"id": "a", "status": "proposed", "impact": 3, "proposed_at": "1"},
                  {"id": "b", "status": "proposed", "impact": 4, "proposed_at": "3"},
                  {"id": "c", "status": "proposed", "impact": 4, "proposed_at": "2"},
                  {"id": "d", "status": "written", "impact": 5, "proposed_at": "0"}]
        self.assertEqual(hn.next_topic(topics)["id"], "c")


class UsageRecorderTests(unittest.TestCase):
    def test_each_claude_json_attempt_is_recorded_with_its_step(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            calls = d / "calls.jsonl"
            (d / "recorder.py").write_text(
                f"import json\nLOG = {str(calls)!r}\n"
                "def record_claude_output(path, **kw):\n"
                "    open(LOG, 'a').write(json.dumps({'first': open(path).read()[:12], **kw}) + '\\n')\n"
                "    if kw['role'] == 'planner':\n"
                "        raise RuntimeError('ledger down')\n")
            limit, ok = d / "limit", d / "claude"
            limit.write_text('#!/bin/sh\necho \'{"is_error": true, "result": "hit your limit"}\'\n')
            ok.write_text('#!/bin/sh\necho \'{"result": "Draft", "total_cost_usd": 0.5}\'\n')
            for f in (limit, ok):
                f.chmod(0o755)
            run_dir = d / "runs" / "20261205T040212-write-x"
            run_dir.mkdir(parents=True)
            cfg = {"_dir": d, "name": "Demo", "usage_recorder": "recorder.py", "agents": [
                {"output": "claude-json", "command": [str(limit)], "api_key_command": ["echo", "k"]},
                {"output": "claude-json", "command": [str(ok)]}]}
            runner = hn.Runner(cfg, d, run_dir, dry=False)
            self.assertEqual(runner.run("round-2-writer", "p"), "Draft")
            self.assertEqual(runner.run("plan", "p"), "Draft")
            rows = [json.loads(line) for line in calls.read_text().splitlines()]
            self.assertEqual([(r["first"], r["role"], r["round"], r["billing"], r["profile"]) for r in rows], [
                ('{"is_error":', "writer", 2, "api", "limit"), ('{"result": "', "writer", 2, "subscription", "claude"),
                ('{"is_error":', "planner", None, "api", "limit"), ('{"result": "', "planner", None, "subscription", "claude")])
            self.assertEqual({(r["source"], r["project"], r["run_id"], r["effort"]) for r in rows},
                             {("help-writer", "demo", "20261205T040212-write-x", "medium")})
            self.assertIn("usage of plan.out not recorded: ledger down", (run_dir / "agent.err").read_text())
            self.assertIsNone(hn.Runner(cfg, d, run_dir, dry=True).record)
            cfg["usage_recorder"] = "missing.py"
            self.assertIsNone(hn.Runner(cfg, d, run_dir, dry=False).record)


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo, self.plan_dir, self.log = root / "app", root / "plan", root / "calls.log"
        self.repo.mkdir()
        (self.repo / "README.md").write_text("app\n")
        for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"]):
            subprocess.run(["git", "-C", str(self.repo), *cmd], check=True)
        self.plan_dir.mkdir()
        self.plan = {
            "name": "demo", "app": "Demo", "repo": str(self.repo), "output_dir": "articles", "state_dir": "state",
            "audience": "Drivers.", "max_rounds": 3,
            "agents": [{"label": "fake", "output": "text", "command": [sys.executable, str(HERE / "fake_agent.py"), "{prompt}"]}],
        }
        self.write_plan()
        os.environ["FAKE_LOG"] = str(self.log)
        for k in ("FAKE_REVIEWS", "FAKE_WRITER"):
            os.environ.pop(k, None)

    def tearDown(self):
        subprocess.run(["git", "-C", str(self.repo), "worktree", "prune"])
        self.tmp.cleanup()

    def write_plan(self):
        (self.plan_dir / "help-plan.json").write_text(json.dumps(self.plan))

    def help_next(self, *args):
        self.assertEqual(hn.main([str(self.plan_dir), *args]), 0)

    def topics(self):
        return {t["id"]: t for t in hn.load_topics(self.plan_dir / "state")}

    def calls(self):
        return self.log.read_text().splitlines()

    def test_plan_then_write_passing_on_the_second_round(self):
        self.help_next("plan")
        self.assertEqual(set(self.topics()), {"log-a-session", "restore-purchases"})
        os.environ["FAKE_REVIEWS"] = "revise,pass"
        self.help_next("write")
        t = self.topics()["log-a-session"]
        self.assertEqual((t["status"], t["rounds"]), ("written", 2))
        article = (self.plan_dir / "articles" / "log-a-session.md").read_text()
        self.assertIn('title: "Log a session"', article)
        self.assertIn('  - "App/B.swift:2"', article)
        self.assertIn("review: pass after 2 round(s)", article)
        self.assertTrue(article.rstrip().endswith("Open **Sessions** and tap **+**."))
        roles = [c.split()[0] for c in self.calls()]
        self.assertEqual(roles, ["planner", "writer", "reviewer", "writer", "reviewer"])
        # The revising writer sees its draft and the review; the second reviewer also sees the writer's notes.
        self.assertIn("draft.md review.md", self.calls()[3])
        self.assertIn("notes.md", self.calls()[4])
        ledger = [json.loads(l) for l in (self.plan_dir / "state" / "ledger.jsonl").read_text().splitlines()]
        self.assertEqual([e["action"] for e in ledger], ["plan", "write"])

    def test_rounds_run_out_and_the_draft_needs_review(self):
        self.help_next("plan")
        os.environ["FAKE_REVIEWS"] = "revise"
        self.help_next("write", "restore-purchases")
        t = self.topics()["restore-purchases"]
        self.assertEqual((t["status"], t["rounds"], t["open_findings"]), ("needs-review", 3, 1))
        self.assertIn("review: revise after 3 round(s)", (self.plan_dir / "articles" / "restore-purchases.md").read_text())

    def test_an_unusable_draft_goes_back_to_the_writer_without_a_review(self):
        self.help_next("plan")
        os.environ["FAKE_WRITER"] = "bad"
        self.help_next("write")
        roles = [c.split()[0] for c in self.calls()]
        self.assertEqual(roles, ["planner", "writer", "writer", "reviewer"])
        self.assertEqual(self.topics()["log-a-session"]["rounds"], 2)

    def test_next_plans_only_when_few_topics_wait(self):
        self.plan["min_waiting"] = 1
        self.write_plan()
        self.help_next("next")  # nothing waits: plans two topics, writes one
        self.help_next("next")  # one still waits: writes it without planning
        self.assertEqual([c.split()[0] for c in self.calls()].count("planner"), 1)
        self.help_next("next")  # none waits: plans again (the fake proposes only known ids) and finds nothing to write
        self.assertEqual([c.split()[0] for c in self.calls()].count("planner"), 2)
        self.assertEqual({t["status"] for t in self.topics().values()}, {"written"})

    def test_rejected_topics_are_skipped_and_not_proposed_again(self):
        self.help_next("plan")
        self.help_next("set", "log-a-session", "rejected", "--note", "covered on the features page")
        self.help_next("plan")
        self.assertEqual(self.topics()["log-a-session"]["status"], "rejected")
        self.assertEqual(self.topics()["log-a-session"]["owner_notes"], "covered on the features page")
        self.help_next("write")
        self.assertEqual(self.topics()["restore-purchases"]["status"], "written")

    def test_dry_run_stores_nothing(self):
        self.help_next("next", "--dry")
        self.assertEqual(self.topics(), {})
        self.assertFalse((self.plan_dir / "articles").exists())
        self.assertFalse((self.plan_dir / "state" / "ledger.jsonl").exists())


class SiteTests(EndToEndTests):
    """Drafts on a branch in a worktree of the site repository, approval and publishing by PR."""

    def setUp(self):
        super().setUp()
        root = Path(self.tmp.name)
        self.origin, self.site, self.drafts = root / "origin.git", root / "site", root / "site-drafts"
        git = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)
        git("init", "-q", "--bare", "-b", "main", str(self.origin))
        git("clone", "-q", str(self.origin), str(self.site))
        (self.site / "web/content/help/en").mkdir(parents=True)
        (self.site / "web/content/help/en/.gitkeep").write_text("")
        git("add", ".", cwd=self.site)
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "site", cwd=self.site)
        git("push", "-q", "origin", "HEAD:main", cwd=self.site)
        git("config", "user.name", "t", cwd=self.site)
        git("config", "user.email", "t@t", cwd=self.site)
        self.gh_log = root / "gh.log"
        os.environ["FAKE_GH_LOG"] = str(self.gh_log)
        os.environ.pop("FAKE_PR_STATE", None)
        self.plan["sections"] = [{"id": "getting-started", "title": "Getting started"}]
        self.plan["site"] = {
            "repo": str(self.site), "worktree": str(self.drafts), "branch": "help/demo", "base": "origin/main",
            "content_dir": "web/content/help/en", "github_repo": "example/site", "pr_title": "Publish Demo help",
            "pr_footer": "Refs example/app#8", "build_command": ["sh", "-c", "echo built > web/sitemap.txt"],
            "gh": [sys.executable, str(HERE / "fake_gh.py")],
        }
        self.write_plan()

    def draft(self, topic_id):
        return (self.drafts / "web/content/help/en" / f"{topic_id}.md").read_text()

    def site_git(self, *args):
        return subprocess.run(["git", "-C", str(self.site), *args], check=True, capture_output=True, text=True).stdout

    def test_a_written_article_lands_on_the_drafts_branch_as_a_draft(self):
        self.help_next("next")
        text = self.draft("log-a-session")
        self.assertTrue(text.startswith("---\ntitle: 'Log a session'\nsummary: 'Record a session: track, laps.'\n"))
        self.assertIn("section: getting-started\ncontentType: how-to\nstatus: draft\n", text)
        self.assertNotIn("App/A.swift", text)  # code sources stay in the state directory
        self.assertIn("Help draft: Log a session (pass after 1 round(s))", self.site_git("log", "--format=%s", "help/demo"))

    def test_approve_then_publish_opens_one_pr_and_a_merge_marks_it_published(self):
        self.help_next("next")
        self.help_next("approve", "log-a-session")
        self.assertIn("status: published", self.draft("log-a-session"))
        self.assertEqual(self.topics()["log-a-session"]["status"], "approved")
        self.help_next("publish")
        t = self.topics()["log-a-session"]
        self.assertEqual((t["status"], t["pr"]), ("in-pr", "https://github.com/example/site/pull/7"))
        branch = [b for b in self.site_git("ls-remote", "--heads", "origin").split() if "publish" in b][0]
        files = self.site_git("ls-tree", "-r", "--name-only", branch.replace("refs/heads/", "origin/"))
        self.assertIn("web/content/help/en/log-a-session.md", files)
        self.assertIn("web/sitemap.txt", files)  # the build command ran before the commit
        self.assertNotIn("node_modules", files)
        self.assertIn("Refs example/app#8", self.gh_log.read_text())
        os.environ["FAKE_PR_STATE"] = "MERGED"
        self.help_next("list")
        self.assertEqual(self.topics()["log-a-session"]["status"], "published")

    def test_publish_with_nothing_approved_does_nothing(self):
        self.help_next("next")
        self.help_next("publish")
        self.assertFalse(self.gh_log.exists())

    def test_reject_removes_the_draft_and_sends_the_topic_back_with_the_note(self):
        self.help_next("next")
        with self.assertRaises(SystemExit):
            self.help_next("reject", "log-a-session")  # a note is required
        self.help_next("reject", "log-a-session", "--note", "Mention the Pro badge")
        t = self.topics()["log-a-session"]
        self.assertEqual((t["status"], t["owner_notes"]), ("proposed", "Mention the Pro badge"))
        self.assertFalse((self.drafts / "web/content/help/en/log-a-session.md").exists())
        self.assertIn("Notes from the owner:\nMention the Pro badge", hn.topic_md(t))  # what the writer reads
        self.help_next("write", "log-a-session")
        self.assertTrue((self.drafts / "web/content/help/en/log-a-session.md").exists())

    def test_drop_retires_the_topic(self):
        self.help_next("next")
        self.help_next("drop", "log-a-session")
        self.assertEqual(self.topics()["log-a-session"]["status"], "rejected")
        self.assertFalse((self.drafts / "web/content/help/en/log-a-session.md").exists())

    def test_a_busy_drafts_worktree_keeps_the_article_for_approve(self):
        self.help_next("next")
        (self.drafts / "web/content/help/en/.gitkeep").write_text("owner editing")
        self.help_next("write", "restore-purchases")  # the site refuses, the article is still stored
        self.assertEqual(self.topics()["restore-purchases"]["status"], "written")
        (self.drafts / "web/content/help/en/.gitkeep").write_text("")
        self.help_next("approve", "restore-purchases")
        self.assertIn("status: published", self.draft("restore-purchases"))

    def test_main_is_merged_into_the_drafts_branch(self):
        self.help_next("next")
        (self.site / "README.md").write_text("new on main\n")
        self.site_git("add", "README.md")
        self.site_git("commit", "-qm", "main moves on")
        self.site_git("push", "-q", "origin", "HEAD:main")
        self.help_next("approve", "log-a-session")
        self.assertEqual((self.drafts / "README.md").read_text(), "new on main\n")


class BriefTests(unittest.TestCase):
    def test_site_text_or_site_block_description(self):
        self.assertIn("Site: example.app", hn.brief("writer", {"app": "A", "site": "example.app"}, "a" * 40, []))
        text = hn.brief("writer", {"app": "A", "site": {"description": "example.app Support", "repo": "/x"}}, "a" * 40, [])
        self.assertIn("Site: example.app Support", text)
        self.assertNotIn("/x", text)
        self.assertNotIn("Site:", hn.brief("writer", {"app": "A", "site": {"repo": "/x"}}, "a" * 40, []))


class RegressionTests(unittest.TestCase):
    def test_article_about_rate_limits_is_not_mistaken_for_rate_limit_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "reply.out"
            article = (
                "=== ARTICLE ===\n"
                "---\n"
                'title: "Handle API rate limits"\n'
                'summary: "What to do when you hit a rate limit."\n'
                "sources:\n"
                '  - "App/Client.swift:12"\n'
                "---\n"
                "Wait a minute and try again.\n"
                "=== END ===\n"
            )
            out.write_text(json.dumps({"is_error": False, "result": article, "total_cost_usd": 0.01}))
            reply, cost = hn.agent_result(out, "claude-json")
            self.assertEqual(reply, article)
            self.assertAlmostEqual(cost, 0.01)

            err = Path(tmp) / "limit.out"
            err.write_text(json.dumps({"is_error": False, "result": "You have hit your usage limit for today.", "total_cost_usd": 0.0}))
            reply, _ = hn.agent_result(err, "claude-json")
            self.assertIsNone(reply)

    def test_front_matter_unquotes_escaped_quotes_for_approve(self):
        article = hn.render_article(
            {"id": "add-item", "kind": "flow", "impact": 5},
            {"title": 'Use the "Add" button', "summary": 'Tap "Add" to begin.', "sources": ["App/Add.swift:1"]},
            "Body text.",
            "a" * 40,
            {"verdict": "pass", "rounds": 1},
        )
        meta, body = hn.parse_front_matter(article)
        self.assertEqual(meta["title"], 'Use the "Add" button')
        self.assertEqual(meta["summary"], 'Tap "Add" to begin.')
        self.assertEqual(body, "Body text.")

    def test_default_agent_uses_restricted_mode(self):
        self.assertIn("--restricted", hn.DEFAULT_AGENTS[0]["command"])

    def test_write_refuses_published_topic(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan_dir = Path(tmp) / "plan"
            plan_dir.mkdir()
            state = plan_dir / "state"
            state.mkdir()
            (plan_dir / "help-plan.json").write_text(json.dumps({
                "name": "ex", "app": "Ex", "repo": str(plan_dir), "output_dir": str(plan_dir / "out"),
                "state_dir": str(state),
            }))
            hn.save_topics(state, [{"id": "done", "title": "Done", "kind": "flow", "impact": 5, "status": "published"}])
            with self.assertRaises(SystemExit) as ctx:
                hn.main([str(plan_dir / "help-plan.json"), "write", "done"])
            self.assertIn("refusing to overwrite", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
