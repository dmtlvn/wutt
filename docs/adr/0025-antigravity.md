# 0025. In Antigravity, a report is added to the result of the tool

**Status:** superseded by [0039](0039-one-adapter-per-agent.md), 2026-12-26

## Context

[ADR 0021](0021-codex.md) split the hooks into a shared part, which decides what to say, and one adapter per agent, which reads that agent's input and answers in its format. It asked two things of the next agent: its hooks must be able to pass on a message after an edit, and to hold the agent at the end. Antigravity's can hold the agent. After a tool call, they can't add a message, but they get the tool's result and may replace it.

It differs from the other two in more ways:

- It reads only JSON on standard output. It ignores exit codes, and one unknown key makes the whole answer invalid.
- Nothing a hook says when the agent stops reaches the user.
- The hook at the end also runs when the user or a limit stopped the agent, and when a subagent finishes, which is a second agent that the first one started to do a part of the work.
- It doesn't say how long a shell command ran.

## Decision

- **After an edit, the agent gets the tool's result with the report after it.** So it still sees that the edit worked.
- **A message for the user goes through the agent.** When wutt gives up on a stuck agent, it holds it once more and asks it to pass the message on. So the agent has to answer once more.
- **wutt holds only an agent that finished by itself,** never one that the user or a limit stopped.
- **A subagent isn't held.** Its edits count for the session of the agent that started it, and wutt holds that agent for them.
- **A hook before each shell command notes the time,** as for Codex. It answers without a decision, and Antigravity then asks for permission as it would without wutt.

## Alternatives

- **Pass the report on with the hook that runs each time before Antigravity calls the language model.** It can add a message of its own. But wutt would then start once more for each step of the agent, and have to keep the report in a file until then.
- **Look up when a command started in Antigravity's log of the session.** The hook gets the path of that file, and it has times in it. But its format isn't documented.

## Consequences

- **Good:** The shared part now returns what to say, and each adapter says it. An adapter is 20 to 50 lines.
- **Bad:** If another hook replaces the result after wutt without keeping it, the report is lost. The hook at the end still holds the agent.
- **Risks and follow-ups:** The adapter was tried with the command line of Antigravity 1.6.4, in real sessions. The desktop app and the IDE use the same file and the same format, but weren't tried.
- **Revisit if:** No condition was recorded.

## Notes

- **2026-12-25:** Accepted.
- **2026-12-26:** Superseded, because [0039](0039-one-adapter-per-agent.md) describes the decision for all agents. The title and the labels of the consequences follow the template, and nothing else changed. The size of an adapter was right at the time, and Antigravity's has grown since. The earlier text is in commit `a4b946f`.
