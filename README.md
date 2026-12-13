# Seatly

**Event ticket booking kata** · Paladugu Nandith Kumar

Seatly lets people discover upcoming events, reserve tickets and cancel before the start time. Organizers manage inventory and see the value of confirmed bookings. The React and TypeScript interface talks to a FastAPI REST service backed by an on-disk SQLite database.

[Try the public demo](https://seatly-events-nk.fondzebu256.chatgpt.site) · [Run locally](#run-the-demo) · [Screenshots](#screenshots) · [API](#api) · [Test report](docs/TEST-REPORT.md) · [My AI Usage](#my-ai-usage)

![Seatly discovery page with upcoming concerts, sport, comedy and conferences](docs/screens/discover.jpg)

## Run the demo

Use Python 3.11 or 3.12 with pip and venv. A fresh Git clone also needs Node.js 22 or 24 and npm. The optional local ZIP includes the compiled interface, so running that copy only requires Python. The initial dependency installation requires internet access.

If you received the Git bundle, clone it in a terminal from the folder containing the file.

```sh
git clone PaladuguNandithKumar.bundle Seatly
cd Seatly
```

If you received the local ZIP, extract it and open a terminal inside the `Seatly` folder. Start the application from the project root.

**Windows**

```powershell
py -3.11 demo.py
```

Use `py -3.12 demo.py` if Python 3.12 is installed instead.

**Linux or macOS**

```sh
python3 demo.py
```

Open [Seatly](http://127.0.0.1:8000) once Uvicorn starts. Stop the server with Ctrl+C. The launcher creates `.venv`, installs runtime dependencies and builds the interface when `frontend/dist` is absent. Use `--rebuild` to reinstall and rebuild after source changes, `--port 8001` if the default port is occupied or `--check` to prepare dependencies and check imports without running a server.

| Demo shortcut | Email | Password | Access |
| --- | --- | --- | --- |
| Demo attendee | guest@example.com | Seatly-demo1 | Discover events, reserve and cancel your own tickets |
| Demo admin | host@example.com | Seatly-demo1 | All attendee tools, event management and sales totals |

The shortcuts use the same login API as the form. The demo creates 12 fictional events relative to its first launch and persists changes in `data/demo.sqlite3`. It binds to loopback. Keep these sample credentials local. To start over, stop the server and move the demo database and its matching WAL and SHM files to a backup directory. Normal mode has a separate database.

### A two-minute walkthrough

1. Choose **Demo attendee**. Open **Neon Valley Festival**, select two tickets and confirm the ₹2,998 total.
2. Open **My bookings** and download the calendar entry. The receipt shows the original unit price.
3. Open a private browser window as **Demo admin**. In **Manage events**, search for `NEON`. Change the ticket price. Booking value stays at ₹2,998 for those two tickets.
4. Return to the attendee window and cancel the booking. The receipt remains marked cancelled. Refresh the admin window to see two seats returned and the value removed.
5. For a conflict demonstration, open the editor in two admin windows and save different edits. The stale editor receives a conflict and must reload the current version.

## Development setup

Run these commands from the repository root. On Windows, using Command Prompt avoids changing the PowerShell execution policy.

| Platform | Create the environment | Activate it in each terminal |
| --- | --- | --- |
| Windows Command Prompt | `py -3.11 -m venv .venv` | `.venv\Scripts\activate.bat` |
| Windows PowerShell | `py -3.11 -m venv .venv` | `.\.venv\Scripts\Activate.ps1` |
| Linux or macOS | `python3 -m venv .venv` | `source .venv/bin/activate` |

**Terminal 1** runs the API.

```sh
python -m pip install -r backend/requirements-dev.txt
python -m backend.server --demo
```

**Terminal 2** runs the frontend in development mode.

```sh
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite, usually [localhost on port 5173](http://localhost:5173). Vite forwards `/api` to port 8000. For a single-origin build, run `npm run build` from `frontend` and restart the Python server. FastAPI serves the compiled interface at the root and interactive [OpenAPI documentation](http://127.0.0.1:8000/docs) at `/docs`.

### Start with empty data

Use the activated Python environment. Create the first administrator interactively using a new email address. Registration always creates an attendee. The provisioning command refuses to elevate an existing account.

```sh
python -m backend.server --create-admin
python -m backend.server
```

Normal mode writes to `data/seatly.sqlite3`. Both commands accept `--data DIRECTORY`. Use the same directory for both. The schema initializes automatically. Normal mode reads `SEATLY_SECRET` from the process environment. Use at least 32 unpredictable characters and keep the value out of Git. If unset, the server generates a signing secret on startup, so restarting invalidates active sessions. Demo mode always generates a fresh secret.

## API

Register or log in with JSON containing `email` and `password` (8–128 characters). Registration accepts an optional `name`. Copy `access_token` from the response into the **Authorize** dialog in the API docs, or send `Authorization: Bearer <token>`. Tokens expire in one hour. The API reads the current role from SQLite on each protected request.

| HTTP | Route | Access | Behaviour |
| --- | --- | --- | --- |
| POST | `/api/auth/register` | Public | Create an account and issue a JWT |
| POST | `/api/auth/login` | Public | Verify credentials and issue a JWT |
| GET | `/api/auth/me` | Signed in | Return the current account |
| GET | `/api/config` | Public | Report whether demo shortcuts should appear |
| GET | `/api/events` | Signed in | List upcoming events in chronological order |
| GET | `/api/events/search` | Signed in | Combine text, date and price filters |
| POST | `/api/events` | Admin | Publish an event |
| PUT | `/api/events/{id}` | Admin | Change one or more event fields |
| DELETE | `/api/events/{id}` | Admin | Archive an event with no confirmed bookings |
| POST | `/api/events/{id}/add-seats` | Admin | Increase availability by `{"seats":50}` |
| POST | `/api/events/{id}/book` | Signed in | Reserve `{"tickets":2}` |
| GET | `/api/bookings/me` | Signed in | Return only the caller's receipts, newest first |
| POST | `/api/bookings/{id}/cancel` | Owner | Cancel before the event and release seats once |
| GET | `/api/admin/events` | Admin | List upcoming events with confirmed totals, optionally filtered by `q` |

### Event body

```json
{
  "code": "HYD-OPEN-01",
  "name": "Open Mic Night",
  "venue": "Studio One, Hyderabad",
  "category": "Comedy",
  "starts_at": "2030-05-18T19:30:00+05:30",
  "ticket_price": 299.50,
  "seats_available": 80
}
```

Use a future timestamp with an explicit offset. Prices are in Indian rupees to two decimal places. Zero is valid for free events. Codes accept letters, numbers, hyphens and underscores. Categories support custom text. On update, the UI includes the event's current `version` to detect edits or bookings made while a form was open.

**Search** accepts `name`, `venue`, `category`, `date_from`, `date_to`, `min_price`, `max_price` and `q`. Name and venue use Unicode case-insensitive substring matching. Category is an exact case-insensitive match. The general search includes the code. Bounds are inclusive. Date-only values use UTC calendar days. The browser converts local filter boundaries to UTC. For example, `GET /api/events/search?venue=Hyderabad&category=Concert&max_price=1200`.

**Checkout** accepts an optional `expected_price` in rupees. A mismatch returns HTTP 409 before any seat change. The client generates an `Idempotency-Key` for the order. Repeating the same key for the same user, event and ticket count returns the existing booking. Reusing it for a different event or ticket count returns 409. A new checkout starts a new order. When unsure whether an earlier order succeeded, check **My bookings** before opening another checkout.

**Responses** include a human-readable `detail` on errors. Expect 401 for missing or expired authentication, 403 for a permission failure, 404 for missing records, 409 for a business conflict and 422 for invalid input. Successful event creation, registration and booking return 201. Event deletion returns 204.

## How the booking rules hold

- **Atomic inventory.** Each write takes a SQLite `BEGIN IMMEDIATE` transaction before reading state. The update checks remaining stock in SQL. The booking insert and seat decrement commit together. Cancellation checks ownership, status and the start time before adding seats back in the same transaction.
- **Historical prices.** Amounts are stored in integer paise. A database constraint checks each total against its original unit price and quantity. Admin totals sum confirmed receipts. An event edit changes future quotes, while existing receipts retain their original prices.
- **Time boundaries.** The API stores offset-aware UTC timestamps in a fixed-width format. It rejects both booking and cancellation at the exact start instant. A browser timer updates the controls at that boundary. Lists also refresh every 30 seconds.
- **Deletion and capacity.** Archived events keep their codes reserved and preserve cancelled receipts. The API refuses deletion while a confirmed booking exists. Available seats plus confirmed tickets cannot exceed one million, leaving room for cancellations. Admin changes to available seats specify unsold inventory.
- **Accounts.** Argon2id hashes protect passwords. Registration forbids a role field. The SPA keeps the bearer token in session storage and stores saved event IDs locally per account. Sign-out removes the local token. Passwords and database files stay out of Git.

### Code guide

| Path | Responsibility |
| --- | --- |
| `backend/app.py`, `backend/server.py` | App factory, validation errors, command line, static UI |
| `backend/database.py`, `backend/schema.sql` | Connections, transactions, constraints and indexes |
| `backend/auth.py` | Identity, JWT handling and authorization dependencies |
| `backend/inventory.py`, `backend/events.py` | Input models, inventory rules, event CRUD and search |
| `backend/bookings.py`, `backend/reports.py` | Reservations, cancellations, history and admin totals |
| `frontend/src/` | React components, typed API client, Tailwind and responsive CSS |
| `backend/tests/`, `frontend/e2e/` | pytest API suite and Playwright browser journeys |
| `scripts/verify_inventory.py` | Reproducible concurrent HTTP exercise against temporary data |

### Scope

This is a working, single-host reservation system. It tracks general admission quantities and booking value. It does not process payments, issue numbered seats or send email. SQLite serializes writers. For a high-volume deployment, the next steps would be PostgreSQL transactions, schema migrations, a managed signing secret, TLS, rate limits, backup and recovery tests, and a separate load test. No publicly accessible demo server is required.

## Tests

The [full test report](docs/TEST-REPORT.md) links the JUnit files, coverage results, commit checkpoints and HTTP exercise. **69 backend tests and 7 Chromium tests passed** in a clean local clone. Backend coverage including branches was **99.4%**. In a separate run, 20 accounts attempted to reserve 12 tickets. Exactly 12 succeeded. Two simultaneous cancellation attempts for each winner restored exactly 12 seats.

With the development dependencies installed and the environment active, run from the repository root.

```sh
python -m pytest -q --cov
python scripts/verify_inventory.py
cd frontend
npm ci
npm run build
npx playwright install chromium --only-shell
npm test
```

The backend suite uses temporary on-disk databases and a controllable clock. Playwright starts an isolated API on port 8193. The GitHub Actions workflow runs lint, formatting, coverage, concurrency, compilation and browser checks on pushes and pull requests.

## Optional hosted demonstration

Open [Seatly](https://seatly-events-nk.fondzebu256.chatgpt.site) and choose **Demo attendee** to book tickets or **Demo admin** to manage events. No ChatGPT login is required. The public demo uses the React interface with a JavaScript Worker and Cloudflare D1 because the host cannot run the Python server directly. Use the local setup above to evaluate the submitted FastAPI, Argon2id, JWT and SQLite implementation and its concurrency tests.

The review environment gives each browser a separate, time-limited set of sample events. Each environment expires after 24 hours. An update checks the stored revision before committing its changes. The demo uses short-lived opaque tokens and fictional `@example.com` accounts. It cannot access the submitted SQLite file. Two browser profiles demonstrate separate catalogues. Use the same browser profile to switch between attendee and admin when checking inventory.

## Screenshots

The screenshots came from the running application with local demo data. [Photo sources and credits](docs/ASSETS.md) are included.

| Sign-in | Checkout |
| --- | --- |
| ![Registration and role shortcuts](docs/screens/login.jpg) | ![Review two tickets and total price](docs/screens/checkout.jpg) |
| **Booking history** | **Organizer console** |
| ![Confirmed and cancelled tickets](docs/screens/bookings.jpg) | ![Booking totals and event controls](docs/screens/admin.jpg) |

<details>
<summary>Phone layout at 390 pixels</summary>
<img src="docs/screens/phone.jpg" width="390" alt="Mobile discovery with search, category filters and a concert">
</details>

## My AI Usage

I supplied the assessment brief and asked **ChatGPT with Codex** to build a working full-stack submission. The assistant had an extensive implementation role. It chose the stack, wrote the initial tests, application code, demo data, interface, verification scripts and documentation. It ran the commands, inspected failures and screenshots, and created the Git commits. The commit author reflects the automated environment. Each assisted commit includes a ChatGPT co-author trailer.

The most useful part of this workflow was turning ambiguous situations into tests. A server-side deadline check passed while a checkout left open in the browser still appeared actionable. A browser test advanced the clock to reproduce the issue, and the fix added a timer. Another test showed SQLite's default case conversion missed accented names. The application now registers Unicode case folding on every connection.

The main risk is that one assistant can write a test and implementation with the same incorrect assumption. The project checks the same behaviour at different levels. For example, the API tests inspect state after an injected database error, and a separate script starts a real server, signs in distinct customers and checks the final balance. These checks improve confidence in the business rules. They cannot establish that the service is ready for arbitrary traffic or replace understanding how the transaction works.

After the original build, I asked ChatGPT to decide whether to deploy a demo. It adapted the React client to a separate hosting environment, wrote the JavaScript Worker and storage tests, and initially published the site privately. Five additional adapter checks passed locally. The preview loaded both demo roles. At my request, ChatGPT then made the demo public and verified that a visitor could open the URL, choose Demo attendee and load the event catalogue without a ChatGPT login. The optional adapter is maintained in a separate deployment repository and is excluded from the 76 assessment tests.

The [ChatGPT conversation](prompts/ChatGPT-Codex.txt) is a plain-text copy of the user-facing assessment conversation. The coding environment did not provide a native conversation export. The file contains the prompts and assistant replies, with local delivery paths redacted where applicable.
