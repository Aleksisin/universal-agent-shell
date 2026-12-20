---
description: Synchronize the snapshot with the tree
argument-hint: [scope]
---
# /sync — Synchronize the state

Compare `docs/handoff/state.md` with the tree: `git status --short`, the
last commit, open reservations and andon. Rewrite the snapshot entirely
with the current state only.

Do no analysis. State only: what is current, what is open, what diverges.
A divergence between the snapshot and the tree is named, never smoothed
over. This command is the one write to the snapshot allowed outside the
post-merge handoff, and it is followed by a consistency run.
