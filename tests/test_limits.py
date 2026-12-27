"""A small page or term entry can't use up the computer's memory, and can't stop the check with an error in wutt."""

import subprocess
import sys
import textwrap

import pytest

from wutt.forms import FormSpec, compile_form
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
