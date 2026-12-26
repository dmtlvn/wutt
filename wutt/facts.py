"""The shared facts that rules query (ADR 0008), computed once per run.

The engine computes facts permissively and records where each comes from: every mention gets all
the justifications a reader might have for knowing its term. Rules make the judgements.
"""

from __future__ import annotations

import html
import posixpath
import re
import urllib.parse
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import groupby
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from . import files
from .config import CONFIG_NAME, Config
from .diagnostics import plural
from .forms import CompiledForm
from .glossary import Glossary, Term
from .graph import Graph
from .markup import term_link
from .parse import TAGGED, Block, Link, Page, TermLinkKind, is_page_name, line_starts, position

if TYPE_CHECKING:
    from .rules import RuleSet

MentionKind = Literal["def", "term", "fwd", "link", "plain"]   # link: a page link that names the term
Reason = Literal["defined", "linked", "inherited", "announced"]
Reach = Literal["block", "section", "page"]
Outcome = Literal["block", "section", "page", "descendant", "elsewhere", "none"]


@dataclass
class Justification:
    kind: Reason
    source: "Mention"         # the definition, link or forward mention that gives the reason
    page: str | None = None   # inherited: the ancestor page
    depth: int = 0            # linked: extra hops beyond the link's target; 0 for a term link
    distance: int = 0         # inherited: `requires` steps to the ancestor
    scope: Reach | Literal[""] = ""   # announced: what the two mentions share
    group: bool = False       # defined: the definition comes later in the same block

    def describe(self) -> str:
        if self.kind == "inherited":
            return f"inherited from {self.page}" + (f" ({self.distance} steps away)" if self.distance > 1 else "")
        if self.kind == "linked":
            how = "term link" if self.source.kind == "term" else "page link"
            hops = f", {plural(self.depth, 'hop')} from the definition" if self.depth else ""
            return f"{how} at line {self.source.pos[0]}{hops}"
        if self.kind == "announced":
            return f"forward mention at line {self.source.pos[0]} (same {self.scope})"
        return f"defined at line {self.source.pos[0]}"


@dataclass
class Resolution:
    kind: Outcome             # where the definition is, seen from the forward mention
    site: "Mention | None" = None
    distance: int = 0


@dataclass(eq=False)
class Mention:
    term: str
    kind: MentionKind
    page: "PageFacts"
    block: Block
    block_index: int
    start: int                # span in block.text
    end: int
    link: Link | None = None
    depth: int = 0            # for "link": hops from the link's target to the definition
    section: int = 0
    justifications: list[Justification] = field(default_factory=list)
    resolution: Resolution = field(default_factory=lambda: Resolution("none"))   # forward mentions only

    @property
    def surface(self) -> str:
        return self.block.text[self.start:self.end]

    @property
    def offset(self) -> int:
        for o in self.block.offsets[self.start:self.end]:
            if o >= 0:
                return o
        return self.link.src_start if self.link else -1

    @property
    def pos(self) -> tuple[int, int]:
        return self.page.page.position(self.offset)

    @property
    def where(self) -> str:
        return f"{self.page.rel}:{self.pos[0]}"

    @property
    def highlighted(self) -> bool:
        return self.kind != "plain"

    def as_link(self, kind: TermLinkKind = "term", text: str | None = None) -> str:
        """How to write this mention, or another text in its place, as a term link: advice for the page's author."""
        text = self.surface if text is None else text
        return term_link(html.escape(text, quote=False) if self.block.html else text, kind, self.term, self.block.html)

    @property
    def in_heading(self) -> bool:
        return self.block.heading > 0

    @property
    def in_other_link(self) -> bool:
        return any(self.block.in_link[self.start:self.end])

    @property
    def known(self) -> bool:
        return bool(self.justifications)


@dataclass
class RejectHit:
    page: "PageFacts"
    block: Block
    block_index: int
    start: int
    end: int
    form: CompiledForm
    plural: bool

    @property
    def surface(self) -> str:
        return self.block.text[self.start:self.end]


@dataclass
class LinkSite:
    """A link at its place on a page."""
    block: Block
    block_index: int
    link: Link
    target: str = ""          # for a page link: the page it leads to


@dataclass(eq=False)
class PageFacts:
    page: Page
    doc_rel: str              # relative to the docs folder: the name used in `requires` and the spine
    sections: list[int] = field(default_factory=list)
    mentions: list[Mention] = field(default_factory=list)
    page_links: list[LinkSite] = field(default_factory=list)
    broken_links: list[LinkSite] = field(default_factory=list)    # to pages that don't exist
    unknown_terms: list[LinkSite] = field(default_factory=list)   # term links with an ID that isn't in the glossary
    rejects: list[RejectHit] = field(default_factory=list)

    @property
    def rel(self) -> str:
        return self.page.rel

    @property
    def requires_setting(self) -> str:
        """Where the author of this page writes which pages it requires."""
        return "`requires` in this page's front matter" if self.page.format == "md" else (
            "this page's `wutt-requires` meta tag")

    def block_mentions(self, block_index: int) -> list[Mention]:
        return [m for m in self.mentions if m.block_index == block_index]


@dataclass
class SpineIssue:
    rel: str                  # the file that declares the edge
    line: int
    page: str
    required: str


def _path_in(href: str) -> str:
    """The path of a link, without a query or an anchor."""
    return urllib.parse.unquote(href.split("#", 1)[0].split("?", 1)[0])


def _norm(path: str) -> str:
    """A page path from `requires` or `spine`, relative to the docs folder."""
    return posixpath.normpath(path.strip("/"))


class Facts:
    """What the docs say. docs/writing-rules.md lists the parts that rules, also those of other projects, rely on."""

    def __init__(self, root: Path, config: Config, config_path: Path | None, config_lines: dict[str, int],
                 glossary: Glossary, pages: dict[str, Page], rules: RuleSet):
        self.root = root
        self.docs = (root / config.docs).resolve()
        self.config = config
        self.config_path = config_path
        self.config_lines = config_lines
        self.glossary = glossary
        self.rules = rules
        self.terms: dict[str, Term] = glossary.terms
        self.pages: dict[str, PageFacts] = {d: PageFacts(p, d) for d, p in sorted(pages.items())}
        self.doc_rels = {pf.rel: doc_rel for doc_rel, pf in self.pages.items()}   # by the path from the project
        self.link_graph = Graph()
        self.spine = Graph()
        self.spine_issues: list[SpineIssue] = []
        self.concept_graph = Graph()
        self.definitions: dict[str, list[Mention]] = defaultdict(list)
        self._reach: dict[str, dict[str, int]] = {}
        self._line_starts = {p.rel: p.line_starts for p in pages.values()}
        self._build()

    # -- building ---------------------------------------------------------------

    def _build(self) -> None:
        self.link_graph.add_nodes_from(self.pages)
        self.spine.add_nodes_from(self.pages)
        level = self.config.section_level
        for pf in self.pages.values():
            s, pf.sections = 0, []
            for b in pf.page.blocks:
                if b.heading and b.heading <= level:
                    s += 1
                pf.sections.append(s)
            self._links(pf)
            self._tagged_and_plain(pf)
        for pf in self.pages.values():
            for m in pf.mentions:
                if m.kind == "def":
                    self.definitions[m.term].append(m)
        self._build_spine()
        for pf in self.pages.values():
            self._link_mentions(pf)
        for pf in self.pages.values():
            self._justify(pf)
        self._resolve_forwards()
        self._build_concept_graph()

    def _target(self, pf: PageFacts, href: str, built: bool = False) -> tuple[str | None, bool]:
        """The docs page an href points to, and whether it looks like a link to a docs page at all.

        With `built`, the link may name the page as it is on the finished site: `a.html` for `a.md`.
        """
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith("//"):
            return None, False
        path = _path_in(href)
        if not path:
            return None, False
        cand = path.lstrip("/") if path.startswith("/") else posixpath.normpath(
            posixpath.join(posixpath.dirname(pf.doc_rel), path))
        options = [cand]
        if path.endswith("/"):
            options = [posixpath.join(cand, "index.md"), posixpath.join(cand, "index.html")]
        elif not posixpath.splitext(cand)[1]:
            options += [cand + ".md", cand + ".html", posixpath.join(cand, "index.md")]
        elif built and cand.endswith(".html"):
            options.append(cand.removesuffix(".html") + ".md")
        for o in options:
            if o in self.pages:
                return o, True
        return None, is_page_name(cand)

    def _on_disk(self, pf: PageFacts, href: str) -> bool:
        """Whether an href names a file that isn't a page here: one outside the docs folder, or an excluded one."""
        path = _path_in(href)
        folder = self.docs if path.startswith("/") else (self.docs / pf.doc_rel).parent
        return (folder / path.lstrip("/")).is_file()

    def _links(self, pf: PageFacts) -> None:
        for bi, block in enumerate(pf.page.blocks):
            for link in block.links:
                if link.kind in TAGGED:
                    if link.target not in self.terms:
                        pf.unknown_terms.append(LinkSite(block, bi, link))
                    continue
                # Site generators convert the links in Markdown, but not those in the HTML around it.
                target, internal = self._target(pf, link.target, built=block.html and pf.page.format == "md")
                if target is not None:
                    pf.page_links.append(LinkSite(block, bi, link, target))
                    if target != pf.doc_rel:
                        self.link_graph.add_edge(pf.doc_rel, target)
                elif internal and not self._on_disk(pf, link.target):
                    pf.broken_links.append(LinkSite(block, bi, link))

    def _tagged_and_plain(self, pf: PageFacts) -> None:
        forms, rejects = self.glossary.forms, self.glossary.rejects
        for bi, block in enumerate(pf.page.blocks):
            for link in block.links:
                if link.kind in TAGGED and link.target in self.terms:
                    pf.mentions.append(Mention(link.target, link.kind, pf, block, bi, link.start, link.end, link,
                                               section=pf.sections[bi]))
            where = f"{pf.rel}:{block.line}"
            for h in forms.find(block.views(), detected_only=True, where=where):
                pf.mentions.append(Mention(h.form.term, "plain", pf, block, bi, h.start, h.end,
                                           section=pf.sections[bi]))
            for h in rejects.find(block.views(keep_tagged=True), detected_only=True, where=where):
                pf.rejects.append(RejectHit(pf, block, bi, h.start, h.end, h.form, h.plural))

    @property
    def _config_rel(self) -> str:
        return self.config_path.name if self.config_path else CONFIG_NAME

    def files_read(self) -> list[str]:
        """The settings, the pages and the term entries, also those that wutt can't read. Paths as in a report."""
        entries = [*(t.rel for t in self.terms.values()), *(p.rel for p in self.glossary.problems)]
        return [self._config_rel, *(pf.rel for pf in self.pages.values()), *entries]

    def _build_spine(self) -> None:
        edges: list[tuple[str, str, str, int]] = []   # (required, page, declaring file, line)
        for pf in self.pages.values():
            for req in pf.page.requires:
                edges.append((_norm(req), pf.doc_rel, pf.rel, pf.page.requires_line))
        cfg_rel = self._config_rel
        for page, reqs in self.config.spine.items():
            line = self.config_lines.get(f"spine.{page}", 1)
            if _norm(page) not in self.pages:
                self.spine_issues.append(SpineIssue(cfg_rel, line, page, page))
                continue
            for req in reqs:
                edges.append((_norm(req), _norm(page), cfg_rel, line))
        for req, page, rel, line in edges:
            if req not in self.pages:
                self.spine_issues.append(SpineIssue(rel, line, page, req))
            else:
                self.spine.add_edge(req, page)

    def reach(self, target: str) -> dict[str, int]:
        if target not in self._reach:
            self._reach[target] = self.link_graph.distances(target) or {target: 0}
        return self._reach[target]

    def depth(self, target: str, term_id: str) -> int | None:
        """Extra hops from `target` to the page that defines the term, or None if it isn't reachable."""
        dist = self.reach(target)
        hops = [dist[d.page.doc_rel] for d in self.definitions.get(term_id, []) if d.page.doc_rel in dist]
        return min(hops) if hops else None

    def _link_mentions(self, pf: PageFacts) -> None:
        """Page links whose text names a term introduce it (ADR 0032)."""
        added: list[Mention] = []
        for site in pf.page_links:
            for h in self.glossary.forms.find(site.block.views(), detected_only=False,
                                              lo=site.link.start, hi=site.link.end):
                depth = self.depth(site.target, h.form.term)
                if depth is not None:
                    added.append(Mention(h.form.term, "link", pf, site.block, site.block_index, h.start, h.end,
                                         site.link, depth=depth, section=pf.sections[site.block_index]))
        if added:
            spans = {(m.block_index, m.start, m.end) for m in added}

            def overlaps(m: Mention) -> bool:
                return m.kind == "plain" and any(b == m.block_index and s < m.end and m.start < e for b, s, e in spans)
            pf.mentions = [m for m in pf.mentions if not overlaps(m)] + added
        pf.mentions.sort(key=lambda m: (m.block_index, m.start))

    def unlooked_for(self) -> dict[str, list[str]]:
        """The terms that wutt doesn't look for in plain text, each with the page of every use it passes over."""
        out: dict[str, list[str]] = {t.id: [] for t in self.terms.values() if not t.detected}
        if out:
            for pf in self.pages.values():
                for block in pf.page.blocks:
                    for h in self.glossary.forms.find(block.views(), detected_only=False, where=pf.rel):
                        if h.form.term in out:
                            out[h.form.term].append(pf.rel)
        return out

    def ancestors(self, doc_rel: str) -> dict[str, int]:
        """The pages that a page requires, also through others, each with its distance."""
        dist = self.spine.distances(doc_rel, reverse=True)
        dist.pop(doc_rel, None)
        return dist

    def descendants(self, doc_rel: str) -> dict[str, int]:
        """The pages that require a page, also through others, each with its distance."""
        dist = self.spine.distances(doc_rel)
        dist.pop(doc_rel, None)
        return dist

    def inherited(self, doc_rel: str) -> dict[str, list[Justification]]:
        out: dict[str, list[Justification]] = defaultdict(list)
        for anc, dist in self.ancestors(doc_rel).items():
            for m in self.pages[anc].mentions:
                if m.kind == "def":
                    out[m.term].append(Justification("inherited", m, page=anc, distance=dist))
        return out

    def _scope(self, source: Mention, m: Mention) -> Reach:
        if source.block_index == m.block_index:
            return "block"
        return "section" if source.section == m.section else "page"

    def _justify(self, pf: PageFacts) -> None:
        """The knowledge walk (ADR 0008): give every mention on the page its justifications."""
        inherited = self.inherited(pf.doc_rel)
        introduced: dict[str, list[tuple[Reason, Mention]]] = defaultdict(list)   # so far, by term
        for _, block_mentions in groupby(pf.mentions, key=lambda m: m.block_index):
            mentions = list(block_mentions)
            definitions = [m for m in mentions if m.kind == "def"]
            for m in mentions:
                m.justifications = [self._justification(reason, source, self._scope(source, m))
                                    for reason, source in introduced[m.term]]
                m.justifications += inherited.get(m.term, [])
                if m.kind == "def":
                    continue
                # All definitions in a paragraph count as made together, also for what comes before them.
                here = [d for d in definitions if d.term == m.term]
                m.justifications += [Justification("defined", d, group=True) for d in here if d.start > m.start]
                m.justifications += [Justification("defined", d) for d in here if d.start < m.start]
                if reason := self._introduces(m):
                    introduced[m.term].append((reason, m))
            for d in definitions:
                introduced[d.term].append(("defined", d))

    def _introduces(self, m: Mention) -> Reason | None:
        """How a mention lets the reader know its term from there on, if it does."""
        if m.kind == "link" or (m.kind == "term" and self.config.term_style == "link"):
            return "linked"
        if m.kind == "fwd":
            return "announced"
        return "defined" if m.kind == "def" else None

    @staticmethod
    def _justification(reason: Reason, source: Mention, scope: Reach) -> Justification:
        return Justification(reason, source, depth=source.depth, scope=scope if reason == "announced" else "")

    def known_at(self, pf: PageFacts, line: int | None = None) -> dict[str, list[str]]:
        """What the reader knows just before `line`, or at the end of the page, for `wutt scope`."""
        out: dict[str, list[str]] = defaultdict(list)
        for term_id, js in self.inherited(pf.doc_rel).items():
            out[term_id] += [j.describe() for j in js]
        for m in sorted(pf.mentions, key=lambda m: (m.block_index, m.kind == "def")):
            if line is not None and m.block.line >= line:
                break
            if reason := self._introduces(m):
                out[m.term].append(self._justification(reason, m, "page").describe())
        return out

    def _resolve_forwards(self) -> None:
        for pf in self.pages.values():
            descendants = None
            for m in pf.mentions:
                if m.kind != "fwd":
                    continue
                sites = self.definitions.get(m.term, [])
                later = [d for d in sites if d.page is pf and (d.block_index, d.start) > (m.block_index, m.start)]
                if later:
                    d = later[0]
                    m.resolution = Resolution(self._scope(d, m), d)
                    continue
                if descendants is None:
                    descendants = self.descendants(pf.doc_rel)
                down = [(descendants[d.page.doc_rel], d) for d in sites if d.page.doc_rel in descendants]
                if down:
                    dist, d = min(down, key=lambda x: x[0])
                    m.resolution = Resolution("descendant", d, dist)
                elif sites:
                    m.resolution = Resolution("elsewhere", sites[0])
                else:
                    m.resolution = Resolution("none")

    def _build_concept_graph(self) -> None:
        self.concept_graph.add_nodes_from(self.terms)
        for term_id, sites in self.definitions.items():
            d = sites[0]
            group = {m.term for m in d.page.block_mentions(d.block_index) if m.kind == "def"}
            for m in d.page.block_mentions(d.block_index):
                if m.kind != "fwd" and m.term not in group:
                    self.concept_graph.add_edge(m.term, term_id)

    # -- queries ----------------------------------------------------------------

    def all_mentions(self):
        for pf in self.pages.values():
            yield from pf.mentions

    def forward_mentions(self):
        return (m for m in self.all_mentions() if m.kind == "fwd")

    def position(self, rel: str, offset: int) -> tuple[int, int]:
        """The line and column of a place in a page or another file of the project."""
        if rel not in self._line_starts:
            self._line_starts[rel] = line_starts(files.read(self.root / rel))
        return position(self._line_starts[rel], offset)
