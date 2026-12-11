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
- **Owner.** Reviews each article on the site's dev server, where it appears
  as a draft exactly as it will ship (see "The site"). A `needs-review`
  article also has open findings, kept in its run directory. Then:
  - `help-next PLAN approve ID` marks it ready to publish;
  - `help-next PLAN reject ID --note "…"` removes the draft and queues the
    topic again; the writer gets the note;
  - `help-next PLAN drop ID` removes the draft and retires the topic;
  - `help-next PLAN publish` opens one PR with everything approved. When the
    PR merges, its topics become `published`.

The default agent runs in a detached checkout of the app with Claude Code's
`--restricted` mode (`--tools Read,Glob,Grep`, no shell, no edits, no web, no
MCP servers), which confines file reads to that checkout. If you define custom
commands under `agents` in your plan, `help-next` does not add sandbox or
read-only flags to them — restrict those commands yourself. The script parses
their replies and stores the results.

## Requirements

- Unix-like OS (macOS or Linux; uses `fcntl.flock` for run/worktree locking)
- Python 3.9+ and `git`
- For the default agent: a recent [Claude Code](https://docs.claude.com/en/docs/claude-code) CLI supporting `--restricted` and `--output-format json`
- For `site` PR publishing: GitHub CLI (`gh`) signed in (or a custom `gh` command in `site`)

## Install

```sh
git clone https://github.com/jnersn/agent-help-writer.git agent-help-writer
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
help-next example-app approve ID      # after reviewing the draft on the site's dev server
help-next example-app publish         # one PR with every approved article
```

| Plan key | Meaning |
|---|---|
| `name`, `app` | Short id (for the state directory) and the app's display name |
| `repo`, `ref`, `fetch` | The app's git repository, the ref to read (default `HEAD`), and whether to fetch `remote` (default `origin`) and its tags first, for a ref such as `origin/main` |
| `release_tags` | Optional: read the newest tag matching this pattern (`v*`) instead of `ref`, so articles describe the released app, not unreleased work |
| `sections` | Optional: the site's help sections, `[{"id", "title"}]`; the planner puts each topic in one |
| `site` | Optional: where drafts are reviewed and published (below) |
| `audience`, `style` | Passed to every agent: who reads the articles, house style |
| `site` as text, or `site.description` | Passed to every agent: where the articles appear |
| `output_dir` | Where finished articles go, as `<id>.md` |
| `state_dir` | `topics.json`, `ledger.jsonl`, `runs/` and the app checkout (default `~/.local/state/agent-help-writer/<name>`) |
| `propose`, `min_waiting` | Topics per planning run (5), and how few proposed topics make `next` plan again (2) |
| `max_rounds` | Writer and reviewer rounds before an article is left for the owner (3) |
| `model`, `effort`, `dry_model`, `dry_effort` | Model settings for normal and `--dry` runs |
| `issues_command` | Optional: prints recent issue titles, a weak signal for the planner |
| `agents` | Optional: agent commands tried in turn until one replies (same format as [agent-review-scheduler](https://github.com/jnersn/agent-review-scheduler)): `command` with `{prompt}`, `{model}`, `{effort}`; `output` `claude-json` or `text`; `unset_env`; `api_key_command`; `profile` (name given to the usage recorder, default the command's name) |
| `usage_recorder` | Optional: a Python file (relative to the plan) with `record_claude_output(path, *, source, role, billing, profile, project, effort, run_id, round)`. It's called after every `claude-json` attempt, failed ones included: `source` `help-writer`, `role` `planner`, `writer` or `reviewer`, `billing` `api` when the agent has an `api_key_command`, else `subscription`. Errors are logged to the run's `agent.err` and never stop a run; `--dry` records nothing |
| `prompts_dir` | Optional: your own `common.md`, `planner.md`, `writer.md`, `reviewer.md` |

## The site

With a `site` block, every written article is also committed, as a draft,
to a long-lived branch in a worktree of the site's repository. Run the site's
dev server in that worktree to review drafts as they will look in production.
The site must build drafts only on its dev server. help-next merges the site's
base into the branch before each change (a merge commit, never a rebase), and
it refuses to touch the worktree while it has uncommitted changes. An article
written while the worktree is busy is kept, and `approve` adds it later.

```json
"site": {
  "repo": "~/src/example-site",
  "worktree": "~/src/example-site-help",
  "branch": "help/example",
  "base": "origin/main",
  "description": "example.app; articles are listed on its Support page, each at /support/<id>.",
  "content_dir": "apps/example-web/content/help/en",
  "build_command": ["node", "apps/example-web/scripts/build-help.mjs"],
  "github_repo": "example/example-site",
  "pr_title": "Publish Example help articles",
  "pr_footer": "Refs example/example-app#8"
}
```

- The site's article file has `title`, `summary`, `section`, `contentType`
  (`how-to`, `reference` or `troubleshooting`, from the topic's kind),
  `status` (`draft`, or `published` once approved) and `dateModified`. The
  code sources stay in `output_dir`.
- The worktree links the main checkout's untracked `shared` paths (default
  `["node_modules"]`; add, for example, a dev server's certificate folder).
- Plans for several apps can share one worktree and branch (one site
  repository holding several sites). A run waits for any other run on the
  same worktree, so nightly jobs for different apps can be scheduled together.
- `publish` builds its PR on a fresh branch from `base` in a temporary
  worktree. It runs `build_command` there, so committed outputs such as a
  sitemap are up to date.
- `gh` must be signed in; set `gh` to another command to replace it.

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
- Translations: the example site supports `/<lang>/support/<id>`, but the writer only
  writes the default language.
