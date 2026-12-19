# Synthetic commerce sample workspace

This directory is a **synthetic** multi-service commerce workspace used for local
development, ingestion tests and evaluation cases. It contains no real company
data, credentials, personal information or production configuration.

## Layout

```text
v1.8/                     # one immutable source-version snapshot
  docs/                   # Markdown architecture docs and runbooks
  openapi/                # OpenAPI specification
  config/                 # structured configuration
```

Every path is addressed as `v1.8/docs/...`. A new release is added as a new
`v1.9/` (or later) directory. Files inside an existing version are never edited
in place, so retrieval can answer "what did we know as of v1.8?".

## Services

| Service | Role |
|---|---|
| `checkout-service` | Accepts checkout requests and orchestrates payment and stock |
| `payment-adapter` | Wraps the external card provider |
| `inventory-service` | Reserves and releases stock |

## Planted evidence-ledger scenarios

| Type | Scenario | Where |
|---|---|---|
| `fact` | Provider authorization calls can take up to 5 seconds | `v1.8/docs/payment-adapter.md` |
| `inference` | The configured 3000 ms checkout timeout is shorter than the documented 5 s provider latency, so some valid requests may be retried | `v1.8/config/services.yaml` plus `v1.8/docs/payment-adapter.md` |
| `conflict` | The payment runbook says a failed authorization is retried at most twice; checkout configuration sets `max_retries: 3` | `v1.8/docs/payment-adapter.md` vs `v1.8/config/services.yaml` |
| `unknown` | No source states whether the payment adapter is idempotent | absent from every file in `v1.8/` |

## Changing the sample

- Keep every value synthetic.
- Never add real keys, tokens, hostnames or customer data.
- Add a new version directory instead of editing a published snapshot.
