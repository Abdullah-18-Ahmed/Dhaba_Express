# Dhaba Express Online | Client brief

## What the restaurant needs

Dhaba Express is taking its restaurant ordering system online. Customers should be able to order several dishes from a browser and see their order progress automatically. Staff should be able to start all waiting orders with one action, keep the two stoves busy, and see how much the restaurant earned from delivered orders.

Show prices in rupees (Rs) and delivery estimates in minutes. Keep accounts, orders and status changes in the database so customers can return to check their history.

## Who uses it

| User | What they need |
| --- | --- |
| Visitor | Browse the available dishes and register a customer account. |
| Customer | Sign in, put multiple dishes in one order, enter a delivery address and optional note, follow their own orders, and cancel an order while it is waiting. |
| Staff | Sign in with the restaurant's provisioned staff account, start waiting orders, follow individual orders, and view the sales report. |

## A complete online order

1. The customer registers and signs in. They add dishes and quantities to one order, enter a delivery address, and optionally leave a note. The confirmation shows the order number and the total calculated from current menu prices.
2. The order starts as `placed`. The customer can cancel it while it is still `placed`. Once the kitchen claims it, the cancellation is refused.
3. A staff member selects **Start cooking**. The page acknowledges the action promptly, and the kitchen processes the waiting orders in the background. Pressing the button again cannot claim or charge the same order twice.
4. The order moves through `paying → paid → cooking → delivered`. Save each status so the browser can update automatically. A paid order waits until one of the two stoves is free.
5. Payments are simulated and can fail. The kitchen tries up to three times, with at most two seconds per attempt. If the attempts are exhausted, only that order becomes `failed`. Other orders keep moving.
6. Show an estimate of 50 minutes in rain and 30 minutes otherwise. Use 30 minutes if weather data is unavailable. The sales report counts every order by status and uses delivered orders for revenue and best-selling dish.

## Two-browser acceptance walkthrough

Open two independent browser sessions, one for a customer and one for staff. Use fresh test orders so the results are easy to identify.

| Scenario | Customer browser | Staff browser and expected result |
| --- | --- | --- |
| Successful order | Register, sign in, and order one karahi and two chai with a valid address. For menu prices of Rs 1,200 and Rs 80 respectively, expect Rs 1,360. Keep the order open. | Select **Start cooking**. The customer page updates without a manual refresh and ends at `delivered` with an estimate. Confirm the order contributes its total to revenue. |
| Failed payment | Place a new order and keep it open alongside another waiting order. | Use a controlled payment failure for one order and success for the other. The first shows `failed` after three attempts and adds no revenue. The other can reach `delivered`. |
| Cancellation | Place another order and cancel it before staff starts cooking. | Start a batch after cancellation. The cancelled order stays `cancelled`, is excluded from processing, and adds no revenue. A cancellation request against an order already claimed by the kitchen is refused. |

Confirm that a second customer cannot read or follow the first customer's order. Confirm that a customer cannot start the kitchen or view the staff sales report.

## Online delivery

Hand in the GitHub repository link, a README with instructions to run the app, and screenshots or a short video of one order from registration to delivery. The Online starter supplies 67 tests for its seven milestones. Keep the private `.env` file out of the repository. See the [technical requirements](techRequirements.md#online-assignment) for the API and grading criteria.

## Current portfolio demo

The existing demo uses FastAPI, LangChain and LangGraph with a vanilla HTML, CSS and JavaScript interface, hosted on Vercel with Supabase PostgreSQL. It supports multi-dish orders, customer history, chef processing, and owner reports. Registration offers Customer, Chef and Owner roles, and the site uses cookie sessions.

The Online assignment calls for a provisioned staff account, bearer tokens, delivery addresses and notes, cancellation before the kitchen claim, a background kitchen action and live status streaming. The current demo's corresponding web flow uses dashboard polling and waits for a kitchen batch to finish. See the [implementation comparison](techRequirements.md#current-portfolio-demo) for details.

## Original CLI baseline

The following requirements apply to the original Python CLI assignment. They preserve its scope, walkthrough and assessment target.

### What the restaurant needs

Dhaba Express is a small restaurant with two stoves. Customers need to place orders and check their progress. The kitchen needs to process a batch without making everyone wait for one failed payment. The owner needs a sales report that counts revenue only when food has been delivered.

Build a terminal application that answers short commands in plain language. Save accounts and orders across restarts. Show prices in rupees (Rs) and delivery estimates in minutes.

### Who uses it

| User | What they need |
| --- | --- |
| Customer | Register, sign in, browse dishes, place an order and see only their own order history. |
| Kitchen operator | Start all waiting orders with one command and see each outcome plus today's delivery estimate. |
| Owner | Review order counts, status breakdown, revenue and the best-selling dish, with a JSON copy saved to disk. |

These describe how people use the program. In the required version, any signed-in user can run the kitchen and report commands. Staff-only access is an optional upgrade.

### A complete order

1. A customer registers with a unique username and a password of at least eight characters. Returning customers can log in.
2. The customer chooses one menu item and a quantity from 1 through 20. An omitted quantity means one. Show the order number, dish, quantity and total. Explain invalid input without saving an order or ending the session.
3. The kitchen runs `cook`. Each waiting order starts as `placed`. After successful payment it becomes `paid`, then `cooked`, then `delivered`. Save each change so the customer can check progress.
4. Allow up to three payment attempts of two seconds each. If all fail, mark that order `failed` and continue with the others. Only two dishes can cook at once.
5. Estimate 50 minutes in rain and 30 minutes otherwise. If live weather is unavailable, use 30 minutes and log a warning. These are estimates displayed to the user.
6. The owner runs `report` to see the results and save the same figures as JSON.

### Acceptance example

Start with an empty order history and the sample menu prices. Run the following commands, entering a password at the registration prompt. Sign in if the starter requires it.

```text
register sara
order karahi
order chai 2
order pizza
my-orders
cook
report
```

| Check | Expected result |
| --- | --- |
| Valid orders | One karahi costs Rs 1,200. Two chai cost Rs 160 together. |
| Unknown dish | The program explains that pizza is unavailable. The session continues with only two orders. |
| History | Sara sees both orders. Another customer sees neither in their own history. |
| Successful batch | Both orders show delivered. The estimate reflects weather or the fallback. |
| Report | Two orders, two delivered, Rs 1,360 revenue, and chai as best seller by units. The JSON agrees. |

Repeat with a payment failure. The failed order must remain visible in the status counts and contribute zero revenue.

### Delivery

Provide a runnable Python CLI in the starter repository, a README with setup and run instructions, a GitHub repository link, and screenshots or a short video of one complete order. All 35 supplied tests should pass. See the [original CLI technical requirements](techRequirements.md#original-cli-baseline) for implementation and verification.

A web interface, FastAPI migration and bonus features are outside this initial delivery.
