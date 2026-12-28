# Dhaba Express Online | Implementation plan

[Specification](spec.md) · [Task checklist](task.md) · [Client walkthrough](clientBrief.md#two-browser-acceptance-walkthrough)

## Prepare the Online starter

1. Use the supplied SMIT Dhaba Express Online Kit. Its API implementation lives in `app/` and its unmodified tests live in `online_tests/` so the original CLI test files can retain their names.
2. Integrate the Online assignment into this repository and the existing Dhaba Express app. Inspect the official starter as a reference before merging its contracts and supplied tests. Keep the current theme, browser layout, and assets. Use a separate local test database and keep deployment data out of automated checks.
3. Run `uv sync` from the Online starter once available. Prepare local settings from its environment example, generate a private signing key, and configure the provisioned staff account. Confirm secret files are ignored. Follow the starter and its tests when the slides leave details unspecified.

## Implement in milestone order

| Milestone | Implementation approach | Verification gate |
| --- | --- | --- |
| 1. Settings, database and startup | Initialize schema and seed menu at startup, provision staff, define scoped SQLModel sessions, and wire middleware, errors, static assets, and health. | `uv run pytest online_tests/test_1_setup.py -x` and check `/docs`. |
| 2. Pydantic schemas | Normalize usernames before pattern validation. Validate distinct order lines, address, note, and query filters. Define public models with the starter's serialization contract. | `uv run pytest online_tests/test_2_schemas.py -x`. |
| 3. Menu | Use `MenuFilter` as a query model, build the filtered SQLModel statement, return public dish models, and validate the detail ID. | `uv run pytest online_tests/test_3_menu.py -x`. |
| 4. Accounts and login | Add `pwdlib`, dummy-hash verification, signed JWTs, and current-user and staff dependencies. Make public signup create customers only. | `uv run pytest online_tests/test_4_auth.py -x`. |
| 5. Orders and cancellation | Fetch dishes together and write orders and lines in one transaction after validation. Add customer filters and a shared order-access dependency. Use a status-conditional cancellation update. | `uv run pytest online_tests/test_5_orders.py -x`. |
| 6. Kitchen and external services | Commit an atomic `placed → paying` claim before scheduling background work. Share the weather client and stove permits across batches within the single local app process. Run claimed orders in a task group and persist each transition. | `uv run pytest online_tests/test_6_kitchen.py -x`. |
| 7. Live status and sales | Add the authorized SSE route, staff sales endpoint, and starter page integration. Stream status changes with short-lived reads and close at terminal status. | `uv run pytest online_tests` with all 67 Online tests and complete the two-browser walkthrough. |

## Integration details

- **Claim and cancellation.** Use the starter's atomic claim helper if supplied. Process the IDs returned by the committed claim and schedule nothing for an empty claim. A failed or rolled-back claim must not start payment. Verify a concurrent cancel and claim cannot both succeed. Keep transactions short and independent of payment, cooking delays, and weather requests.
- **Background processing.** Use the lifespan HTTP client with a bounded weather request. Retry payment through the starter helper only, applying a fresh two-second timeout to each of up to three attempts. Mark exhausted orders failed inside their task. Hold a shared application-level semaphore permit only while a dish is cooking. Use a single worker for local assignment acceptance. Multi-worker coordination or durable job recovery would require separate deployment work.
- **Live browser behavior.** Use the supplied bearer-token request pattern for protected routes. Read SSE with the starter's authenticated streaming client or a a same-origin EventSource backed by an HttpOnly signed session cookie for the themed browser page. Keep tokens out of URLs. Check authorization before opening a stream and query status in fresh sessions until it changes or becomes terminal.
- **Reporting.** Aggregate counts by persisted status, sum stored totals for delivered orders, and compute best seller from delivered line quantities. Use deterministic fixtures to verify that failed and cancelled orders affect status counts but contribute no sales.

## Verification and submission

1. Run each milestone's supplied tests at its gate. Resolve failures against the starter contract without weakening the tests. Run all 67 tests in the Online starter before calling the assignment complete.
2. Use isolated data and two browser sessions to show signup, multi-dish ordering, kitchen acknowledgment, live progress, and sales. Also check controlled payment failure, early and late cancellation, overlapping kitchen requests, weather fallback, and access restrictions.
3. Restart locally to check SQLite persistence. Record actual tests passed and any checks that could not run. Provide Online setup and run instructions, the repository link, and registration-to-delivery screenshots or video. Check that no private configuration or SQLite data enters the handoff.
4. Treat bonus features and hosted deployment as separate follow-up work. Use the Online bonus list and a dedicated test if one is selected. Do not use the existing portfolio deployment as the Online verification environment.
