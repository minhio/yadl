# System Architecture Map

> Concise structural map for fast orientation (~60 lines max). Do not summarize individual classes—document only entrypoints, data flow, trust boundaries, and external dependencies.

## 1. Entrypoints & Runtime Topology
{{ENTRYPOINTS_SUMMARY}}

## 2. Core Request & Data Flow
```mermaid
flowchart LR
    Client["Client / Caller"] --> Entry["Entrypoint / Router"]
    Entry --> Domain["Domain Services"]
    Domain --> Store["Primary Data Store"]
```

## 3. Trust, Auth & Tenancy Boundaries
{{TRUST_BOUNDARIES}}

## 4. External Services & Integrations
{{EXTERNAL_SERVICES}}

## 5. Cross-Cutting Invariants
- Keep shared boundary contracts in one canonical module before domain logic executes.
- Update this map in the same changeset whenever an entrypoint, data store, trust boundary, or external integration is added or removed.
