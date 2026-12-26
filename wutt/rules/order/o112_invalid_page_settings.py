from .. import Rule, rule


@rule("O112", "invalid-page-settings", "error", since="0.9.0")
class InvalidPageSettings(Rule):
    """wutt can't read a page's settings: the front matter isn't valid YAML, or a key is unknown.

    ## Why
    A page's `requires` places it in the reading order. When wutt can't read it, the page silently
    loses its place, and every term it inherits is reported as undefined, far from the real cause.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md
    ---
    The tiler runs first.
    ```
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      require: [a.md]
    ---
    The tiler runs first.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The tiler runs first.
    ```
    In HTML, the settings are `<meta>` tags named `wutt-requires` and `wutt-ignore`:
    ```html fail
    <meta name="wutt-require" content="a.html">
    <p>The tiler runs first.</p>
    ```
    """

    def check(self, facts):
        for pf in facts.pages.values():
            for problem in pf.page.settings_problems:
                yield self.at_line(pf.rel, problem.line, problem.message, ways=problem.ways, context=problem.message)
