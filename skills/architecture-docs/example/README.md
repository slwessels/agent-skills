# Example web shop: architecture

This folder holds the architecture of the project in the C4 style: a few levels, each one zooming in on a box of the level above. `index.html` is the diagram page. This file says the same in words.

Depth: 4 (levels 1 to 4).

Last checked against commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678 on 2026-12-09

A made-up online shop.

## How to open the diagrams

- Double-click `index.html` to open it in your browser. Point at a box to see what it is and where it comes from. A box marked `zoom in` opens the next level; `Up one level` or the browser Back button goes up again.
- Or serve the folder and open the address it prints: run `python3 -m http.server` in this folder.
- GitHub shows the source of an HTML file, not the page. Open the file from your own computer or serve it.
- Nothing is loaded from the internet; the page is one file.

## Index

- Level 1: System context
- Level 2: Containers
- Level 3: Shop API parts
- Level 3: Web app parts
- Level 3: Worker parts
- Level 3: Search service parts
- Level 3: Shop database schema
- Level 4: Orders code
- Level 4: Catalogue code
- Level 4: Payments code
- Level 4: Shop pages code
- Level 4: Mailer code
- Level 4: Indexer code
- Level 4: Customers
- Level 4: Catalogue
- Level 4: Orders

## Level 1: System context

System context: the system, the people who use it and the other systems it talks to.

Parts:

- **Customer** (person, Person): Browses the shop and places orders.
- **Shop staff** (person, Person): Keeps products and stock up to date.
- **Web shop** (system, Software system): Sells products online: catalogue, orders, payments and emails. Opens: Level 2: Containers.
- **Payment provider** (external, External system): Takes card payments for orders.
- **Email service** (external, External system): Sends order emails to customers.
- **Courier** (external, External system): Collects parcels.

Connections:

- Customer to Web shop: browses, orders
- Shop staff to Web shop: manages stock
- Web shop to Payment provider: takes payments
- Web shop to Email service: sends emails
- Web shop to Courier: books deliveries

Sources:

- `README.md`
- `docs/staff.md`
- `src/`
- `src/api/payments.py`
- `src/worker/mailer.py`

## Level 2: Containers

Containers: the separately running or deployable parts and how they talk to each other.

Parts:

- **Customer** (person, Person): Browses the shop and places orders.
- **Web app** (container, Browser app): The pages the customer sees. Opens: Level 3: Web app parts.
- **Shop API** (container, Python service): Catalogue, orders and payments behind one interface. Opens: Level 3: Shop API parts.
- **Background worker** (container, Python process): Sends emails and other slow jobs from a queue. Opens: Level 3: Worker parts.
- **Shop database** (store, SQL database): Products, orders and customers. Opens: Level 3: Shop database schema.
- **Payment provider** (external, External system): Takes card payments for orders.
- **Email service** (external, External system): Sends order emails to customers.
- **Search service** (container, Search index): Lets buyers search the catalogue. Opens: Level 3: Search service parts.

Connections:

- Customer to Web app: browses shop
- Web app to Shop API: calls
- Shop API to Shop database: reads, writes
- Shop API to Payment provider: takes payments
- Shop API to Background worker: queues jobs
- Background worker to Shop database: reads, writes
- Background worker to Email service: sends emails
- Web app to Search service: searches

Sources:

- `README.md`
- `docs/plans/search.md`
- `src/api/main.py`
- `src/api/models.py`
- `src/api/payments.py`
- `src/web/`
- `src/worker/mailer.py`
- `src/worker/main.py`

## Level 3: Shop API parts

Components: the main building blocks inside one container.

Parts:

- **Request router** (component, URL routes): Maps each request to a handler. No code view: A route table only: it maps each address to a component.
- **Catalogue** (component, Product search): Lists and searches products. Opens: Level 4: Catalogue code.
- **Orders** (component, Order rules): Creates orders and checks stock. Opens: Level 4: Orders code.
- **Payments** (component, Payment client): Starts and confirms card payments. Opens: Level 4: Payments code.
- **Job queue** (component, Queue client): Hands slow work to the background worker. No code view: One call to a hosted queue; the Orders code view shows where it is used.
- **Shop database** (store, SQL database): Products, orders and customers.
- **Payment provider** (external, External system): Takes card payments for orders.

Connections:

- Request router to Catalogue: routes searches
- Request router to Orders: routes orders
- Orders to Payments: starts payment
- Orders to Job queue: queues emails
- Orders to Shop database: saves orders
- Catalogue to Shop database: reads products
- Payments to Payment provider: charges cards

Sources:

- `src/api/catalogue.py`
- `src/api/main.py`
- `src/api/models.py`
- `src/api/orders.py`
- `src/api/payments.py`
- `src/api/queue.py`

## Level 3: Web app parts

Components: the main building blocks inside one container.

Parts:

- **Shop pages** (component, Browser code): The catalogue, basket and checkout pages. Opens: Level 4: Shop pages code.
- **API client** (component, Generated code): Calls the Shop API. No code view: Generated from the API description; nothing written by hand.

Connections:

- Shop pages to API client: asks for data

Sources:

- `src/web/client.js`
- `src/web/pages.js`

## Level 3: Worker parts

Components: the main building blocks inside one container.

Parts:

- **Job reader** (component, Queue library): Takes the next job off the queue. No code view: The queue library's own loop; nothing of ours inside.
- **Mailer** (component, Python module): Writes and sends order emails. Opens: Level 4: Mailer code.

Connections:

- Job reader to Mailer: hands over jobs

Sources:

- `src/worker/mailer.py`
- `src/worker/main.py`

## Level 3: Search service parts

Components: the main building blocks inside one container.

Parts:

- **Indexer** (component, Python module): Keeps the search index up to date. Opens: Level 4: Indexer code.

Sources:

- `src/search/index.py`

## Level 3: Shop database schema

Components: the main building blocks inside one container.

Parts:

- **Customers** (component, 2 tables): customers, addresses Opens: Level 4: Customers.
- **Catalogue** (component, 2 tables): products, discount_codes Opens: Level 4: Catalogue.
- **Orders** (component, 3 tables): orders, order_lines, payments Opens: Level 4: Orders.

Connections:

- Orders to Customers: 2 foreign keys
- Orders to Catalogue: 2 foreign keys

Sources:

- `db.schema.json`

## Level 4: Orders code

Code: the classes or functions inside one component.

Parts:

- **place_order()** (component, Python function): Entry point: checks the basket, then runs the steps below.
- **check_stock()** (component, Python function): Refuses the order if an item is out of stock.
- **start_payment()** (component, Python function): Asks the payment module to charge the card.
- **save_order()** (component, Python function): Writes the order to the database.
- **queue_receipt()** (component, Python function): Puts a receipt email on the job queue.

Connections:

- place_order() to check_stock(): checks stock
- place_order() to start_payment(): starts payment
- place_order() to save_order(): saves order
- place_order() to queue_receipt(): queues receipt

Sources:

- `src/api/models.py`
- `src/api/orders.py`
- `src/api/payments.py`
- `src/api/queue.py`

## Level 4: Catalogue code

Code: the classes or functions inside one component.

Parts:

- **search_products** (component, Function): Finds products that match the words typed.
- **read_product** (component, Function): Returns one product with its price and stock.
- **products** (store, Database table): One row per product: name, price and stock.

Connections:

- search_products to products: queries by name
- read_product to products: reads one row

Sources:

- `src/api/catalogue.py`
- `src/api/models.py`

## Level 4: Payments code

Code: the classes or functions inside one component.

Parts:

- **start_charge** (component, Function): Asks the payment provider to charge the card.
- **record_result** (component, Function): Stores what the provider answered.
- **Payment provider** (external, External system): Takes card payments.

Connections:

- start_charge to Payment provider: sends charge
- start_charge to record_result: passes the answer

Sources:

- `src/api/payments.py`

## Level 4: Shop pages code

Code: the classes or functions inside one component.

Parts:

- **showCatalogue** (component, Function): Draws the product list.
- **showCheckout** (component, Function): Draws the basket and takes the order.

Connections:

- showCatalogue to showCheckout: opens checkout

Sources:

- `src/web/pages.js`

## Level 4: Mailer code

Code: the classes or functions inside one component.

Parts:

- **compose_receipt** (component, Function): Builds the receipt text for one order.
- **send_mail** (component, Function): Hands the email to the email service.

Connections:

- compose_receipt to send_mail: passes the text

Sources:

- `src/worker/mailer.py`

## Level 4: Indexer code

Code: the classes or functions inside one component.

Parts:

- **rebuild_index** (component, Function): Reads every product into the index.
- **update_product** (component, Function): Changes one product in the index.

Connections:

- rebuild_index to update_product: reuses

Sources:

- `src/search/index.py`

## Level 4: Customers

Code: the classes or functions inside one component.

Parts:

- **customers** (store, 4 columns): One row per buyer.
- **addresses** (store, 5 columns): Table addresses.

### customers

| Column | Type | Key |
|---|---|---|
| id | bigint | PK |
| email | text | unique |
| name | text |  |
| created_at | timestamp with time zone |  |

### addresses

| Column | Type | Key |
|---|---|---|
| id | bigint | PK |
| customer_id | bigint | to customers.id |
| line1 | text |  |
| city | text |  |
| postcode | text or empty |  |

Connections:

- addresses to customers: by customer_id

Sources:

- `db.schema.json`

## Level 4: Catalogue

Code: the classes or functions inside one component.

Parts:

- **products** (store, 5 columns): What the shop sells.
- **discount_codes** (store, 3 columns): Table discount_codes.

### products

| Column | Type | Key |
|---|---|---|
| id | bigint | PK |
| sku | text | unique |
| name | text |  |
| price_cents | integer |  |
| stock | integer |  |

### discount_codes

| Column | Type | Key |
|---|---|---|
| code | text | PK |
| percent | integer |  |
| ends_on | date or empty |  |

Sources:

- `db.schema.json`

## Level 4: Orders

Code: the classes or functions inside one component.

Parts:

- **orders** (store, 6 columns): One row per order, from basket to parcel.
- **order_lines** (store, 4 columns): Table order_lines.
- **payments** (store, 4 columns): Table payments.

### orders

| Column | Type | Key |
|---|---|---|
| id | bigint | PK |
| customer_id | bigint | to customers.id |
| address_id | bigint or empty | to addresses.id |
| discount_code | text or empty | to discount_codes.code |
| state | text |  |
| total_cents | integer |  |

### order_lines

| Column | Type | Key |
|---|---|---|
| order_id | bigint | PK, to orders.id |
| product_id | bigint | PK, to products.id |
| quantity | integer |  |
| price_cents | integer |  |

### payments

| Column | Type | Key |
|---|---|---|
| id | bigint | PK |
| order_id | bigint | to orders.id |
| provider_ref | text | unique |
| result | text |  |

Connections:

- order_lines to orders: by order_id
- payments to orders: by order_id

Sources:

- `db.schema.json`
