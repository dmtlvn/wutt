"""A small page or term entry can't use up the computer's memory, can't keep wutt busy for minutes, and can't stop the
check with an error in wutt."""

import json
import subprocess
import sys
import textwrap
import time

import pytest

from wutt import config, glossary, review, time_limit
from wutt.forms import FormSpec, compile_form
from wutt.mkdocs import DFN, LINK, elements
from wutt.parse import containers, parse_page
from wutt.yaml_files import YamlError, parse


def nested_aliases(levels):
    """Each level is ten times the one before."""
    return "\n".join(["a0: &a0 [x, x, x, x, x, x, x, x, x, x]"] + [
        f"a{i}: &a{i} [{', '.join([f'*a{i - 1}'] * 10)}]" for i in range(1, levels)]) + "\n"


def nested_counts(count, levels, inner="a"):
    return "(?:" * levels + inner + f"){{{count}}}" * levels


def error_of(pattern):
    return compile_form("t", FormSpec.model_validate({"regex": pattern}), 0, False, 1, 3.0).error or ""


ALIASES = "aliases such as `*a` repeat too much of it"
COUNTS = "counts such as {9} repeat too much of the pattern"


@pytest.mark.parametrize("text", [nested_aliases(9), "s: &s |\n  " + "y" * 20_000 + "\nl: [" + "*s, " * 5_000 + "]\n",
                                  "a: &a\n  ? " + "y" * 5_000 + "\n  : 1\nl: [" + "*a, " * 1_000 + "]\n"])
def test_aliases_cannot_blow_up_a_file(text):
    with pytest.raises(YamlError, match="repeat too much"):
        parse(text)


@pytest.mark.parametrize("text", [
    nested_aliases(3), "x: [" + "a, " * 50_000 + "]", "x: {" + "a, " * 1 + "b, c}", "x: \"" + "y" * 100_000 + "\"",
    "base: &b {O101: warn}\nrules: {<<: *b}\n" + "".join(f"k{i}: *b\n" for i in range(1_000)),
])
def test_ordinary_files_have_no_such_limit(text):
    parse(text)


def test_a_page_with_such_aliases_is_reported(repo):
    repo.write("docs/a.md", f"---\n{nested_aliases(9)}---\nThe [x](term:nope).\n")
    out = repo.cli("check").output
    assert f"The front matter isn't valid YAML, so wutt can't read this page's settings: {ALIASES}" in out
    assert "R101" in out                                      # and the rest of the page is checked


def test_an_entry_and_settings_with_such_aliases_are_reported(repo):
    repo.write("docs/a.md", "Text.\n")
    repo.write("docs/glossary/x.yaml", "name: x\nsummary: y\n" + nested_aliases(9))
    assert f"G101 invalid-entry: YAML error: {ALIASES}" in repo.cli("check").output
    repo.write("wutt.yaml", "version: 1\n" + nested_aliases(9))
    res = repo.cli("check")
    assert res.exit_code == 2 and res.output == f"wutt: wutt.yaml:1: YAML error: {ALIASES}\n"


@pytest.mark.parametrize("pattern", [
    nested_counts(9, 8, "a?"), nested_counts(99, 5), "a{1000000}", "(?:ab|c){9999,}", "(?:a{40}b){40}", "(a{99}[)]){99}",
    r"(a{99}\)){99}", "(?:a{99}(?#[)){99}", "(?x)(?:a{9 9}){9 #\n9}", "(?x: a{99} ){99}", "(?V1)(?:a{99}[[)]]){99}",
    "(?:a{99}[[:alpha:])]){99}", "(?:a{99})(?i){99}", "a{0000001000000}", "a{" + "9" * 5_000 + "}",
])
def test_nested_counts_are_an_error(pattern):
    assert COUNTS in error_of(pattern)


@pytest.mark.parametrize("pattern", ["(?R)", "(?R)||x", "a(b)(?1)", "(?P<n>a)(?&n)", "(?P<n>a)(?P>n)", "(?x)a( ?R)",
                                     "(?x)[#](\n? #\nR)", "(?#[)(?R)"])
def test_a_pattern_cannot_call_itself(pattern):
    """These four characters took a gigabyte, and then ended the check with an error in wutt."""
    assert "wutt allows no calls such as (?R)" in error_of(pattern)


@pytest.mark.parametrize("pattern", [
    r"\d{4}-\d{2}-\d{2}", "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", r"(?:\d{1,3}\.){3}\d{1,3}",
    "ba{0,100000}", "(?:ab?){1,99999}", r"[A-Z]{2,5}\d{500}", "x" * 3_000, "(?x) DMA [ ] \\d{2} # queue\n", "(?i)[{9}]{2}",
    r"\{99999\}", "[[:upper:]]{2}\\d{4}", r"\(?R\)", "[(?R)]", r"(?P<q>['x])y(?P=q)", "(a)?b(?(1)c|d)",
])
def test_ordinary_counts_are_fine(pattern):
    assert error_of(pattern) == ""


@pytest.mark.parametrize("pattern, why", [("(" * 5_000 + "a" + ")" * 5_000, "nested too deeply"), ("(", "missing )"),
                                          ("(?V0)(?V1)a", "doesn't compile"),
                                          ("a{4294967295}", COUNTS)])
def test_a_pattern_that_cannot_be_compiled_is_reported(repo, pattern, why):
    """The first ended the check with a traceback, and turned the hooks off."""
    repo.write("docs/a.md", "Text.\n")
    repo.write("docs/glossary/x.yaml", f"name: x\nsummary: y\nforms: [{{regex: '{pattern}'}}]\n")
    out = repo.cli("check").output
    assert "G104 unsafe-regex" in out and why in out


@pytest.mark.skipif(sys.platform == "win32", reason="Windows doesn't say how much memory a process has used")
def test_a_small_project_needs_little_memory(repo):
    """The real command, in a process of its own. Without the limits, it takes gigabytes."""
    repo.write("docs/a.md", f"---\n{nested_aliases(7)}---\nText.\n")
    repo.write("docs/glossary/x.yaml", "name: x\nsummary: y\nforms:\n"
               + "".join(f"  - regex: '{p}'\n" for p in (nested_counts(9, 6, "a?"), nested_counts(60, 3), "b{999}")))
    code = """
        import resource, sys
        from wutt.cli import app
        try:
            app(["check"])
        finally:
            used = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print("MB:", used // (2**20 if sys.platform == "darwin" else 2**10), file=sys.stderr)
        """
    res = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=repo.root, capture_output=True,
                         text=True, check=False)
    assert res.stdout.count(COUNTS) == 2 and ALIASES in res.stdout, res.stdout + res.stderr
    assert int(res.stderr.rpartition("MB:")[2]) < 200


# -- time (ADR 0006) ----------------------------------------------------------------------

SLOW = "(?:a|aa)+b"      # it takes twice as long with every other letter, and `text` has 40
TEXT = "a" * 40 + "c"


@pytest.fixture
def quick(monkeypatch):
    """Smaller limits, so that the tests needn't wait for the real ones. Returns the seconds since then."""
    monkeypatch.setattr(glossary, "ALL_PATTERNS", 0.2)
    monkeypatch.setattr(config, "SAME_PATTERNS", 0.2)
    monkeypatch.setattr(containers, "_time_limit", lambda source: 0.2)
    start = time.perf_counter()
    return lambda: time.perf_counter() - start


def entry(name, *patterns, **options):
    return f"name: {name}\nsummary: y\nforms: {json.dumps([{'regex': p, **options} for p in patterns])}\n"


@pytest.mark.parametrize("settings", ["", "matching: {regex-timeout-ms: 3600000}\n"])
def test_all_patterns_together_have_a_time_limit(repo, quick, settings):
    """Each had 50 milliseconds for each paragraph, so this took a minute, and as long as the settings allowed."""
    repo.write("wutt.yaml", f"version: 1\n{settings}")
    repo.write("docs/glossary/slow.yaml", entry("slow thing", *(f"{SLOW}{i}" for i in range(20))))
    repo.write("docs/glossary/tiler.yaml", entry("tile cutter", "tilers?"))
    repo.write("docs/a.md", f"{TEXT}\n\n" * 60 + "The tilers are late.\n")
    found = repo.check()
    assert quick() < 5
    assert len([d for d in found if d.code == "G104"]) == 20
    assert "and in 60 more places, so it was skipped there" in next(d.message for d in found if d.code == "G104")
    assert "O101" in [d.code for d in found if d.line == 121]    # the pattern that isn't slow works to the end


def test_examples_share_that_limit(repo, quick):
    repo.write("docs/a.md", "Text.\n")
    repo.write("docs/glossary/slow.yaml", entry("slow thing", SLOW, examples=[TEXT + "c" * i for i in range(100)]))
    assert repo.codes().count("G105") == 100 and quick() < 5


def test_the_patterns_of_all_entries_share_that_limit(repo, quick):
    """Here, each tries one name of another term."""
    repo.write("docs/a.md", "Text.\n")
    repo.write("docs/glossary/other.yaml", f"name: {TEXT}\nsummary: y\n")
    for i in range(60):
        repo.write(f"docs/glossary/slow{i}.yaml", entry(f"slow thing {i}", f"{SLOW}{i}"))
    assert repo.codes().count("G103") == 60 and quick() < 5


def test_what_ordinary_patterns_take_does_not_count(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(time_limit, "perf_counter", lambda: clock[0])

    def takes(seconds):
        def find(text, timeout):
            clock[0] += min(seconds, timeout)
            if seconds > timeout:
                raise TimeoutError
            return timeout
        return find
    limit = time_limit.TimeLimit(5)
    for _ in range(100_000):                                      # 5 seconds in all, for 50 MB
        limit.run("fast", takes(5e-5), "x" * 500, 0.05)
    assert limit.left == 5
    tries = 0
    with pytest.raises(TimeoutError):
        while tries := tries + 1:
            limit.run("slow", takes(0.049), "x" * 500, 0.05)
    assert 100 <= tries <= 105 and clock[0] < 11
    assert limit.run("fast", takes(5e-5), "x" * 500, 0.05) == time_limit.LAST_CHANCE   # it still runs
    for _ in range(2):
        with pytest.raises(TimeoutError):
            limit.run("late", takes(1), "x", 0.05)
    assert clock[0] < 11                                          # the second time, it isn't even tried


@pytest.mark.parametrize("setting", ["exclude: ['PATTERN']", "include: ['PATTERN']",
                                     "per-file-rules: {'PATTERN': {O101: off}}"])
def test_file_patterns_do_not_stall(repo, quick, monkeypatch, setting):
    """A few `*` and one long name were enough to stall every command and hook for hours."""
    repo.write("wutt.yaml", "version: 1\n" + setting.replace("PATTERN", "*a" * 9 + "*b") + "\n")
    repo.write(f"docs/{'ab' * 60}.md", "Text.\n")
    assert repo.cli("check").exit_code == 0 and quick() < 5
    monkeypatch.setattr(config, "SAME_PATTERNS", 0)               # what happens if one takes too long all the same
    monkeypatch.setattr(time_limit, "LAST_CHANCE", 0)
    res = repo.cli("check")
    assert res.exit_code == 2
    assert res.output.startswith("wutt: wutt.yaml: a pattern for files takes too long on 'abab")


def test_file_patterns_have_a_time_limit_for_all_files(quick):
    """Here, each file takes a tenth of a second."""
    patterns = config.FilePatterns(["*/**/" * 12 + "c"])
    with pytest.raises(config.ConfigError, match="takes too long on 'ab/ab/"):
        for i in range(1_000):
            patterns.match("ab/" * 250 + f"{i}.md")
    assert quick() < 5


def test_ordinary_file_patterns_mean_what_they_did(repo):
    for name in ("a.md", "log/a.md", "log/keep.md", "x/y/z.md", "[a].md", "B.MD"):
        repo.write(f"docs/{name}", "The [x](term:nope).\n")
    repo.write("wutt.yaml", "version: 1\nexclude: ['# a comment', '', 'log/*', '!log/keep.md', '**/y/', '[[]a].md', b.*]\n")
    assert sorted(d.file for d in repo.check() if d.code == "R101") == ["docs/B.MD", "docs/a.md", "docs/log/keep.md"]


def test_a_page_has_a_time_limit(repo, quick):
    """markdown-it needs a minute for 60 KB of this."""
    repo.write("docs/a.md", "> <div>\n<a\n" * 5_000)
    res = repo.cli("check")
    assert quick() < 5 and res.exit_code == 2 and res.output.startswith("wutt: docs/a.md takes too long to read. ")


@pytest.mark.parametrize("read", [
    lambda page: page("<" + "a-" * 20_000), lambda page: page("<div markdown>\n<" + "a-" * 20_000 + "</" * 20_000),
    lambda page: page("<div " + "markdown " * 5_000), lambda page: review.words("`" * 200_000 + "a`"),
    lambda page: review.words("<!--" * 50_000), lambda page: review.words("<pre>" * 50_000),
    lambda page: list(elements("<a " * 50_000 + "</a>", "a", LINK)),
    lambda page: list(elements("<a href='term:x'" * 3_000 + "</a>", "a", LINK)),
    lambda page: list(elements("<dfn data-term='x'>" * 20_000, "dfn", DFN)),
    lambda page: error_of("[^" * 20_000), lambda page: error_of("a" + "(" * 900 + "[a" * 10_000)])
def test_text_without_an_end_is_read_once(tmp_path, read):
    """wutt's own patterns looked for a missing end again from every place. Each of these took from 5 s to minutes."""
    def page(text):
        path = tmp_path / "a.md"
        path.write_text(text, encoding="utf-8")
        return parse_page(path, "a.md")
    start = time.perf_counter()
    read(page)
    assert time.perf_counter() - start < 2


@pytest.mark.parametrize("name", ["a*a_" * 5_000, "0" * 400, "word" * 5_000, "the-" * 5_000 + "x"])
def test_a_name_may_be_very_long(repo, name):
    """400 digits ended every command with a traceback, and the others took minutes."""
    repo.write("docs/a.md", "Text.\n")
    repo.write("docs/glossary/x.yaml", f"name: '{name}'\nsummary: y\n")
    start = time.perf_counter()
    assert repo.cli("check").exit_code == 0 and time.perf_counter() - start < 3


def test_what_the_review_counts_as_text():
    text = """\
        ---
        title: front
        ---
        One [two](three/four) `five` <b title="six">seven</b> ```eight``` nine.

        ```sh ten
        eleven
        ```
        <!-- twelve
        --> <pre class="thirteen">fourteen
        fifteen</pre> sixteen

        ~~~
        seventeen
        ```
        ~~~~
        eighteen <script src="nineteen"
        """
    assert list(review.words(textwrap.dedent(text))) == ["one", "two", "seven", "nine", "sixteen", "eighteen"]
    assert list(review.words("one <code>two <!-- three")) == ["one", "two", "three"]   # nothing says where they end
