# Example shop: build progress

Internal. Status on 2027-01-02.

How it was counted: Built: the share of a part's rules and steps that have code with tests; a half-built one counts half.

Built: 54%. Tested: 34%.

## Parts

| Id | Part | Built | Tested | Gaps and notes |
|---|---|---|---|---|
| 1.1 | Catalogue | 90 | 85 | Pages and search work |
| 1.2 | Promotions | 30 | 0 | Discount codes only |
| 2.1 | Basket | 85 | 80 | Add, change and remove items |
| 2.2 | Payment | 50 | 40 | A stand-in provider |
| 3.1 | Picking list | 70 | 0 | Printed list |
| 3.2 | Courier booking | 0 | 0 | Not started; No courier is connected. |
| 4.1 | Build and deploy | 60 | - | Automatic tests, manual deploy |

## Journeys

| Step | Name | Status | Gaps and notes |
|---|---|---|---|
| buyer.browse | Browse the catalogue | Built |  |
| buyer.basket | Check the basket | Built |  |
| buyer.pay | Pay | Part built |  |
| buyer.confirm | Get confirmation | Built |  |
| buyer.track | Track the parcel | Designed, not built | The website promises tracking. It is not built. |
| buyer.return | Return an item | Not built | How many days does a buyer have? |

## Architecture

- containers/web: 80 
- containers/api: 60 
- containers/search: planned 

## Gaps

- Courier booking: No courier is connected.
- Take orders: A slow payment reply can create a second order
- Track the parcel: The website promises tracking. It is not built.
- Return an item: How many days does a buyer have?
- Web app: Which payment provider do we use?

## Open questions

- Q1 (Take orders): Which payment provider do we use?

## Decisions

- 2026-12-01: One web app for buyers and staff.

## Wording that does not match the rules

- Track every parcel live. Rule: Tracking is not built.
