# agent-help-writer

`help-next` builds an app's help centre a few articles at a time. A planner
agent maps what users can do in the app and proposes the topics that most need
an article. A writer agent drafts the top one, and a reviewer agent checks it
against the code. They loop until the reviewer passes the article or the
rounds run out.

There's no need to wait for user feedback to know what to document: the
planner ranks flows and features by how central they are and how little the UI
explains them. Run it by hand, or on a schedule, and the help grows over time,
most useful topics first.

It is a single Python 3 script with no dependencies. The default agent is
[Claude Code](https://docs.claude.com/en/docs/claude-code), restricted to
reading, but any command that takes a prompt and prints a reply works.

## How it works

```
plan ──► topics.json ──► write ─► writer ─► reviewer ─┬─ pass ──────► article (written)
         (proposed)               ▲                   │
                                  └──── findings ◄────┴─ revise, up to max_rounds ─► article (needs-review)
```

- **Planner.** Reads the app and the list of topics already known, and
  proposes up to `propose` new ones. Each comes with:
  - its kind: flow, feature or troubleshooting;
  - an impact score from 1 to 5;
  - its entry points in the code;
  - the questions the article must answer.

  Topics already known are never proposed again, including ones the owner
  rejected.
- **Writer.** Writes the article as Markdown, with front matter that lists a
  `path:line` source for each fact. When revising, it fixes the reviewer's
  findings, and it can push back with a source when it thinks the draft was
  right.
- **Reviewer.** Checks every step, label, limit and paid-tier claim against the
  code, then completeness against the topic's questions, the rules (no code
  names in the body, no unreleased features) and readability. It passes the
  article when nothing blocking is left and at most two minor findings remain.
- **Owner.** Reads the result:
  - `written` articles are ready to publish;
  - `needs-review` articles have open findings, kept in the run directory.

  `help-next PLAN set ID rejected|proposed|published` records the decision.
  `--note` passes guidance to the writer for the next attempt.

All agents run in a detached checkout of the app and cannot write anything.
The script parses their replies and stores the results.

## Install

```sh
git clone <this repo> agent-help-writer
agent-help-writer/install.sh        # links ~/.local/bin/help-next
```

## Set up an app

```sh
mkdir -p ~/.config/agent-help-writer/example-app
cp agent-help-writer/examples/help-plan.json ~/.config/agent-help-writer/example-app/
# edit it, then:
help-next example-app plan --dry      # cheap model; prints the proposals, stores nothing
help-next example-app plan
help-next example-app list
help-next example-app write           # the top proposed topic
help-next example-app next            # scheduled: plan when fewer than min_waiting wait, then write one
```

| Plan key | Meaning |
|---|---|
| `name`, `app` | Short id (for the state directory) and the app's display name |
| `repo`, `ref`, `fetch` | The app's git repository, the ref to read (default `HEAD`), and whether to fetch `remote` (default `origin`) first, for a ref such as `origin/main` |
| `audience`, `site`, `style` | Passed to every agent: who reads the articles, where they appear, house style |
| `output_dir` | Where finished articles go, as `<id>.md` |
| `state_dir` | `topics.json`, `ledger.jsonl`, `runs/` and the app checkout (default `~/.local/state/agent-help-writer/<name>`) |
| `propose`, `min_waiting` | Topics per planning run (5), and how few proposed topics make `next` plan again (2) |
| `max_rounds` | Writer and reviewer rounds before an article is left for the owner (3) |
| `model`, `effort`, `dry_model`, `dry_effort` | Model settings for normal and `--dry` runs |
| `issues_command` | Optional: prints recent issue titles, a weak signal for the planner |
| `agents` | Optional: agent commands tried in turn until one replies (as in `agent-review-scheduler`): `command` with `{prompt}`, `{model}`, `{effort}`; `output` `claude-json` or `text`; `unset_env`; `api_key_command` |
| `prompts_dir` | Optional: your own `common.md`, `planner.md`, `writer.md`, `reviewer.md` |

## Articles

```markdown
---
title: "Add lap times to a session"
summary: "Record each lap's time while you edit a session, then reorder or delete them."
id: add-lap-times
kind: flow
impact: 5
app_commit: 3f2a91c0…
written: 2026-10-30
review: pass after 2 round(s)
sources:
  - "App/Views/LapTimes/EditLapTimesView.swift:88"
---
Body in Markdown, with `[screenshot: …]` placeholders where a picture would help.
```

`app_commit` and `sources` are there so a later check can find articles whose
sources have changed since they were written.

## Tests

```sh
python3 -m unittest discover -s tests
```

## Not yet

- Drift checks: re-review articles whose `sources` changed since `app_commit`.
- Screenshots taken by UI tests in place of the placeholders.
- Opening a PR on the site repository instead of writing to `output_dir`.
