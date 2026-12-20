# Provenance

Date: 2026-12-20. Shell version: 0.1.0.

This shell is a derivative work assembled from the service layer of a private
source project and from a shared skills library. Nothing here is claimed as
original where it is not.

## Sources

| Source | What was taken |
|---|---|
| The source project (private, AGPL-3.0-only) | the shape of the rulebook (`AGENTS.md`), the adapter model (`.claude/`, `.codex/`), the hooks' design, the consistency contour's idea and its check catalog, the pre-commit ritual, the acceptance gate, the governance gate (`risk_engine/`, `policy/`), the handoff layer and its guides (`docs/handoff/rules.md`, `docs/guides/parallel-work.md`, `window-mail.md`, `environments-map.md`, `codex-adapter.md`, `coding-standards.md`, `eol-canon.md`, `verification-tools.md`, `consistency-checks.md`, `artifact-registry.md`, `invariants-map.md`), the ADR format |
| A shared skills library (private) | the general skills carried into `.claude/skills/`, translated and condensed to English |

The source project is licensed AGPL-3.0-only, and this shell is a derivative of
it, so it is licensed AGPL-3.0-only as well.

## What was generalised

- Names: project-prefixed role and skill names lost the prefix; domain names
  do not appear in the shell's carriers.
- Paths: local absolute paths were replaced by relative paths from the
  repository root; no local user path or machine name remains.
- Rules: the universal rule was kept; project-specific incident narration was
  dropped. Where an incident carried the reason for a rule, it is summarised
  as the measured class, not as the story.
- Checks: the source contour had twenty-one checks over a monorepo; the shell
  keeps ten that make sense for any repository (the list is in
  `docs/guides/consistency-checks.md`).
- Governance: the registry is plain JSON (`policy/invariants.json`) read with
  the standard library.
- Handoff: the snapshot/journal split and its rotation stay; the project's
  domain counters, phase numbering and merge queue do not.
- Skills: the universal library was translated and condensed to English;
  project-specific references and machine paths were removed.

## What was excluded

- The source project's domain: methodology, pipeline, collector, panel,
  learning plane and data.
- The merge queue and the release contour that depends on it.
- Machine-specific scripts (temp/scratch cleanup, git-config guards, scheduled
  jobs) tied to one host.
- Domain skills that only make sense inside the source project, and oversized
  skills that would not be readable in a general library.

## Language

All normative documents, skills, scripts and reports of the shell are in
English. The public history was rebuilt on 2026-12-20: no non-English text and
no local traces remain in the history.

## License

AGPL-3.0-only, as the source (`LICENSE`). In short: you may use and modify
this software, but if you run a modified version as a network service, its
source must be made available under the same license.

## Repository

Public GitHub repository: `https://github.com/Aleksisin/universal-agent-shell`
(published 2026-12-20).
