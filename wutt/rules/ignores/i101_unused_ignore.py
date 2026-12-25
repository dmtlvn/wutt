from ...diagnostics import Edit
from .. import Rule, rule


@rule("I101", "unused-ignore", "warn", fix="safe", since="0.9.0")
class UnusedIgnore(Rule):
    """An ignore marker silences nothing.

    ## Why
    Stale markers hide future problems and make reviewers question text that is fine. The fix
    removes the marker.

    ## Examples
    ```files fail
    --- wutt.yaml ---
    version: 1
    rules:
      O101: warn
    --- docs/index.md ---
    <!-- wutt: ignore O101 -->
    The [tiler](term:tiler) splits tensors.
    ```
    ```files pass
    --- wutt.yaml ---
    version: 1
    rules:
      O101: warn
    --- docs/index.md ---
    <!-- wutt: ignore O101 -->
    The tiler splits tensors.
    ```
    A marker whose rules are all off on its page can't have been needed, so it isn't judged. Turning
    a rule off doesn't make `--fix` delete its markers:
    ```markdown pass
    <!-- wutt: ignore O101 -->
    The [tiler](term:tiler) splits tensors.
    ```
    A marker that names something that isn't a rule is left to I103:
    ```markdown pass
    <!-- wutt: ignore V10 -->
    The [tiler](term:tiler) splits tensors.
    ```
    """

    post = True

    def check(self, facts):
        for pf in facts.pages.values():
            page = pf.page
            for m in page.markers:
                if m.directive == "ignore-end" or facts.marker_usage.get(id(m)) or id(m) in facts.inert_markers:
                    continue
                if any(not facts.rules.resolve(s) for s in m.selectors):
                    continue   # I103 reports it, and the way out is the right name, not to remove the marker
                if m.whole_lines:
                    start = page.line_starts[m.line - 1]
                    end = page.line_starts[m.end_line] if m.end_line < len(page.line_starts) else len(page.source)
                else:
                    start, end = m.src_start, m.src_end
                what = " ".join([*m.selectors, *(f'"{p}"' for p in m.phrases)]) or "everything"
                yield self.at_line(pf.rel, m.line, f"This marker ignores {what}, but nothing here needed it.",
                                   edits=[Edit(start, end, "")], ways=["remove the marker"],
                                   context=page.source[m.src_start:m.src_end])
