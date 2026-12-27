---
wutt:
  requires: [reading-order.md, managing-the-glossary.md]
---
# Rules and configuration

There is no single correct way to write docs. So each question that wutt asks is a [rule](fwd:rule) of its own, and each project decides how much the answer matters. This page shows how to set the rules, how to ignore a false alarm, and what the fixes do.

## Rules

A [rule](def:rule) is one check. It has a code, such as O101, a name, such as `undefined-term`, and a default level. Some rules also have options, or a fix that wutt can apply. The letter in the code is the category:

| Category | What it checks |
|---|---|
| G, glossary | The glossary itself is consistent. |
| R, references | Links lead to terms and pages that exist. |
| O, order | The reader knows a term before a page uses it. |
| H, highlighting | Pages mark terms as often, and in the places, that the project wants. |
| V, vocabulary | Pages don't use rejected forms or deprecated terms. |
| D, definitions | Definitions exist, say enough, and don't go in circles. |
| I, [ignore markers](fwd:ignore_marker) | Each marker is necessary, and names what it ignores. |

`wutt rule O101` prints the documentation of a rule, with its settings in your project. `wutt rule --all` lists every rule. The [rules reference](reference/rules.md) has the documentation of all of them.

## Levels

The [level](def:level) of a rule says how much it matters in your project. There are three:

- `error` makes `wutt check` fail. The rule is then mandatory.
- `warn` reports the problem, but the check still passes.
- `off` doesn't run the rule.

By default, only inconsistent data is an error. Examples are an invalid term entry, a link to an unknown term, two definitions of one term, and a cycle in the reading order. Most rules about writing give warnings. Rules about style, such as those about highlighting, are off.

You change levels in `wutt.yaml`:

```yaml
rules:
  undefined-term: error        # the name or the code of a rule
  H: warn                      # a whole category
  H104: off
  all: warn                    # every rule
```

The most specific setting wins: a code or a name before a category, and a category before `all`.

### Presets

A [preset](def:preset) is a ready-made set of levels from which a project starts. You choose it with `extends`:

```yaml
extends: [strict]
```

| Preset | Levels |
|---|---|
| `minimal` | Only the rules about inconsistent data run, all as `error`. |
| `recommended` | Each rule has its default level. A project without `extends` gets this one. |
| `strict` | The glossary, reference and order rules are `error`, and all others are `warn`. Only O110 is off, because it reports nearly every mention if the reading order is long. |

A preset is a file with levels under `rules`, so you can write your own and give its path. The settings of the project override its presets.

### New rules

A [preview rule](def:preview_rule) is a new rule that runs only if the project sets `preview: true` in `wutt.yaml`. So a new rule never changes the results of a project that didn't ask for it, not even with the `strict` preset. If you select a preview rule without that setting, wutt tells you that the rule doesn't run.

## Options and files

Some rules have options. You set them together with the level:

```yaml
rules:
  forward-off-page:
    allow-descendants: true     # accept an explanation on a later page
  H101: {level: warn, scope: section}
```

A misspelled option or an invalid value is an error that names the rule and the line.

Several H rules count for each page or for each [section](def:section). A section starts at a heading of level 2 or above, and ends before the next one. The `section-level` setting changes the level.

Parts of the docs can have their own levels. For example, a folder of working notes doesn't need the rules about order, highlighting and definitions:

```yaml
per-file-rules:
  "log/**": {O: off, H: off, D: off}
```

To see the settings for a page, and where each one comes from, run `wutt config show docs/log/2026-10.md`.

To choose rules for a single run, use `--select`, `--extend-select` and `--ignore` with `wutt check`.

## Ignore markers

wutt sometimes finds a term where there is none, and a rule is sometimes wrong about one sentence. An [ignore marker](def:ignore_marker) is an HTML comment that turns off some rules for some text:

```markdown
<!-- wutt: ignore V101 -- the changelog quotes the old name -->
Renamed the IO queue to the DMA queue.
```

| Marker | What it ignores |
|---|---|
| `<!-- wutt: ignore -->` | Every rule, in the next paragraph, list, table or heading. Inside a paragraph, it covers that paragraph. |
| `<!-- wutt: ignore O101 V -->` | Only these rules and categories, in the same place |
| `<!-- wutt: ignore "bank" -->` | Only this phrase, in the same place. The quotes can be straight or curly. |
| `<!-- wutt: ignore-start -->` … `<!-- wutt: ignore-end -->` | Everything between the two. Without the second one, it covers the rest of the page. |
| `ignore: [V101]` in front matter | These rules, on the whole page |

The text after `--` is a comment. You can leave it out, but a reason helps the reviewer. `wutt ignores` lists every marker with the text that it covers.

wutt also checks the markers themselves:

- **A marker that ignores nothing** (I101). To find out, wutt always runs all rules of the project, even with `--select I101`. If you leave out a rule with `--ignore`, wutt doesn't report a marker that may be there for that rule.
- **A marker with an unknown name,** such as `V10` (I103). If one rule is a likely match, wutt suggests it. I101 doesn't report such a marker, so `--fix` doesn't delete it.

## Fixes

wutt fixes a problem only if there is exactly one right repair. There are two kinds of fixes:

- **A [safe fix](def:safe_fix)** changes only markup, so the reader sees the same words as before. An example is a forward mention that isn't necessary, which becomes a term link. `wutt check --fix` applies the safe fixes.
- **An [unsafe fix](def:unsafe_fix)** changes words. An example is a rejected form, which becomes the name of the term. The match may be a false alarm, or the grammar may need a change. `wutt check --fix --unsafe-fixes` applies these too.

Most rules have no fix, because several repairs are right. For example, you can define an unknown term, link it, or require the page that defines it. Only the writer can choose.

`wutt check --diff` shows the fixes and changes nothing. To turn off the fix of a rule, name the rule in `wutt.yaml`:

```yaml
fix:
  unfixable: [H103]
```

## Rules that report too much

`wutt check --statistics` counts how often each rule reports something, and how often a marker ignores it. If a rule has high numbers, it may have the wrong level or need other options. You can also replace it with [a rule of your own](writing-rules.md).
