from wutt.glossary import GAP
from wutt.parse import parse_page

MD = """\
---
wutt:
  requires: [index.md]
  ignore: [H]
---
# Title about the IO queue

Para with [DMA queue](term:dma_queue) and `code kind` and *em \\* x* &amp; y
second [ref text][r] ![alt](img.png) <https://x.y> and [link](other.md "t") end.
  third <!-- wutt: ignore O101 "bank" -- a comment --> line

<!-- wutt: ignore-start V -->

> quoted [x](def:foo) text
> more

- item [two](fwd:bar)

| A | B |
|---|---|
| cell [a](term:a) | other ``x ` y`` z |

```
[fenced](term:nope)
```

<!-- wutt: ignore-end -->

[r]: term:ref_id
"""

HTML = """\
<!doctype html>
<html><head><title>T</title><meta name="wutt-requires" content="index.md, a/b.md"></head>
<body>
<h2>Memory &amp; queues</h2>
<p>The memory has 4 <a href="fwd:mem_channel">channels</a>. A
<dfn data-term="mem_channel">channel</dfn> is a lane. Set <code>kind</code> and see
<a href="other.html#x">the other page</a>.</p>
<!-- wutt: ignore O101 -->
<ul><li>first <b>bank</b></li><li>second</li></ul>
<pre>[not](term:x)</pre>
</body></html>
"""


def parse(tmp_path, text, name):
    path = tmp_path / name
    path.write_text(text)
    return parse_page(path, name)


def check_offsets(page):
    for block in page.blocks:
        for ch, off in zip(block.text, block.offsets, strict=True):
            if off >= 0 and not ch.isspace() and page.source[off] != "&":
                assert page.source[off] == ch, (block.text, ch)


def test_markdown_blocks_links_and_metadata(tmp_path):
    page = parse(tmp_path, MD, "page.md")
    check_offsets(page)
    assert (page.requires, page.ignore) == (["index.md"], ["H"])
    title, para = page.blocks[0], page.blocks[1]
    assert (title.text, title.heading) == ("Title about the IO queue", 1)
    assert "code kind" in para.text
    code = "".join(c for c, k in zip(para.text, para.code, strict=True) if k)
    assert code == "code kind"
    links = [(link.kind, link.target, para.text[link.start:link.end]) for link in para.links]
    assert links == [("term", "dma_queue", "DMA queue"), ("term", "ref_id", "ref text"), ("href", "other.md", "link")]
    first = para.links[0]
    assert page.source[first.src_start:first.src_end] == "[DMA queue](term:dma_queue)"
    assert page.source[first.text_start:first.text_end] == "DMA queue"
    assert page.source[first.id_start:first.id_end] == "term:dma_queue"
    assert not any("fenced" in b.text for b in page.blocks)


def test_markdown_markers(tmp_path):
    page = parse(tmp_path, MD, "page.md")
    inline, start, end = page.markers
    assert (inline.selectors, inline.phrases, inline.comment, inline.block is page.blocks[1]) == \
        (["O101"], ["bank"], "a comment", True)
    assert (start.directive, start.selectors, start.whole_lines, start.next_lines) == ("ignore-start", ["V"], True, (14, 15))
    assert end.directive == "ignore-end"


def test_html_blocks_links_and_metadata(tmp_path):
    page = parse(tmp_path, HTML, "page.html")
    check_offsets(page)
    assert page.requires == ["index.md", "a/b.md"]
    heading, para, first, second = page.blocks
    assert (heading.text, heading.heading) == ("Memory & queues", 2)
    links = [(link.kind, link.target, para.text[link.start:link.end]) for link in para.links]
    assert links == [("fwd", "mem_channel", "channels"), ("def", "mem_channel", "channel"),
                     ("href", "other.html#x", "the other page")]
    fwd, dfn, _ = para.links
    assert page.source[fwd.src_start:fwd.src_end] == '<a href="fwd:mem_channel">channels</a>'
    assert page.source[fwd.id_start:fwd.id_end] == "fwd:mem_channel"
    assert page.source[dfn.id_start:dfn.id_end] == "mem_channel"
    assert "".join(c for c, k in zip(para.text, para.code, strict=True) if k) == "kind"
    assert (first.text, second.text) == ("first bank", "second")
    (marker,) = page.markers
    assert (marker.selectors, marker.next_lines) == (["O101"], (9, 9))
    assert not any("not" in b.text for b in page.blocks)


def test_views_hide_what_a_form_shouldnt_see(tmp_path):
    page = parse(tmp_path, "See [DMA queue](term:dma_queue) and `kind` here.\n", "v.md")
    b = page.blocks[0]
    assert b.view(False) == f"See {GAP * 9} and {GAP * 4} here."
    assert b.view("only") == f"{GAP * 18}kind{GAP * 6}"
    assert b.view(True, keep_tagged=True) == "See DMA queue and kind here."


def _page(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return parse_page(path, name)


def test_html_edge_cases(tmp_path):
    page = _page(tmp_path, "a.html", """\
<p>Line<br>break, <img src="x.png"> picture &#169; and <a href="term:tiler">an open link
<p>next paragraph<br/>with <hr/> a rule</p>
<pre><code>[x](term:skip) <a href="term:skip">skip</a></code></pre>
<script>var a = "<a href='term:skip'>";</script>
<p>Text <!-- plain comment --> and <!-- wutt: ignore O101 --> marker.</p>
<p>A <dfn>plain definition</dfn> without a term.</p>
""")
    texts = [b.text for b in page.blocks]
    assert texts[0].startswith("Line break,") and "© and an open link" in texts[0]
    assert page.blocks[0].links[0].target == "tiler"                    # closed at the block boundary
    assert texts[1].startswith("next paragraph with")
    assert not any("skip" in t for t in texts)
    assert [m.block is not None for m in page.markers] == [True]
    assert page.blocks[-2].text.replace(GAP, "|") == "Text and | marker."
    assert page.blocks[-1].links == []


def test_markdown_link_edge_cases(tmp_path):
    page = _page(tmp_path, "a.md", """\
See [the tiler](term:tiler "a title (with parens)") and [a file](a\\(b\\).md) and [ref][r].

![an image [nested]](x.png) then ``a `b` c`` then [x](term:tiler).

[r]: term:tiler
""")
    b0, b1 = page.blocks[0], page.blocks[1]
    links = [(link.kind, link.target) for link in b0.links]
    assert links[0] == ("term", "tiler") and links[1][0] == "href" and links[2] == ("term", "tiler")
    first = b0.links[0]
    assert page.source[first.id_start:first.id_end] == "term:tiler"
    assert page.source[first.src_start:first.src_end] == '[the tiler](term:tiler "a title (with parens)")'
    assert "a `b` c" in b1.text and b1.links[-1].target == "tiler"
    assert page.source[b1.links[-1].src_start:b1.links[-1].src_end] == "[x](term:tiler)"


def test_page_that_is_not_utf8_is_a_clean_error(repo):
    (repo.root / "docs").mkdir(exist_ok=True)
    (repo.root / "docs/a.md").write_bytes("Caf\xe9 au lait.\n".encode("latin-1"))
    res = repo.cli("check")
    assert res.exit_code == 2 and "docs/a.md is not valid UTF-8" in res.output


def test_marker_comments(tmp_path):
    page = _page(tmp_path, "a.md", "<!-- wutt: ignore -- why -->\nA.\n\n<!-- wutt: ignore O101 -- a -- b -->\nB.\n")
    blanket, coded = page.markers
    assert (blanket.selectors, blanket.comment, blanket.blanket) == ([], "why", True)
    assert (coded.selectors, coded.comment) == (["O101"], "a -- b")


def test_meta_tag_without_content(tmp_path):
    page = _page(tmp_path, "a.html", '<meta name="wutt-requires">\n<meta name="wutt-ignore">\n<p>Text.</p>\n')
    assert page.requires == [] and page.ignore == []
