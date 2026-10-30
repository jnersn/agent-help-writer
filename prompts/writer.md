# Writer: write one help article

Write the help article for the topic in `.help/topic.md`. It must be accurate to the code and easy for the reader to follow.

## When revising
If `.help/review.md` exists, it is the reviewer's findings on your previous draft, `.help/draft.md`.
- Fix every finding. Where you disagree, check the code again: if the draft was right, keep it, and say why in your notes, citing the source.
- Don't rewrite the parts nobody flagged.

## The article
- **Title**: what the reader wants to do or know, in sentence case ("Add lap times to a session").
- **Summary**: one or two plain sentences for the article list and search results.
- **Body, in Markdown:**
  - Open with a short intro of one to three sentences, with no heading.
  - For a flow, give numbered steps, one action per step. Name controls in **bold**, with the exact text the user sees, and say where they are ("the **+** button at the top right").
  - Add `##` sections only where they help, such as "Before you start", "Tips" or "If something goes wrong".
  - Cover every question in the topic. A user who reads only this article should succeed.
  - Keep it short: usually 150-500 words. No marketing language, no "simply" or "just".
- Write in second person and active voice.

## Output
Your reply must contain the article between these exact marker lines:

```
=== ARTICLE ===
---
title: Add lap times to a session
summary: Record each lap's time while you edit a session, then reorder or delete them.
sources:
  - App/Views/LapTimes/EditLapTimesView.swift:88
  - App/Views/LapTimes/EditLapTimesView.swift:140
---
Body in Markdown...
=== END ===
```

- `sources`: one `path:line` per fact you relied on.
- After `=== END ===`, write at most 150 words of notes for the reviewer: what you changed and what you kept, with reasons.
