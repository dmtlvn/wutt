---
wutt:
  requires: [getting-started.md]
---
# Publishing the docs

A browser can't follow wutt's links, so a site needs them turned into ordinary ones. With MkDocs, a plugin does that during the build. For every other site generator, `wutt render` writes a copy of the docs that needs no plugin.

## With MkDocs

The plugin comes with wutt. Install wutt in the environment that builds the site, and add the plugin to `mkdocs.yml`:

```yaml
plugins:
  - search
  - wutt
```

If `mkdocs.yml` had no `plugins` list before, keep `search` in it: MkDocs includes it by default only when there is no list.

On the site, every definition and every [term link](term:term_link) then shows the term's summary as a tooltip, and a term link leads to the [definition site](term:definition_site). The plugin also adds a page that lists all terms. A term that no page defines yet links to its entry there.

This happens after MkDocs has turned the pages into HTML. So it also works in places that `wutt check` doesn't read, such as text from a macro or an included file.

MkDocs copies a page written in HTML to the site without the theme. The plugin converts its term links as well, and points its links to Markdown pages at their address on the site.

| Option | Default | Meaning |
|---|---|---|
| `glossary_page` | `glossary.md` | The name of the generated page. If your docs already have a page with this name, choose another one. |
| `config_file` | the nearest `wutt.yaml` | The path to `wutt.yaml`, relative to `mkdocs.yml`. By default, the plugin looks in the folder of `mkdocs.yml` and then in the folders above it. |

If `mkdocs.yml` has a `nav`, add the page to it, or readers find it only through links and the search:

```yaml
nav:
  - Home: index.md
  - Glossary: glossary.md
```

**The plugin doesn't check the docs.** It only warns about a link to a term that doesn't exist, which makes `mkdocs build --strict` fail. Run `wutt check` in CI as well, as [Adopting wutt](adopting.md) describes.

### Styling

Material for MkDocs shows the summaries in its own tooltip style when its `content.tooltips` feature is on. To make term links look different from other links, add a style sheet with `extra_css`:

```css
a[data-term] { text-decoration: underline dotted; }
```

### Versions

The plugin needs MkDocs 1.6 or later, and also works with its forks MkDocs NG and ProperDocs. Zensical doesn't run MkDocs plugins, and MkDocs 2 is announced to have none. Use `wutt render` with them.

## With another site generator

```sh
wutt render --out build/docs
```

This writes a copy of the docs in standard Markdown or HTML, with a glossary page, and replaces the copy from the last run. The command is unstable: any release may change what it writes, so check your site after an upgrade. Point the generator at `build/docs` instead of `docs`. For Zensical, that is one line in `mkdocs.yml`:

```yaml
docs_dir: build/docs
```

The [command reference](reference/cli.md) shows what each kind of link becomes. `wutt render` changes only the links that `wutt check` reads, so a term link in a file that a page includes, or in an extension wutt doesn't know, stays as it is. The same goes for a link from an HTML page to a Markdown page, which ends in `.md` and is broken on most sites.
