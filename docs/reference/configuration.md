# Configuration

## Files

```text
wutt.yaml                     project configuration
docs/
  index.md ...                pages, in Markdown or HTML
  glossary/                   one YAML file per term
    dma_queue.yaml
.wutt/
  cache/                      word lists and hook state; wutt keeps it out of Git
.claude/                      written by `wutt init --agent claude`
  settings.json               the hooks, and permission to load the skill
  skills/wutt/SKILL.md        the skill
```

## wutt.yaml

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
| `include`, `exclude` | all `.md` and `.html` files; nothing | Which pages to read, as gitignore-style patterns. `*.md` also covers `.MD`. |
| `glossary` | `<docs>/glossary` | The [glossary](term:glossary) folder. Its entries end in `.yaml` or `.yml`. |
| `section-level` | `2` | A heading at this level or above starts a new [section](term:section) |
| `term-style` | `link` | How `wutt render` and the MkDocs plugin write [term links](term:term_link). With `highlight`, a term link is only a visual mark, so it no longer introduces the term. `highlight` is unstable: any release may change it. |
| `matching.common-word-zipf` | `3.0` | A single word below this English frequency, on the Zipf scale, counts in plain text by default |
| `matching.regex-timeout-ms` | `50` | The time limit for one regular expression on one paragraph. All of them together may take 5 seconds longer than ordinary ones. |
| `spine` | `{}` | Extra `requires` lists, for pages that can't carry front matter |
| `extends` | `[recommended]` | The [presets](term:preset) to start from: names, or paths to files |
| `preview` | `false` | Also run preview rules |
| `rules` | `{}` | Levels and options, by rule code, rule name, category or `all` |
| `per-file-rules` | `{}` | Levels for the pages that match a pattern |
| `plugins` | `[]` | More rules: paths of Python files or folders, which each user [registers](../writing-rules.md#registering-a-plugin), and names of [installed packages](../writing-rules.md#rules-from-a-package) that bring rules. The interface for rules is unstable: any release may change it. |
| `fix.unfixable` | `[]` | Rules whose fixes never run |

Unknown keys, unknown rules, unknown options, invalid values, and a `docs` or `glossary` folder that doesn't exist are errors, reported with their line, and `wutt` exits with 2.

### Symlinks

A page, a [term entry](term:term_entry) or any other file in the docs folder may be a symlink, for example to the README of the project. wutt checks the file that it leads to, and `wutt check --fix` changes that file.

If a symlink leads out of the project, wutt still checks the page, but never changes it. `wutt check --fix` and `wutt term` say which files they left alone, and `wutt render` stops, because it would publish a file from elsewhere on your computer. The Git repository around `wutt.yaml` counts as the project, and so does a `docs` or `glossary` folder elsewhere that `wutt.yaml` names. If `wutt.yaml` itself is a symlink, the project is the folder that the symlink is in.

### Folders that wutt skips

Some folders inside the docs folder never hold docs, which matters most with `docs: .`, where the docs folder is the whole project. wutt never reads `node_modules`, Python virtual environments, `.git` or `.wutt`. It also skips every other folder whose name starts with a dot. To read one of those, bring it back in `exclude`:

```yaml
exclude: ["!.github/"]
```

Folders with generated files, such as `site` or `build`, are read like any other. List them under `exclude` if they are inside the docs folder.

### Rule settings

A value under `rules` is a level, `off`, `warn` or `error`, or a mapping with an optional `level` and the rule's options. Options can only be set under a rule's own code or name. Within one file, a code or name beats a category, which beats `all`. The project file overrides its presets, and later presets override earlier ones. `per-file-rules` override `rules` for the pages they match, and the command line overrides everything.

## Term entries

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | The display name; always a form |
| `summary` | yes | One or two sentences, without the term itself |
| `forms` | no | Synonyms: strings, or mappings with the keys below |
| `reject` | no | [Rejected forms](term:rejected_form), written like forms |
| `deprecated` | no | `true`, or the ID of the term that replaces this one |

A form mapping takes `text` or `regex`, and optionally `detect` (`auto`, `always` or `never`), `case` (`ignore` or `exact`), `plural`, `code` (`false`, `true` or `only`), `raw`, `examples` and `counterexamples`. [Managing the glossary](../managing-the-glossary.md) explains each key.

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

These are the only page settings. Other front-matter keys belong to other tools and wutt leaves them alone, but an unknown key under `wutt:`, an unknown `wutt-` meta tag, or front matter that isn't valid YAML is reported by O112.
