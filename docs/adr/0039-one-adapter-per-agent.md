# 0039. Every agent gets the same behaviour, through a small adapter of its own

**Status:** accepted, 2026-12-24

## Context

Claude Code, Codex and Antigravity all have hooks, which are commands that an agent's program runs at set moments. They differ in what a hook gets and in how it can answer:

- Claude Code names the edited file. Codex sends a patch, which can change several files.
- An exit code of 2 sends a message to the agent in Claude Code. After an edit in Codex, the message would replace the result of the edit, and the agent could believe that the edit failed. Antigravity ignores exit codes and reads only JSON.
- In Antigravity, a hook can't add a message after an edit, only replace the result. When the agent stops, nothing that a hook says reaches the user.

## Decision

- **Every agent gets the same behaviour, as far as its hooks allow it.** `wutt/hooks.py` decides what to report, and when to keep an agent from finishing, for all of them ([0012](0012-agents.md)).
- **An adapter for each agent knows the rest:** how to read the input, how to answer, and where the agent's settings and skills are. It also knows whether the agent finished by itself, and which agent started it to do a part of the work. An adapter is a class in `wutt/agents.py`.
- **A report never takes the place of an edit's result.** The agent sees both.
- **If a hook can't reach the user, the agent passes the message on.**

## Alternatives

- **One command for all agents that guesses from the input.** The inputs look so much alike that a change in one agent could make the guess wrong without anyone noticing.
- **For Antigravity, report with the hook that runs before each call of the language model.** It can add a message of its own. But wutt would start once more for each step of the agent, and would have to keep the report in a file until then.
- **For Antigravity, read from its log when a shell command started.** The log isn't documented. A hook before the command notes the time instead.

## Consequences

- **Good:** A new agent needs little more than a new class, if its hooks can pass on a message after an edit and keep the agent from finishing. A correction in the shared part reaches all agents.
- **Bad:** wutt depends on formats that others change. In Antigravity, the agent has to answer once more to pass a message on to the user.
- **Risks and follow-ups:** The adapters were tried with Claude Code 2.1.357, with Codex 0.180.0 and a scripted model, and with the command line of Antigravity 1.6.4. If another hook replaces a result in Antigravity after wutt and doesn't keep it, the report is lost, but the hook at the end still keeps the agent from finishing.
- **Revisit if:** the agents agree on one format for hooks, or an agent's hooks can neither pass on a message after an edit nor keep it from finishing.

## Notes

- **2026-12-26:** Replaces [0021](0021-codex.md) and [0025](0025-antigravity.md), which describe this decision for one agent each. The decision is the same. When wutt holds an agent is in [0012](0012-agents.md). The details of each agent are in `wutt/agents.py`.
