# Decision records

These records explain why wutt works the way it does. Each one covers a single decision: the problem, what was decided, and what follows from it. Read them before changing how wutt behaves, not to learn how to use it.

| Record | Decision |
|---|---|
| [0001](0001-record-decisions.md) | Record decisions in this folder |
| [0002](0002-remind-dont-gate.md) | Remind, don't gate |
| [0003](0003-one-file-per-term.md) | Keep the glossary as one YAML file per term |
| [0004](0004-term-links.md) | Mark terms with ordinary links that carry IDs |
| [0005](0005-plain-mentions.md) | Look for unmarked terms only where the wording is distinctive |
| [0006](0006-regular-expressions.md) | Allow regular expressions, with guard rails |
| [0007](0007-reading-order.md) | Declare the reading order as a graph of its own |
| [0008](0008-facts-and-rules.md) | Collect facts permissively and let rules judge them |
| [0009](0009-every-question-is-a-rule.md) | Make every judgement call a rule |
| [0010](0010-ignore-markers.md) | Make ignore markers cheap, but always visible |
| [0011](0011-fixes.md) | Fix only what has one right answer |
| [0012](0012-agents.md) | Reach agents through hooks and a skill |
| [0013](0013-rendering.md) | Render to standard Markdown and HTML |
| [0014](0014-exact-positions.md) | Parse with exact source positions |
| [0015](0015-local-and-fast.md) | Stay local, deterministic and fast enough for a hook |
| [0016](0016-testing.md) | Test in layers, and pin the wording |
| [0017](0017-mkdocs-plugin.md) | Resolve term links in the HTML that MkDocs makes |
| [0018](0018-word-list.md) | Carry the word list, not the library |
| [0019](0019-skipped-folders.md) | Skip folders that never hold docs |
| [0020](0020-docs-site.md) | Build wutt's own docs with MkDocs and its built-in theme |
| [0021](0021-codex.md) | Give Codex the same hooks through a thin adapter |
| [0022](0022-containers.md) | Read admonitions, tabs and HTML blocks in place |
| [0023](0023-shell-edits.md) | See what a shell command changed by when files changed |
| [0024](0024-finding-terms.md) | Ask the agent to find unregistered terms |
| [0025](0025-antigravity.md) | Add reports to tool results in Antigravity |
| [0026](0026-when-wutt-fails.md) | When wutt fails, say so and hold nobody |
| [0027](0027-json-output.md) | Give places as lines and columns in the JSON, and a version |
| [0028](0028-rules-of-a-run.md) | Give each run a set of rules of its own |
| [0029](0029-rules-from-packages.md) | Run the rules of a package only if the settings name it |

## Adding a record

Copy the shape of an existing one: status, context, decision, consequences. Number it after the last. A record is about a choice someone could reasonably have made differently, so a bug fix doesn't need one.

An accepted record isn't rewritten when the decision changes. Write a new one, and change the old one's status to "Superseded by" with a link. Correcting an error or closing an open question in place is fine.
