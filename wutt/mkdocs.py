"""A MkDocs plugin: term links become real links with tooltips, and a glossary page is added (ADR 0017).

It changes the HTML that MkDocs makes, not the Markdown. That way it also covers text that only MkDocs understands,
such as admonitions, tabs and included snippets.
"""

from __future__ import annotations

import html
import posixpath
import re
from pathlib import Path
from urllib.parse import unquote

from mkdocs.config import base
from mkdocs.config import config_options as option
from mkdocs.exceptions import PluginError
from mkdocs.plugins import BasePlugin, event_priority, get_plugin_logger
from mkdocs.structure.files import File
from mkdocs.utils import get_relative_url

from .config import ConfigError
from .glossary import Glossary, load_glossary
from .parse import HTML
from .project import locate

log = get_plugin_logger("wutt")

LINK = re.compile(r"""<a(?P<before>(?:\s[^>]*?)?)\shref=(?P<q>["'])(?P<kind>def|term|fwd):(?P<id>[^"'>]*)(?P=q)"""
                  r"""(?P<after>[^>]*)>(?P<text>.*?)</a>""", re.S)
DFN = re.compile(r"""<dfn(?P<before>(?:\s[^>]*?)?)\sdata-term=(?P<q>["'])(?P<id>[^"'>]*)(?P=q)"""
                 r"""(?P<after>[^>]*)>(?P<text>.*?)</dfn>""", re.S)
PAGE_LINK = re.compile(r"""(?P<before><a\b[^>]*?\shref=(?P<q>["']))(?P<path>[^"'>?#:]+\.(?:md|markdown))"""
                       r"""(?P<after>(?:[?#][^"'>]*)?(?P=q))""", re.I)


def _inline(text: str) -> str:
    """The text of a glossary entry as HTML, with its `code` marked."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text, quote=False))


class WuttConfig(base.Config):
    config_file = option.Optional(option.File(exists=True))   # wutt.yaml; by default, the one `wutt` itself would find
    glossary_page = option.Type(str, default="glossary.md")


class WuttPlugin(BasePlugin[WuttConfig]):
    glossary: Glossary
    page: File                  # the generated glossary page
    homes: dict[str, File]      # term ID -> the page or HTML file that defines it
    highlight: bool
    watched: list[Path]

    def on_files(self, files, /, *, config):
        start = Path(config.config_file_path or "mkdocs.yml").resolve().parent
        try:
            path, settings, _ = locate(Path(self.config.config_file) if self.config.config_file else None, start)
        except ConfigError as e:
            raise PluginError(f"wutt: {e}") from None
        docs, built = (path.parent / settings.docs).resolve(), Path(config.docs_dir).resolve()
        if docs != built:
            raise PluginError(f"wutt: {path.name} checks the docs in {docs}, but MkDocs builds {built}. "
                              "Set `docs` and `docs_dir` to the same folder.")
        folder = (path.parent / (settings.glossary or f"{settings.docs}/glossary")).resolve()
        self.highlight = settings.term_style == "highlight"
        self.watched = [path, folder]
        self.glossary = load_glossary(folder, path.parent)
        for problem in self.glossary.problems:
            log.warning("%s:%s: %s", problem.rel, problem.line, problem.message)
        for file in list(files):   # the entries are data, and MkDocs would copy them into the site
            source = Path(file.abs_src_path or "").resolve()
            if source.parent == folder and source.suffix in (".yaml", ".yml"):
                files.remove(file)
        name = self.config.glossary_page
        if files.get_file_from_path(name) is not None:
            raise PluginError(f"wutt: {name} exists, and wutt would generate a page with that name. Choose another "
                              "name with the plugin's `glossary_page` setting.")
        self.page = File.generated(config, name, content=self._glossary_page())
        files.append(self.page)
        return files

    def _glossary_page(self) -> str:
        terms = self.glossary.terms
        items = []
        for t in sorted(terms.values(), key=lambda t: t.name.lower()):
            note = " <em>(deprecated)</em>" if t.deprecated else ""
            instead = (f' Use <a href="term:{t.replaced_by}">{_inline(terms[t.replaced_by].name)}</a> instead.'
                       if t.replaced_by in terms else "")
            items += [f'<dt id="term-{t.id}"><a href="term:{t.id}">{_inline(t.name)}</a>{note}</dt>',
                      f"<dd>{_inline(t.summary)}{instead}</dd>"]
        return "\n".join(["# Glossary", "", '<dl class="glossary">', *items, "</dl>", ""])

    def on_env(self, env, /, *, config, files):
        """Every page is HTML now, and none is written yet: find the definitions, then convert the static HTML pages."""
        static = {}
        self.homes = {}
        for file in sorted(files, key=lambda f: f.src_uri):
            if file.inclusion.is_excluded():
                continue
            if file.is_documentation_page():
                text = (file.page.content if file.page else None) or ""
            elif file.src_uri.lower().endswith(HTML):
                try:
                    text = static[file] = file.content_bytes.decode("utf-8")
                except UnicodeDecodeError:   # wutt reads UTF-8 only, so this can't be one of its pages
                    continue
            else:
                continue
            for m in (*LINK.finditer(text), *DFN.finditer(text)):
                if m.groupdict().get("kind", "def") == "def":
                    self.homes.setdefault(m["id"], file)
        for file, text in static.items():
            converted = self._page_links(self._convert(text, file), file, files)
            if converted != text:
                file.content_bytes = converted.encode("utf-8")
        return env

    @event_priority(100)   # before plugins that check links or minify the page
    def on_post_page(self, output, /, *, page, config):
        return self._convert(output, page.file)

    def on_serve(self, server, /, *, config, builder):
        for path in self.watched:
            server.watch(str(path))
        return server

    def _page_links(self, text: str, here: File, files) -> str:
        """Point an HTML page's links to Markdown pages at their URLs, which MkDocs does only for Markdown pages."""

        def link(m: re.Match) -> str:
            path = unquote(m["path"])
            folder = "" if path.startswith("/") else posixpath.dirname(here.src_uri)
            target = files.get_file_from_path(posixpath.normpath(posixpath.join(folder, path.lstrip("/"))))
            return m[0] if target is None else m["before"] + target.url_relative_to(here) + m["after"]

        return PAGE_LINK.sub(link, text)

    def _convert(self, text: str, here: File) -> str:
        anchored: set[str] = set()

        def element(m: re.Match) -> str:
            kind, term_id, inner = m.groupdict().get("kind", "def"), m["id"], m["text"]
            term = self.glossary.terms.get(term_id)
            if term is None:
                log.warning("%s: '%s' is not a term in the glossary, so its link is dropped.", here.src_uri, term_id)
                return inner
            attrs = m["before"] + m["after"]
            if not re.search(r"\stitle=", attrs):
                attrs += f' title="{html.escape(term.summary)}"'
            if kind == "def":
                anchor = "" if term_id in anchored else f' id="term-{term_id}"'
                anchored.add(term_id)
                return f"<dfn{anchor}{attrs}>{inner}</dfn>"
            if self.highlight:
                return f'<span data-term="{term_id}"{attrs}>{inner}</span>'
            home = self.homes.get(term_id, self.page)
            if home is self.page and here is self.page:   # its only home is this very entry
                return inner
            url = "" if home is here else get_relative_url(home.url, here.url)
            return f'<a data-term="{term_id}" href="{url}#term-{term_id}"{attrs}>{inner}</a>'

        return DFN.sub(element, LINK.sub(element, text))
