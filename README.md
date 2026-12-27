# Dhaba Express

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
