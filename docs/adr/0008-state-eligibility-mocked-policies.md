# ADR 0008: Pharmacy state eligibility and mocked medication policies

- Status: Accepted
- Date: 2026-11-09
- Origin: architecture review of the [handoff](../../handoff-backend.md).

## Context

The study needs state-specific eligibility/pricing and pharmacist assessment without assuming a mock certifies legal compliance.

## Decision

Accept delivery only within the pharmacy's registered Brazilian state (UF). Derive the pricing state from the server-validated address; changes require revalidation. Validate applicable PMC by product/state and persist a snapshot. Keep prescriptions in prescription and use versioned mocked medication policies for requirements, retention, quantities, and CPF/time-window limits. Record decision reasons. Simulate the SNGPC adapter without real transmission.

## Alternatives considered

Choosing the pricing state independently from delivery violates the study rule. Inferring every prescription requirement from the package label alone does not represent medication-specific policies.

## Consequences

The state restriction is a project rule, not a claim of a universal tax prohibition. Data/scenarios must identify the origin and effective dates of the rules they represent; legal validation/updates for real use are outside this study. Missing-PMC policy and expiry margins are in ADR 0010.

## Implementation status

The catalog context stores PMC reference data per product and state with a named source and half-open effective periods, rejects overlapping periods, and exposes `get_applicable_pmc`. Accounts validates the address state (UF) and CEP. The pharmacy's state is configured as `PHARMACY_STATE` (default `SP`). The pricing context has a skeleton for delivery-state eligibility, PMC capping, versioned mocked medication policies, and quotes whose state comes from the customer's stored address; its tables exist, but the rules raise `NotImplementedError` and are not enforced yet.
