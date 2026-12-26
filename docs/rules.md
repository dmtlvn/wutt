---
wutt:
  requires: [reading-order.md, managing-the-glossary.md]
---
# Rules and configuration

There is no correct way to write docs, so wutt has no built-in idea of correct docs either. Every question it asks is a rule, and each project decides how much each answer matters. This page covers how rules are named, set, silenced and fixed.

## Rules

A [rule](def:rule) is one check. Each has a code, such as O101, a name, such as `undefined-term`, a default level, and sometimes options and an automatic fix. The letter of the code is the category:

| Category | Checks |
|---|---|
| G, glossary | that the glossary itself is consistent |
| R, references | that links name real terms and pages |
| O, order | that the reader knows a term before meeting it unexplained |
| H, highlighting | how much, and where, terms are marked |
| V, vocabulary | rejected, deprecated and unregistered wordings |
| D, definitions | that definitions exist, say enough, and don't go in circles |
| I, [ignore markers](fwd:ignore_marker) | that markers are needed and narrow |

`wutt rule O101` prints a rule's documentation, with its current level and options in this project. `wutt rule --all` lists every rule, and the [rules reference](reference/rules.md) has the whole catalogue, generated from the rules themselves.

## Levels

Each rule runs at one of three levels. `error` makes `wutt check` fail, `warn` reports without failing, and `off` doesn't run the rule. By default, only inconsistent data is an error: an invalid glossary entry, a link to a term that doesn't exist, two definitions of one term, a cycle in the reading order. Rules about writing are warnings, and rules that encode a house style, such as the highlighting rules, are off.

A project changes levels in `wutt.yaml`:

```yaml
rules:
  undefined-term: error        # a rule name or code
  H: warn                      # a whole category
  H104: off
  all: warn                    # every rule
```

A code or name is more specific than a category, which is more specific than `all`, and the most specific setting wins.

A [preset](def:preset) is a ready-made set of levels that a project starts from, listed under `extends`:

| Preset | Levels |
|---|---|
| `minimal` | data integrity only: glossary errors, unknown term IDs, duplicate definitions, a broken reading order |
| `recommended` | each rule's default level; this is what a project gets without `extends` |
| `strict` | every rule at `warn` or above, with the glossary, reference and order rules at `error`; only O110 stays off, because it reports nearly every mention on docs with a long reading order |

A preset is just a file of rule levels, so a team can write its own and list its path. The project's own settings override its presets.

## Options and files

Some rules have options. A rule's entry takes them next to its level:

```yaml
rules:
  forward-off-page:
    allow-descendants: true     # forward mentions may resolve on later pages
  H101: {level: warn, scope: section}
```

Options are checked against the rule's own definition, so a misspelled option or an invalid value is an error that names the rule and the line.

Several H rules count per [section](def:section) or per page. A section starts at a heading of level 2 or above, and the `section-level` setting changes that.

Different parts of the docs can have different levels. A folder of working notes, for example, might be checked for vocabulary only:

```yaml
per-file-rules:
  "log/**": {O: off, H: off, D: off}
```

On the command line, `--select`, `--extend-select` and `--ignore` choose rules for one run, as in ruff. New rules start in preview, and run only in projects that set `preview: true`, so an upgrade never changes a project's results unasked. If you ask for a preview rule by its code or name without that setting, wutt says that the rule doesn't run.

To see the effective settings for a page, and where each comes from, run `wutt config show docs/log/2026-10.md`.

## Ignore markers

Automatic detection makes mistakes, and a rule is sometimes wrong about a particular sentence. An [ignore marker](def:ignore_marker) is an HTML comment that exempts some text from some rules:

```markdown
<!-- wutt: ignore V101 -- the changelog quotes the old name -->
Renamed the IO queue to the DMA queue.
```

| Marker | Exempts |
|---|---|
| `<!-- wutt: ignore -->` | the next paragraph, list, table or heading; inside a paragraph, that paragraph |
| `<!-- wutt: ignore O101 V -->` | the same, from the named rules and categories only |
| `<!-- wutt: ignore "bank" -->` | only matches of that phrase, in the next block |
| `<!-- wutt: ignore-start -->` … `<!-- wutt: ignore-end -->` | everything between the two |
| `ignore: [V101]` in front matter | the whole page |

Anything after `--` is a comment. No reason is required, because markers are meant to be cheap. They are never hidden, though. `wutt ignores` lists every marker with the text it covers, so a second review pass can question each one, and a marker that ignores nothing is reported (I101).

A phrase can be in straight or curly quotes, so a marker typed in an editor that curls quotes still works. A name that is not a rule, rule name or category, such as `V10`, is reported (I103), with the rule it most likely meant when one stands out. I101 doesn't report a marker like that as unused, so `--fix` doesn't delete it.

A marker is unused if it silences nothing, whichever rules you ask to see. So with `--select I101`, wutt also runs the project's other rules, and reports only the markers that silence none of them. A marker that may be there for a rule you left out with `--ignore` isn't reported.

## Fixes

A fix needs a strong opinion about the right result, and a rule can prove something is wrong without knowing the one right repair. wutt fixes only where an enabled rule leaves exactly one answer, and it sorts its fixes in two classes:

- A [safe fix](def:safe_fix) edits only markup, so the words the reader sees don't change. Turning an unnecessary forward mention into a term link is one. `wutt check --fix` applies safe fixes.
- An [unsafe fix](def:unsafe_fix) changes words. Replacing a rejected form with the term's name is one: the result is predictable, but the match may be a false alarm, or the grammar may need adjusting. These run only with `wutt check --fix --unsafe-fixes`.

Most rules have no fix at all, because several repairs are valid. An undefined term, for example, can be defined, linked, marked or inherited, and only the writer can choose. `wutt check --diff` shows the fixes without applying them, and `fix: {unfixable: [H103]}` in `wutt.yaml` turns a rule's fix off.

## Noisy rules

A rule that fires often, or that is often ignored, may be at the wrong level, need different options, or need replacing with a better rule. `wutt check --statistics` counts the diagnostics and the ignored diagnostics per rule, which is the place to start.
