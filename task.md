# Dhaba Express Online | Task checklist

[Specification](spec.md) · [Implementation plan](plan.md) · [Technical requirements](techRequirements.md#online-assignment)

Mark an item `[x]` only after its Online implementation and verification are complete. These checkboxes track the Online assignment. The previously documented 42 tests cover the CLI and portfolio demo.

## Starter and setup

- [x] Obtain the official Online starter and identify its 67 supplied tests, supporting modules, and `app/static` browser page. Record any missing artifacts before implementation.
- [x] Integrate the Online features into the existing app and preserve its browser theme. Confirm the starter settings and test contracts. Keep test data isolated from the deployment and local secrets ignored and untracked.

## 1. Settings, database and startup

- [x] Configure pydantic-settings, SQLite initialization and menu seeding, yield-based session cleanup, and startup staff provisioning.
- [x] Verify that `GET /health` responds successfully and the existing sign-in page still loads.
- [x] Verify the Online starter's middleware, error responses, static assets, and startup. Inspect `/docs`.
- [x] Pass `uv run pytest online_tests/test_1_setup.py -x`.

## 2. Pydantic schemas

- [x] Implement username normalization, 1–10 unique dish lines, trimmed address and note validation, public response models, and strict menu query validation.
- [x] Pass `uv run pytest online_tests/test_2_schemas.py -x` independently of a running app or database.

## 3. Menu

- [x] Serve an available-only menu sorted by name with maximum-price, spiciness, and search filters. Implement positive-ID dish lookup, missing-dish `404`, and public output fields.
- [x] Pass `uv run pytest online_tests/test_3_menu.py -x`.

## 4. Accounts and login

- [x] Implement customer registration, duplicate-name `409`, `pwdlib` hashing, dummy-hash verification, OAuth2 form login, signed JWTs, and `GET /auth/me`.
- [x] Verify environment-provisioned staff, a uniform invalid-login `401`, and customer `403` responses on staff-only routes.
- [x] Pass `uv run pytest online_tests/test_4_auth.py -x`.

## 5. Orders and cancellation

- [x] Fetch requested dishes in one query, reject unknown or sold-out dishes, and persist a single order with totals computed from database prices.
- [x] Implement newest-first customer history with limit, offset, and status filters. Reuse ownership checks and return `404` for missing or inaccessible orders.
- [x] Cancel only `placed` orders with a conditional update. Verify a late cancellation returns `409`.
- [x] Pass `uv run pytest online_tests/test_5_orders.py -x`.

## 6. Payment, weather and kitchen

- [x] Atomically claim waiting orders as `paying`, return `202` with the count, and schedule only the claimed orders for background processing.
- [x] Use one lifespan weather client and verify 50 minutes for rain and 30 for dry weather or a lookup failure.
- [x] Use a task group, at most three two-second payment attempts, a shared two-stove limit, and persisted status changes. Verify that one exhausted payment does not stop sibling orders and overlapping cook requests cannot double-claim.
- [x] Pass `uv run pytest online_tests/test_6_kitchen.py -x`.

## 7. Live status and reporting

- [x] Stream authorized order status changes with SSE, fresh database sessions, and closure at `delivered`, `failed`, or `cancelled`.
- [x] Implement the staff sales report with counts for all statuses and delivered-only revenue and best seller. Connect the starter browser page to the Online API.
- [x] Pass `uv run pytest online_tests` with all 67 supplied Online tests and record the actual results.

## Acceptance and handoff

- [x] Complete the customer and staff walkthrough in separate browser sessions. Record a successful order, an isolated payment failure, and cancellation before claim. Verify live updates, order privacy, and persistence after restart.
- [x] Add Online setup and review instructions to the README and verify the private Online settings and database are ignored.
- [ ] Submit the updated project and walkthrough evidence through the course handoff.
- [ ] If an Online bonus is selected, implement one eligible feature and add a dedicated test. Keep this separate from the assessed baseline.

## Verification record

- All 67 supplied Online tests passed. The copied suite matches the course kit. All 42 existing CLI and portfolio tests passed separately.
- A two-session Microsoft Edge check exercised the shared theme, menu search, customer signup, multi-dish checkout, cancellation, a successful delivery alongside a simulated failure, and the staff report. The browser used the application through its ASGI test transport.
- A separate concurrency check verified late cancellation returns 409, overlapping kitchen batches peak at two active stoves, each order is claimed once, and accounts and orders remain available after app restart.
- Walkthrough evidence is saved as [the menu](docs/screenshots/online-menu.png), [order outcomes](docs/screenshots/online-order-results.png), and [the staff sales report](docs/screenshots/online-sales.png).
