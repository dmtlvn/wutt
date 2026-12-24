from .. import Rule, rule


@rule("O106", "spine-missing-page", "error", since="0.9.0")
class SpineMissingPage(Rule):
    """`requires`, or the `spine` setting, names a page that doesn't exist.

    ## Why
    The reading order can't be checked against a page wutt can't find.

    ## Examples
    ```files fail
    --- docs/b.md ---
    ---
    wutt:
      requires: [missing.md]
    ---
    B.
    ```
    ```files pass
    --- docs/a.md ---
    A.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    B.
    ```
    """

    def check(self, facts):
        for issue in facts.spine_issues:
            if issue.page == issue.required:
                msg = f"The spine setting lists '{issue.page}', which doesn't exist."
            else:
                msg = f"'{issue.page}' requires '{issue.required}', which doesn't exist."
            yield self.at_line(issue.rel, issue.line, msg, ways=["correct the path; paths are relative to the docs "
                                                                 "folder"], context=issue.page + issue.required)
