# Dhaba Express Online | Technical requirements

## Online assignment

The Online starter provides the browser page, supporting modules and 67 tests. The slides specify 12 files to complete across seven milestones. Use the supplied starter and its tests for details the slides leave open, such as unspecified response fields and exact validation messages. The original CLI assessment and the deployed portfolio demo have separate contracts.

See the [client brief](clientBrief.md) for the browser walkthrough and acceptance scenarios.

### Starter architecture

- Serve the supplied HTML and JavaScript from `app/static`. The page calls the API with `fetch()`, sends the signed bearer token on protected requests, and consumes a live order-status stream.
- Use FastAPI routers for menu, authentication, orders, kitchen and reports. Use Pydantic schemas at the HTTP boundary and SQLModel models and sessions for the SQLite database. Define shared dependencies such as `SessionDep`, `CurrentUser`, `StaffUser` and `WeatherClient`.
- Reuse the starter's models, errors, logging, retry helper, simulated payment company and static page. Keep input validation and authorization at the API boundary and persist order state in the database.
- Load settings with pydantic-settings. For local setup, copy `.env.example` to `.env` if needed, generate a private `SECRET_KEY`, and configure the staff account through environment settings. Keep secrets out of version control and logs.

### API and access

In this table, **order owner** means the customer who placed that order. The Online starter grants staff access as specified below. The deployed demo's **Owner** dashboard role is a separate concept.

| Method and path | Access | Contract | Milestone |
| --- | --- | --- | ---: |
| `GET /health` | Public | Report that the app is running. | 1 |
| `GET /menu` | Public | List available dishes sorted by name, with optional filters. | 3 |
| `GET /menu/{dish_id}` | Public | Validate a positive dish ID and return `404` if the dish is missing. | 3 |
| `POST /auth/register` | Public | Create a customer account. Return `409` for a duplicate username. | 4 |
| `POST /auth/token` | Public | Accept the OAuth2 password form and return a signed access token. Return `401` for invalid credentials. | 4 |
| `GET /auth/me` | Signed in | Return the current user's public details. | 4 |
| `POST /orders` | Customer | Validate and create a multi-dish order with a server-calculated total. Return `201`. | 5 |
| `GET /orders` | Customer | List the customer's orders newest first, with limit, offset and status filtering. | 5 |
| `GET /orders/{order_id}` | Order owner or staff | Return the order or `404` if it is missing or inaccessible. | 5 |
| `POST /orders/{order_id}/cancel` | Order owner or staff | Cancel a `placed` order. Return `404` if inaccessible and `409` if it is too late to cancel. | 5 |
| `POST /kitchen/cook` | Staff | Atomically claim waiting orders, schedule background processing and return `202` with the number claimed. | 6 |
| `GET /orders/{order_id}/events` | Order owner or staff | Stream saved status changes via SSE. Return `404` for missing or inaccessible orders. | 7 |
| `GET /reports/sales` | Staff | Return order counts, status breakdown, delivered revenue and best seller by delivered units. | 7 |

### Milestones and checks

| Milestone | Starter files | Verification command |
| --- | --- | --- |
| 1. Settings, database and startup | `config.py`, `database.py`, `main.py` | `uv run pytest tests/test_1_setup.py` |
| 2. Pydantic schemas | `schemas.py` | `uv run pytest tests/test_2_schemas.py` |
| 3. Menu | `routers/menu.py` | `uv run pytest tests/test_3_menu.py` |
| 4. Accounts and login | `security.py`, `routers/auth.py` | `uv run pytest tests/test_4_auth.py` |
| 5. Orders and cancellation | `routers/orders.py` | `uv run pytest tests/test_5_orders.py` |
| 6. Payment, weather and kitchen | `services.py`, `kitchen.py`, `routers/kitchen.py` | `uv run pytest tests/test_6_kitchen.py` |
| 7. Live status and reports | `routers/orders.py`, `routers/reports.py` | `uv run pytest` with all 67 supplied Online tests |

#### 1. Settings, database and startup

In `init_db()`, create the SQLite parent directory if needed, initialize the SQLModel tables, and seed the menu if it is empty. Run initialization and `ensure_staff_account()` during app startup. Provide a yield-based `get_session()` dependency that closes the SQLModel session on exit. Wire the starter middleware, centralized error handling and `/health` in `main.py`. Use `uv run fastapi dev` and open `/docs` to inspect the running API after setup.

#### 2. Pydantic schemas

Normalize the username before applying the `UserCreate` pattern. `OrderCreate` accepts 1–10 order lines, rejects repeated dish IDs, trims the address before checking its 10–200 character length, and accepts an optional note of up to 200 characters. `OrderPublic` reads from model attributes and adds `item_count`. `MenuFilter` rejects unknown filters. Keep schema tests independent of the app and database.

#### 3. Menu

Use `Annotated[MenuFilter, Query()]` to parse list filters. Start with available dishes, apply each supplied filter for maximum price, spiciness or search, and sort by dish name. Validate the detail path with `Path(ge=1)`. Use `DishPublic` to omit the internal `available` field.

#### 4. Accounts and login

Use `pwdlib` for password hashing and verification. `authenticate()` looks up the normalized username and verifies against `DUMMY_HASH` when no account exists to reduce timing differences. Unknown users and wrong passwords receive the same `401` response. Use OAuth2 bearer authentication and PyJWT to issue and verify signed access tokens. Resolve the caller through `get_current_user()`. Public registration creates customers. The staff account comes from environment settings, and `require_staff()` returns `403` for customers.

#### 5. Orders and cancellation

Load all requested dishes in one query. Reject unknown or sold-out dishes as `BadOrder` with `400` and validate the complete request before saving. Calculate each line and the order total from database prices. A client-supplied price must never affect the total.

Use an ownership dependency for order detail, cancellation and streaming. Keep the ownership check and the state restriction distinct. A missing order or another customer's inaccessible order returns `404`. For an authorized cancellation, update the status only if it is still `placed` so cancellation and kitchen claiming cannot both succeed.

#### 6. Payment, weather and kitchen

- In one atomic database operation, claim the waiting `placed` orders and move them to `paying`. Schedule `process_all()` with FastAPI `BackgroundTasks` only for those claimed orders. Return `202` immediately with the claimed count. A repeat request must never claim or charge the same order twice.
- Use one shared weather HTTP client for the application lifespan. Read precipitation from Open-Meteo. Use 50 minutes when it rains, 30 otherwise, and 30 if the weather lookup fails.
- Run claimed orders concurrently in an `asyncio.TaskGroup`. Use the starter retry helper to allow at most three total payment attempts with a two-second timeout on each. Catch exhausted `PaymentFailed` in the affected order task, save `failed`, and let siblings continue.
- After payment, save `paid` and wait for a permit from a shared two-permit semaphore. Save `cooking` while using a stove, release the permit when finished, then save `delivered` with the delivery estimate. Persist each transition so clients can see it.

#### 7. Live status and sales reporting

Stream order status with Server-Sent Events (SSE). Use the starter's `current_status()` helper with a fresh session for each read. Emit status changes and stop after sending `delivered`, `failed` or `cancelled`. The stream uses the same order access rules as the detail endpoint.

The sales response contains `orders`, `by_status`, `revenue` and `best_seller`. Count every order in the first two fields. Sum stored totals for delivered orders only and count delivered line quantities by dish to determine the best seller. Verify the full workflow in the supplied web page.

### Verification and handoff

Use the starter's isolated database, fake weather API and deterministic payment substitute for automated checks. Run one milestone at a time and use `-x` to stop at the first failure when diagnosing an issue. The slides show `E       assert (201 == 201 and 1 == 1200)` as a **teaching example** of trusting a client-provided price of 1. It illustrates why the database should determine the total of 1200. It does not document a failure in this repository.

Run all 67 Online starter tests, then demonstrate one complete order from registration to delivery. Check that another customer's order returns `404`, a late cancellation returns `409`, repeat cook requests cannot double-claim, one payment failure leaves siblings running, and the SSE stream stops at a terminal status. Submit the GitHub link, run instructions in the README, and a short video or screenshots of the walkthrough. Confirm `.env` is untracked.

| Online assessment | Marks |
| --- | ---: |
| All 67 tests pass and the app works from registration to delivery | 35 |
| API methods and status codes, schemas and clear error messages | 15 |
| Hashed passwords, signed tokens, order privacy, staff-only actions and secret handling | 20 |
| Background kitchen work, two stoves, time limits and retries | 15 |
| Ability to explain any selected file without AI | 15 |
| One eligible bonus with a dedicated test | +10 |

**Online bonus options.** Staff menu creation and editing via `POST /menu` and `PATCH /menu`, dish photos with `UploadFile`, a one-minute lockout after five wrong passwords, customer–kitchen chat over WebSockets, or the menu exposed as an MCP tool with `app.mcp()`.

**Optional extensions.** The slides list hosted PostgreSQL for a Vercel deployment (with Neon as an example), Docker, a Next.js frontend with CORS, Alembic migrations, and refresh tokens. These are separate extension ideas.

## Current portfolio demo

The current repository uses FastAPI, LangChain and LangGraph with a vanilla HTML, CSS and JavaScript frontend. Local mode uses SQLite, while the Vercel deployment uses Supabase PostgreSQL. Its [README](README.md#tests) documents a 42-test suite. The 67 tests above belong to the Online starter.

| Area | Current demo | Online requirement |
| --- | --- | --- |
| Identity and authorization | Self-selected Customer, Chef and Owner roles, Argon2 passwords and server-side cookie sessions. Chef handles kitchen actions and Owner sees reports. | Public customer registration, environment-provisioned staff, and signed OAuth2 bearer tokens. Staff can cook and see reports. |
| Menu and orders | `GET /menu`, multi-dish `POST /orders`, and `GET /orders/me`. | Menu filters and detail route, plus delivery address, optional note, paginated order history, authorized detail and cancellation. |
| Kitchen | A lock guards batch processing. The request waits for the result and uses `placed → paid → cooked → delivered` on success. | Atomically claim orders as `paying`, return `202` and process in the background. Save `cooking` while a stove is occupied. |
| Updates and reports | Dashboard polling and owner reporting at `/reports/overview`. | Authorized SSE at `/orders/{order_id}/events` and staff sales reporting at `/reports/sales`. |

## Original CLI baseline

The following requirements preserve the original CLI assignment, its 35 supplied tests, and its separate scoring and bonus options.

Read [Original CLI baseline](clientBrief.md#original-cli-baseline) for the original CLI user experience and acceptance example. Complete the existing Python CLI in place. Keep the starter layout, public signatures, commands, schema, configuration and supplied tests intact. Use the starter and tests to resolve details the slides leave open, such as report paths, tie handling and exact output formatting. Flag any actual conflicts.

### Setup and constraints

- Work from the extracted `dhaba-starter` root containing `main.py`, `pyproject.toml` and `tests/`. Inspect the repository first. If the kit is missing, identify what is missing before attempting to recreate its interfaces.
- Read the supplied config, logs, errors and models modules, then the eight implementation files and tests. Reuse existing dataclasses, exceptions, helpers and dispatcher.
- Run `uv sync`. Use the project's pinned Python version compatible with Python 3.11+ for `asyncio.TaskGroup` and `asyncio.timeout`. Copy `.env.example` to `.env` only if absent. Keep `.env` ignored and untracked.
- Use SQLite, argon2-cffi, asyncio, the starter's async HTTP client and pytest. The slides show `httpx2`. Verify the import against the starter dependencies before coding.
- Use SQL `?` placeholders with bound values. Never log passwords, hashes or secrets. Keep code readable enough to explain each function.
- Complete the seven milestones below in order. Run each check and correct failures before moving on. Do not weaken, skip or replace supplied tests.

### 1. Database | database.py

Implement `connect()` with `@contextmanager`. Open `sqlite3.connect(config.DB_PATH)`, set `row_factory = sqlite3.Row` and yield the connection for use in a `with` block. Commit on success. On an exception, roll back and re-raise. Always close in `finally`. Use the existing schema and initialization logic.

Check with `uv run pytest tests/test_1_database.py -x`.

### 2. Decorators | decorators.py

- `@command(name)` registers the handler under its command name for the existing dispatcher and returns the callable.
- `@async_timer` awaits the wrapped function, logs elapsed time and preserves its result or exception.
- `@retry(times, on)` awaits the function up to `times` total attempts. Return immediately on success. Log matching failures, re-raise the last one and let unrelated exceptions propagate immediately.
- Preserve metadata with `functools.wraps` on wrappers and forward positional and keyword arguments.

Check with `uv run pytest tests/test_2_decorators.py -x`.

### 3. Accounts | accounts.py

Implement registration and login. Reject passwords shorter than eight characters. Hash with Argon2 before storing the username and password hash. Map a duplicate username to `UsernameTaken`. Fetch users by parameterized username lookup and verify the stored hash. Raise `LoginFailed` with the same public message for unknown usernames and incorrect passwords. Chain verification errors where appropriate.

Check with `uv run pytest tests/test_3_accounts.py -x`.

### 4. Menu and orders | orders.py

- `get_menu()` returns a mapping from dish name to dish dataclass. Use existing menu data.
- `place_order()` validates the dish and integer quantity (1–20 inclusive) before writing. Raise `BadOrder` on invalid input. Calculate total from menu price multiplied by quantity. Save the authenticated user's ID, dish, quantity, total and initial status `placed`. Return the order with its generated ID.
- `orders_of()` filters by the current user's ID in SQL. `all_orders()` yields orders one at a time. Support the starter's status queries and updates, including `orders_with_status("placed")`.
- Verify that three chai at Rs 80 each total Rs 240. Reject 0, 21 and unknown dishes without inserting rows.

Check with `uv run pytest tests/test_4_orders.py -x`.

### 5. External services | services.py

Use the supplied payment helper. In `take_payment(order)`, await `call_payment_company(order)` inside `asyncio.timeout(config.PAYMENT_TIMEOUT)` with a two-second limit per attempt. Convert timeouts and connection failures to `PaymentFailed(order.id)` with exception chaining. Apply `@retry(times=3, on=PaymentFailed)` once. Do not add a second retry loop.

In `delivery_minutes(client)`, await the client's GET request to Open-Meteo using the starter's location and request settings. Check HTTP status and parse the current rain value. Return 50 for rain above zero and 30 otherwise. On weather service, network or parsing failure, log a warning and return 30. Preserve task cancellation.

Check with `uv run pytest tests/test_5_services.py -x`.

### 6. Concurrent kitchen | kitchen.py

1. In `process_all()`, fetch only placed orders and load the menu once. Create one shared `asyncio.Semaphore(config.STOVES)` with two permits and one async HTTP client with a five-second timeout.
2. In one `asyncio.TaskGroup`, start one weather task for the batch and one `process_order(order, menu[order.dish], stoves)` task per waiting order.
3. In each order task, await payment. Catch exhausted `PaymentFailed` locally, persist `failed` and return so sibling tasks continue. On success persist `paid`.
4. Use `async with stoves` around cooking only. Release the stove before delivery. Persist `cooked` and then `delivered` as each step finishes. Keep returned order objects consistent with the database. Use nonblocking waits and avoid holding a database transaction across network calls.
5. After the group finishes, return the batch and weather task result. Running `cook` again must leave completed and failed orders alone.

Check with `uv run pytest tests/test_6_kitchen.py -x`.

### 7. Reporting and commands | report.py and app.py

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

### Final verification and handoff

Run `uv run pytest` for the full suite, then `uv run main.py` for the client brief walkthrough. Check the saved JSON against the terminal output. Verify persistence after restart and confirm `.env` is untracked. Report actual test counts, changed files and any checks that could not run. Document setup, commands and tests in README.md.

| Assessment | Marks |
| --- | ---: |
| All 35 supplied tests pass and the CLI works end to end | 35 |
| Concurrent orders, two stoves, timeouts and retries | 20 |
| Friendly errors and useful logs | 15 |
| Password hashing, safe SQL and secret handling | 15 |
| Ability to explain any function | 15 |

### Optional work only on request

For up to 10 bonus marks, implement one feature with a separate test. Options include cancellation before payment, staff-only cook and report access, a one-minute lockout after five wrong passwords, multiple dishes per order, or recovery of interrupted orders.

A later FastAPI migration could expose GET /menu and POST /orders, use Pydantic models, provide the database through a yield dependency and handle DhabaError centrally. Keep this separate from the assessed CLI.
