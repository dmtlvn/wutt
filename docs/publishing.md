---
wutt:
  requires: [getting-started.md]
---
# Publishing the docs

A browser can't follow wutt's links, so a site needs ordinary links instead. For MkDocs, wutt has a plugin that converts them during the build. For every other site generator, `wutt render` writes a copy of the docs with ordinary links.

## With MkDocs

The MkDocs plugin comes with wutt. Install wutt in the environment that builds the site, and add the plugin to `mkdocs.yml`:

```yaml
plugins:
  - search
  - wutt
```

If `mkdocs.yml` had no `plugins` list before, keep `search` in it: MkDocs includes it by default only when there is no list.

On the site, every definition and every [term link](term:term_link) then shows the summary of the term as a tooltip. A term link leads to the [definition site](term:definition_site). The plugin also adds a page that lists all terms. If no page defines a term yet, its links lead to that page.

The plugin works on the HTML that MkDocs has made. So it also converts links in places that `wutt check` doesn't read, such as text from a macro or an included file.

MkDocs copies a page written in HTML to the site without the theme. The plugin converts the term links in it, and also its links to Markdown pages.

| Option | Default | Meaning |
|---|---|---|
| `glossary_page` | `glossary.md` | The name of the page that lists all terms. If your docs already have a page with this name, choose another one. |
| `config_file` | the nearest `wutt.yaml` | The path to `wutt.yaml`, relative to `mkdocs.yml`. By default, the plugin looks in the folder of `mkdocs.yml` and then in the folders above it. |

If `mkdocs.yml` has a `nav`, add the page to it. Otherwise readers find it only through links and the search:

```yaml
nav:
  - Home: index.md
  - Glossary: glossary.md
```

**The plugin doesn't check the docs.** It only warns about a link to a term that doesn't exist, and about a term entry that it can't read. Both make `mkdocs build --strict` fail. Run `wutt check` in CI as well, as [Adopting wutt](adopting.md) describes.

### Styling

Material for MkDocs, a popular theme, shows the summaries in its own tooltip style when its `content.tooltips` feature is on. To make term links look different from other links, add a style sheet with `extra_css`:

```css
a[data-term] { text-decoration: underline dotted; }
```

### Versions

The plugin needs MkDocs 1.6 or later, and also works with its forks MkDocs NG and ProperDocs. Zensical, a site generator by the authors of that theme, doesn't run MkDocs plugins, and the plan for MkDocs 2 is to have none. Use `wutt render` with them.

## With another site generator

```sh
wutt render --out build/docs
```

This writes a copy of the docs in standard Markdown or HTML, with a page that lists all terms. It replaces the copy from the last run. The command is unstable: any release may change what it writes, so check your site after an upgrade.

Then set the generator to read `build/docs` instead of `docs`. For Zensical, that is one line in `mkdocs.yml`:

```yaml
docs_dir: build/docs
```

The [command reference](reference/cli.md#wutt-render) shows what each kind of link becomes. `wutt render` leaves some links as they are:

- **A term link that `wutt check` doesn't read,** for example in a file that a page includes, or in a Markdown extension that wutt doesn't know.
- **A link from an HTML page to a Markdown page.** It ends in `.md`, so it is broken on most sites. A term link in an HTML page has the same problem if a Markdown page defines the term.
