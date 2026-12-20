# Window mail: a message between neighbouring windows

The channel one window uses to reach another on the same machine: where the
carrier lives, how a window is addressed, how delivery is confirmed. Not
normative — on conflict with the code or an ADR, they are correct.

## Why the channel exists

Several windows work on one tree on one machine. They already share a
declaration: `HERMES_HOME/window-claims/<address>.txt`, the list of paths a
window considers its own. The ritual reads it and excludes a neighbour's
declared files from "my files", so a window sees foreign red without answering
for it.

That carrier answers one question: **whose files are these.** It does not
answer "which window is this" or "did the message arrive". The prose in reports
("report it to the owner of the window") had no address and no confirmation, so
it reached the addressee only if the addressee opened the shared document.

The channel adds three parts and nothing else:

| Missing part | Added by |
|---|---|
| address — which window is this | derived from the worktree path |
| direction — who writes to whom | `from` / `to` in the letter header |
| confirmation — did it arrive | `ack/` and `done/` |

It switches no ritual step off, and the declaration stays voluntary.

## The carrier

Two directories under `HERMES_HOME`, common to every tree of the machine and
therefore outside git by construction:

```text
<HERMES_HOME>/window-claims/<address>.txt   a window's declaration: its paths
<HERMES_HOME>/window-mail/<address>/
    box/     letters waiting to be read
    sent/    a copy of what was sent
    ack/     "read" confirmation
    done/    "subject closed" confirmation
```

A directory *inside* the tree is visible to one window only, which is why the
carrier is not there.

## The address is derived, never written by hand

The address is the readable tail of the worktree directory plus a digest of the
full path:

```text
probe-base-52e784e0-029c82
└── dir tail ─┘     └─ digest ─┘
```

Both halves are load-bearing. Candidates that were rejected, and why:

| Candidate | Stable between runs | Distinguishes windows | Verdict |
|---|---|---|---|
| process id | no — changes every run | yes | rejected |
| repository name | yes | no — every window writes to the same project | rejected |
| a shared `_window-id` file | no — one file for the machine | no under a race | rejected |
| **worktree path** | yes | yes — one window, one unique path | **used** |

The digest is mandatory: two windows in identically named directories of
different trees share the tail. The full path is normalised (forward and
backward separators) before hashing, or a window cannot read its own mailbox.

**One namespace:** the address must equal the declaration file name. A
desynchronisation between them refuses a send with the wrong reason ("the window
has not declared itself") when the real cause is the mismatch.

### A role is an addressee that outlives the window

A window address is derived from its worktree path, so it dies with the window.
A letter to a closed window sits in a mailbox nobody opens. A **role** address is
derived from the name (`role-reviewer`), so it survives:

| | window address | role address |
|---|---|---|
| derived from | the worktree path | the name |
| survives a new window | no | yes |
| use it for | "this window in this worktree" | "whoever takes the review" |

A role is an addressee for letters, not a worker: registering one takes an
address, never an obligation to do the work. The sender chooses between the two.

## The letter

One file: a header, a blank line, a body. The header is read line by line:

```text
---
from: window-mail-20261002-9a523c
to: ste-clarity-20261002-c8228f
subject: the contour breaks silently
id: m-f7c389e2a2
at: 2026-10-02T21:14:03.117
kind: request
priority: urgent
thread: t-77
---

after your commit the ritual should turn green
```

| Field | Values | What it buys |
|---|---|---|
| `kind` | `request` / `notice` / `conflict` / `handover` / `info` | a request is distinguishable from an announcement by machine; the default is `notice` |
| `priority` | `urgent` / `high` / `normal` / `low` | important first — and unrecognised first too, otherwise "not understood" sinks to the tail |
| `thread` | free | a reply continues a thread instead of starting a new letter |

A value outside a closed list is a named refusal at send time and a visible
marking at read time — never a silent downgrade.

Header values are escaped at **write** time (backslash, `|`, CR, LF, in that
order): the subject is printed into the ritual's own output, and an unescaped
newline or a verdict marker in a subject forges a line of the step's output.

Two hard input rules:

- **`<` and `>` are refused, not escaped.** A shell eats them before the tool
  runs, so the letter would arrive truncated and the tool would not know. Quote
  them or use `--body-file`.
- **`--home` is the root** of `HERMES_HOME` (the directory containing
  `window-claims` and `window-mail`). Passing the `window-mail` directory shifts
  the channel one level down and nothing refuses: `send` returns 0, `neighbors`
  reports zero, and the letter lands in a directory no reader opens. A send
  that reports success proves only that a file was written *somewhere*; read it
  back from the recipient's box or run `report`.

## Two confirmations, not one

`ack/` means the window **saw** the letter. `done/` means the addressee **closed**
the subject. Different events: read, and did. What the sender needs is "the
neighbour saw it", not "I sent it".

`report` separates the two. An unread letter is a delivery debt and `ack/`
clears it; `done/` records that the subject itself is finished. The ritual step
repeats an unread letter on every run of the addressee's window.

## The tool

The channel is driven by a small CLI with these commands (the helper script is
not carried in this release; the protocol below is the contract):

```
window_mail.py me                       my address and declaration state
window_mail.py register --as ROLE        declare a ROLE: address from the name, survives the window
window_mail.py register --as-window PATH declare a WINDOW: address from the path, dies with it
window_mail.py neighbors                live addressees (windows and roles)
window_mail.py inbox                    unread for me
window_mail.py send TO "subject" ["body"]
    [--kind request|notice|conflict|handover|info]
    [--priority urgent|high|normal|low] [--thread ID]
window_mail.py ack ID...                the window read the message
window_mail.py done ID...               the addressee closed the subject
window_mail.py report                   what of what I sent was delivered
window_mail.py ritual-lines             lines for the ritual step
window_mail.py --selftest               cells, including the negative ones
```

Common options: `--home DIR`, `--worktree PATH`, `--from ADDR` (checks only).
Exit codes: 0 a fact, 1 a debt or a mismatch, 2 a refusal with a named reason.

## Limits

- The step does not gate. Unread mail is a print; a neighbour may be absent, and
  its unread letter must not block a commit by the window that reads it.
- Mail is not a carrier for the human. The snapshot, an ADR and the journal keep
  their own homes.
- The address space is the machine. Two windows on another machine are not
  covered.
- The channel is voluntary; its absence is named (the count of foreign files is
  printed together with the reason a declaration was not read), not silent.
