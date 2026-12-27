"""Finds a project's settings, rules, term entries and pages on disk, and reads them into the facts."""

from __future__ import annotations

import os
import posixpath
from collections.abc import Callable, Iterable
from pathlib import Path

from . import files, plugins, registry
from .config import CONFIG_NAME, Config, ConfigError, FilePatterns, find_config, load_config
from .facts import Facts
from .glossary import ENTRY_FILES, load_glossary
from .parse import PAGES, Page, is_page_name, parse_page
from .parse.containers import TooSlow
from .rules import RuleSet

OUTSIDE = "leads out of the project through a symlink"
HIDDEN = ".*/"   # folders such as .github and .claude: rarely docs, but a project may want them


def folders(root: Path, config: Config) -> tuple[Path, Path]:
    """The docs folder and the glossary folder."""
    return (root / config.docs).resolve(), (root / config.glossary_folder).resolve()


class LeadsOut(ConfigError):
    """wutt would have to write to a place outside the project, to which only a symlink leads."""


def leads_out(path: Path, root: Path, config: Config | None = None) -> bool:
    """Whether a path in a project is really somewhere else, because of a symlink on the way.

    Somebody else may have made the symlink, so wutt reads what is there, but never changes or publishes it. The Git
    repository around the project belongs to it, because docs often link to a README there. So does a docs or glossary
    folder elsewhere that `wutt.yaml` names, where everybody can see it.
    """
    named = [Path(os.path.normpath(root / f)) for f in ((config.docs, config.glossary_folder) if config else ())]
    top = _repository(root)
    ours = [(top, top.resolve()), *((f, f.resolve()) for f in named if not f.is_relative_to(top))]
    place, real = Path(os.path.abspath(path)), path.resolve()
    return any(place.is_relative_to(f) for f, _ in ours) and not any(real.is_relative_to(f) for _, f in ours)


def _repository(root: Path) -> Path:
    """The Git repository that a project is in, or else the project. Some people have one for their whole home."""
    home = Path(os.path.expanduser("~"))
    around = (d for d in [root, *root.parents] if d not in (home, *home.parents))
    return next((d for d in around if (d / ".git").exists()), root)


def make_sure_it_stays(path: Path, root: Path, config: Config | None = None) -> None:
    """Stop before wutt writes to a path that leads out of the project."""
    if leads_out(path, root, config):
        rel = Path(os.path.relpath(path, root)).as_posix()
        raise LeadsOut(f"{rel} {OUTSIDE}, so wutt doesn't write there.")


def discover(root: Path, config: Config) -> dict[str, Path]:
    docs, _ = folders(root, config)
    is_page = _page_test(root, config)
    # A symlinked page keeps the place it has in the docs.
    return {p.relative_to(docs).as_posix(): p for p in files.docs_files(docs, PAGES) if is_page(p)}


def docs_behind(path: Path, root: Path, config: Config) -> list[Path]:
    """The pages and term entries that a file is: itself, or symlinks to it.

    The hook asks after every edit, so this looks through the docs only for a file that a symlink there could lead to.
    """
    docs, glossary = folders(root, config)
    is_entry = path.suffix in ENTRY_FILES
    if (is_entry and path.parent == glossary) or (files.in_docs(path, docs) and _page_test(root, config)(path)):
        return [path]
    others = glossary.iterdir() if is_entry else discover(root, config).values() if is_page_name(path.name) else []
    return [p for p in others if p.is_symlink() and p.resolve() == path.resolve()]


def _page_test(root: Path, config: Config) -> Callable[[Path], bool]:
    """A test for files in the docs folder: is this one a page?"""
    docs, glossary = folders(root, config)
    include = FilePatterns(config.include)
    exclude = FilePatterns([HIDDEN, *config.exclude])   # so `!.github/` brings one back

    def is_page(path: Path) -> bool:
        if not is_page_name(path.name) or glossary in path.resolve().parents:
            return False
        doc_rel = path.relative_to(docs).as_posix()
        return include.match(doc_rel) and not exclude.match(doc_rel)
    return is_page


def locate(config_path: Path | None = None, start: Path | None = None) -> tuple[Path, Config, dict[str, int]]:
    """Find and read `wutt.yaml`, and make sure that the folders it names exist."""
    path = config_path or find_config((start or Path.cwd()).resolve())
    if path is None:
        raise ConfigError(f"No {CONFIG_NAME} found in this folder or its parents. Run `wutt init`.")
    path = files.place_of(path)   # a symlink keeps its own, or wutt would work on another project
    root = path.parent
    config, lines = load_config(path)
    for key, folder in (("docs", config.docs), ("glossary", config.glossary)):   # a typo must not pass as clean docs
        if folder is not None and not (root / folder).is_dir():
            raise ConfigError(f"{path.name}:{lines.get(key, 1)}: {key}: there is no folder '{folder}'")
    return path, config, lines


def load_rules(path: Path, config: Config, lines: dict[str, int], skip_unregistered: bool = False) -> RuleSet:
    """The built-in rules and those of the project with this `wutt.yaml`.

    A plugin that the user hasn't registered is an error, or is left out and named in the `missing` of the result.
    """
    where = f"{path.name}:{lines.get('plugins', 1)}: plugins"
    own = [p for p in config.plugins if "/" in p or p.endswith(".py")]
    copies: dict[Path, Path] = {}
    missing = []
    try:
        for name in own:
            plugin = registry.read((path.parent / name).resolve())
            if copy := registry.find(plugin):
                copies[copy] = plugin.path
            elif skip_unregistered:
                missing.append(registry.why_not(plugin, name))
            else:
                raise ConfigError(f"{where}: {registry.why_not(plugin, name)}")
        return plugins.load(copies, [p for p in config.plugins if p not in own], missing)
    except ConfigError:
        raise
    except registry.NotAPlugin as e:
        raise ConfigError(f"{where}: {name} {e}") from None
    except plugins.NoSuchPackage as e:
        raise ConfigError(f"{where}: {e}") from None
    except Exception as e:
        raise ConfigError(f"{where}: {type(e).__name__}: {e}{_left_behind(e, copies.values())}") from None


def _left_behind(error: Exception, originals: Iterable[Path]) -> str:
    """What to do if a plugin imports a file next to it, which isn't in the copy that wutt runs."""
    wanted = (error.name or "").partition(".")[0] if isinstance(error, ModuleNotFoundError) else ""
    for path in originals:
        if wanted and ((path.parent / f"{wanted}.py").is_file() or (path.parent / wanted).is_dir()):
            return (f". wutt runs a copy of {path.name} without the files next to it. To use several files, put them "
                    "in a folder with an `__init__.py`, and list the folder.")
    return ""


def load(config_path: Path | None = None, start: Path | None = None, use: RuleSet | None = None,
         skip_unregistered: bool = False) -> Facts:
    """Read a project. `use` takes the place of the rules that its settings name.

    `skip_unregistered` is for whoever can go on without a plugin and says so. A check has to stop.
    """
    path, config, lines = locate(config_path, start)
    root = path.parent
    rule_set = use or load_rules(path, config, lines, skip_unregistered)
    glossary = load_glossary(folders(root, config)[1], root,
                             config.matching.common_word_zipf, config.matching.regex_timeout_ms / 1000)
    pages = {d: _parse(p, posixpath.normpath(posixpath.join(config.docs, d)))
             for d, p in discover(root, config).items()}
    return Facts(root, config, path, lines, glossary, pages, rule_set)


def _parse(path: Path, rel: str) -> Page:
    """Read and parse a page. This happens on every run, without a cache (ADR 0037)."""
    try:
        return parse_page(path, rel)
    except UnicodeDecodeError as e:
        raise ConfigError(f"{rel} is not valid UTF-8: {e.reason} at byte {e.start}.") from None
    except TooSlow:
        raise ConfigError(f"{rel} takes too long to read. Its Markdown mixes or nests blocks in an unusual way: "
                          f"simplify it, or leave the page out with `exclude` in {CONFIG_NAME}.") from None
