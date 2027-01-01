# Example web shop: architecture

This folder holds the architecture of the project in the C4 style: a few levels, each one zooming in on a box of the level above. `index.html` is the diagram page. This file says the same in words.

Depth: 4 (levels 1 to 4).

Last checked against commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678 on 2026-12-09

A made-up online shop. Built shows the share of each part's steps that have tested code.

## How to open the diagrams

- Double-click `index.html` to open it in your browser. Point at a box to see what it is and where it comes from. A box marked `zoom in` opens the next level; `Up one level` or the browser Back button goes up again.
- Or serve the folder and open the address it prints: run `python3 -m http.server` in this folder.
- GitHub shows the source of an HTML file, not the page. Open the file from your own computer or serve it.
- Nothing is loaded from the internet; the page is one file.

A claim the code could not prove is marked [UNVERIFIED].

## Index

- Level 1: System context
- Level 2: Containers
- Level 3: Shop API parts
- Level 4: Orders code

## Level 1: System context

System context: the system, the people who use it and the other systems it talks to.

Parts:

- **Customer** (person, Person): Browses the shop and places orders.
- **Shop staff** (person, Person): Keeps products and stock up to date.
- **Web shop** (system, Software system): Sells products online: catalogue, orders, payments and emails. Opens: Level 2: Containers.
- **Payment provider** (external, External system): Takes card payments for orders.
- **Email service** (external, External system): Sends order emails to customers.
- **Courier** (external, External system): Collects parcels. [UNVERIFIED] The link to the courier was not found in the code.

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

Last checked against commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678 on 2026-12-09

## Level 2: Containers

Containers: the separately running or deployable parts and how they talk to each other.

Parts:

- **Customer** (person, Person): Browses the shop and places orders.
- **Web app** (container, Browser app): The pages the customer sees. Built: 80%. Open: Which payment provider do we use?.
- **Shop API** (container, Python service): Catalogue, orders and payments behind one interface. Built: 60%. Opens: Level 3: Shop API parts.
- **Background worker** (container, Python process): Sends emails and other slow jobs from a queue.
- **Shop database** (store, SQL database): Products, orders and customers.
- **Payment provider** (external, External system): Takes card payments for orders.
- **Email service** (external, External system): Sends order emails to customers.
- **Search service** (container, Planned service): Will let buyers search the catalogue. Planned, not built. Built: 0%.

Connections:

- Customer to Web app: browses shop
- Web app to Shop API: calls
- Shop API to Shop database: reads, writes
- Shop API to Payment provider: takes payments
- Shop API to Background worker: queues jobs
- Background worker to Shop database: reads, writes
- Background worker to Email service: sends emails
- Web app to Search service: will search

Sources:

- `README.md`
- `docs/plans/search.md`
- `src/api/main.py`
- `src/api/models.py`
- `src/api/payments.py`
- `src/web/`
- `src/worker/mailer.py`
- `src/worker/main.py`

Last checked against commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678 on 2026-12-09

## Level 3: Shop API parts

Components: the main building blocks inside one container.

Parts:

- **Request router** (component, URL routes): Maps each request to a handler.
- **Catalogue** (component, Product search): Lists and searches products.
- **Orders** (component, Order rules): Creates orders and checks stock. Opens: Level 4: Orders code.
- **Payments** (component, Payment client): Starts and confirms card payments.
- **Job queue** (component, Queue client): Hands slow work to the background worker.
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

Last checked against commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678 on 2026-12-09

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

Last checked against commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678 on 2026-12-09
