# Dhaba Express | Technical requirements for Codex CLI

Read [clientBrief.md](clientBrief.md) for the user experience and acceptance example. Complete the existing Python CLI in place. Keep the starter layout, public signatures, commands, schema, configuration and supplied tests intact. Use the starter and tests to resolve details the slides leave open, such as report paths, tie handling and exact output formatting. Flag any actual conflicts.

## Setup and constraints

- Work from the extracted `dhaba-starter` root containing `main.py`, `pyproject.toml` and `tests/`. Inspect the repository first. If the kit is missing, identify what is missing before attempting to recreate its interfaces.
- Read the supplied config, logs, errors and models modules, then the eight implementation files and tests. Reuse existing dataclasses, exceptions, helpers and dispatcher.
- Run `uv sync`. Use the project's pinned Python version compatible with Python 3.11+ for `asyncio.TaskGroup` and `asyncio.timeout`. Copy `.env.example` to `.env` only if absent. Keep `.env` ignored and untracked.
- Use SQLite, argon2-cffi, asyncio, the starter's async HTTP client and pytest. The slides show `httpx2`. Verify the import against the starter dependencies before coding.
- Use SQL `?` placeholders with bound values. Never log passwords, hashes or secrets. Keep code readable enough to explain each function.
- Complete the seven milestones below in order. Run each check and correct failures before moving on. Do not weaken, skip or replace supplied tests.

## 1. Database | database.py

Implement `connect()` with `@contextmanager`. Open `sqlite3.connect(config.DB_PATH)`, set `row_factory = sqlite3.Row` and yield the connection for use in a `with` block. Commit on success. On an exception, roll back and re-raise. Always close in `finally`. Use the existing schema and initialization logic.

Check with `uv run pytest tests/test_1_database.py -x`.

## 2. Decorators | decorators.py

- `@command(name)` registers the handler under its command name for the existing dispatcher and returns the callable.
- `@async_timer` awaits the wrapped function, logs elapsed time and preserves its result or exception.
- `@retry(times, on)` awaits the function up to `times` total attempts. Return immediately on success. Log matching failures, re-raise the last one and let unrelated exceptions propagate immediately.
- Preserve metadata with `functools.wraps` on wrappers and forward positional and keyword arguments.

Check with `uv run pytest tests/test_2_decorators.py -x`.

## 3. Accounts | accounts.py

Implement registration and login. Reject passwords shorter than eight characters. Hash with Argon2 before storing the username and password hash. Map a duplicate username to `UsernameTaken`. Fetch users by parameterized username lookup and verify the stored hash. Raise `LoginFailed` with the same public message for unknown usernames and incorrect passwords. Chain verification errors where appropriate.

Check with `uv run pytest tests/test_3_accounts.py -x`.

## 4. Menu and orders | orders.py

- `get_menu()` returns a mapping from dish name to dish dataclass. Use existing menu data.
- `place_order()` validates the dish and integer quantity (1–20 inclusive) before writing. Raise `BadOrder` on invalid input. Calculate total from menu price multiplied by quantity. Save the authenticated user's ID, dish, quantity, total and initial status `placed`. Return the order with its generated ID.
- `orders_of()` filters by the current user's ID in SQL. `all_orders()` yields orders one at a time. Support the starter's status queries and updates, including `orders_with_status("placed")`.
- Verify that three chai at Rs 80 each total Rs 240. Reject 0, 21 and unknown dishes without inserting rows.

Check with `uv run pytest tests/test_4_orders.py -x`.

## 5. External services | services.py

Use the supplied payment helper. In `take_payment(order)`, await `call_payment_company(order)` inside `asyncio.timeout(config.PAYMENT_TIMEOUT)` with a two-second limit per attempt. Convert timeouts and connection failures to `PaymentFailed(order.id)` with exception chaining. Apply `@retry(times=3, on=PaymentFailed)` once. Do not add a second retry loop.

In `delivery_minutes(client)`, await the client's GET request to Open-Meteo using the starter's location and request settings. Check HTTP status and parse the current rain value. Return 50 for rain above zero and 30 otherwise. On weather service, network or parsing failure, log a warning and return 30. Preserve task cancellation.

Check with `uv run pytest tests/test_5_services.py -x`.

## 6. Concurrent kitchen | kitchen.py

1. In `process_all()`, fetch only placed orders and load the menu once. Create one shared `asyncio.Semaphore(config.STOVES)` with two permits and one async HTTP client with a five-second timeout.
2. In one `asyncio.TaskGroup`, start one weather task for the batch and one `process_order(order, menu[order.dish], stoves)` task per waiting order.
3. In each order task, await payment. Catch exhausted `PaymentFailed` locally, persist `failed` and return so sibling tasks continue. On success persist `paid`.
4. Use `async with stoves` around cooking only. Release the stove before delivery. Persist `cooked` and then `delivered` as each step finishes. Keep returned order objects consistent with the database. Use nonblocking waits and avoid holding a database transaction across network calls.
5. After the group finishes, return the batch and weather task result. Running `cook` again must leave completed and failed orders alone.

Check with `uv run pytest tests/test_6_kitchen.py -x`.

## 7. Reporting and commands | report.py and app.py

| Report field | Meaning |
| --- | --- |
| `orders` | Total number of orders across all statuses |
| `by_status` | Number of orders in each status |
| `revenue` | Sum of totals for delivered orders only |
| `best_seller` | Dish with the highest total quantity sold. Follow starter tests for eligible statuses, ties and empty reports. |

Build these values in `build_report()`. Print the report and save matching valid JSON to the configured destination. Use `asyncio.to_thread` for blocking file work in async handlers. Handle an empty history without crashing.

Keep the existing help, menu, registration and login behavior. Register these async commands with `@command`. Each must call `session.require_user()` before performing work.

| Command | Behavior |
| --- | --- |
| `order <dish> [quantity]` | Default to 1. Reject nonnumeric input with `BadOrder` before integer conversion. Place the order and show its confirmation. |
| `my-orders` | List only the signed-in customer's orders and statuses. |
| `cook` | Await the batch and display each outcome and the delivery estimate. |
| `report` | Display the sales summary and write the JSON file. |

Reuse `handle()` to dispatch commands and turn `DhabaError` into friendly messages. Check malformed input, missing login, failed payment and unavailable weather. Keep useful diagnostic logs without sensitive data.

## Final verification and handoff

Run `uv run pytest` for the full suite, then `uv run main.py` for the client brief walkthrough. Check the saved JSON against the terminal output. Verify persistence after restart and confirm `.env` is untracked. Report actual test counts, changed files and any checks that could not run. Document setup, commands and tests in README.md.

| Assessment | Marks |
| --- | ---: |
| All 35 supplied tests pass and the CLI works end to end | 35 |
| Concurrent orders, two stoves, timeouts and retries | 20 |
| Friendly errors and useful logs | 15 |
| Password hashing, safe SQL and secret handling | 15 |
| Ability to explain any function | 15 |

## Optional work only on request

For up to 10 bonus marks, implement one feature with a separate test. Options include cancellation before payment, staff-only cook and report access, a one-minute lockout after five wrong passwords, multiple dishes per order, or recovery of interrupted orders.

A later FastAPI migration could expose GET /menu and POST /orders, use Pydantic models, provide the database through a yield dependency and handle DhabaError centrally. Keep this separate from the assessed CLI.
