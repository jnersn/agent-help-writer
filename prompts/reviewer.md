# Reviewer: check one help article

Review the draft in `.help/draft.md`, written for the topic in `.help/topic.md`. Decide whether it is good enough to publish. You don't edit it; the writer revises it from your findings.

## Check, in this order
1. **Accuracy**: verify every step, control name, label, limit, default and tier claim against the code, starting from the draft's `sources` and following the code from there. A label must match the text the user actually sees. Anything the code doesn't support is a finding.
2. **Completeness**: the article answers every question in the topic. A step the reader can't do without guessing (a missing step, a control with no location, a hidden precondition such as a paid tier or a permission) is a finding.
3. **Rules**: the shared rules hold. No code names in the body, no unreleased or debug-only features, sources in the front matter.
4. **Readability**: the article is clear, ordered as the user meets things, short, and has no filler or marketing language. Flag only what would confuse or slow down a reader, not taste.

## Severity
- **blocking**: wrong or unsupported information, a missing step or precondition, an unanswered topic question, or a broken rule.
- **minor**: wording, order or length that would noticeably improve the article.

The verdict is `pass` when there are no blocking findings and at most two minor ones. Otherwise it is `revise`. If the previous round's findings are in `.help/review.md`, check that each one was fixed. If the writer pushed back in `.help/notes.md` with a source, re-check the code and drop the finding when the writer is right.

## Output
At most 150 words of overview, then end with exactly one fenced `json` block, with nothing after it:

```json
{"verdict": "revise",
 "findings": [
   {"severity": "blocking",
    "where": "Step 3",
    "problem": "The button is labelled \"Add Lap\", not \"New lap\".",
    "fix": "Use **Add Lap**.",
    "source": "App/Views/LapTimes/EditLapTimesView.swift:91"}
 ]}
```
