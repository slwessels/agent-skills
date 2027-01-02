# Traceability matrix

Made by trace_check.py. Do not edit.

| Capability | Requirement | Journey steps | Tests | State |
|---|---|---|---|---|
| 1.1 Catalogue | REQ-CAT-1 A buyer can find a product in the catalogue. | buyer.browse | tests/buyer.spec.ts:5 | written |
| 1.2 Promotions | REQ-CAT-2 A discount code lowers the total. |  |  | NONE (skipped: Promotions are not in the first release) |
| 2.1 Basket | REQ-ORD-1 The basket shows each item and the total. | buyer.basket | tests/buyer.spec.ts:10 | written |
| 2.2 Payment | REQ-ORD-2 An order is paid before it is picked. | buyer.pay, buyer.confirm | tests/buyer.spec.ts:15 | written |
| 3.1 Picking list | REQ-FUL-1 Staff can print a picking list for paid orders. |  |  | NONE (skipped: Checked by hand until the staff screen exists) |
| 3.2 Courier booking | REQ-FUL-2 Staff can book a courier for a packed order. |  |  | NONE |
| 3.2 Courier booking | REQ-FUL-3 A buyer can follow their parcel. | buyer.track |  | NONE |
| 3.2 Courier booking | REQ-FUL-4 A buyer can ask to return an item. | buyer.return |  | NONE |
| 4.1 Build and deploy | none |  |  | NONE (skipped: Checked by the deploy pipeline, not by a requirement) |
