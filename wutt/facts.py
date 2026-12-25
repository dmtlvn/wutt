"""The shared facts that rules query (ADR 0008), computed once per run.

The engine computes facts permissively and records where each comes from: every mention gets all
the justifications a reader might have for knowing its term. Rules make the judgements.
"""

from __future__ import annotations

import posixpath
import re
import urllib.parse
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pathspec

from . import files
from .config import CONFIG_NAME, Config, ConfigError, find_config, load_config
from .diagnostics import plural
from .glossary import ENTRY_FILES, CForm, Glossary, Term, load_glossary
from .graph import Graph
from .parse import HTML, MARKDOWN, TAGGED, Block, Link, Page, line_starts, parse_page, position


@dataclass
class Justification:
    kind: str                 # "defined", "linked", "inherited" or "announced"
    source: "Mention"         # the definition, link or forward mention that gives the reason
    page: str | None = None   # inherited: the ancestor page
    depth: int = 0            # linked: extra hops beyond the link's target; 0 for a term link
    distance: int = 0         # inherited: `requires` steps to the ancestor
    scope: str = ""           # announced: "block", "section" or "page"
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
    kind: str                 # "block", "section", "page", "descendant", "elsewhere" or "none"
    site: "Mention | None" = None
    distance: int = 0


@dataclass(eq=False)
class Mention:
    term: str
    kind: str                 # "def", "term", "fwd", "link" (a page link that names the term) or "plain"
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
    form: CForm
    plural: bool

    @property
    def surface(self) -> str:
        return self.block.text[self.start:self.end]


@dataclass(eq=False)
class PageFacts:
    page: Page
    doc_rel: str              # relative to the docs folder: the name used in `requires` and the spine
    sections: list[int] = field(default_factory=list)
    mentions: list[Mention] = field(default_factory=list)
    page_links: list[tuple[int, Link, str]] = field(default_factory=list)   # (block index, link, target)
    broken: list[tuple[int, Link]] = field(default_factory=list)
    unknown: list[tuple[int, Link]] = field(default_factory=list)
    rejects: list[RejectHit] = field(default_factory=list)

    @property
    def rel(self) -> str:
        return self.page.rel

    def block_mentions(self, block_index: int) -> list[Mention]:
        return [m for m in self.mentions if m.block_index == block_index]


@dataclass
class SpineIssue:
    rel: str                  # the file that declares the edge
    line: int
    page: str
    required: str


def _norm(path: str) -> str:
    """A page path from `requires` or `spine`, relative to the docs folder."""
    return posixpath.normpath(path.strip("/"))


class Facts:
    def __init__(self, root: Path, config: Config, config_path: Path | None, config_lines: dict[str, int],
                 glossary: Glossary, pages: dict[str, Page]):
        self.root = root
        self.config = config
        self.config_path = config_path
        self.config_lines = config_lines
        self.glossary = glossary
        self.terms: dict[str, Term] = glossary.terms
        self.pages: dict[str, PageFacts] = {d: PageFacts(p, d) for d, p in sorted(pages.items())}
        self.link_graph = Graph()
        self.spine = Graph()
        self.spine_issues: list[SpineIssue] = []
        self.concept_graph = Graph()
        self.definitions: dict[str, list[Mention]] = defaultdict(list)
        self.marker_usage: dict[int, int] = {}   # id(marker) -> diagnostics it silenced; set by the engine
        self.inert_markers: set[int] = set()   # ids of markers whose rules are all off; set by the engine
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
            self._walk(pf)
        self._resolve_forwards()
        self._build_concept_graph()

    def _target(self, pf: PageFacts, href: str, built: bool = False) -> tuple[str | None, bool]:
        """The docs page an href points to, and whether it looks like a link to a docs page at all.

        With `built`, the link may name the page as it is on the finished site: `a.html` for `a.md`.
        """
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith("//"):
            return None, False
        path = urllib.parse.unquote(href.split("#", 1)[0].split("?", 1)[0])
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
        return None, posixpath.splitext(cand)[1].lower() in (*MARKDOWN, *HTML)

    def _on_disk(self, pf: PageFacts, href: str) -> bool:
        """Whether an href names a file that isn't a page here: one outside the docs folder, or an excluded one."""
        path = urllib.parse.unquote(href.split("#", 1)[0].split("?", 1)[0])
        docs = self.root / self.config.docs
        return ((docs / path.lstrip("/")) if path.startswith("/") else (docs / pf.doc_rel).parent / path).is_file()

    def _links(self, pf: PageFacts) -> None:
        for bi, block in enumerate(pf.page.blocks):
            for link in block.links:
                if link.kind in TAGGED:
                    if link.target not in self.terms:
                        pf.unknown.append((bi, link))
                    continue
                # Site generators convert the links in Markdown, but not those in the HTML around it.
                target, internal = self._target(pf, link.target, built=block.html and pf.page.format == "md")
                if target is not None:
                    pf.page_links.append((bi, link, target))
                    if target != pf.doc_rel:
                        self.link_graph.add_edge(pf.doc_rel, target)
                elif internal and not self._on_disk(pf, link.target):
                    pf.broken.append((bi, link))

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

    def _build_spine(self) -> None:
        edges: list[tuple[str, str, str, int]] = []   # (required, page, declaring file, line)
        for pf in self.pages.values():
            for req in pf.page.requires:
                edges.append((_norm(req), pf.doc_rel, pf.rel, pf.page.requires_line))
        cfg_rel = self.config_path.name if self.config_path else CONFIG_NAME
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
        """Page links whose text names a term introduce it (ADR 0008)."""
        added: list[Mention] = []
        for bi, link, target in pf.page_links:
            block = pf.page.blocks[bi]
            for h in self.glossary.forms.find(block.views(), detected_only=False, lo=link.start, hi=link.end):
                d = self.depth(target, h.form.term)
                if d is not None:
                    added.append(Mention(h.form.term, "link", pf, block, bi, h.start, h.end, link, depth=d,
                                         section=pf.sections[bi]))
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
        dist = self.spine.distances(doc_rel, reverse=True)
        dist.pop(doc_rel, None)
        return dist

    def descendants(self, doc_rel: str) -> dict[str, int]:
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

    def _scope(self, source: Mention, m: Mention) -> str:
        if source.block_index == m.block_index:
            return "block"
        return "section" if source.section == m.section else "page"

    def _walk(self, pf: PageFacts, stop_line: int | None = None) -> list[tuple[Mention, str]]:
        """The knowledge walk (ADR 0008): give every mention on the page its justifications."""
        inherited = self.inherited(pf.doc_rel)
        linkish = self.config.term_style == "link"
        seen: list[tuple[Mention, str]] = []
        by_block: dict[int, list[Mention]] = defaultdict(list)
        for m in pf.mentions:
            by_block[m.block_index].append(m)
        for bi in sorted(by_block):
            ms = by_block[bi]
            if stop_line is not None and pf.page.blocks[bi].line >= stop_line:
                break
            defs = [m for m in ms if m.kind == "def"]
            for m in ms:
                js = []
                for src, kind in seen:
                    if src.term != m.term:
                        continue
                    if kind == "announced":
                        js.append(Justification("announced", src, scope=self._scope(src, m)))
                    elif kind == "linked":
                        js.append(Justification("linked", src, depth=src.depth))
                    else:
                        js.append(Justification("defined", src))
                js += inherited.get(m.term, [])
                if m.kind != "def":
                    js += [Justification("defined", d, group=True) for d in defs
                           if d.term == m.term and d.start > m.start]
                    js += [Justification("defined", d) for d in defs if d.term == m.term and d.start < m.start]
                if stop_line is None:
                    m.justifications = js
                if (m.kind == "term" and linkish) or m.kind == "link":
                    seen.append((m, "linked"))
                elif m.kind == "fwd":
                    seen.append((m, "announced"))
            seen += [(d, "defined") for d in defs]
        return seen

    def known_at(self, pf: PageFacts, line: int) -> dict[str, list[str]]:
        """What the reader knows just before `line`, for `wutt scope`."""
        out: dict[str, list[str]] = defaultdict(list)
        for term_id, js in self.inherited(pf.doc_rel).items():
            out[term_id] += [j.describe() for j in js]
        for src, kind in self._walk(pf, stop_line=line):
            j = Justification(kind, src, depth=src.depth, scope="page")
            out[src.term].append(j.describe())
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
                    kind = "block" if d.block_index == m.block_index else (
                        "section" if d.section == m.section else "page")
                    m.resolution = Resolution(kind, d)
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


# -- loading ---------------------------------------------------------------------


HIDDEN = ".*/"   # folders such as .github and .claude: rarely docs, but a project may want them


def folders(root: Path, config: Config) -> tuple[Path, Path]:
    """The docs folder and the glossary folder."""
    return (root / config.docs).resolve(), (root / (config.glossary or f"{config.docs}/glossary")).resolve()


def discover(root: Path, config: Config) -> dict[str, Path]:
    docs, _ = folders(root, config)
    is_page = _page_test(root, config)
    # A symlinked page keeps the place it has in the docs.
    return {p.relative_to(docs).as_posix(): p for p in files.docs_files(docs, (*MARKDOWN, *HTML)) if is_page(p)}


def concerns_docs(path: Path, root: Path, config: Config) -> bool:
    """Whether a file is a page or a term entry. The hook asks after every edit, so this reads no other file."""
    docs, glossary = folders(root, config)
    if path.parent == glossary:
        return path.suffix in ENTRY_FILES
    return files.in_docs(path, docs) and _page_test(root, config)(path)


def _page_test(root: Path, config: Config) -> Callable[[Path], bool]:
    """A test for files in the docs folder: is this one a page?"""
    docs, glossary = folders(root, config)
    include = pathspec.GitIgnoreSpec.from_lines(config.include)
    exclude = pathspec.GitIgnoreSpec.from_lines([HIDDEN, *config.exclude])   # so `!.github/` brings one back

    def is_page(path: Path) -> bool:
        if path.suffix.lower() not in (*MARKDOWN, *HTML) or glossary in path.resolve().parents:
            return False
        doc_rel = path.relative_to(docs).as_posix()
        return include.match_file(doc_rel) and not exclude.match_file(doc_rel)
    return is_page


def locate(config_path: Path | None = None, start: Path | None = None) -> tuple[Path, Config, dict[str, int]]:
    """Find and read `wutt.yaml`, and make sure that the folders it names exist."""
    path = config_path or find_config((start or Path.cwd()).resolve())
    if path is None:
        raise ConfigError(f"No {CONFIG_NAME} found in this folder or its parents. Run `wutt init`.")
    path = path.resolve()
    root = path.parent
    config, lines = load_config(path)
    for key, folder in (("docs", config.docs), ("glossary", config.glossary)):   # a typo must not pass as clean docs
        if folder is not None and not (root / folder).is_dir():
            raise ConfigError(f"{path.name}:{lines.get(key, 1)}: {key}: there is no folder '{folder}'")
    return path, config, lines


def load_rules(root: Path, config: Config) -> None:
    """The built-in rules and those of the project."""
    from . import rules
    rules.load_builtin()
    if config.plugins:
        try:
            rules.load_plugins([(root / p).resolve() for p in config.plugins])
        except Exception as e:
            raise ConfigError(f"plugins: {type(e).__name__}: {e}") from None


def load(config_path: Path | None = None, start: Path | None = None) -> Facts:
    path, config, lines = locate(config_path, start)
    root = path.parent
    load_rules(root, config)
    glossary = load_glossary(folders(root, config)[1], root,
                             config.matching.common_word_zipf, config.matching.regex_timeout_ms / 1000)
    pages = {d: _parse(p, _norm(posixpath.join(config.docs, d))) for d, p in discover(root, config).items()}
    return Facts(root, config, path, lines, glossary, pages)


def _parse(path: Path, rel: str) -> Page:
    try:
        return parse_page(path, rel)
    except UnicodeDecodeError as e:
        raise ConfigError(f"{rel} is not valid UTF-8: {e.reason} at byte {e.start}.") from None
