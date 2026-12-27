# Configuration

This page lists every file and setting of wutt. [Rules and configuration](../rules.md) explains how to use them.

## Files

```text
wutt.yaml                     project configuration
docs/
  index.md ...                pages, in Markdown or HTML
  glossary/                   one YAML file per term
    dma_queue.yaml
.wutt/
  cache/                      notes of the hooks, which wutt keeps out of Git
.claude/                      written by `wutt init --agent claude`
  settings.json               the hooks, and permission to load the skill
  skills/wutt/SKILL.md        the skill
```

wutt also has a folder of its own, outside all projects. It keeps the plugins that you have registered there, and a cache about English words. The [command reference](cli.md#wutt-plugin) says where this folder is.

## wutt.yaml

Every setting is optional. This example shows all of them:

```yaml
version: 1
docs: docs
include: ["**/*.md", "**/*.html"]
exclude: ["drafts/**"]
glossary: docs/glossary

section-level: 2
term-style: link
matching:
  common-word-zipf: 3.0
  regex-timeout-ms: 50
spine:
  reference/rules.md: [rules.md]

extends: [recommended]
preview: false
rules:
  undefined-term: error
  H: warn
  H101: {scope: section, inherited: false}
per-file-rules:
  "log/**": {O: off, H: off, D: off}
plugins: [tools/wutt_local.py]
fix:
  unfixable: [H103]
```

| Key | Default | Meaning |
|---|---|---|
| `version` | `1` | The version of this format. It is separate from the version of wutt. |
| `docs` | `docs` | The docs folder. Page paths everywhere else are relative to it. |
| `include` | all `.md` and `.html` files | The pages to read, as patterns like those in `.gitignore`. `*.md` also covers `.MD`. |
| `exclude` | `[]` | The pages to leave out, as patterns of the same kind |
| `glossary` | `<docs>/glossary` | The [glossary](term:glossary) folder. Its entries end in `.yaml` or `.yml`. |
| `section-level` | `2` | A heading at this level or above starts a new [section](term:section) |
| `term-style` | `link` | How wutt writes [term links](term:term_link) on a [MkDocs site](../publishing.md) and with `wutt render`. With `highlight`, a term link is only a visual mark, and doesn't introduce the term. `highlight` is unstable: any release may change it. |
| `matching.common-word-zipf` | `3.0` | How rare an English word must be for wutt to look for it in [plain text](../writing.md#plain-mentions). The number is on the Zipf scale, and 3.0 is about once in a million words. |
| `matching.regex-timeout-ms` | `50` | The time limit for one regular expression on one paragraph. All of them together may take 5 seconds longer than ordinary ones. |
| `spine` | `{}` | `requires` lists for pages that can't have front matter |
| `extends` | `[recommended]` | The [presets](term:preset) to start from: `minimal`, `recommended`, `strict`, or the path of a file |
| `preview` | `false` | Whether to run [preview rules](term:preview_rule) too |
| `rules` | `{}` | The [level](term:level) and the options of each [rule](term:rule), as [described below](#rule-settings) |
| `per-file-rules` | `{}` | Levels for the pages that match a pattern |
| `plugins` | `[]` | More rules, from two sources. One is the path of a [plugin](term:plugin), which each user has to [register](../writing-rules.md#registering-a-plugin). The other is the name of an [installed package](../writing-rules.md#rules-from-a-package). The interface for rules is unstable: any release may change it. |
| `fix.unfixable` | `[]` | Rules whose fixes never run |

If a key, a rule or an option is unknown, or a value is invalid, wutt names the line and exits with 2. It does the same if the docs folder doesn't exist, or a glossary folder that `wutt.yaml` names. Without a glossary folder at the default place, wutt runs with an empty glossary.

### Symlinks

A page, a [term entry](term:term_entry) or any other file in the docs folder may be a symlink, for example to the README of the project. wutt checks the file that it leads to, and `wutt check --fix` changes that file.

If a symlink leads out of the project, wutt still checks the page, but never changes it. `wutt check --fix` and `wutt term` say which files they left alone. `wutt render` stops, because it would publish a file from elsewhere on your computer.

The project is the Git repository around `wutt.yaml`. A `docs` or `glossary` folder elsewhere belongs to it too, if `wutt.yaml` names the folder. If `wutt.yaml` itself is a symlink, only the place of the symlink counts, and not the file that it leads to.

### Folders that wutt skips

Some folders never have docs in them. This matters most with `docs: .`, where the docs folder is the whole project. wutt never reads `node_modules`, Python virtual environments, `.git` or `.wutt`.

It also skips every other folder whose name starts with a dot. To read one of those, name it under `exclude` with a `!`:

```yaml
exclude: ["!.github/"]
```

wutt reads folders with generated files, such as `site` or `build`, like any other. If they are inside the docs folder, list them under `exclude`.

### Rule settings

A key under `rules` is the code or the name of a rule, a category, or `all`. Its value is one of these:

- a level: `off`, `warn` or `error`;
- a mapping with the options of the rule, and a `level` if you want to change it. This works only for a single rule.

If several settings are about the same rule, the first of these that says something wins:

1. the command line;
2. `per-file-rules`, for the pages that match;
3. `rules` in `wutt.yaml`;
4. the presets, the last one first.

Within one file, a code or a name wins over a category, and a category over `all`.

## Term entries

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | The name that the docs should use. It is always a form. |
| `summary` | yes | One or two sentences, without the term itself |
| `forms` | no | Other wordings that the docs may use: strings, or mappings with the keys below |
| `reject` | no | [Rejected forms](term:rejected_form), written like forms |
| `deprecated` | no | `true`, or the ID of the term that replaces this one |

A mapping under `forms` or `reject` has `text` or `regex`, and can have these keys:

| Key | Values |
|---|---|
| `detect` | `auto`, `always` or `never` |
| `case` | `ignore` or `exact` |
| `code` | `false`, `true` or `only` |
| `plural` | `true` or `false`, only with `text` |
| `raw` | `true` or `false`, only with `regex` |
| `examples`, `counterexamples` | Lists of strings, only with `regex` |

[Managing the glossary](../managing-the-glossary.md#forms) explains each key.

## Page metadata

A Markdown page sets its `requires` list and page-wide ignores in front matter:

```markdown
---
wutt:
  requires: [hw/overview.md]
  ignore: [V101]
---
```

An HTML page uses meta tags:

```html
<meta name="wutt-requires" content="hw/overview.html">
<meta name="wutt-ignore" content="V101">
```

A page has no other settings. Rule O112 reports an unknown key under `wutt:`, an unknown meta tag that starts with `wutt-`, and front matter that isn't valid YAML. Other keys in the front matter belong to other tools, so wutt leaves them alone.
