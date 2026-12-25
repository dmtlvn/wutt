# 0012. Reach agents through hooks and a skill

**Status:** accepted, 2026-11-01; the hooks were revised on 2026-12-23

## Context

An agent reads its instructions at the start of a session and follows them less and less as the session grows. A problem found in CI comes too late, when the agent has finished and its context is gone. The best moment to say something is right after the edit.

## Decision

`wutt init --agent claude` installs three things.

**A hook after each edit** reports the errors on the edited page, the warnings that are new there, and new errors on other pages. Each warning is shown once.

**A hook when the agent stops** holds it while errors remain. It holds only a session that edited the docs. If the agent tries again and nothing changed, wutt lets it go and tells the user, so a stuck agent doesn't loop. Since [ADR 0024](0024-finding-terms.md), it also asks the agent once to look for new terms in what it wrote.

**A skill** tells the agent the conventions before it writes. It also runs `wutt skill context`, which prints the project's current terms and mandatory rules. Copying the terms into the skill would make it stale after the first new term.

Details that were easy to get wrong:

- With exit code 0, nobody sees a hook's standard error. A message for the user has to be `systemMessage` in JSON on standard output.
- The hook finds the project from the edited file, not from the session's folder, so that worktrees work.
- An edit outside the docs must cost almost nothing, because the hook runs after every edit.
- When an agent breaks `wutt.yaml`, it has to hear about it. Otherwise wutt would silently stop checking.
- `wutt skill context` never fails, because a failing command stops Claude Code from loading the skill at all.
- The skill pre-approves only commands that read, and since ADR 0024 `wutt term new`, which only adds a file. `wutt render` replaces a folder, so it isn't one of them.

## Consequences

- The hooks saw only edits made with the editing tools, not files written from a shell. Since [ADR 0023](0023-shell-edits.md) they see both. CI remains the gate.
- Whether to load the skill is the agent's choice. In tests, a small edit didn't trigger it, so the first report of a session names it.
- Other agents can use the skill, the command line, and an instruction snippet from the docs. Codex has the same hooks since [ADR 0021](0021-codex.md), and Antigravity since [ADR 0025](0025-antigravity.md).
