---
source_version: 1.8
service: payment-adapter
owner: synthetic-payments-team
---

# payment-adapter

`payment-adapter` is the only component that calls the external card provider.
It normalizes provider errors into a small set of internal results:
`authorized`, `declined` and `provider_unavailable`.

## Provider latency

Provider authorization requests can take up to **5 seconds**. The adapter does
not add its own queueing delay.

## Retry policy

A failed authorization is retried at most **twice**. The adapter surfaces the
final result to `checkout-service`, which owns the retry loop.

## Failure handling

- `declined` results are returned to checkout without a retry.
- `provider_unavailable` results are retried up to the documented limit.
- INC-214: retries after a slow response produced duplicate payment attempts.
