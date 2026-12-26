# 0023. wutt tells what a shell command changed by when files changed

**Status:** accepted, 2026-12-24

## Context

The [hook](0012-agents.md) that checks the docs after an edit ran only after the agent's editing tools. But agents also write with the shell, not to get around the check, but because `echo ... >> page.md`, `sed` or a short script is quick. In a test with three real sessions, all three did. wutt then neither reported a problem nor counted the session as one that edited the docs, so the agent could finish with errors. Agents usually delete and move pages in the shell, too.

A shell command doesn't say which files it changed. A page may also change because a person saves it, because another session edits it, or because `git pull` brings a new version. None of these should keep an agent from finishing that only worked on code.

## Decision

- **The hook also runs after shell commands,** and looks for pages, term entries and settings that changed while the command ran. Claude Code says how long a command took. For agents that don't, another hook notes when a command starts.
- **It also runs after a command that fails,** because `echo ... >> page.md && wutt check` fails exactly when it wrote something wrong.
- **Each change belongs to one session.** wutt remembers the modification time and size of every file that a session has already heard about, so a long command in another session doesn't claim it too. The same list shows which pages are gone.
- **What Git brings in doesn't count.** After a command such as `git pull` or `git switch`, wutt leaves out the pages that are the same as in the last commit.

## Alternatives

- **Compare the docs only when the agent stops.** It costs less, but the reminders come late, and wutt can't tell who changed a page in the meantime.
- **Read the command to find the files.** A script can write anywhere, so this would miss much and guess the rest.
- **Remember the state of all files before each command.** That needs a second hook run for every command in Claude Code too, where the duration is enough.

## Consequences

- **Good:** An agent hears about a problem no matter how it wrote the page.
- **Bad:** Every shell command costs a hook run: about 0.13 seconds in a small project, and 0.23 with 1,800 pages. To keep it that low if the docs folder is a whole repository, wutt looks at the name of a file before anything else.
- **Risks and follow-ups:** If a person saves a page during a command of the agent, wutt takes it for the agent's edit. If a command keeps running in the background, Claude Code and Codex report only its start, so wutt doesn't see what it writes later.
- **Revisit if:** agents tell their hooks which files a command changed.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. Corrected: the old text said that agents can delete and move a page only in the shell, but Codex can also do it with a patch. The advice for projects with older hooks is in the changelog. The earlier text is in commit `a4b946f`.
