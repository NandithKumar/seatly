# Seatly test report

**13 December 2026, IST** · **76 passed, 0 failed, 0 skipped** · **99.4% backend coverage** with branch measurement enabled.

The suite ran against a clean local clone at `0667862`. Python 3.12.16, Node 24.24.0, npm 11.21.3, React 19, Vite 6 and Playwright 1.55.1 with Chromium ran on Linux. The independent HTTP exercise below ran against the same application code. CI configuration is included. These numbers are local results.

| Suite | Passed | What the assertions establish |
| --- | ---: | --- |
| Accounts | 10 | Passwords are hashed, login survives a restart, token expiry and role restrictions hold |
| Events | 33 | Admin permissions, unique codes, stale versions, UTC boundaries, Unicode search, date and price ranges |
| Bookings | 21 | Stock never goes negative in the race, failed writes roll back, cancellations restore seats once, original prices survive edits |
| Setup | 3 | Isolated demo storage, admin creation, repeated startup and loopback binding |
| Admin reporting | 2 | Access protection and confirmed totals after repricing and cancellation |
| Chromium | 7 | Registration and login, checkout, calendar download, cancellation, admin forms, mobile filters, start-time transitions, quote conflicts and dashboard search |

**Recorded results** are available as [pytest JUnit XML](results/api-tests.xml), [Playwright JUnit XML](results/web-tests.xml), [coverage output](results/coverage.txt) and [HTTP results](results/inventory.txt). Pytest finished in 7.79 seconds and Playwright in 13.5 seconds. The TypeScript check, Vite build, Ruff checks and Prettier checks passed.

Coverage counts application statements and branches under `backend/`. It excludes tests, the root demo launcher, verification scripts and frontend source. The uncovered paths relate to startup and static-file mounting in `server.py`. Browser tests cover the built interface separately.

## What happened under contention

The standalone check starts a real Uvicorn process on loopback with an isolated SQLite file, registers 20 accounts and synchronizes their requests at a barrier.

| Operation | Successful | Conflict | Seats remaining |
| --- | ---: | ---: | ---: |
| 20 buyers request one of 12 seats | 12 | 8 | 0 |
| Each winner sends two cancellation requests concurrently | 12 | 12 | 12 |

The winners received 12 distinct booking IDs. No cancelled seat was credited twice. This is a bounded correctness experiment on one machine. It establishes no throughput guarantee.

The API suite also forces an insert to fail after a seat decrement using a temporary SQLite trigger. The transaction returns to seven available seats with no receipt. Four simultaneous retries of one order using the same key return the same booking ID.

## Red, green and refactoring

Run `git log --reverse --oneline` in a clone. The following are real checkpoints in the submitted history.

| Behaviour | Failing test commit | Passing implementation |
| --- | --- | --- |
| Registration and token expiry | `57a6151` | `a7d1b6e` |
| Events and protected search | `5b888f4` | `d481a46` |
| Booking and cancellation | `c320c04` | `6134789` |
| Demo isolation and reopening a started event | `0eca0c1` | `339b4f6` |
| Browser journeys | `7f624dd` | `1046ad3` |
| Checkout deadlines, Unicode and ID bounds | `b201835` | `2a0e202` |
| Admin totals | `0fc17ca` | `d011445` |

At `5fd46d5` the shared event rules moved out of route handlers while the 35 tests at that stage stayed green. Early authentication and event tests also exposed a missing module and a fixture name collision. The browser suite initially needed a more precise locator for the Filters button.

## Reproduce

Follow the [development installation](../README.md#development-setup). Activate the virtual environment and run these commands from the repository root.

```sh
python -m pytest -q --cov
python scripts/verify_inventory.py
ruff check backend scripts demo.py
ruff format --check backend scripts demo.py
cd frontend
npm ci
npm run build
npx playwright install chromium --only-shell
npm test
npx prettier --check src e2e "*.ts"
```

The browser suite starts a separate backend on port 8193 and uses its own temporary database. On Linux hosts missing shared browser libraries, use `npx playwright install --with-deps chromium --only-shell`. To see a trace after a failed browser test, use the `npx playwright show-trace` command printed in the error.

## Limits

The tests use Chromium, including a 390 px simulated mobile viewport. Other browser engines, physical devices, hosted deployment and sustained load are unverified. The calendar test checks a download and file extension. It does not open a third-party calendar client.
