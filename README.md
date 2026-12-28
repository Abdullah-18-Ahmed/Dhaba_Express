# Dhaba Express

## Run the Online assignment

The Online entry point uses the existing Dhaba Express theme with the course API. It adds delivery addresses and notes, menu filters, cancellation, a background kitchen, live order updates, and a staff sales report. Its SQLModel database and provisioned staff account are separate from the portfolio demo's Supabase data.

Install Python 3.12 or later and run `uv sync`. For first-time setup, copy [`.env.online.example`](.env.online.example) to `.env.online`. Generate a signing key with `uv run python -c "import secrets; print(secrets.token_hex(32))"`, save it under `SECRET_KEY`, and choose a `STAFF_PASSWORD` of at least eight characters before the first startup. Keep the configuration private. The staff user is created at first startup, and editing the password setting later does not change an existing account's hash.

```powershell
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the application](http://127.0.0.1:8000/) and [the API docs](http://127.0.0.1:8000/docs). Use a regular window for a customer and a private window for staff.

1. Create a customer account, add a Karahi and two Chai, enter a fictional delivery address, and place the order. The expected total is Rs 1,360. Open **My orders** to follow it.
2. In the private window, log in with the staff username and password from `.env.online` and select **Cook waiting orders**. The customer should see status updates and a delivery estimate. Open **Sales report** as staff.
3. Place another order and select **Cancel order** before staff starts it. It should stay cancelled when you run another batch. The sold quantity and revenue should exclude that order.
4. To exercise the payment failure path on local demo data, set `PAYMENT_FAIL_RATE=1` before restarting the server. Place and cook a fresh order, then confirm it becomes failed and contributes no revenue. Set the rate back to `0` for a predictable successful walkthrough or `0.2` for occasional simulated failure.

Run the 67 supplied Online tests with `uv run pytest online_tests`. The tests use a temporary database and simulated external services. Run the 42 CLI and portfolio tests separately with `uv run pytest tests`. See the [Online task checklist](task.md) for delivery status.

### Deploy the Online app on the existing Vercel project

1. In Supabase, open **Connect → Transaction pooler** and copy the URI on port 6543. Replace the password placeholder and percent-encode any reserved characters in the password. Vercel uses verified TLS with the bundled Supabase CA and disables prepared statements. [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. In the existing Vercel project, add the following variables to the Preview environment for the Online branch. Ensure automatic system environment variables are enabled so the app receives `VERCEL=1`.

   | Name | Value |
   | --- | --- |
   | `ONLINE_DATABASE_URL` | Supabase Transaction pooler URI |
   | `SECRET_KEY` | Private signing key of at least 32 characters |
   | `STAFF_USERNAME` | Username of the provisioned Online staff account |
   | `STAFF_PASSWORD` | That account's password |

   At first connection the Online app creates and seeds the private `dhaba_online` schema. It uses separate accounts and orders from the earlier portfolio schema and local SQLite database. If the staff account already exists there, use its current credentials. Setting a new environment password does not replace its hash.
3. Push the Online branch and open its **Preview** deployment. Check `/health` for `{"status":"ok","app":"Dhaba Express Online"}`, then follow the customer and staff walkthrough. Check order visibility, cancellation, delivery, and the revenue total. The hosted kitchen claims up to eight waiting orders per click and coordinates two stoves across workers. SSE connections refresh periodically within the function runtime limit. [Vercel preview and production deployments](https://vercel.com/docs/git)
4. After reviewing the preview, set the same required variables for Production, then merge into the project's production branch. Check the production URL before sharing it. Production will use the same Online schema if it points to the same Supabase project and database.

The hosted kitchen uses request-bound background work for the simulated portfolio workflow. A function stopped mid-batch can leave an order in an intermediate status. This version has no durable worker queue. [Vercel guidance on Python background jobs](https://examples.vercel.com/kb/guide/python-and-vercel-queues)

## Original CLI and portfolio demo

Dhaba Express is a restaurant ordering app with a Python CLI and a web interface. They share the same business rules and use SQLite by default. The web backend uses FastAPI, LangChain, and LangGraph. The frontend uses HTML, CSS, and JavaScript. Web action routing requires no model credentials.

## Setup

Install `uv` and Python 3.11 or later, then run these commands in the project directory. The implementation was verified with Python 3.12.3.

```powershell
uv sync
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

`.env` is optional and ignored by Git. The defaults are `dhaba.db` for accounts and orders, `dhaba.log` for application logs, and `report.json` for the latest sales report. Set `DB_PATH`, `LOG_FILE`, or `REPORT_PATH` in `.env` to use different paths. `WEATHER_URL`, `STOVES`, and `PAYMENT_TIMEOUT` keep their starter defaults.

## Web review

```powershell
uv run uvicorn dhaba.web_api:app --host 127.0.0.1 --port 8765 --workers 1
```

Open [Dhaba Express](http://127.0.0.1:8765/) in a browser on the same machine. Browser sessions last up to eight hours and are stored with accounts and orders in the configured database.

1. The opening page offers **Sign in** and **Sign up**. Click **Sign up**, choose **Customer**, and create an account. Existing accounts default to Customer.
2. Add one Karahi and two Chai. Check the total of Rs 1,360 and click **Place order** once. **My orders** should show one ticket with both dishes.
3. Open the account menu, sign out and create a separate **Chef** account. Check the quantities under **Waiting**, then click **Cook waiting orders**. **Recover interrupted orders** resumes paid or cooked orders.
4. Sign out and create a separate **Owner** account. Click **Generate report**. On an empty database after successful delivery, expect one order, Rs 1,360 revenue and Chai as best seller. Select **Export JSON** and compare the downloaded summary with the server copy in report.json.

Roles are self-selected at registration. Anyone who signs up can create a staff account. Each login uses the saved role. Guests can browse the public menu. The CLI and API enforce the same role restrictions. Payments are simulated and can fail after three attempts.

[Menu screenshot](docs/screenshots/01-menu.png) · [Completed kitchen batch](docs/screenshots/02-kitchen.png) · [Sales report screenshot](docs/screenshots/03-report.png)

## Deploy on Vercel with Supabase

1. In the local `.env`, set `MIGRATION_DATABASE_URL` to the Supabase Session pooler URI on port `5432` and `DATABASE_URL` to the Transaction pooler URI on port `6543`. Use the database password with URI encoding for reserved characters.
2. For a new Supabase project, run `uv run python -m scripts.migrate_supabase` to verify a dry run, then rerun it with `--apply` to import the local SQLite data. Run `uv run python -m scripts.prepare_supabase` to create session storage.
3. Import the GitHub repository in Vercel and choose **FastAPI** with the repository root as the Root Directory. Set **Production** environment variable `DATABASE_URL` to the Transaction pooler URI. Keep migration credentials and local database files out of the deployment.
4. Deploy and verify sign-in, a multi-dish customer order, chef processing, and an owner JSON export on the Vercel URL.

The portfolio demo permits self-registration for all three roles. The hosted kitchen processes up to eight orders per action. Repeat the action for remaining orders. Vercel receives application logs, and the owner's **Export JSON** action downloads the report in the browser.

## CLI review

```powershell
uv run main.py
```

| Command | What it does |
| --- | --- |
| `help` | List available commands. |
| `register <username> [customer/chef/owner]` / `login <username>` | Enter a password at the prompt. |
| `menu` | Show dishes and prices. |
| `order <dish> [quantity]` | Customers can also enter pairs such as order karahi 1 chai 2. |
| `my-orders` | Show the current customer's order history. |
| `cook` | Process waiting orders and display the delivery estimate. |
| `recover` | Resume interrupted orders marked paid or cooked. |
| `report` | Print the sales summary and save the matching JSON. |
| `quit` | Exit. |

For the brief walkthrough, register, run `order karahi`, `order chai 2`, and `order pizza`, then check my-orders. Log in as Chef to cook and Owner to report. `order pizza` should explain that the dish is unavailable and leave your two valid orders intact.

## Tests

```powershell
uv run pytest
uv run pytest tests/test_6_kitchen.py -x
```

The suite contains 35 supplied CLI tests, six web integration tests, and one interrupted-order recovery test. A successful test run reports 42 passes. The [task checklist](task.md) records the handoff status.

The live estimate uses weather data from [Open-Meteo](https://open-meteo.com/).

## Web assets

The browser loads photographs, the karahi logo, decorative trim and fonts from [the static asset directory](dhaba/web/assets/). The sign-in screen and menu banner use [feast.webp](dhaba/web/assets/feast.webp). The four menu items use individual WebP files named after their menu keys. Bricolage Grotesque and DM Sans are served locally with their license files.

The kitchen board refreshes automatically. It shows waiting tickets, orders being cooked or awaiting delivery, and up to 30 recent delivered or failed tickets. The owner view reads current totals without writing a file. **Generate report** and **Export JSON** both save a fresh summary. Export also downloads that same summary.

<details>
<summary>Food photography prompts (built-in ImageGen)</summary>

[Sign-in and banner image](dhaba/web/assets/feast.webp)

> Portrait orientation 4:5 full bleed editorial food photograph for a contemporary Pakistani restaurant. Directly overhead, an abundant, impeccably styled real Pakistani dhaba feast filling the composition. Hero at center slightly right is a rustic black iron karahi with two round handles, packed full of glossy rich fiery red tomato chicken karahi with fresh ginger matchsticks, a small scattering of cilantro and vivid whole green chilis. Large beautiful blistered golden tandoori naan in a woven basket enters from upper left, a hammered copper bowl of vibrant orange and white long grain chicken biryani with caramelized onions partially cropped bottom left, a small white bowl of yogurt raita at top right, sliced purple onions, lime wedges on a tiny blue painted ceramic saucer, tiny coriander sprigs, glint of a brass spoon, an elegant dark red and indigo traditional Sindhi ajrak printed cloth napkin draping in from lower right corner. Dark rich walnut plank table with breathing room between dishes. Delicious, refined editorial food styling, dramatic warm sunlight from upper left, beautiful shadows, high contrast with vivid yet realistic colors, lush photoreal textures, tack sharp details, mouthwatering, shot on a professional camera. Edge to edge food photography only, NO text, no people, no graphics, no collage or frames.

[Karahi](dhaba/web/assets/karahi.webp), [biryani](dhaba/web/assets/biryani.webp), [naan](dhaba/web/assets/naan.webp) and [chai](dhaba/web/assets/chai.webp)

> Wide 16:9 canvas. A single edge-to-edge restaurant menu photo sheet divided precisely into 2 columns and 2 rows of equal landscape photos. Four independent photographs exactly meeting in the middle with NO gaps, dividers, letters, watermarks or text. All four are overhead or slightly angled editorial photos, each entire dish centered with generous dark wooden table visible around it within its quadrant, slight red patterned Sindhi napkin detail. Each subject must be centered with ALL sides of vessel visible, 15 percent vertical padding for banner cropping. Beautiful warm natural window sunlight, rich shadows and matching Pakistani dhaba food styling, crisp photorealism.
> TOP LEFT: fully visible round black handled karahi with delicious chunky Pakistani chicken tomato curry with cilantro, ginger and green chili.
> TOP RIGHT: fully visible wide shallow antique brass platter heaped with vibrant saffron yellow and white long grain chicken biryani, fried onions, mint, fresh lemon wedges and a little bowl of raita beside it.
> BOTTOM LEFT: two or three golden buttered sesame naan flatbreads, delicious tan and dark charred blisters, piled in a shallow woven basket with a small metal bowl of melting butter on the side.
> BOTTOM RIGHT: slightly angled overhead close shot of a clear short glass teacup WITH HANDLE filled with creamy caramel chai on a saucer, green cardamom pods, cinnamon sticks, a steam wisp and two little biscuits. Enough space around every dish to see its silhouette clearly. Photographs only.

</details>
