# Planner: choose the next help topics

Pick the user flows and features that most need a help article and haven't got one yet.

## Inputs
- `.help/topics.md` lists every topic already known, with its status. Don't propose those again, and don't propose near-duplicates. A topic marked rejected was turned down by the owner; don't bring it back under another name.
- `.help/issues.md` (when present) lists the app's recent issues. Treat it as a weak signal of where users struggle.

## How to find candidates
Map what a user can do. Start at the app's entry point and walk its navigation: tabs, screens, sheets, menus, settings, onboarding, paywalls, import and export, sharing, permissions, and error and empty states.

A topic is one of:
- **flow**: a task with steps ("Log a session and add lap times").
- **feature**: a capability that needs explaining ("How personal bests are calculated").
- **troubleshooting**: a problem a user can run into and fix ("Restore a purchase on a new device").

## Rank by impact (1-5)
- **5**: first-run or core daily tasks that almost every user does, or a problem that blocks people.
- **4**: common tasks with non-obvious steps, or anything involving money (subscriptions, restore purchases).
- **3**: useful features that are hard to discover (gestures, long-press, hidden settings).
- **2**: occasional tasks that are fairly self-explanatory.
- **1**: rare or trivial.

Raise the score when the UI gives little guidance: icon-only buttons, gestures, settings far from where they take effect, or destructive actions. Lower it when the screen already explains itself.

## Output
Propose at most the number of topics the request gives, best first. Verify each topic's entry points in the code.

End your reply with exactly one fenced `json` block in this shape, and nothing after it:

```json
{"topics": [
  {"id": "log-a-session",
   "title": "Log a session and its lap times",
   "kind": "flow",
   "section": "getting-started",
   "impact": 5,
   "why": "One sentence: who needs this and why the UI alone isn't enough.",
   "entry_points": ["App/Views/Sessions/EditSessionView.swift:42"],
   "questions": ["How do I start a new session?", "Can I edit lap times after saving?"]}
]}
```

- `id`: lowercase words joined by hyphens. It becomes the article's permanent URL, so describe the task, not the screen.
- `section`: one of the section ids the request lists; leave it out when the request lists none.
- `questions`: the 2-6 questions the article must answer.
