# Architecture

This is a map of the shipped repository, not a product specification. The short
version: a **job engine** runs durable work, a **behaviour harness** decides whether
a change behaves the same, an **agent loop** edits a copy of a target, and a
**local approval path** records a human decision without turning it into a model
success.

```mermaid
flowchart TB
  subgraph engine[Job engine — src/engine]
    API[enqueue / workflow API] --> Q[(jobs · workflows)]
    Q --> WK[workers with leases]
    WK --> SB[Sandbox: tar in, container, tar out]
    WK --> REC[Reconciler]
    REC --> Q
  end
  subgraph harness[Behaviour harness — src/harness]
    CASES[Case set + sha256] --> RUN[run_pass]
    OLD[old target] --> RUN
    NEW[new target] --> RUN
    RUN --> OBS[observations]
    OBS --> CMP[compare_sets]
    CMP --> VER[verdicts + report]
    CMP --> RULES[field projections / rules]
  end
  subgraph agent[Agent evaluation — src/agent]
    TASK[Frozen task] --> LOOP[plan/act/verify/reflect]
    LOOP <--> MODEL[model API]
    LOOP <--> TOOLS[WorkspaceToolbox]
    TOOLS --> HARNESS[harness + hidden gate + suite]
    LOOP --> STORE[(agent_runs · llm_calls)]
  end
  subgraph approval[Approval — local only]
    HAND[Handover.publish] -. explicit .-> SVC[ReviewService]
    SVC --> TABLES[(artifact · approvals · patch_log)]
    UI[HTMX review page] --> TABLES
  end
  TOOLS --> CAND[Candidate record]
  CAND -. not automatic .-> HAND
```

## Components

| component | path | owns |
| --- | --- | --- |
| job engine | `src/engine` | durable jobs, leases/fencing, workflows, retries, dead letters, sandbox lifecycle |
| behaviour harness | `src/harness` | cases, deterministic execution, observation projection, comparison rules, mutation evaluation |
| agent loop | `src/agent` | prompt assembly, tool calls, token accounting, terminal rules, durable call store |
| evaluation runner | `scripts/agent_eval.py` | 12 frozen tasks, per-task gate/suite, record writing |
| approval service | `src/engine/approvals.py` | sealed candidate, one decision, stale refusal, CAS append, expiry |
| review UI | `src/engine/review_ui.py` | localhost-only HTML, escaped diff, CSRF, CSP, D28 flags |

## Trust boundaries

1. **Model output is untrusted.** Tool arguments are parsed and bounded; patches pass
   allowed-path, size, AST, secret, entropy and copied-test checks before apply. The
   candidate is never executed on the host.
2. **The hidden gate lives outside the agent workspace.** A model cannot read its
   cases or edit the gate. The target suite is also outside the editable tree.
3. **The harness is fallible by construction.** Every report carries case hash,
   unsupported count, A/A noise and verdict counts; an unobserved value is
   `unsupported`, not equal.
4. **Approval is not execution.** The review service reads a sealed diff and appends
   a patch-log row; it does not run code or apply a patch to a workspace.
5. **Review is local.** The WSGI app checks `REMOTE_ADDR` is loopback, uses strict CSP,
   serves local HTMX/CSS, and requires a CSRF token on every POST.

## Failure states

| state | meaning |
| --- | --- |
| `gate_rejected` | a submitted patch changed behaviour outside the allowed patterns; not a model refusal |
| `suite_failure` | gate or target suite failed; recorded as failed, never accepted |
| `budget_exhausted` | token/call/time cap stopped the run; a patch may be absent or incomplete |
| `forced_terminal` | wrap-up window forced a terminal call; not a voluntary `give_up` |
| `candidate_incomplete` | D28 hand-over at the cap; visible in review, never accepted automatically |
| `finished_open_difference` | model submitted while a difference was open; shown as not a success |
| stale hashes | the bytes changed after review opened; decision refused |
| expired | seven days passed without a decision; no apply |

## What is deliberately not coupled

The evaluation runner writes its own JSONL record and never calls the review service.
That keeps the 20-run evaluation reproducible without a database approval row. The
bridge is `src/agent/handover.py`; it is a library call, not a background daemon.