# 0044. wutt runs a plugin file only after the user has registered it on this computer

**Status:** accepted, 2026-12-26

## Context

A plugin is a Python file with a project's own rules. The setting `plugins` in `wutt.yaml` names it, and until now that was enough for wutt to run it. So the author of a repository decided what ran on the computer of everybody who used wutt there.

The [hooks](0012-agents.md), which an agent's program runs by itself, made this worse. They look for `wutt.yaml` from the edited file and from the agent's current folder. That may be a repository that was cloned a moment ago, or a branch from somebody else's pull request. Claude Code runs hooks [outside the sandbox](https://code.claude.com/docs/en/sandboxing) that limits the agent's own commands. In a test with version 0.10.0, the input that a hook gets after `git clone` and `cd` was enough to run a plugin of the cloned repository, and nothing said so.

To read the plugin first didn't help for certain. Python can keep a compiled copy of a file next to it, in `__pycache__`. A repository can bring such a copy with other code in it, and Python ran that instead of the source.

## Decision

- **wutt runs a plugin file only if the user has registered it with `wutt plugin add`.** This is so for every command, in the hooks and in CI. The command says what registering means, shows the files or what has changed in them, and asks.
- **Registering copies the source to a folder in the user's home, and wutt runs only that copy.** A plugin with several files is a folder, and is copied as a whole.
- **A plugin is known by its content.** After a change, it isn't registered any more. The same plugin in another Git worktree is.
- **`plugins` in `wutt.yaml` still says which rules a project needs.** If a plugin isn't registered, `wutt check` stops with exit code 2. The hooks go on with the other rules and tell the user, because an agent can't decide this for the user.
- **An installed package needs no registration.** Whoever installed it has already made that decision ([0029](0029-rules-from-packages.md)).

## Alternatives

- **Register the path of a plugin or the folder of a project.** The user would have to do it only once. But a branch that somebody else wrote can change the file at that path, and it would run at the next edit.
- **Keep only a hash of the content,** as [direnv](https://direnv.net) does for its `.envrc` files. wutt then couldn't show what has changed, and would have to find every file that a plugin imports.
- **Never run plugins in the hooks.** It is the simplest way to protect them. But an agent would no longer hear about a project's own rules while it writes, and the other commands would still run the code.
- **An option in the command of the hook that allows plugins.** It would need no new command, but it has the same weakness as a path.
- **Run plugins in a sandbox.** Python has no reliable one, and those of the operating systems differ.

## Consequences

- **Good:** A cloned repository or a checked-out branch can't run code through wutt. What runs is what the user was shown, also if the repository has compiled files.
- **Bad:** Everybody who works on a project has to register its plugins, and again after each change. CI needs a step for it. In a project that already has a plugin file, `wutt check` stops until that has happened.
- **Risks and follow-ups:** The copy is only the plugin itself. If a registered plugin reads or runs other files of the project, those can change without a new registration. A copy stays until `wutt plugin remove`, even if the project is gone.
- **Revisit if:** projects do without rules of their own because registering is too much work.

## Related

- [0026](0026-when-wutt-fails.md): why a check without all its rules mustn't look like one that passed
- [0036](0036-no-code-from-the-docs.md): wutt runs no other code that comes with the docs
- [Writing rules](../writing-rules.md#registering-a-plugin): how to register a plugin
