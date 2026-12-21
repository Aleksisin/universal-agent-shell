---
name: window-mail
license: AGPL-3.0-only
license_source: LICENSE
compatibility: Repository with AGENTS.md; Python 3.10+ for helper scripts
description: "Addressed mail between neighbouring windows on one machine: a message reaches a specific neighbour and is confirmed. Use when a window must pass a fact, request an action or verify delivery, instead of writing to a shared document the neighbour may never read."
---

# Window to window: addressed mail with confirmation

## What it covers

A project where several agent windows work side by side keeps a shared claim
channel: `HERMES_HOME/window-claims/<window>.txt` lists the paths each window
considers its own. The ritual excludes other windows' claimed files from "mine",
so a neighbour sees foreign red marks without being responsible for them.

A claim answers **"whose files are these"**. It does not answer **"which window
is this"** or **"did a message reach it"**. Hence reports that say "notify the
window owner" or "report to the neighbour" in prose: the addressee is named in
plain text, delivery is never checked, and unread mail is never counted.

## Channel

Shared carrier: `HERMES_HOME/window-mail/` — common to every tree on the
machine, and therefore outside git by construction. The channel tool is
separate from this skill; its subcommands:

```
me                       my address and claim state
register --as ROLE       declare ROLE: address from the name, survives the window
register --as-window P   declare WINDOW: address from the path, dies with the window
inbox                    unread messages for me
send TO "subject" ["body"]
    [--kind request|notice|conflict|handover|info]   default notice
    [--priority urgent|high|normal|low]              default normal
    [--thread ID]                                    reply continues a thread
ack ID...                the window read the message
done ID...               the addressee closed the matter
report                   which sent messages were delivered
ritual-lines             lines for a ritual step
```

Flags: `--home DIR`, `--worktree PATH`, `--from ADDR` (checks only). Exit
codes: 0 — fact, 1 — debt or mismatch, 2 — refusal with a named reason.

## The address is derived, not typed

Address = readable directory tail + a digest of the full worktree path.
Requirements for any inter-window channel: **stable across runs** and
**distinguishes windows**. Rejected candidates:

| Candidate | Stable | Distinguishes | Verdict |
|---|---|---|---|
| PID | no (changes each run) | yes | unusable |
| repository name | yes | no — all windows write one branch | unusable |
| a `_window-id` file per machine | no — one for all | no under a race | unusable |
| **worktree path** | yes | yes | **usable** |

The digest is mandatory: the tail alone is shared by two windows in same-named
folders of different trees, which is the "claims merged together" class.

**The mail address must match the claim file name** — one namespace. A
mismatch hides the real reason for a refusal ("window did not declare itself"
even with a working claim).

## Role: an addressee that outlives the window

A window address is derived from the worktree path, so it **dies with the
window**: mail sent to a closed window stays in a mailbox nobody opens, and a
new window gets a new address, hence a new mailbox. The message was delivered
and could not be read.

A role solves this structurally: the role address is derived from the **name**
(`role-<name>`), not from the path, so it survives a window change. Window and
role addresses live in one namespace, separated by the `role-` prefix.

| | window address | role address |
|---|---|---|
| derived from | worktree path | name (`role-reviewer`) |
| survives a window change | no | yes |
| use when | "this window with this worktree" | "whoever takes on review / analysis / on-call" |

Sending to a dead window address gives an **empty** mailbox; a fail-closed
refusal names the reason and the live addressees.

**Limit to know in advance.** A role is an addressee for MAIL, not an executor
of work. A role does not perform a task and is not accountable for content:
declaring role "reviewer" claims an address, not an obligation to act. When a
message needs action, the sender chooses the addressee kind on purpose: a role
when delivery matters more than who reads it.

## Angle brackets are refused, not escaped

Subject and body **must not contain** `<` or `>`. A neighbour once sent the
subject `git -C <worktree> config core.bare` and the mail arrived **truncated**:
without quotes the shell treats the brackets as redirection, the command fails
before the tool starts, and the addressee reads a fragment and draws a
conclusion from the fragment.

Escaping does not help: escaping protects the **write**, while the brackets are
lost **earlier**, in the shell. The tool never knew it lost part of the text and
stayed silent. So the only honest defence is to refuse before writing, naming
both brackets and giving the way out: quote the brackets, or take the body from
a file (`--body-file`). `send` refuses at once and no message appears in the
mailbox — unlike silent corruption.

## Two confirmations, not one

`ack/` — the window saw the message. `done/` — the addressee closed the matter.
Different events: read and done. The sender needs "the neighbour saw it", not
"the queue accepted it", and delivery debt stays visible to the sender on every
run while `done/` is missing.

## Message envelope: kind, priority, thread, escaping

- **kind** (`request` / `notice` / `conflict` / `handover` / `info`) — without
  it, "unread" means only "unread" and a request cannot be told from a notice.
  Default is `notice`: **a request must be named as one**;
- **priority** (`urgent` / `high` / `normal` / `low`) — important first, and
  **unresolved first too**: otherwise "did not understand" drowns at the tail
  of the list;
- **thread** (`--thread`) — a reply continues a thread instead of starting a
  new one;
- a value outside the closed list is a **named refusal** on send and a
  **marker** on read, never a silent downgrade.

**Escaping must happen on WRITE, not only on print.** The mail header is parsed
line by line, so an unescaped newline in the subject cuts the header and the
tail reads as a separate field. Order of replacements matters: backslash
**first**, otherwise a literal `\\n` is indistinguishable from an escaped
newline. The replacement is visible, not a deletion: a silently shortened
subject reads as lost data.

Why it matters at all: **a subject is printed into the ritual output an agent
reads.** Without escaping, a subject like `status | RED | ritual not green`
printed the `RED` marker into a step that produced nothing. Unread mail
**never sinks**: the ritual print repeats it every run, and mail older than
`STALE_DAYS` (7, the same threshold as abandoned window claims) gets an age and
is called delivery debt.

## Rules the tests hold

- fail-closed refusal on both sides: sender and addressee must declare
  themselves, or a message would come from a window that does not exist or drop
  into no mailbox;
- the message id comes from content and time (`sha256`), **not** `hash()` —
  `hash()` is randomised per process and the id would not survive a restart;
- a broken mail header is a named refusal, not a record with an empty sender:
  otherwise a "from ?:" line appears in the mailbox and the message looks
  delivered while unreadable;
- you can acknowledge only what sits in your own mailbox;
- a mail write is atomic (temp file plus `os.replace`): the neighbour reads its
  mailbox at the same moment.

## Presence: a window must refresh itself

Sending to a silent address **refuses with a named reason** instead of creating
the mailbox again. Otherwise mail to a dead address passes, the message
disappears without a trace, and a dead window's claim is indistinguishable from
a live one. The responsiveness threshold is `PRESENCE_STALE_S = 3600`, named as
a constant with its ground in the code.

**The ritual refreshes the mark on every run.** That is the only reason the
rule works at all: a rule nobody refreshes turns into a ban for everyone — a
live window silent for an hour became unreachable even though the refusal was
correct. One `register` is enough; after that you can forget it.

Two limits, both measured:

- the mark is written **before** the mailbox is read — otherwise the first run
  of a new window sees itself as unresponsive and refuses to send to itself and
  to windows it just declared;
- the claim is **not created** by that step — there is nothing to refresh when
  it does not exist, and a step that declares the window on its own would erase
  the difference between "not declared" and "stale".

A role ages like a window: its presence is refreshed by whoever took the role,
not by the window that sent the mail.

## When to use, when not

**Use** — a fact for a neighbour, a request for action, a delivery debt: "after
you commit manifest.json, the ritual must turn green", "your window sets a flag
in the shared config".

**Do not use** — anything that belongs in a shared document: a registry, an ADR,
a human decision. A message is what the addressee must see **on its own run**;
a write to a shared file does not reach the addressee, even if they open it
later.

## Limits

- The tool does not touch the project tree and is not called by the ritual
  itself. In a wired ritual a step prints `ritual-lines` in its mail block,
  shows unread mail and delivery debt, and does NOT fail the run: a neighbour
  may legitimately be absent.
- A claim stays voluntary and disables no ritual step.
- The address space is the machine: mail is visible between windows on this
  machine and is not meant as a carrier for a human.
- The claims channel (read from `window-claims`) and the mail channel are
  separate. The mail canon does **not** read `_window-id`; otherwise a neighbour
  could impersonate the window's identity.
