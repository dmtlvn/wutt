from pydantic import Field

from .. import Rule, RuleOptions, rule


@rule("D101", "thin-definition", "warn", since="0.9.0")
class ThinDefinition(Rule):
    """A definition block has fewer than `min-words` words besides the term.

    ## Why
    It catches stubs like "The tiler tiles." It can't tell whether a long definition is clear;
    that is still a job for review.

    ## Examples
    ```markdown fail
    The [tiler](def:tiler) tiles.
    ```
    ```markdown pass
    The [tiler](def:tiler) is the compiler pass that splits each tensor into tiles that fit in on-chip memory.
    ```
    """

    class Options(RuleOptions):
        min_words: int = Field(12, description="how many words a definition needs besides the term")

    def check(self, facts):
        for m in facts.all_mentions():
            if m.kind == "def":
                words = m.block.words() - len(m.surface.split())
                if words < self.opts.min_words:
                    yield self.at(m, f"The definition of '{m.term}' has {words} words besides the term "
                                  f"(at least {self.opts.min_words} expected).",
                                  ways=["say what the term is, what it is for, and how it relates to terms the "
                                        "reader already knows"])
