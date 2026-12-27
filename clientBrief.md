# Dhaba Express | Client brief

## What the restaurant needs

Dhaba Express is a small restaurant with two stoves. Customers need to place orders and check their progress. The kitchen needs to process a batch without making everyone wait for one failed payment. The owner needs a sales report that counts revenue only when food has been delivered.

Build a terminal application that answers short commands in plain language. Save accounts and orders across restarts. Show prices in rupees (Rs) and delivery estimates in minutes.

## Who uses it

| User | What they need |
| --- | --- |
| Customer | Register, sign in, browse dishes, place an order and see only their own order history. |
| Kitchen operator | Start all waiting orders with one command and see each outcome plus today's delivery estimate. |
| Owner | Review order counts, status breakdown, revenue and the best-selling dish, with a JSON copy saved to disk. |

These describe how people use the program. In the required version, any signed-in user can run the kitchen and report commands. Staff-only access is an optional upgrade.

## A complete order

1. A customer registers with a unique username and a password of at least eight characters. Returning customers can log in.
2. The customer chooses one menu item and a quantity from 1 through 20. An omitted quantity means one. Show the order number, dish, quantity and total. Explain invalid input without saving an order or ending the session.
3. The kitchen runs `cook`. Each waiting order starts as `placed`. After successful payment it becomes `paid`, then `cooked`, then `delivered`. Save each change so the customer can check progress.
4. Allow up to three payment attempts of two seconds each. If all fail, mark that order `failed` and continue with the others. Only two dishes can cook at once.
5. Estimate 50 minutes in rain and 30 minutes otherwise. If live weather is unavailable, use 30 minutes and log a warning. These are estimates displayed to the user.
6. The owner runs `report` to see the results and save the same figures as JSON.

## Acceptance example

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

## Delivery

Provide a runnable Python CLI in the starter repository, a README with setup and run instructions, a GitHub repository link, and screenshots or a short video of one complete order. All 35 supplied tests should pass. See [technical requirements](techRequirements.md) for implementation and verification.

A web interface, FastAPI migration and bonus features are outside this initial delivery.
