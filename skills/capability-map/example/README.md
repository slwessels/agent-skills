# Example shop: business capability map

Status on 2026-12-31. Built in total: 54%.

Built: the share of a part's rules and steps that have tested code. A half-built one counts half.

## Attract buyers (Customer, 60%)

| Part | Built | What is there |
|---|---|---|
| Catalogue | 90% | Pages and search work |
| Promotions | 30% | Discount codes only |

## Take orders (Core, 68%)

| Part | Built | What is there |
|---|---|---|
| Basket | 85% | Add, change and remove items |
| Payment | 50% | A stand-in provider |

Risks and defects:

- A slow payment reply can create a second order

## Fulfil orders (Core, 35%)

| Part | Built | What is there |
|---|---|---|
| Picking list | 70% | Printed list |
| Courier booking | 0% | Not started |

## Run the platform (Support, 60%)

| Part | Built | What is there |
|---|---|---|
| Build and deploy | 60% | Automatic tests, manual deploy |

## Open questions

- Q1 (Take orders): Which payment provider do we use? Until answered: A stand-in

## Decisions

- 2026-12-01 (All): One web app for buyers and staff.

## Business rules

- Take orders: An order is paid before it is picked.

## Key points

- Only made-up data is used.
