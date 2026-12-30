# Guides

Every document in this directory, one line each. The list is a closed list:
consistency check 10 (Document reachability) reddens when a guide exists that
is not named here, so a new guide is added together with its line.

| Guide | What it is for |
|---|---|
| `README.md` | This index. |
| `adoption.md` | Installing the shell into a project: prerequisites, quick start, what gets installed, `project.json`, hooks, skills fan-out, the first commit ritual, updating later, what is intentionally not included. |
| `parallel-work.md` | Working beside other windows: the fourteen rules condensed, and the worktree procedure (create, reserve, merge order, clean-clone check). |
| `window-mail.md` | The window-to-window mail channel: carrier, addressing, the letter, ack/done, the tool, limits. |
| `environments-map.md` | How the three environments (Claude Code, Codex, Hermes) are wired, and where each mechanism lives. |
| `codex-adapter.md` | Running Codex CLI against the repository: trust step, config keys, hooks wrapper, agent TOML, rules, skills junction. |
| `coding-standards.md` | The engineering working rules: carriers, encoding, file tools instead of shell, no silent weakening, a test red before the fix, commit subjects. |
| `eol-canon.md` | Line endings: the `.gitattributes` rules, LF working copies, and the CRLF traps on Windows. |
| `verification-tools.md` | The table of verification tools with their commands and when to run each. |
| `consistency-checks.md` | The catalog of the fifteen consistency checks: what each one checks, how it fails, how to fix it. |
| `artifact-registry.md` | Review artifacts: where they live, the schema, the draft tool, binding to an exact SHA, why CRITICAL needs two. |
| `invariants-map.md` | The invariant registry: `policy/invariants.json` format, the control-plane list, how to add an invariant, severity mapping to risk class. |
| `cross-model.md` | The cross-model workflow: plan review by a second family before the work, verification after it, verdict and limits. |
| `feature-workflow.md` | Feature folders: `REQUEST`, research with a GO/NO-GO gate, plan with test gates, implement record, and the script that creates them. |
| `permissions.md` | Permissions and hardening: what the shell sets, optional write confinement and sandbox, the limits of each mechanism. |
| `harness.md` | Why the harness matters: the capabilities a prompt cannot replace, and the two consequences the shell is built on. |
| `skill-actions.md` | Skill actions and the session bootstrap: action vocabulary, per-harness tool maps, the Hermes plugin hook, and the adapter acceptance test. |
| `writing-for-agents.md` | Writing steering documents: context pointers and branches, the two loads, information hierarchy, completion criteria, leading words, pruning, splitting. |
| `glossary.md` | Shared language: the repository glossary with `_Avoid_` lists, rules for challenging terms, and when an ADR is offered. |
| `diagrams/shell-architecture.html` | The whole structure of the shell as one self-contained SVG map: entry rulebook, the three environments, hooks, roles, the machine contour, governance, document layers and tools; clickable zones open a detail table. |
| `diagrams/shell-architecture.svg` | Static standalone SVG preview of the shell architecture map rendered directly in `README.md` (the page's own vector diagram with the click handlers removed and a standalone XML header, font style, dark background and a replaced footer hint added). |

Start with `adoption.md` if you are installing the shell, and with
`consistency-checks.md` if a run is red.
