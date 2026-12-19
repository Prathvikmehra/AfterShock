---
source_version: 1.8
service: checkout-service
owner: synthetic-platform-team
---

# checkout-service

`checkout-service` accepts checkout requests, validates the cart, reserves stock
through `inventory-service`, and authorizes payment through `payment-adapter`.
It is the only service that talks to the external payment provider, and it does
so through the adapter.

## Request flow

1. Validate the request and cart totals.
2. Call `inventory-service` to reserve stock.
3. Call `payment-adapter` to authorize the payment.
4. Confirm the order and release any unused reservation.

## Latency budget

The end-to-end checkout budget is 2500 ms at p95. The provider call is allowed
to consume most of that budget, but the total request must still return within
the caller's timeout.

## Timeout

The checkout timeout is configured in `config/services.yaml`. The current
snapshot configures **3000 ms**. The previous release used 8000 ms.

## Retry behavior

Checkout retries a failed payment authorization. The `payment-adapter` runbook
says a failed authorization is retried at most twice; see
`docs/payment-adapter.md`. The effective retry count comes from
`config/services.yaml`.

## Operational notes

- Incident INC-214: aggressive retries produced duplicate payment attempts.
- Every checkout attempt carries a synthetic correlation ID.
