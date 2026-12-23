# ADR 0001: Single-pharmacy scope

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

This is a pharmacy e-commerce study. The previous directory name suggested a marketplace, although there were no requirements for multiple sellers.

## Decision

Use the BemFarma brand and local name `bemfarma`. Serve one pharmacy. The store owner manages inventory through the UI. Do not introduce sellers, payment splitting, or multiple stores in this scope.

## Alternatives considered

A marketplace and multiple branches were considered during the review and excluded from the current scope.

## Consequences

One commercial operation owns the inventory. Expanding to multiple stores requires revisiting inventory ownership, pricing, payments, and shipments. The directory was renamed; no Git repository or remote existed at the time of that rename.

## Implementation status

The scope and local name are recorded in the handoff; the backend is not implemented.

Amended on 2026-12-22: the backend is now partly implemented; the [README](../../README.md#project-status) lists the state of each context.
