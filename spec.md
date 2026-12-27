# Dhaba Express specification

## What the restaurant needs

Dhaba Express needs to take orders, show customers their progress, process waiting orders on two stoves, and report revenue once orders are delivered. Accounts and orders must persist across restarts. Display prices in rupees (`Rs`) and delivery estimates in minutes.

The delivery has two parts. The assessed Python CLI follows the supplied starter and accepts short commands. The web application adds a FastAPI backend using LangChain and LangGraph and a frontend built with HTML, CSS, and JavaScript. Both use the same business rules and SQLite store. The CLI contract remains the baseline for assessment. [Client brief](clientBrief.md) · [Technical requirements](techRequirements.md)

## Who uses it

| User | Capabilities |
| --- | --- |
| Customer | Register, sign in, browse the menu, place an order, and see the status of their own orders. |
| Kitchen operator | Start a batch of waiting orders and see each outcome and the batch delivery estimate. |
| Owner | View order counts, status breakdown, revenue, and the best-selling dish, with the same figures saved as JSON. |

Order placement and history require sign-in. Only chefs can view and process active tickets. Only owners can generate reports. Users choose their role at registration. Existing accounts are customers. Derive the user identity from the authenticated session and filter personal history by that identity in SQL.

## A complete order

1. Register with a unique username and a password of at least eight characters, or sign in with an existing account. Invalid credentials produce the same public error for an unknown username and an incorrect password.
2. Choose one or more distinct dishes with 1 to 20 units per dish. Each cart has one payment, status and total. Omission defaults to one. Confirm the generated order number, dish, quantity, and total. Explain invalid input without saving an order or ending the session.
3. Start a batch with `cook` or the corresponding web action. Select `placed` orders and persist each successful transition through `paid`, `cooked`, and `delivered`. Keep returned status values consistent with the database.
4. Allow up to three payment attempts with a two-second timeout per attempt. Mark exhausted orders `failed` and continue processing the other orders. At most two orders occupy a stove at once. Release the stove before delivery. Later batches select only `placed` orders, so completed and failed orders are left alone.
5. Fetch weather once per batch. Display 50 minutes when current rain is above zero and 30 minutes otherwise. If weather retrieval or parsing fails, log a warning and display 30 minutes. The estimate is informational.
6. Run `report` or its web equivalent. Display the sales report and save the same figures as valid JSON to the configured destination.

## Setup and constraints

Work in the copied `dhaba-starter` root. Preserve its layout, public signatures, dispatcher, commands, schema, configuration, and supplied tests. Review the config, logging, errors, and models modules before reviewing the eight implementation files and their tests. Use `uv sync`, Python 3.11 or later, and an ignored, untracked `.env` copied from `.env.example` if needed. The starter declares and imports `httpx2`.

Use SQLite, `argon2-cffi`, `asyncio`, the starter HTTP client, and pytest for the CLI baseline. Bind SQL parameters using `?` placeholders. Keep passwords, hashes, and secrets out of logs. Preserve supplied tests and follow them for exact output, configured report paths, and report edge cases. Record any actual conflict found during starter inspection.

## 1. Database | `database.py`

`connect()` is a context manager that opens `config.DB_PATH`, sets `sqlite3.Row` as the row factory, commits on success, rolls back and re-raises on error, and always closes the connection. Reuse the starter schema and initialization logic.

## 2. Decorators | `decorators.py`

`@command(name)` registers and returns the handler. `@async_timer` awaits its target, logs elapsed time, and preserves its result or exception. `@retry(times, on)` uses at most `times` attempts, logs matching failures, returns on success, re-raises the last matching failure, and propagates unrelated exceptions immediately. Wrappers preserve metadata with `functools.wraps` and forward positional and keyword arguments.

## 3. Accounts | `accounts.py`

Validate password length, hash with Argon2 before insertion, and map duplicate usernames to `UsernameTaken`. Look up usernames using bound SQL parameters and verify the stored hash. Raise `LoginFailed` with a consistent public message and chain verification errors where appropriate.

## 4. Menu and orders | `orders.py`

`get_menu()` maps dish names to the starter dish dataclasses. `place_order()` validates the dish and quantity before writing and raises `BadOrder` on invalid input. It stores the authenticated user ID, dish, quantity, price times quantity, and `placed` status, and returns the order with its generated ID. `orders_of()` filters by user ID in SQL. `all_orders()` yields orders individually. Retain the starter's status queries and updates, including `orders_with_status("placed")`.

## 5. External services | `services.py`

`take_payment(order)` calls the supplied `call_payment_company(order)` inside `asyncio.timeout(config.PAYMENT_TIMEOUT)`. Convert timeouts and connection failures to chained `PaymentFailed(order.id)` exceptions. Apply `@retry(times=3, on=PaymentFailed)` once.

`delivery_minutes(client)` uses the starter location and request settings to query Open-Meteo. Check the HTTP status before reading current rain. Preserve task cancellation and use the warning and 30-minute fallback for weather service, network, and parsing failures.

## 6. Concurrent kitchen | `kitchen.py`

`process_all()` loads the menu once and creates one shared `asyncio.Semaphore(config.STOVES)` with two permits and one async HTTP client with a five-second timeout. One `asyncio.TaskGroup` runs the weather lookup and one `process_order()` task per waiting order. Each order task catches exhausted `PaymentFailed` locally, persists `failed`, and returns. Successful tasks persist each transition and use the semaphore only during cooking. Use nonblocking waits and keep database transactions short so they do not span external calls. Return the batch and the weather result after the group completes.

## 7. Reporting and commands | `report.py` and `app.py`

| JSON field | Meaning |
| --- | --- |
| `orders` | Count of orders across all statuses. |
| `by_status` | Count by status, including failed orders when present. |
| `revenue` | Sum of totals for delivered orders only. |
| `best_seller` | Dish with the highest total quantity across delivered orders. Ties go to the dish with the earliest delivered order by order ID. The value is `null` when no orders are delivered. |

`build_report()` produces a summary that also works with an empty history. Print it and save matching JSON using the configured destination. Offload blocking file work from async handlers with `asyncio.to_thread`.

Keep the starter's help, menu, registration, and login behavior. Register `order <dish> [quantity]`, `my-orders`, `cook`, and `report` with `@command`, and call `session.require_user()` before work. Explicit nonnumeric quantities raise `BadOrder` before conversion. Dispatch with `handle()` and show friendly `DhabaError` messages while retaining useful diagnostic logs.

## Web application

| Component | Responsibility |
| --- | --- |
| FastAPI | Serve the web interface and expose menu, session, order, kitchen, and report actions. Validate inputs and outputs with Pydantic. Provide database access through a yield dependency where needed and map domain errors centrally. |
| LangChain | Use a runnable to normalize and validate supported web actions into a typed action and payload. Keep action mapping deterministic. |
| LangGraph | Route validated actions through a graph to the existing backend functions. Enforce authentication for protected actions and return typed results to FastAPI. Persist business state through the SQLite-backed functions. |
| HTML, CSS, and JavaScript | Provide menu browsing, account forms, order placement and confirmation, order history, kitchen controls, and the sales summary. Show pending, empty, success, and error states as appropriate. |

The proposed API contract is below. Sign-in establishes a server-managed session, and protected requests use its identity. Return response models that expose only the data needed by the interface.

| Endpoint | Access and result |
| --- | --- |
| `GET /menu` | Public menu with dish names and prices. |
| `POST /register` | Account creation result. |
| `POST /login`, `POST /logout` | Establish or end the browser session. |
| `GET /session` | Return the current signed-in username or `null`. |
| `POST /orders` | Customer order placement and confirmation. |
| `GET /orders/me` | Signed-in customer's own orders and statuses. |
| `POST /kitchen/cook` | Chef-only batch processing, per-order outcomes, and one delivery estimate. |
| `POST /reports` | Owner-only report generation, returning the summary that is saved as JSON. |

## Acceptance example

Start with empty order history. Register `sara`, enter a valid password, and sign in if the starter requires it. Run `order karahi`, `order chai 2`, `order pizza`, `my-orders`, `cook`, and `report`.

| Check | Expected result |
| --- | --- |
| Order totals | Karahi costs Rs 1,200 and two chai total Rs 160. A separate quantity check confirms three chai total Rs 240. |
| Validation | `pizza`, quantities `0` and `21`, and malformed quantities are rejected without inserting orders. Sara's session continues. |
| History | Sara sees both valid orders. A second customer sees neither in their own history. |
| Kitchen | Both orders are delivered in the successful run. The output shows 50 minutes in rain or 30 minutes in dry weather or on fallback. |
| Report | Two orders, two delivered, Rs 1,360 revenue, and chai as the best seller by units. The JSON matches the displayed figures. |
| Failed payment | A failed order appears in status counts, contributes zero revenue, and does not prevent a sibling order from reaching delivery. |

Repeat the workflow through the browser with equivalent inputs. Verify protected web actions reject unauthenticated requests, order history stays private across accounts, and the browser shows the backend's persisted order statuses, estimate, and report values.

## Delivery and final verification

Deliver the runnable CLI and web application in the starter repository, a README with setup and run instructions for both entry points, the GitHub repository link, and screenshots or a short video showing one complete order. Run milestone checks in order, then `uv run pytest` and the CLI walkthrough with `uv run main.py`. Verify the web workflow, JSON parity, persistence after restart, and that `.env` is untracked. Report actual test counts, changed files, and any checks that could not run.

| Assessment | Marks |
| --- | ---: |
| All 35 supplied tests pass and the CLI works end to end | 35 |
| Concurrent orders, two stoves, timeouts, and retries | 20 |
| Friendly errors and useful logs | 15 |
| Password hashing, safe SQL, and secret handling | 15 |
| Ability to explain any function | 15 |

## Optional work only on request

The selected bonus is interrupted-order recovery. Chefs can run `recover` in the CLI or `POST /kitchen/recover` in the browser. The action finishes `paid` and `cooked` orders using the recorded payment. A dedicated test covers recovery and confirms completed, failed, and newly placed orders are skipped.
