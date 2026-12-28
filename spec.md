# Dhaba Express Online | Specification

[Client brief](clientBrief.md) · [Technical requirements](techRequirements.md#online-assignment) · [Implementation plan](plan.md) · [Task checklist](task.md)

## Scope and users

Deliver the course's Online assignment in the existing Dhaba Express app. Follow the FastAPI starter's SQLModel, SQLite, Pydantic, and API contracts while extending the current browser interface in the same theme. Use the supplied browser page as a client-contract reference. Visitors can browse the menu and create customer accounts. Customers can place and follow their own orders. Staff use an environment-provisioned account to start the kitchen, inspect orders, and see sales.

The original CLI and deployed portfolio demo are separate baselines. The demo uses Vercel, Supabase, cookie sessions, and self-selected Customer, Chef, and Owner roles. Its API and documented 42-test suite do not establish compliance with the Online assignment. The supplied Online kit is integrated through `app.main:app`. The 67 supplied tests are in `online_tests/`. The Online entry point shares the existing theme while using its own SQLite database and environment-provisioned staff.

## API contract

| Method and path | Access | Required behavior |
| --- | --- | --- |
| `GET /health` | Public | Confirm the app is running. |
| `GET /menu` | Public | Return available dishes sorted by name. Apply supplied maximum-price, spiciness, and search filters. Reject unknown filters. |
| `GET /menu/{dish_id}` | Public | Require a positive ID. Return `404` for a missing dish. Omit the internal availability field from public dish responses. |
| `POST /auth/register` | Public | Normalize the username before validation, create a customer, and return `409` for a duplicate username. |
| `POST /auth/token` | Public | Accept the OAuth2 password form and issue a signed JWT. Return the same `401` message for unknown usernames and incorrect passwords. |
| `GET /auth/me` | Signed in | Return the authenticated user's public details. |
| `POST /orders` | Customer | Validate the entire order, use database prices, and save one `placed` order with its lines. Return `201` with its public representation. |
| `GET /orders` | Customer | Return only the caller's orders newest first, with limit, offset, and status filters. |
| `GET /orders/{order_id}` | Order owner or staff | Return one order or `404` if missing or inaccessible. |
| `POST /orders/{order_id}/cancel` | Order owner or staff | Change `placed` to `cancelled`. Return `404` if missing or inaccessible and `409` if no longer `placed`. |
| `POST /kitchen/cook` | Staff | Atomically claim waiting orders as `paying` and return `202` with the number claimed. Process the claimed orders in the background. |
| `GET /orders/{order_id}/events` | Order owner or staff | Stream persisted status changes with SSE. Return `404` if missing or inaccessible. Close after a terminal status. |
| `GET /reports/sales` | Staff | Return order counts, status breakdown, delivered revenue, and best seller by delivered units. |

An order's owner is the customer who placed it. Reject customer calls to staff-only routes with `403`. Use `pwdlib` for password hashing and verification, including a dummy-hash check for missing accounts, and PyJWT for token signing and verification. Public registration cannot assign staff privileges. Keep secrets out of responses, logs, and Git.

## Order data and kitchen behavior

- Accept 1–10 distinct dish lines. Trim the address before checking its 10–200 character length and allow an optional note of up to 200 characters. Use the starter's line fields and quantity constraints. Include `item_count` in `OrderPublic` and follow the supplied tests for its exact semantics.
- Fetch all requested dishes in one query. Reject unavailable or unknown dishes with `400` and save nothing on invalid input. Calculate line prices and the order total from the database.
- Persist `placed → paying → paid → cooking → delivered`. Payment exhaustion moves `paying` to `failed`. Cancellation moves `placed` to `cancelled`. Claiming and cancellation must compete on the same persisted `placed` condition so only one can succeed.
- Use at most three payment attempts with a two-second timeout per attempt. A failed payment stops only the affected order. Share two stove permits across active kitchen work and hold a permit only while cooking. Display 50 minutes for rain and 30 for dry weather or a lookup failure.
- Authorize the SSE request before streaming, read status through fresh sessions, and stop at `delivered`, `failed`, or `cancelled`. Sales count orders in every status. Only delivered orders contribute revenue and dish quantities. Defer unspecified report details such as ties to the starter contract.

## Acceptance and handoff

| Scenario | Pass condition |
| --- | --- |
| Successful browser order | A customer orders one karahi and two chai with a valid address. With the sample prices, the total is Rs 1,360. Staff starts the kitchen and the customer sees saved progress without a manual refresh. Delivery adds the total to sales. |
| Failure and cancellation | One exhausted payment becomes `failed` while a sibling can reach `delivered`. An order cancelled before claim stays cancelled. A late cancellation returns `409`. Failed and cancelled orders contribute zero revenue. |
| Privacy and concurrency | Another customer gets `404` for private order details, cancellation, and SSE. A customer gets `403` for staff actions. Concurrent cook requests cannot claim the same order twice or exceed two active stoves. |
| Persistence and verification | Accounts and orders survive restart. All 67 supplied Online tests pass. The README, GitHub link, and screenshots or video document the Online flow. |

The Online rubric assigns 35 marks for functionality and the full suite, 15 for API design, 20 for security, 15 for async kitchen behavior, and 15 for explaining the code. One eligible Online bonus with a dedicated test can earn up to 10 additional marks. The earlier interrupted-order recovery bonus belongs to the original project record.
