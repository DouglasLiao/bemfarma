# ADR 0009: Initial Python backend and a Go experiment through flags and Kustomize

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

There is interest in studying Go later without changing public module contracts or assuming unmeasured performance improvements.

## Decision

Keep Python initially. Prepare future implementation selection through `TRANSITIONS_BACKEND`, defaulting to `python`, configured per environment/deployment through Kustomize. The public contract resolves the adapter. Until Go exists and is validated, an unimplemented backend must prevent startup. Go will run in a separate process within the same repository/delivery unit; topology and protocol must be defined before activation.

## Alternatives considered

Immediately extracting transitions adds transactional boundaries. Per-request dynamic flags and an external flag service are unnecessary for the first increment. A sidecar is possible, not a chosen topology.

## Consequences

Kustomize provides configuration; the application interprets the flag. Reference the hashed ConfigMap in the future Deployment to trigger rollouts. RPC does not share database transactions. Start with pure calculations/queries; moving commands requires defining the complete transaction unit and its sole owner. Do not duplicate shadow mutations or blindly fall back after timeouts with possible commits. Activation requires measurements and contract/concurrency tests; switching commands must handle in-flight operations.

## Implementation status

The base and study overlay exist in deploy/kustomize and generate a ConfigMap with `TRANSITIONS_BACKEND=python`. Rendering was validated using `kubectl kustomize deploy/kustomize/overlays/study`. The backend settings (`config/environment.py`) validate `TRANSITIONS_BACKEND` at startup and reject values other than `python`. No Deployment, adapter resolution, or Go implementation exists; nothing was applied to a cluster.
