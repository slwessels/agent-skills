# Example shop: business capability map

Reference as of 2027-01-02.

## Attract buyers (Customer)

Buyers find a product and see what it costs.

| Part | What it does |
|---|---|
| 1.1 Catalogue | Lists and searches products with their details. |
| 1.2 Promotions | Takes discount codes off the total. |

### 1.1 Catalogue

- **Product list**: Every product on sale, with price and picture.
- **Search**: Finds products by the words typed.

### 1.2 Promotions

- **Discount codes**: A code takes an amount off the total.
- **Validity**: A code works between its start and end date.

## Take orders (Core)

A buyer fills a basket and pays.

| Part | What it does |
|---|---|
| 2.1 Basket | Lets a buyer add, change and remove items and see the total. |
| 2.2 Payment | Takes the money through a payment provider. |

### 2.1 Basket

- **Change items**: Add, change the number or remove.
- **Total**: Shows the sum and any discount.

### 2.2 Payment

- **Card payment**: The payment provider takes the card details.
- **Confirmation**: The buyer sees the order number.

## Fulfil orders (Core)

Paid orders are picked and sent.

| Part | What it does |
|---|---|
| 3.1 Picking list | Gives staff the items to collect for paid orders. |
| 3.2 Courier booking | Books a courier for each packed order. |

### 3.1 Picking list

- **Paid orders**: Only paid orders reach the list.
- **Per shelf**: Items are grouped by where they are stored.

### 3.2 Courier booking

- **Booking**: One parcel per packed order.
- **Tracking**: The courier's number is kept on the order.

## Run the platform (Support)

The team releases changes safely.

| Part | What it does |
|---|---|
| 4.1 Build and deploy | Tests and releases each change. |

### 4.1 Build and deploy

- **Tests**: A change that fails a test is not released.
- **Release**: One step puts the new version live.

## Business rules

- Take orders: An order is paid before it is picked.

## Key points

- All names and data here are made up.
