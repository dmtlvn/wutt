from .. import Rule, rule


@rule("I102", "blanket-ignore", "off", since="0.9.0")
class BlanketIgnore(Rule):
    """An ignore marker names no rules and no phrases.

    ## Why
    A marker that ignores everything also hides problems nobody meant to ignore. Naming the rules,
    or the phrase, keeps it narrow and tells a reviewer what it is for.

    ## Examples
    ```markdown fail
    <!-- wutt: ignore -->
    Loads go through the IO queue.
    ```
    ```markdown pass
    <!-- wutt: ignore V101 -->
    Loads go through the IO queue.
    ```
    """

    post = True  # a blanket range starts on its own line, so it would silence the report about itself

    def check(self, facts):
        for pf in facts.pages.values():
            for m in pf.page.markers:
                if m.directive != "ignore-end" and m.blanket:
                    yield self.at_line(pf.rel, m.line, "This marker ignores every rule.",
                                       ways=['name the rules or the phrase: <!-- wutt: ignore V101 "IO queue" -->'],
                                       context=pf.page.source[m.src_start:m.src_end])
