# 0012. Hooks tell the agent about problems right after an edit, and hold it while errors remain

**Status:** accepted, 2026-11-01

## Context

An agent reads its instructions at the start of a session. Language models follow them less reliably the more there is to read: in [a test of 18 models](https://trychroma.com/research/context-rot), the results became less reliable as the input grew, and in [another test](https://arxiv.org/abs/2507.11538), the best of 20 models followed 68% of 500 simple instructions. A problem that is found in CI comes too late, because the agent has finished and no longer knows what it had in mind.

A hook is a command that an agent's program runs by itself at a set moment. Its output can go straight to the agent.

## Decision

- **A hook after each edit** reports the errors on the edited page, the warnings that are new there, and new errors on other pages. Each warning is shown once.
- **A hook when the agent stops** holds it, which means that the agent can't finish, while errors remain, but only if the session edited the docs. If the agent tries again and nothing has changed, wutt lets it go and tells the user, so that an agent that can't solve a problem doesn't go on forever. It never holds an agent that the user or a limit stopped.

## Alternatives

- **Instructions only,** for example in `CLAUDE.md` or `AGENTS.md`. They are what remains for agents without hooks.
- **CI only.** It comes too late for the agent, but it stays as the last check.
- **A hook before each edit that keeps agents from changing the glossary.** The first draft had one. Who may change the glossary is up to each project ([0002](0002-remind-dont-gate.md)).
- **Hooks that come with the skill,** the file with instructions that an agent loads for a task ([0035](0035-terms-in-the-skill.md)). They would work only after the agent has loaded the skill, and the edits of an agent that didn't load it need them most.

## Consequences

- **Good:** The agent hears about a problem while it still works on that text.
- **Bad:** Every edit in the project starts a hook, also one outside the docs. wutt then looks only at the path. The hooks work only with agents that have them, and each agent needs some code of its own in wutt ([0039](0039-one-adapter-per-agent.md)).
- **Risks and follow-ups:** The hooks can't stop an agent that wants to avoid them. Some edits escape them, such as those of a command in the background ([0023](0023-shell-edits.md)). CI and review remain the last check.
- **Revisit if:** agents follow instructions reliably through a long session.

## Notes

- **2026-12-23:** The hook at the end holds only a session that edited the docs, and tells the user when it lets an agent go. Before, it held every session, and the message reached nobody.
- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. The sources in "Context" are new. The hook before each edit and the hooks in the skill under "Alternatives" come from earlier drafts. That wutt never holds an agent that the user or a limit stopped comes from [0025](0025-antigravity.md). The skill moved to [0035](0035-terms-in-the-skill.md). The list of details that were easy to get wrong is gone, because the code and the docs say the same. The earlier text is in commit `a4b946f`.

## Related

- [0023](0023-shell-edits.md): what counts as an edit
- [0024](0024-finding-terms.md): the question about new terms when the agent stops
- [0026](0026-when-wutt-fails.md): what the hooks do if wutt itself fails
