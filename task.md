# Dhaba Express task checklist

Mark each item `[x]` when its work and verification are complete. Work through the seven CLI milestones in order. The web phase follows the CLI baseline. [Specification](spec.md) · [Implementation plan](plan.md)

## What the restaurant needs and who uses it

- [x] Confirm that customers can register, sign in, browse dishes, place orders, and see their own history. Verify chef-only kitchen access and owner-only reports.
- [x] Confirm that accounts and orders persist, prices display in `Rs`, estimates display in minutes, and revenue includes delivered orders only.

## Setup and constraints

- [x] Locate the extracted starter root and confirm it contains `main.py`, `pyproject.toml`, and `tests/`. Record missing starter components or conflicts before implementation.
- [x] Inspect configuration, logging, errors, models, the eight implementation files, and supplied tests. Record the schema, public interfaces, exact output, report path, best-seller eligibility and ties, and empty-report behavior.
- [x] Verify the pinned Python version and async HTTP client dependency and import. Run `uv sync`. Copy `.env.example` to `.env` if absent and confirm the file is ignored and untracked.

## 1. Database | `database.py`

- [x] Implement `connect()` with `@contextmanager`, `config.DB_PATH`, and `sqlite3.Row`. Commit on success, roll back and re-raise on error, and always close. Retain the starter schema and initialization.
- [x] Pass `uv run pytest tests/test_1_database.py -x`.

## 2. Decorators | `decorators.py`

- [x] Register and return handlers with `@command(name)`. Implement async timing and bounded retry with elapsed-time or failure logs, correct exception behavior, `functools.wraps`, and argument forwarding.
- [x] Pass `uv run pytest tests/test_2_decorators.py -x`.

## 3. Accounts | `accounts.py`

- [x] Validate the eight-character minimum, hash before saving with Argon2, and translate duplicate usernames to `UsernameTaken`. Use bound SQL parameters and keep credentials and hashes out of logs.
- [x] Verify the stored hash on login, use the same public `LoginFailed` message for both invalid credential cases, and preserve exception chaining where appropriate.
- [x] Pass `uv run pytest tests/test_3_accounts.py -x`.

## 4. Menu and orders | `orders.py`

- [x] Return the starter menu as a dish mapping. Validate dish and integer quantity from 1 to 20 before writes, compute the price times quantity, and return the persisted `placed` order with its generated ID.
- [x] Filter `orders_of()` by the signed-in user's ID in SQL, yield `all_orders()` one at a time, and support the starter's status queries and updates.
- [x] Verify three chai total Rs 240 and that quantities `0` and `21` and unknown dishes create no rows. Pass `uv run pytest tests/test_4_orders.py -x`.

## 5. External services | `services.py`

- [x] Implement payment with the supplied helper, a configured two-second timeout per attempt, one three-attempt retry decorator, and chained `PaymentFailed` errors for timeouts and connection failures.
- [x] Query Open-Meteo with the starter settings, check the HTTP status, and parse the current rain value. Return 50 minutes in rain and 30 otherwise. Log failures and fall back to 30 while preserving cancellation.
- [x] Pass `uv run pytest tests/test_5_services.py -x`.

## 6. Concurrent kitchen | `kitchen.py`

- [x] Load placed orders and the menu, create one two-permit semaphore and one five-second-timeout async HTTP client, and use a single task group for the weather and order tasks.
- [x] Handle exhausted payment failures within each order task and persist `failed` while sibling tasks continue. On success persist `paid`, `cooked`, and `delivered`, keeping returned order objects in sync.
- [x] Limit stove use to cooking and release the permit before delivery. Use nonblocking waits and short database transactions. Return the batch and estimate, and verify a later batch skips delivered and failed orders.
- [x] Pass `uv run pytest tests/test_6_kitchen.py -x`.

## 7. Reporting and commands | `report.py` and `app.py`

- [x] Build `orders`, `by_status`, delivered-only `revenue`, and unit-based `best_seller` with starter-defined eligibility, ties, and empty behavior. Display the summary and save matching JSON with `asyncio.to_thread` for blocking file work.
- [x] Register `order <dish> [quantity]`, `my-orders`, `cook`, and `report` as authenticated async commands. Default quantity to one, reject nonnumeric quantities before conversion, and display confirmations, statuses, batch outcomes, and the estimate.
- [x] Preserve help, menu, registration, login, and `handle()` behavior. Verify friendly domain errors for malformed input and missing login, continued sessions, and diagnostics for failed payment and weather fallback.
- [x] Run the starter's reporting and command checks, then pass `uv run pytest` and record the supplied test count.

## Web application | FastAPI, LangChain, and LangGraph

- [x] Add FastAPI, LangChain, and LangGraph using the starter's dependency workflow and compatible versions. Preserve the assessed CLI entry point.
- [x] Define typed API requests and responses, session handling, authentication checks, and centralized `DhabaError` responses. Implement the menu, account, order, kitchen, and report endpoints in the specification.
- [x] Implement deterministic action normalization with LangChain and action routing with LangGraph. Invoke the shared backend functions and enforce authorization before protected work.
- [x] Coordinate overlapping web kitchen requests so the same waiting order is not processed twice and the two-stove limit holds.
- [x] Build and connect the HTML, CSS, and JavaScript interface for menu, sign-in, ordering, history, kitchen, and reports. Provide pending, empty, success, and error states where relevant.
- [x] Check the web endpoints and browser flow, including authentication, privacy across accounts, invalid quantities, duplicate kitchen submissions, batch outcomes, and matching report JSON. Rerun the CLI suite after integration.

## A complete order and acceptance example

- [x] Start with empty history and run `uv run main.py`. Register `sara`, sign in if needed, and place `order karahi` and `order chai 2`. Verify Rs 1,200 and Rs 160 respectively.
- [x] Run `order pizza` and verify it leaves only two orders. Run `my-orders` as Sara and a second customer to check that their histories are isolated.
- [x] Run `cook` and `report`. Verify both orders are delivered, the estimate is correct for the weather or fallback, and the CLI and JSON agree on two orders, two delivered, Rs 1,360 revenue, and chai as best seller.
- [x] Exercise a failed payment and a successful sibling order in the same batch. Confirm the failed order remains visible in order history and report status counts and adds zero revenue. Verify weather fallback separately.
- [x] Repeat the acceptance workflow through the browser and verify accounts and orders after restart.

## Delivery, final verification, and handoff

- [x] Confirm all 35 supplied tests pass without skipping or modifying them. Review concurrency, timeouts, retries, friendly errors, logs, password hashing, bound SQL, secret handling, and code readability against the assessment criteria.
- [x] Verify `.env` is ignored and untracked. Document setup, CLI and web startup, commands, and tests in `README.md`.
- [ ] Provide the GitHub repository link. The configured GitHub CLI credentials were rejected.

## Optional work only on request

- [x] Implement and separately test interrupted-order recovery for paid and cooked orders.

## Verification record

- All 42 tests passed, including all 35 supplied tests and seven additional tests. The supplied files match the course kit. The CLI walkthrough verified order isolation, failed weather fallback, matching JSON, and restart persistence.
- Desktop and mobile browser checks exercised the FastAPI app through its ASGI test transport. The managed environment denied TCP loopback requests. Uvicorn startup and the local listening socket were verified separately.
- The course starter was copied into this workspace. Implementation updates are in `dhaba/database.py`, `dhaba/decorators.py`, `dhaba/accounts.py`, `dhaba/orders.py`, `dhaba/services.py`, `dhaba/kitchen.py`, `dhaba/report.py`, `dhaba/app.py`, `dhaba/config.py`, and `dhaba/errors.py`. Web files are `dhaba/web_api.py`, `dhaba/web_flow.py`, and the HTML, CSS, JavaScript, and hero image in `dhaba/web/`.
- Setup and handoff updates are in `.env.example`, `.gitignore`, `pyproject.toml`, `uv.lock`, `README.md`, `spec.md`, `task.md`, and `plan.md`. The added tests are `tests/test_web.py` and `tests/test_recovery.py`.
- Screenshots show the menu, the completed batch, and the report. [Menu](docs/screenshots/01-menu.png) · [Kitchen](docs/screenshots/02-kitchen.png) · [Sales report](docs/screenshots/03-report.png)

- [x] Save signup roles and enforce access in the CLI, API and browser.
- [x] Combine multiple dishes into one order, payment and delivery with per-dish sales counts.
