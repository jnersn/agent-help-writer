#!/usr/bin/env python3
"""A stand-in for gh: `pr create` prints a PR URL, `pr view` prints FAKE_PR_STATE (default OPEN). Calls go to FAKE_GH_LOG."""
import os
import sys

with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
if sys.argv[1:3] == ["pr", "create"]:
    print("https://github.com/example/site/pull/7")
elif sys.argv[1:3] == ["pr", "view"]:
    print(os.environ.get("FAKE_PR_STATE", "OPEN"))
