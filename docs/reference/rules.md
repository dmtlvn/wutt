# Rules

Every rule wutt ships, generated from the rule modules by `wutt rule --all --format md`. Each rule has a code, a name, a default level and, for some, a fix and options. The examples are the rule's tests: wutt's test suite runs every one of them.

## Glossary (G)

| Code | Name | Default | Fix | Summary |
|---|---|---|---|---|
| [G101](#g101-invalid-entry) | invalid-entry | error | — | A glossary entry fails the schema, or its file name isn't a valid term ID. |
| [G102](#g102-bad-deprecation) | bad-deprecation | error | — | `deprecated` names a term that doesn't exist, or one that is deprecated itself. |
| [G103](#g103-ambiguous-form) | ambiguous-form | error | — | Two terms share a form, or one term's regex matches another term's form. |
| [G104](#g104-unsafe-regex) | unsafe-regex | error | — | A regex form doesn't compile, matches the empty string, or hit the time limit. |
| [G105](#g105-regex-example-failed) | regex-example-failed | error | — | A regex form misses one of its `examples`, or matches one of its `counterexamples`. |
| [G106](#g106-reject-conflict) | reject-conflict | error | — | A rejected form matches a form of some term. |
| [G107](#g107-self-referential-summary) | self-referential-summary | warn | — | A summary uses one of the term's own forms. |

### G101 invalid-entry

A glossary entry fails the schema, or its file name isn't a valid term ID.

Default: `error`. Fix: none.

wutt can't check the docs against an entry it can't read, and every link to that term looks
like a link to an unknown term.

#### Examples

Reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
--- docs/index.md ---
The tiler.
```

Not reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
summary: The compiler pass that splits tensors into tiles.
--- docs/index.md ---
The tiler.
```

### G102 bad-deprecation

`deprecated` names a term that doesn't exist, or one that is deprecated itself.

Default: `error`. Fix: none.

A deprecated term points readers and fixes to its replacement. A replacement that is missing
or retired leads nowhere.

#### Examples

Reported:

```text
--- docs/glossary/old_unit.yaml ---
name: dataflow unit
summary: The old name for the arithmetic queue.
deprecated: compute_queue
--- docs/index.md ---
Nothing here.
```

Not reported:

```text
--- docs/glossary/old_unit.yaml ---
name: dataflow unit
summary: The old name for the arithmetic queue.
deprecated: compute_queue
--- docs/glossary/compute_queue.yaml ---
name: compute queue
summary: The instruction queue that holds arithmetic instructions.
--- docs/index.md ---
Nothing here.
```

### G103 ambiguous-form

Two terms share a form, or one term's regex matches another term's form.

Default: `error`. Fix: none.

A wording that belongs to two terms can't be resolved to either, so every mention of it is a
coin toss.

#### Examples

Reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
summary: The compiler pass that splits tensors into tiles.
forms: [splitter]
--- docs/glossary/planner.yaml ---
name: planner
summary: The compiler pass that orders the tiles.
forms: [splitter]
--- docs/index.md ---
Nothing here.
```

Reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
summary: The compiler pass that splits tensors into tiles.
forms:
  - regex: 'tile (splitter|planner)'
--- docs/glossary/planner.yaml ---
name: tile planner
summary: The compiler pass that orders the tiles.
--- docs/index.md ---
Nothing here.
```

Not reported:

```markdown
The example glossary has no shared forms.
```

### G104 unsafe-regex

A regex form doesn't compile, matches the empty string, or hit the time limit.

Default: `error`. Fix: none.

A broken pattern silently matches nothing, an empty match matches everywhere, and a pattern
that backtracks badly can stall every check. Patterns that time out are skipped.

#### Examples

Reported:

```text
--- docs/glossary/dma_queue.yaml ---
name: DMA queue
summary: The instruction queue that holds data-movement instructions.
reject:
  - regex: 'I/?O queues?('
--- docs/index.md ---
Nothing here.
```

Reported:

```text
--- docs/glossary/dma_queue.yaml ---
name: DMA queue
summary: The instruction queue that holds data-movement instructions.
forms:
  - regex: '(DMA)?'
--- docs/index.md ---
Nothing here.
```

Not reported:

```text
--- docs/glossary/dma_queue.yaml ---
name: DMA queue
summary: The instruction queue that holds data-movement instructions.
reject:
  - regex: 'I/?O queues?'
--- docs/index.md ---
Nothing here.
```

### G105 regex-example-failed

A regex form misses one of its `examples`, or matches one of its `counterexamples`.

Default: `error`. Fix: none.

Examples are the tests of a pattern. A failing example means the pattern doesn't do what its
author meant.

#### Examples

Reported:

```text
--- docs/glossary/dma_queue.yaml ---
name: DMA queue
summary: The instruction queue that holds data-movement instructions.
reject:
  - regex: 'IO queues?'
    examples: [IO queue, I/O queue]
--- docs/index.md ---
Nothing here.
```

Not reported:

```text
--- docs/glossary/dma_queue.yaml ---
name: DMA queue
summary: The instruction queue that holds data-movement instructions.
reject:
  - regex: 'I/?O queues?'
    examples: [IO queue, I/O queues]
    counterexamples: [IOMMU queue]
--- docs/index.md ---
Nothing here.
```

### G106 reject-conflict

A rejected form matches a form of some term.

Default: `error`. Fix: none.

The rules could never be satisfied together: writing the term would produce a rejected
wording.

#### Examples

Reported:

```text
--- docs/glossary/dma_queue.yaml ---
name: DMA queue
summary: The instruction queue that holds data-movement instructions.
reject:
  - regex: 'queues?'
--- docs/index.md ---
Nothing here.
```

Not reported:

```markdown
The example glossary rejects "IO queue", which no term uses.
```

### G107 self-referential-summary

A summary uses one of the term's own forms.

Default: `warn`. Fix: none.

A summary is the hover text for readers who haven't met the term yet. "The tiler is the pass
that tiles" tells them nothing.

#### Examples

Reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
summary: The tiler pass of the compiler.
--- docs/index.md ---
Nothing here.
```

Not reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
summary: The compiler pass that splits tensors into tiles.
--- docs/index.md ---
Nothing here.
```

## References (R)

| Code | Name | Default | Fix | Summary |
|---|---|---|---|---|
| [R101](#r101-unknown-term) | unknown-term | error | — | A `def:`, `term:` or `fwd:` link names a term ID that isn't in the glossary. |
| [R102](#r102-duplicate-definition) | duplicate-definition | error | — | A term has more than one definition site. |
| [R103](#r103-link-text-not-a-form) | link-text-not-a-form | warn | — | A term link's text contains none of the term's forms. |
| [R104](#r104-broken-page-link) | broken-page-link | warn | — | A link points to a docs page that doesn't exist. |

### R101 unknown-term

A `def:`, `term:` or `fwd:` link names a term ID that isn't in the glossary.

Default: `error`. Fix: none.

The link points at nothing: there is no summary to show and no definition to go to.

#### Examples

Reported:

```markdown
The [tiler](term:tiller) splits tensors.
```

Not reported:

```markdown
The [tiler](term:tiler) splits tensors.
```

### R102 duplicate-definition

A term has more than one definition site.

Default: `error`. Fix: none.

Links, tooltips and reading-order checks all need to know where a term is explained. Two
definitions also tend to drift apart.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
The [tiler](def:tiler) is a compiler pass.
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
The [tiler](term:tiler) is a compiler pass.
```

### R103 link-text-not-a-form

A term link's text contains none of the term's forms.

Default: `warn`. Fix: none.

Readers learn a term by its name. A link that says something else teaches a second name, and
after a rename it shows that the old wording is still around.

#### Examples

Reported:

```markdown
Tiles are split by the [splitter](term:tiler).
```

Not reported:

```markdown
Tiles are split by the [tiler](term:tiler).
```

### R104 broken-page-link

A link points to a docs page that doesn't exist.

Default: `warn`. Fix: none.

Page links are part of how readers find definitions, and wutt follows them to check
introductions. A broken one helps nobody.

#### Examples

Reported:

```markdown
See [the memory page](memory.md).
```

Not reported:

```text
--- docs/index.md ---
See [the memory page](memory.md).
--- docs/memory.md ---
Memory.
```

## Order (O)

| Code | Name | Default | Fix | Summary |
|---|---|---|---|---|
| [O101](#o101-undefined-term) | undefined-term | warn | — | A plain mention of a term that the reader has no way of knowing at that point. |
| [O102](#o102-unresolved-forward) | unresolved-forward | warn | — | A forward mention is never resolved later in reading order. |
| [O103](#o103-unnecessary-forward) | unnecessary-forward | warn | safe | A forward mention of a term the reader already knows. |
| [O104](#o104-indirect-introduction) | indirect-introduction | warn | — | A page link names a term, but the definition is further than `max-depth` hops beyond the link's target. |
| [O105](#o105-spine-cycle) | spine-cycle | error | — | The reading order has a cycle. |
| [O106](#o106-spine-missing-page) | spine-missing-page | error | — | `requires`, or the `spine` setting, names a page that doesn't exist. |
| [O107](#o107-unused-requirement) | unused-requirement | off | — | A required page passes on no term that this page, or any page after it, uses. |
| [O108](#o108-forward-off-page) | forward-off-page | warn | — | A forward mention is resolved only on a later page, not on this one. |
| [O109](#o109-forward-coverage) | forward-coverage | warn | — | A plain mention relies on a forward mention outside the allowed `scope`. |
| [O110](#o110-distant-inheritance) | distant-inheritance | off | — | A plain mention relies on a definition more than `max-distance` `requires` steps away. |
| [O111](#o111-missing-requirement) | missing-requirement | off | — | A page introduces `min-terms` or more terms through links to the same page. |
| [O112](#o112-invalid-page-settings) | invalid-page-settings | error | — | wutt can't read a page's settings: the front matter isn't valid YAML, or a key is unknown. |

### O101 undefined-term

A plain mention of a term that the reader has no way of knowing at that point.

Default: `warn`. Fix: none.

| Option | Default | Meaning |
|---|---|---|
| `headings` | `False` | also check mentions in headings |

This is the central question wutt asks. At this point, the term isn't defined on this page or
on a page this one requires, and no link or forward mention introduces it. A newcomer reading
here doesn't know what it means.

Only the first such mention of each term on a page is reported, with a count of the rest.

#### Examples

Reported:

```markdown
The tiler splits tensors.
```

Not reported:

```markdown
The [tiler](term:tiler) splits tensors. Later, the tiler runs again.
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The tiler runs first.
```

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
The planner reads [the output](a.md). Then the tiler runs again.
```

### O102 unresolved-forward

A forward mention is never resolved later in reading order.

Default: `warn`. Fix: none.

A forward mention promises the reader an explanation further on. Here none follows: not later
on the page, and not on any page that requires this one.

#### Examples

Reported:

```markdown
The [tiler](fwd:tiler) is never explained.
```

Not reported:

```markdown
The [tiler](fwd:tiler) comes first. The [tiler](def:tiler) splits tensors into tiles.
```

### O103 unnecessary-forward

A forward mention of a term the reader already knows.

Default: `warn`. Fix: safe.

"Explained further on" is misleading when the explanation came earlier. The fix turns the
`fwd:` link into a `term:` link.

#### Examples

Reported:

```markdown
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.

Later, the [tiler](fwd:tiler) runs again.
```

Not reported:

```markdown
The [tiler](fwd:tiler) runs first. The [tiler](def:tiler) splits tensors into tiles.
```

### O104 indirect-introduction

A page link names a term, but the definition is further than `max-depth` hops beyond the link's target.

Default: `warn`. Fix: none.

| Option | Default | Meaning |
|---|---|---|
| `max-depth` | `0` | extra hops allowed beyond the link's target |

A link whose text names a term promises an explanation on the other end. If the target only
links on to the definition, the reader has to hunt for it.

#### Examples

Reported:

```text
--- docs/index.md ---
The planner reads the [tiler output](a.md).
--- docs/a.md ---
See [the details](b.md).
--- docs/b.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
```

Not reported:

```text
--- docs/index.md ---
The planner reads the [tiler output](b.md).
--- docs/a.md ---
See [the details](b.md).
--- docs/b.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
```

### O105 spine-cycle

The reading order has a cycle.

Default: `error`. Fix: none.

If reading A, then B, then C sends the reader back to A, then A gains nothing from C, and the
structure is wrong, however natural it felt to write. The spine must be a DAG. Links between
pages are a separate graph and may form cycles.

#### Examples

Reported:

```text
--- docs/a.md ---
---
wutt:
  requires: [b.md]
---
A.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
B.
```

Not reported:

```text
--- docs/a.md ---
A links to [B](b.md).
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
B links back to [A](a.md).
```

### O106 spine-missing-page

`requires`, or the `spine` setting, names a page that doesn't exist.

Default: `error`. Fix: none.

The reading order can't be checked against a page wutt can't find.

#### Examples

Reported:

```text
--- docs/b.md ---
---
wutt:
  requires: [missing.md]
---
B.
```

Not reported:

```text
--- docs/a.md ---
A.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
B.
```

### O107 unused-requirement

A required page passes on no term that this page, or any page after it, uses.

Default: `off`. Fix: none.

`requires` tells the reader to read another page first. If nothing from that page is used, the
requirement only adds reading.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
Nothing from that page.
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The tiler runs first.
```

A hub page that defines nothing, but passes terms on to the pages that require it, is used:

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/hub.md ---
---
wutt:
  requires: [a.md]
---
The overview of the compiler, with nothing to define.
--- docs/b.md ---
---
wutt:
  requires: [hub.md]
---
The tiler runs first.
```

### O108 forward-off-page

A forward mention is resolved only on a later page, not on this one.

Default: `warn`. Fix: none.

| Option | Default | Meaning |
|---|---|---|
| `allow-descendants` | `False` | accept a definition on a page that requires this one |

A reader who meets a forward mention expects the explanation soon, not several pages later.
Projects whose reading order is designed for that can set `allow-descendants`.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](fwd:tiler) is covered on the next page.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
```

Not reported:

```text
--- wutt.yaml ---
version: 1
rules:
  forward-off-page: {allow-descendants: true}
--- docs/a.md ---
The [tiler](fwd:tiler) is covered on the next page.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
```

Not reported:

```markdown
The [tiler](fwd:tiler) comes first. The [tiler](def:tiler) splits tensors into tiles.
```

### O109 forward-coverage

A plain mention relies on a forward mention outside the allowed `scope`.

Default: `warn`. Fix: none.

| Option | Default | Meaning |
|---|---|---|
| `scope` | `"block"` | how far a forward mention may reach |

A forward mention tells the reader an explanation is coming. The further a plain mention is
from it, the less likely the reader still remembers the promise.

#### Examples

Reported:

```markdown
The [tiler](fwd:tiler) is described below.

Before that, note that the tiler runs first.

The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
```

Not reported:

```markdown
The [tiler](fwd:tiler) is described below, and the tiler runs first.

The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
```

### O110 distant-inheritance

A plain mention relies on a definition more than `max-distance` `requires` steps away.

Default: `off`. Fix: none.

| Option | Default | Meaning |
|---|---|---|
| `max-distance` | `1` | requires steps; 1 means pages listed directly in `requires` |

A page that requires another page relies on everything that page requires, too. Far down a
chain, the reader may have read the defining page long ago.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
B.
--- docs/c.md ---
---
wutt:
  requires: [b.md]
---
The tiler runs first.
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
B.
--- docs/c.md ---
---
wutt:
  requires: [b.md, a.md]
---
The tiler runs first.
```

### O111 missing-requirement

A page introduces `min-terms` or more terms through links to the same page.

Default: `off`. Fix: none, preview.

| Option | Default | Meaning |
|---|---|---|
| `min-terms` | `3` |  |

A page that leans on another page's vocabulary probably assumes the reader has read it. Saying
so with `requires` lets the page use those terms without a link each time. A page that comes
later in the reading order is never suggested, because requiring it would make a cycle.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler), the [compute queue](def:compute_queue) and the
[DMA queue](def:dma_queue) are explained here together in one long paragraph.
--- docs/b.md ---
The [tiler](term:tiler) feeds the [compute queue](term:compute_queue) and the
[DMA queue](term:dma_queue).
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler), the [compute queue](def:compute_queue) and the
[DMA queue](def:dma_queue) are explained here together in one long paragraph.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The tiler feeds the compute queue and the DMA queue.
```

Not reported:

```text
--- docs/a.md ---
---
wutt:
  requires: [b.md]
---
The [tiler](def:tiler), the [compute queue](def:compute_queue) and the
[DMA queue](def:dma_queue) are explained here together in one long paragraph.
--- docs/b.md ---
The [tiler](term:tiler) feeds the [compute queue](term:compute_queue) and the
[DMA queue](term:dma_queue).
```

### O112 invalid-page-settings

wutt can't read a page's settings: the front matter isn't valid YAML, or a key is unknown.

Default: `error`. Fix: none.

A page's `requires` places it in the reading order. When wutt can't read it, the page silently
loses its place, and every term it inherits is reported as undefined, far from the real cause.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md
---
The tiler runs first.
```

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  require: [a.md]
---
The tiler runs first.
```

Not reported:

```text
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

Reported:

```html
<meta name="wutt-require" content="a.html">
<p>The tiler runs first.</p>
```

## Highlighting (H)

| Code | Name | Default | Fix | Summary |
|---|---|---|---|---|
| [H101](#h101-unhighlighted-term) | unhighlighted-term | off | safe | A term is mentioned in a scope (a page or a section) but never highlighted there. |
| [H102](#h102-late-highlight) | late-highlight | off | safe | A term's first highlight in a scope comes after a plain mention of it. |
| [H103](#h103-repeated-highlight) | repeated-highlight | off | safe | A term is highlighted more than `max` times in a scope. |
| [H104](#h104-highlight-density) | highlight-density | off | — | A scope has more than `max` highlights in total. |

### H101 unhighlighted-term

A term is mentioned in a scope (a page or a section) but never highlighted there.

Default: `off`. Fix: safe.

| Option | Default | Meaning |
|---|---|---|
| `scope` | `"page"` |  |
| `inherited` | `True` | also require highlights for terms the page inherits through `requires` |

Readers who arrive in the middle of a page look for the first marked mention of a term to find
its definition. The fix turns the first mention into a term link.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The tiler runs first.
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The [tiler](term:tiler) runs first. The tiler runs again later.
```

A highlight in a heading counts, although a heading mention is never required to be one:

Not reported:

```markdown
## The [tiler](term:tiler)

The tiler runs first.
```

### H102 late-highlight

A term's first highlight in a scope comes after a plain mention of it.

Default: `off`. Fix: safe.

| Option | Default | Meaning |
|---|---|---|
| `scope` | `"page"` |  |

The highlight is where a reader looks for help with a term, so it belongs on the first
mention. The fix moves a term link to the first mention.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The tiler runs first. Later, the [tiler](term:tiler) runs again.
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The [tiler](term:tiler) runs first. Later, the tiler runs again.
```

### H103 repeated-highlight

A term is highlighted more than `max` times in a scope.

Default: `off`. Fix: safe.

| Option | Default | Meaning |
|---|---|---|
| `scope` | `"page"` |  |
| `max` | `1` |  |

A page about one thing mentions it constantly, and linking every mention is noise that hides
the links that matter. Only term links and forward mentions count. The definition site is the
anchor the others point to, and a page link is also navigation, so neither is a repeat. The fix
removes the extra term links.

#### Examples

Reported:

```markdown
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
The [tiler](term:tiler) runs first, and the [tiler](term:tiler) runs last.
```

Not reported:

```markdown
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
The tiler runs first, and the tiler runs last.
```

Not reported:

```markdown
The [tiler](fwd:tiler) runs first. The [tiler](def:tiler) splits tensors into tiles that fit in memory.
```

Not reported:

```text
--- docs/index.md ---
The [tiler](term:tiler) runs first. See [the tiler page](tiler.md) for more.
--- docs/tiler.md ---
The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
```

### H104 highlight-density

A scope has more than `max` highlights in total.

Default: `off`. Fix: none.

| Option | Default | Meaning |
|---|---|---|
| `scope` | `"section"` |  |
| `max` | `10` |  |

When everything is marked, nothing stands out. Too many highlights in one section usually
means the section introduces too much at once, or repeats links it doesn't need.

#### Examples

Reported:

```text
--- wutt.yaml ---
version: 1
rules:
  highlight-density: {max: 2}
--- docs/index.md ---
The [tiler](term:tiler) feeds the [compute queue](term:compute_queue) and the
[DMA queue](term:dma_queue).
```

Not reported:

```markdown
The [tiler](term:tiler) feeds two queues.
```

## Vocabulary (V)

| Code | Name | Default | Fix | Summary |
|---|---|---|---|---|
| [V101](#v101-rejected-form) | rejected-form | warn | unsafe | Text matches a rejected form of a term. |
| [V102](#v102-deprecated-term) | deprecated-term | warn | unsafe | A deprecated term is mentioned. |
| [V103](#v103-candidate-term) | candidate-term | off | — | An unregistered phrase looks like a term. |

### V101 rejected-form

Text matches a rejected form of a term.

Default: `warn`. Fix: unsafe.

A rejected form is a wording the maintainers decided is wrong for the term, often a name an
agent invented. The unsafe fix replaces it with the term's name. Check the result: the match
may be a false alarm, and the grammar around it may need adjusting.

#### Examples

Reported:

```markdown
Loads go through the IO queue.
```

Not reported:

```markdown
Loads go through the DMA queue.
```

### V102 deprecated-term

A deprecated term is mentioned.

Default: `warn`. Fix: unsafe.

The project has retired the term. The unsafe fix replaces plain wording with the replacement's
name, and rewrites a link's text and ID.

#### Examples

Reported:

```markdown
Arithmetic goes to the dataflow unit.
```

Not reported:

```markdown
Arithmetic goes to the compute queue.
```

### V103 candidate-term

An unregistered phrase looks like a term.

Default: `off`. Fix: none, preview.

| Option | Default | Meaning |
|---|---|---|
| `min-count` | `2` | repetitions needed for acronyms and head-noun phrases |
| `ignore` | `[]` | phrases that are not terms, e.g. CPU, GPU |
| `heads` | `HEADS` |  |

wutt only checks terms in the glossary, so a name an agent invents is invisible until someone
registers it. This rule looks for likely terms: repeated acronyms, repeated phrases that end in
a head noun such as "queue" or "unit", and naming cues such as "we call X".

#### Examples

Reported:

```markdown
Tiles stream through the tile engine. The tile engine is fast.
```

Not reported:

```markdown
Tiles stream through the DMA queue. The DMA queue is fast.
```

Not reported:

```markdown
Rule G101 checks entries, and G101 runs first.
```

## Definitions (D)

| Code | Name | Default | Fix | Summary |
|---|---|---|---|---|
| [D101](#d101-thin-definition) | thin-definition | warn | — | A definition block has fewer than `min-words` words besides the term. |
| [D102](#d102-unused-term) | unused-term | warn | — | A glossary term is never mentioned in the docs. |
| [D103](#d103-missing-definition) | missing-definition | warn | — | A term is mentioned but has no definition site anywhere. |
| [D104](#d104-definition-cycle) | definition-cycle | warn | — | Definitions refer to each other in a cycle. |

### D101 thin-definition

A definition block has fewer than `min-words` words besides the term.

Default: `warn`. Fix: none.

| Option | Default | Meaning |
|---|---|---|
| `min-words` | `12` |  |

It catches stubs like "The tiler tiles." It can't tell whether a long definition is clear;
that is still a job for review.

#### Examples

Reported:

```markdown
The [tiler](def:tiler) tiles.
```

Not reported:

```markdown
The [tiler](def:tiler) is the compiler pass that splits each tensor into tiles that fit in on-chip memory.
```

### D102 unused-term

A glossary term is never mentioned in the docs.

Default: `warn`. Fix: none.

An unused entry is either a term the docs forgot to explain, or a stale entry nobody needs.
Deprecated terms are exempt.

#### Examples

Reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
summary: The compiler pass that splits tensors into tiles.
--- docs/index.md ---
Nothing here.
```

Not reported:

```text
--- docs/glossary/tiler.yaml ---
name: tiler
summary: The compiler pass that splits tensors into tiles.
--- docs/index.md ---
The tiler.
```

### D103 missing-definition

A term is mentioned but has no definition site anywhere.

Default: `warn`. Fix: none.

Readers only get the glossary summary, and term links point at the generated glossary page
instead of an explanation.

#### Examples

Reported:

```markdown
The [tiler](term:tiler) splits tensors.
```

Not reported:

```markdown
The [tiler](def:tiler) is the compiler pass that splits each tensor into tiles that fit in memory.
```

### D104 definition-cycle

Definitions refer to each other in a cycle.

Default: `warn`. Fix: none.

If the tiler is explained through the planner, and the planner through the tiler, a reader
can't learn either. Terms that really depend on each other belong in one paragraph, where they
count as defined together.

#### Examples

Reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) is the pass that runs after the [compute queue](term:compute_queue) fills up.
--- docs/b.md ---
The [compute queue](def:compute_queue) is the queue that the [tiler](term:tiler) fills with work.
```

Not reported:

```text
--- docs/a.md ---
The [tiler](def:tiler) and the [compute queue](def:compute_queue) work together: the tiler fills the
compute queue with arithmetic instructions.
```

## Ignore markers (I)

| Code | Name | Default | Fix | Summary |
|---|---|---|---|---|
| [I101](#i101-unused-ignore) | unused-ignore | warn | safe | An ignore marker silences nothing. |
| [I102](#i102-blanket-ignore) | blanket-ignore | off | — | An ignore marker names no rules and no phrases. |
| [I103](#i103-unknown-ignore-selector) | unknown-ignore-selector | warn | — | An ignore marker, or a page's `ignore` list, names something that is not a rule. |

### I101 unused-ignore

An ignore marker silences nothing.

Default: `warn`. Fix: safe.

Stale markers hide future problems and make reviewers question text that is fine. The fix
removes the marker.

#### Examples

Reported:

```text
--- wutt.yaml ---
version: 1
rules:
  O101: warn
--- docs/index.md ---
<!-- wutt: ignore O101 -->
The [tiler](term:tiler) splits tensors.
```

Not reported:

```text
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

Not reported:

```markdown
<!-- wutt: ignore O101 -->
The [tiler](term:tiler) splits tensors.
```

A marker that names something that isn't a rule is left to I103:

Not reported:

```markdown
<!-- wutt: ignore V10 -->
The [tiler](term:tiler) splits tensors.
```

### I102 blanket-ignore

An ignore marker names no rules and no phrases.

Default: `off`. Fix: none.

A marker that ignores everything also hides problems nobody meant to ignore. Naming the rules,
or the phrase, keeps it narrow and tells a reviewer what it is for.

#### Examples

Reported:

```markdown
<!-- wutt: ignore -->
Loads go through the IO queue.
```

Not reported:

```markdown
<!-- wutt: ignore V101 -->
Loads go through the IO queue.
```

### I103 unknown-ignore-selector

An ignore marker, or a page's `ignore` list, names something that is not a rule.

Default: `warn`. Fix: none.

A misspelt selector ignores nothing, so the marker silently does nothing. I101 doesn't judge a
marker like that: the fix is to correct the name, not to delete the marker.

#### Examples

Reported:

```markdown
<!-- wutt: ignore V10 -->
Loads go through the IO queue.
```

Not reported:

```markdown
<!-- wutt: ignore V101 -->
Loads go through the IO queue.
```

Reported:

```text
--- docs/index.md ---
---
wutt:
  ignore: [undefined-terms]
---
The tiler splits tensors.
```
