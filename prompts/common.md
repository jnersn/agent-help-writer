# Shared rules for every help-writer agent

These rules apply to the planner, the writer and the reviewer. Read them together with your role file.

## The reader
- The articles are how-to and knowledge-base pages on the app's public website. The reader is a user of the app, not a developer: they see screens, buttons, menus and messages, never code.
- The plan file describes the audience and the site; the request repeats it. Write for that audience.

## Ground everything in the code
- The app's source is checked out read-only in the current directory. If it has agent instructions (CLAUDE.md, AGENTS.md) or a README, read them first.
- Every user-visible statement comes from the code, not from what apps like this usually do. That covers the names of screens, buttons, menu items, tabs and fields, the order of steps, limits and defaults, error messages, and which features need a paid tier.
- Use the exact text the user sees. Take it from string literals, localization files and accessibility labels. When text is built at run time, describe it rather than guess it.
- Back each step or fact with a `path:line` source. Sources go in the article's front matter, never in its body.
- When the code doesn't settle something, such as a platform behaviour, leave it out or say it plainly, without guessing.

## Never
- Mention code, file names, class names, feature flags, debug or test-only screens, or unreleased work (code behind flags or reachable only in debug builds).
- Promise future features, or copy wording from the roadmap.
- Invent screenshots. Where a screenshot would help, put a placeholder line `[screenshot: what it shows]`.

## Work efficiently
Every turn re-reads the whole conversation. Batch the reads and searches you already know you need (5-10 at once), don't read the same file twice, and read only the relevant ranges of large files.
