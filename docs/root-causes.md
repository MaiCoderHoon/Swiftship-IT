# Root causes: the top 3 exceptions

These are the three single exceptions with the most money at risk, as of 15 Dec 2026 12:00 UTC. Written by `python -m api.documents`. Do not edit by hand.

## ORD-1046: late, not delivered, penalty $565.25

**What happened.** The shipment has not arrived. It is 32 hours late. The longest silence was 84 hours, between InTransit and Delayed. The carrier first reported a delay 10 hours after the promised time. The records do not say why the shipment was slow.

- Carrier: BAR
- Customer tier: Enterprise
- Promised: 14 Dec 2026 04:00 UTC
- Carrier event, PickedUp: 10 Dec 2026 02:00 UTC
- Carrier event, InTransit: 11 Dec 2026 02:00 UTC
- Carrier event, Delayed: 14 Dec 2026 14:00 UTC
- Delivery time: not delivered as of 15 Dec 2026 12:00 UTC
- Contracted amount: $172.00
- Invoiced: INV-5043 for $171.53
- Order value: $5,652.50
- Penalty: $565.25. The penalty rate is an assumption to confirm.

## ORD-1024: late delivery, penalty $399.80

**What happened.** The shipment arrived 19 hours late. The longest silence was 77 hours, between InTransit and Delayed. The carrier first reported a delay 2 hours before the promised time. The records do not say why the shipment was slow.

- Carrier: FFX
- Customer tier: Enterprise
- Promised: 10 Dec 2026 04:00 UTC
- Carrier event, PickedUp: 6 Dec 2026 02:00 UTC
- Carrier event, InTransit: 6 Dec 2026 21:00 UTC
- Carrier event, Delayed: 10 Dec 2026 02:00 UTC
- Carrier event, OutForDelivery: 10 Dec 2026 19:00 UTC
- Delivery time: 10 Dec 2026 23:00 UTC
- Contracted amount: $331.25
- Invoiced: INV-5022 for $331.02
- Refund claim: INV-5054 for $599.70, dated 14 Dec 2026. The report does not use refund claims yet.
- Order value: $3,998.00
- Penalty: $399.80. The penalty rate is an assumption to confirm.

## ORD-1003: late delivery, penalty $396.43

**What happened.** The shipment arrived 38 hours late. The longest silence was 63 hours, between InTransit and Delayed. The carrier first reported a delay 2 hours before the promised time. The records do not say why the shipment was slow.

- Carrier: BAR
- Customer tier: Standard
- Promised: 29 Nov 2026 06:00 UTC
- Carrier event, PickedUp: 25 Nov 2026 15:00 UTC
- Carrier event, InTransit: 26 Nov 2026 13:00 UTC
- Carrier event, Delayed: 29 Nov 2026 04:00 UTC
- Carrier event, OutForDelivery: 30 Nov 2026 16:00 UTC
- Delivery time: 30 Nov 2026 20:00 UTC
- Contracted amount: $189.75
- Invoiced: INV-5003 for $190.14
- Order value: $7,928.50
- Penalty: $396.43. The penalty rate is an assumption to confirm.
