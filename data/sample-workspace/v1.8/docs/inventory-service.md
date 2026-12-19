---
source_version: 1.8
service: inventory-service
owner: synthetic-ops-team
---

# inventory-service

`inventory-service` owns stock levels for the synthetic catalogue. It exposes
reservation and release operations used by `checkout-service`.

## Reservation behavior

- Reservations are held for 15 minutes.
- A reservation is confirmed when checkout reports a successful authorization.
- Expired reservations are released automatically.
- Reservation calls are not retried by checkout; a failed reservation returns a
  retryable error to the caller.

## Latency budget

The reservation budget is 400 ms at p95. Inventory reads are served from a
local synthetic data set.
