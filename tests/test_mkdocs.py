"""The MkDocs plugin, through real builds with MkDocs' own theme."""

import re

import pytest
from mkdocs.commands.build import build
from mkdocs.config import load_config
from mkdocs.exceptions import Abort

DEF = "The [tiler](def:tiler) splits tensors."


@pytest.fixture
def site(repo, tmp_path_factory):
    out = tmp_path_factory.mktemp("site")

    def run(strict=True, options="{}", **settings):
        repo.write("mkdocs.yml", f"site_name: t\ntheme: mkdocs\nplugins: [{{wutt: {options}}}]\n"
                                 "markdown_extensions: [admonition, attr_list]\n")
        build(load_config(str(repo.root / "mkdocs.yml"), site_dir=str(out), strict=strict, **settings))
        return lambda page: (out / page).read_bytes().decode("utf-8")
    run.out = out
    return run


def main(page: str) -> str:
    """The part of a page that comes from its source."""
    return page.split('role="main">')[1].split("<footer")[0]


def test_links_tooltips_and_the_glossary_page(repo, site):
    repo.write("docs/index.md", f"# Home\n\n{DEF} The [tiler](term:tiler) again, and a [DMA queue](term:dma_queue).\n")
    repo.write("docs/hw/memory.md", "# Memory\n\nA [tiler](fwd:tiler), and `[x](term:tiler)` in code.\n")
    page = site()
    title = 'title="The compiler pass that splits tensors into tiles."'
    home, memory, glossary = main(page("index.html")), main(page("hw/memory/index.html")), main(page("glossary/index.html"))
    assert f'<dfn id="term-tiler" {title}>tiler</dfn>' in home
    assert f'<a data-term="tiler" href="#term-tiler" {title}>tiler</a>' in home
    assert 'href="glossary/#term-dma_queue"' in home                         # nothing defines it yet
    assert f'<a data-term="tiler" href="../../#term-tiler" {title}>tiler</a>' in memory
    assert "<code>[x](term:tiler)</code>" in memory
    assert '<dt id="term-tiler"><a data-term="tiler" href="../#term-tiler"' in glossary
    assert '<dt id="term-dma_queue">DMA queue</dt>' in glossary              # so its entry has nowhere to link to
    assert not list(site.out.rglob("*.yaml"))


def test_urls_without_directories(repo, site):
    repo.write("docs/index.md", f"# Home\n\n{DEF}\n")
    repo.write("docs/hw/memory.md", "# Memory\n\nA [tiler](term:tiler) and a [DMA queue](term:dma_queue).\n")
    memory = main(site(use_directory_urls=False)("hw/memory.html"))
    assert 'href="../index.html#term-tiler"' in memory and 'href="../glossary.html#term-dma_queue"' in memory


def test_text_that_only_mkdocs_reads(repo, site):
    """wutt skips an admonition, but a definition there still gets its anchor, and other pages link to it."""
    repo.write("docs/index.md", f'# Home\n\n!!! note "On the [tiler](term:tiler)"\n    {DEF}\n    [Again](def:tiler).\n')
    repo.write("docs/b.md", "# B\n\n[tiler](term:tiler){.wide title=\"mine\"} and <a href='term:tiler'>raw</a>.\n")
    page = site()
    assert main(page("index.html")).count('id="term-tiler"') == 1
    b = main(page("b/index.html"))
    assert '<a data-term="tiler" href="../#term-tiler" class="wide" title="mine">tiler</a>' in b
    assert b.count('href="../#term-tiler"') == 2


def test_html_pages(repo, site):
    source = ('<!doctype html><title>x</title>\r\n<p>The <dfn data-term="tiler">tiler</dfn> and the '
              '<a class="k" href="term:dma_queue">DMA queue</a>.</p>\r\n')
    (repo.root / "docs/hw").mkdir()
    (repo.root / "docs/hw/x.html").write_bytes(source.encode())
    (repo.root / "docs/latin.html").write_bytes(b'<p>caf\xe9 <a href="term:tiler">t</a></p>')
    repo.write("docs/index.md", "# Home\n\nThe [tiler](term:tiler) and a [DMA queue](def:dma_queue).\n")
    page = site()
    assert 'href="hw/x.html#term-tiler"' in main(page("index.html"))
    x = page("hw/x.html")
    assert '<dfn id="term-tiler" title=' in x and 'href="../#term-dma_queue" class="k" title=' in x
    assert x.count("\r\n") == 2
    assert (site.out / "latin.html").read_bytes() == b'<p>caf\xe9 <a href="term:tiler">t</a></p>'


def test_an_html_page_in_the_navigation(repo, site):
    """MkDocs gives it a page object without content, as if it were a Markdown page that hasn't been read."""
    repo.write("docs/index.md", "# Home\n\nThe [tiler](term:tiler).\n")
    repo.write("docs/x.html", '<p>The <dfn data-term="tiler">tiler</dfn>.</p>\n')
    page = site(nav=[{"Home": "index.md"}, {"X": "x.html"}, {"Glossary": "glossary.md"}])
    assert '<dfn id="term-tiler"' in page("x.html") and 'href="x.html#term-tiler"' in main(page("index.html"))


def test_page_links_in_html_pages(repo, site):
    """MkDocs rewrites the links between Markdown pages, but leaves an HTML page as it is."""
    repo.write("docs/index.md", "# Home\n\n[x](hw/x.html)\n")
    repo.write("docs/hw/memory banks.md", "# Memory\n")
    links = ("../index.md", "/index.md#home", "memory%20banks.md?a=b#c", "../gone.md", "https://example.com/a.md", "y.html")
    repo.write("docs/hw/x.html", "".join(f'<a class="k" href="{to}">z</a>\n' for to in links))

    def hrefs(**settings):
        return re.findall('href="(.*?)"', site(**settings)("hw/x.html"))

    kept = ["../gone.md", "https://example.com/a.md", "y.html"]
    assert hrefs() == ["../", "../#home", "memory%20banks/?a=b#c", *kept]
    assert hrefs(use_directory_urls=False) == ["../index.html", "../index.html#home", "memory%20banks.html?a=b#c", *kept]


def test_highlight_style(repo, site):
    repo.write("wutt.yaml", "version: 1\nterm-style: highlight\n")
    repo.write("docs/index.md", f"# Home\n\n{DEF} The [tiler](term:tiler) again.\n")
    home = main(site()("index.html"))
    assert '<span data-term="tiler" title=' in home and "<a data-term" not in home


def test_an_unknown_term_fails_a_strict_build(repo, site, caplog):
    repo.write("docs/index.md", "# Home\n\nThe [frobnicator](term:frobnicator).\n")
    assert "The frobnicator." in main(site(strict=False)("index.html"))
    assert "index.md: 'frobnicator' is not a term in the glossary" in caplog.text
    with pytest.raises(Abort):
        site()


def test_a_warning_stays_on_one_line(repo, site, caplog):
    """GitHub would obey a command at the start of a line in the log."""
    repo.write("docs/index.md", 'The <a href="term:x\n::add-mask::y">x</a>.\n')
    site(strict=False)
    assert "'x\\n::add-mask::y' is not a term in the glossary" in caplog.text


def test_glossary_entries_are_text(repo, site, caplog):
    repo.write("docs/glossary/odd.yaml", 'name: "`__x__`"\nsummary: A <load> & "store".\ndeprecated: tiler\n')
    repo.write("docs/glossary/bad.yaml", "name: bad\n")
    repo.write("docs/index.md", f"# Home\n\n{DEF} An [x](term:odd).\n")
    page = site(strict=False)
    entry = re.search(r'<dt id="term-odd">.*?</dd>', main(page("glossary/index.html")), re.S)
    assert entry and entry[0].startswith('<dt id="term-odd"><code>__x__</code> <em>(deprecated)</em></dt>\n'
                                         '<dd>A &lt;load&gt; &amp; "store". Use <a data-term="tiler"')
    assert 'title="A &lt;load&gt; &amp; &quot;store&quot;."' in main(page("index.html"))
    assert "docs/glossary/bad.yaml:1: summary: Field required" in caplog.text
    assert not list(site.out.rglob("*.yaml"))


def test_settings_that_cannot_work(repo, site, caplog):
    def refused(why, **settings):
        caplog.clear()
        with pytest.raises(Abort):
            site(**settings)
        assert why in caplog.text

    repo.write("docs/index.md", "# Home\n")
    repo.write("docs/glossary.md", "# Ours\n")
    refused("glossary.md exists, and wutt would generate a page with that name")
    assert "Ours" not in main(site(options="{glossary_page: terms.md}")("terms/index.html"))
    repo.write("other/index.md", "# Other\n")
    refused("but MkDocs builds", docs_dir=str(repo.root / "other"))
    repo.write("wutt.yaml", "version: 9\n")
    refused("wutt.yaml:1: version: Input should be 1")
    (repo.root / "wutt.yaml").unlink()
    refused("No wutt.yaml found")
    repo.write("conf.yaml", "version: 1\n")
    site(options="{config_file: conf.yaml, glossary_page: terms.md}")
