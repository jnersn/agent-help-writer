#!/usr/bin/env python3
"""A stand-in agent for the tests: replies by role (read from .help/role.md) and counts its calls.

FAKE_REVIEWS is a comma-separated list of verdicts the reviewer gives in turn ("revise,pass");
FAKE_WRITER=bad makes the writer's first reply unusable; FAKE_LOG is appended one line per call.
"""
import json
import os
import sys
from pathlib import Path

help_dir = Path(".help")
role = (help_dir / "role.md").read_text().split(":")[0].lstrip("# ").strip().lower()
log = Path(os.environ["FAKE_LOG"])
calls = log.read_text().splitlines() if log.exists() else []
with log.open("a") as f:
    f.write(f"{role} {' '.join(sorted(p.name for p in help_dir.iterdir()))}\n")

if role == "planner":
    known = (help_dir / "topics.md").read_text()
    topics = [
        {"id": "log-a-session", "title": "Log a session", "kind": "flow", "impact": 5, "why": "core",
         "entry_points": ["App/A.swift:1"], "questions": ["How?"]},
        {"id": "restore-purchases", "title": "Restore purchases", "kind": "troubleshooting", "impact": 4},
        {"id": "Bad Id", "title": "dropped"},
    ]
    print("Plan done.\n\n```json\n" + json.dumps({"topics": topics}) + "\n```")
elif role == "writer":
    if os.environ.get("FAKE_WRITER") == "bad" and not any(c.startswith("writer") for c in calls):
        print("Sorry, here is some prose without markers.")
    else:
        print("=== ARTICLE ===\n---\ntitle: Log a session\nsummary: \"Record a session: track, laps.\"\n"
              "sources:\n  - App/A.swift:1\n  - App/B.swift:2\n---\nOpen **Sessions** and tap **+**.\n=== END ===\nFixed it.")
else:
    reviews = os.environ.get("FAKE_REVIEWS", "pass").split(",")
    n = sum(c.startswith("reviewer") for c in calls)
    verdict = reviews[min(n, len(reviews) - 1)]
    findings = [] if verdict == "pass" else [{"severity": "blocking", "where": "Step 1", "problem": "Wrong label.",
                                              "fix": "Use Add.", "source": "App/A.swift:3"}]
    print("Overview.\n\n```json\n" + json.dumps({"verdict": verdict, "findings": findings}) + "\n```")
