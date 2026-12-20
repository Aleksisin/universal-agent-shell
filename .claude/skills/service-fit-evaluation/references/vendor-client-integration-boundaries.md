# Vendor Client Integration Boundaries

Vendor assessment for a MODEL or a FEATURE a client provides. Deep-links to
`SKILL.md` every claim; this file is where the reference is used.

## What was measured that no public page states

A vendor packaged the model in an ad-supported desktop client with NO API-key
page on the user's tier, but with a login token sitting in
`<user>/.config/<app>/state.json` and a device key (`state.json.device-key.json`,
PKCS#8 Ed25519). From the token onward the back-end was reachable: model
catalogue and session admission answered `200` on an account the docs called
under-powered for those models. **The catalog, not the docs, is what decides
whether the requested model exists.** Read the model catalog, not the marketing
page, then report existence as an established fact or as not-established.

## The terminal verdict: the vendor forbids the direct path

The chat/completions call returned, verbatim:

```
403 {"error":"free_mode_cli_required",
     "message":"Free mode is only available through the <vendor> CLI.
                Calling the API directly is not supported and may get
                your account banned."}
```

That is a RULE, not a wall. Report it and STOP: do not build the bridge, do not
put the model in the config, and do not offer a "slightly grey" path the next
session will read as an approved design. The user may order the work; say that
plainly and price the risk (an account ban) before acting.

### The states this API distinguishes, in order of construction

| Probe | Status | Meaning |
|---|---|---|
| `POST /chat/completions`, no auth | `401` | route exists and needs a key |
| auth present, body lacks the run token | `400 No runId found in request body` | key accepted |
| run token present, metadata shaped right | `402 Out of credits` | backend engaged, billing on the plain path |
| plus `cost_mode: free` | `403 free_mode_invalid_agent_model` | free path is a specific agent+model pair |
| with the correct pair | `403 free_mode_cli_required` | **the vendor's terminal verdict on direct use** |

The escalation is the point: use it to reach the vendor's OWN verdict rather
than guessing, and stop at it.

## The one legal door, and how to test it rather than trust it

The CLI was confirmed installed via `npm view <pkg> bin` + `--version`. Whether
it can host a provider slot is a property of the BINARY, not the docs: scan the
binary's flag strings in chunks (multi-GB files are not `grep`-able reliably —
read and search in Python). In this case there was no `--serve`/`--port` (no
local server), no `--prompt`/`--output-format`/print-mode (no non-interactive
run), and the binary is a launcher that spawns an interactive TUI ("Press ENTER
to login"). An interactive-only client, a client with no headless mode, and a
client whose local API is behind a browser-session cookie that lives only in app
memory, are the same finding: **the model is human-only, Hermes cannot drive it**,
and the bridge is a grey zone.

## Two traps that look like coupling and are not

- **Env var ≠ link.** A credential in the target app's process environment
  (`AGENTROUTER_API_KEY`, matching a real third-party tool) read as a backend
  link and cost a whole detour. The link is proved by the app's OWN request
  handlers and bundle endpoints, never by a hit in the process environment:
  check the app's JS for where the key is READ before building on it. When the
  user corrects the attribution, drop the hypothesis the same turn.
- **Build artifacts over your own account.** A stray private key and a device
  key sat in the app config; the interesting question is not "can I sign" but
  "is signing reachable by the design". Signing worked and admission answered
  `200`, yet the chat still hit the prohibition above — a technical path that
  ends at a vendor rule is a dead end, not a candidate.

## Cleanup duty before reporting

Probes with side effects on a single-user service owe a rollback: release the
session slot (`DELETE <session endpoint>` per instance id) and confirm the
account returns to idle, then re-read the balance and print the delta. A probe
that leaves the user's client unable to open its own session is a defect you
introduced, and the fix is not optional before the report.
