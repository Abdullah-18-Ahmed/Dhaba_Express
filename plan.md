# Dhaba Express implementation plan

Implement and verify the assessed CLI in the existing starter first. Then add the FastAPI web application with LangChain, LangGraph, HTML, CSS, and JavaScript. The CLI and web interface will call the same domain functions for accounts, orders, kitchen processing, and reporting. [Specification](spec.md) · [Task checklist](task.md)

## What the restaurant needs and who uses it

Use one order contract for both interfaces. Customers choose one or more dishes, order 1–20 units each, and see their own order history. The kitchen operator starts a batch and sees individual outcomes and one estimate. The owner sees counts, delivered revenue, and the most-sold dish, with a matching JSON file. Signup sets the role. Chefs run the kitchen and owners run reports.

## Setup and constraints

1. Locate the extracted `dhaba-starter` root and confirm it includes `main.py`, `pyproject.toml`, and the supplied tests. The course kit's starter was copied into this workspace for implementation.
2. Read config, logging, errors, and models first, then inspect `database.py`, `decorators.py`, `accounts.py`, `orders.py`, `services.py`, `kitchen.py`, `report.py`, `app.py`, and their tests. Record the expected interfaces, schema, output, report path, and best-seller edge cases. Check the pinned Python version and the starter's async HTTP client import against its declared dependencies.
3. Run `uv sync`, prepare `.env` from `.env.example` only if needed, and verify that `.env` is ignored and untracked. Use the existing dispatcher, configuration, data types, and exceptions throughout implementation.

The starter and tests determine details the briefs leave open. Resolve any actual conflict before changing the affected public contract.

## CLI implementation milestones

Run each check after completing its row. Correct failures before starting the next milestone.

| Milestone | Implementation approach | Verification |
| --- | --- | --- |
| 1. Database | Complete the SQLite context manager and reuse the schema and initialization. Test successful commits, error rollback, and connection cleanup through the starter interface. | `uv run pytest tests/test_1_database.py -x` |
| 2. Decorators | Complete command registration, async timing, and retry. Preserve metadata, arguments, return values, and exception behavior. | `uv run pytest tests/test_2_decorators.py -x` |
| 3. Accounts | Use Argon2 and parameterized SQL for registration and login. Translate duplicates and authentication failures into the starter's domain errors. | `uv run pytest tests/test_3_accounts.py -x` |
| 4. Menu and orders | Validate dish and quantity before insert. Store the calculated total and initial status. Implement ownership-filtered history, order iteration, and status operations. | `uv run pytest tests/test_4_orders.py -x` |
| 5. External services | Wrap each payment attempt in a two-second timeout and use one retry decorator for up to three attempts. Parse current rain and implement the warning and 30-minute weather fallback. | `uv run pytest tests/test_5_services.py -x` |
| 6. Concurrent kitchen | Use one task group for weather and order tasks, a single five-second-timeout HTTP client, and a shared two-permit semaphore for cooking. Persist transitions and contain exhausted payment failures within the affected order task. | `uv run pytest tests/test_6_kitchen.py -x` |
| 7. Reporting and commands | Build the sales summary and JSON export, wire authenticated commands through the starter dispatcher, and verify friendly errors and empty history. Offload blocking file writes with `asyncio.to_thread`. | Run the starter reporting and command checks, then `uv run pytest`. |

Review the CLI implementation against the grading criteria before starting the web phase. Verify that transactions end before external calls, the stove is released before delivery, and a second batch ignores completed and failed orders. Check that logs contain actionable failures while keeping credentials, hashes, and secrets out of them.

## Web application implementation

1. **API and sessions.** Add FastAPI, LangChain, and LangGraph with the project's dependency workflow. Define Pydantic request and response models for the API contract in the specification. Use a yield dependency for scoped database access where needed and reuse the starter's database lifecycle. Do not retain database transactions across graph execution or external calls. Establish server-managed browser sessions and derive user identity from the authenticated session. Map `DhabaError` to consistent client-facing responses.
2. **Action routing.** Use a LangChain runnable to normalize typed API inputs into a supported action and payload. Use a LangGraph workflow to route that action to the existing domain function, check authentication before protected work, and return the result to the route. Bind order ownership to the session and reuse the CLI's validation and calculations. The planned actions are deterministic, so they can operate without model credentials.
3. **Batch execution and reports.** Coordinate concurrent kitchen submissions at the batch entry point so requests do not process the same orders twice or exceed two stoves. Verify the intended deployment's worker and process configuration against that requirement. Generate the displayed report and on-disk JSON from the same summary.
4. **Browser interface.** Serve the HTML, CSS, and JavaScript with the application. Wire the menu, account forms, order form, order confirmations, history, kitchen, and reporting to the API. Show actionable errors and current request status. Let customers refresh their history during a running kitchen batch to see persisted progress.
5. **Integration verification.** Exercise protected routes while signed out and with two accounts. Check invalid and omitted quantities, session termination, overlapping kitchen requests, payment failure, weather fallback, and report parity. Run the browser walkthrough and rerun the supplied CLI suite after integration.

## A complete order and acceptance example

| Scenario | Procedure and pass condition |
| --- | --- |
| Successful order and batch | Start with empty history. Register `sara` and sign in as needed. Place `order karahi` and `order chai 2`. Confirm Rs 1,200 and Rs 160. Run `cook`; both orders become delivered and the estimate appears. |
| Invalid input and ownership | Try `order pizza`, quantity `0`, quantity `21`, and a nonnumeric quantity. Verify that each attempt explains the issue and creates no order. Verify Sara sees her two valid orders and another account sees neither. |
| Sales report | Run `report`. Verify two orders, two delivered, Rs 1,360 revenue, and chai as best seller by units. Compare the printed summary to the saved JSON. Check empty history separately against the starter's expectations. |
| Payment failure | Use the supplied mock or test controls to fail payment for one order across all attempts while another succeeds. Verify the failed status remains visible, excludes the order total from revenue, and leaves the sibling order deliverable. |
| Delivery estimate | Exercise positive rain, zero rain, and unavailable weather. Verify estimates of 50, 30, and 30 minutes respectively, with a warning for fallback. |
| Browser and persistence | Repeat the walkthrough with equivalent browser actions. Restart the application and verify the customer can sign in and retrieve their persisted orders. |

## Delivery, final verification, and handoff

Run the full test suite with `uv run pytest` and the client brief walkthrough with `uv run main.py`. Confirm the browser flow, JSON parity, persistence after restart, and `.env` exclusion. Record actual test counts, changed files, and checks that could not run. Include setup, CLI and web start instructions, commands, and test steps in `README.md`. Provide the GitHub repository link and screenshots or a short video of a complete order.

| Assessment area | Review evidence | Marks |
| --- | --- | ---: |
| CLI correctness | All 35 supplied tests pass and the acceptance walkthrough succeeds. | 35 |
| Concurrency and reliability | Two-stove limit, payment timeout and retry behavior, and isolated payment failure. | 20 |
| Errors and logs | Friendly messages and useful operational diagnostics. | 15 |
| Account and data protection | Argon2 password hashes, bound SQL values, and appropriate secret handling. | 15 |
| Explainable implementation | Readable functions with clear responsibilities. | 15 |

## Optional work only on request

If a bonus is requested, select one of cancellation before payment, staff-only access, temporary login lockout, multiple dishes per order, or interrupted-order recovery. Add a dedicated test for the selected feature and rerun the baseline suite.
