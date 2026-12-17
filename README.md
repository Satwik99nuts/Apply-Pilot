# ApplyPilot

See the [engineering review and verification matrix](docs/engineering-review.md) for the tested workflows, known limitations and instructions for a private resume test. The review leaves the running workspace's profile unchanged.

ApplyPilot is a private, single-user job search and application workspace. Next.js serves the dashboard. FastAPI handles discovery, eligibility checks, local matching, application packets, tracking and daily tasks. The default database is SQLite. Core features run without paid services.

## Find internships and review hiring emails

1. Under **Integrations**, add **Himalayas** and **HN Hiring** once. Sync jobs now or enable the schedule in Automation Settings. Both searches refresh with the other enabled boards. The [Himalayas API](https://himalayas.app/api) covers remote jobs open to India. The [Hacker News hiring thread](https://news.ycombinator.com/submitted?id=whoishiring) contains employer posts that require manual review.
2. Open **Email Drafts** with a verified profile in Assisted mode. Review the address, source wording, original post and eligibility. Edit a draft and copy its body or download an unsent EML file. Use **Prepare materials** before selecting a tailored PDF attachment. The app never emails recruiters through this workflow.
3. After sending an email yourself, log its sent-folder reference. The attempt stays unconfirmed until you record an employer receipt. A profile or listing update can change available drafts.
4. **Integrations → Daily email to me** generates a private local report with job links, draft wording and activity. Use [the Google sign-in guide](docs/integrations.md#daily-email-to-me) for one daily copy to your own mailbox. Email delivery is off by default and separate from employer dry runs.

## Review job alerts and automate follow-ups

Import a saved .eml message under **Integrations** and open **Notifications** to review direct LinkedIn, Indeed and Naukri links. Verify the employer and role before importing. Optional [Gmail alert processing](docs/integrations.md#reviewed-job-alerts) uses separate read-only access.

**Automation Settings** can recover a missed daily report later that day. This is off by default. A recovered report uses your current email and notification settings. Recovery never replays the application queue. [Automatic applications](docs/integrations.md#application-modes) require a supported employer-authorized Lever or Ashby integration and individual approval of the current packet.

## Start and stop on Windows

Open PowerShell in the repository root. For this prepared workspace, start the two processes with the first command. Use the second command when finished.

```powershell
.\.venv\Scripts\python.exe scripts/server.py start
.\.venv\Scripts\python.exe scripts/server.py stop
```

Open [the dashboard](http://127.0.0.1:3000) or [local API documentation](http://127.0.0.1:8000/docs). The launcher checks ports, starts the API and production UI, stores their process IDs and creation times under data, and waits for the proxied health endpoint. Stop after active tasks finish. The script builds the frontend if no build exists. Run a fresh build after frontend changes.

## First use

1. Upload a selectable-text resume PDF in Resume Manager, or place documents/resume.pdf before first startup. Scanned PDFs need text extraction first. The parser accepts unlocked PDFs up to 10 MB and 30 pages. Original uploads are retained by content hash. Replace through Resume Manager after the first import.
2. Check the extracted details and source list on Candidate Profile. Correct any fragmented lines and enter the actual graduation year and experience. Mark the verification box and save. Leaving the profile unverified keeps compatibility scores blank and prevents packet generation.
3. Open Integrations to add or enable company boards, then Sync jobs. Job Discovery also accepts posting links, pasted descriptions and CSV. Review each recommendation's evidence, uncertainties, restrictions, compensation and source. Keep the original posting open to verify details.
4. In a job, check the Greenhouse form where available. Enter any required answers in Cover Letters → Application answer bank. Prepare materials, preview the packet and compare versions in Resume Manager. Re-prepare after corrections. Review every generated document before use.
5. Autofill preview validates a practice form locally. For other forms, follow the original URL and complete the application yourself. Recording an application requires a real receipt. Track notes, statuses, follow-ups and interviews in Applications. Open the bell for reminders, mail suggestions and reports.
6. In Notifications, due follow-ups appear oldest first. Open the role to edit the date, snooze until tomorrow or seven days from today, or clear the reminder. These actions appear in the application timeline and never contact the employer.
7. Configure times, roles, compensation floors, score weights, modes and limits in Automation Settings. Use Ctrl+K for navigation. A fresh database starts paused in Assisted mode with dry run on. This installation's local settings and test results are described in [PROGRESS.md](PROGRESS.md).

The service is intended for a trusted personal computer. It has no multi-user authentication. Bind only to loopback and protect the project directory. Files and database records are stored locally without application-level encryption. Do not publish the service or synchronize private directories to a public repository.

## Install from a fresh checkout

Tested with Python 3.12.10, Node 24.19.0, npm 11.17.0 and Git 2.56.0. No PowerShell activation script is necessary.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe scripts/server.py start
```

Optional local Sentence Transformer inference and Gmail OAuth dependencies can be installed separately. The model download reads public tokenizer and ONNX files. Restart after installation.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/optional.txt
.\.venv\Scripts\python.exe scripts/embeddings.py
```

For optional settings, copy .env.example to .env only if .env does not already exist. The optional [integration guide](docs/integrations.md) describes connection permissions, public API documentation, Gmail, SMTP, Telegram, Ollama and the authorized Lever integration. The database, credentials, local model, uploads and generated materials are ignored by Git.

## Scheduling and limits

The computer must be awake with the backend running. Local schedules use Asia/Kolkata by default. Jobs run at 08:00 and 14:00, matching and shortlisting at 09:00, preparation at 10:00, queue processing at 18:00, and reporting at 21:00. The scheduler checks the current minute and skips missed times while offline. Use Run now for missed tasks. Changing the schedule timezone changes triggers. Reporting dates, application caps and event timestamps use India time. Review failed runs and retry from history.

The default threshold is 80. The default cap is 100 confirmed or attempted submissions per India day. A submission attempt consumes capacity even if confirmation is unclear. There is no guarantee that any given number of roles will qualify. Dry runs never submit. The report is saved under generated/reports and displayed in Notifications.

## Develop and test

Stop production first. In separate terminals run the API and UI for development.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
npm.cmd --prefix frontend run dev
```

Use one API worker. Alembic upgrades run at startup. Back up data/applypilot.db with the server stopped, together with documents and generated, before changing the schema. Use an explicit migration for model changes.

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check backend scripts
.\.venv\Scripts\python.exe -m pip check
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run e2e
npm.cmd --prefix frontend run build
```

Playwright uses installed Edge by default. Set PLAYWRIGHT_CHANNEL to chrome if using Chrome. Stop any Next development server before E2E. The test starts isolated services on 3107 and 8107, uses synthetic data, blocks external browser requests, and never submits. With production running and at least one real listing, run `node verify.mjs` from frontend to check discovery and write private desktop and mobile screenshots under data.

## Docker and PostgreSQL

Docker is optional. To use Compose, install Docker Desktop, stop local ApplyPilot, set POSTGRES_PASSWORD to a strong URL-safe value in .env and run `docker compose up --build -d`. Open the same dashboard URL. Run `docker compose down` to stop and retain the database volume. Compose keeps the database and API internal and binds the UI to loopback. It fixes dry run on. It creates a separate PostgreSQL database and mounts documents, generated files, and any local model. To run PostgreSQL directly, set DATABASE_URL to a SQLAlchemy postgresql+psycopg connection URL before starting the API. There is no automatic SQLite-to-PostgreSQL data transfer.

### Private always-on host

To continue while your laptop is off, use a separate trusted machine you control that stays powered on. Keep all files on that private host. Do not expose the dashboard publicly. This installation has no account authentication.

1. Install Docker with Compose, enable Docker on boot, and use a clean checkout with a private .env and unique URL-safe POSTGRES_PASSWORD. Run `docker compose config --quiet` and `docker compose up --build -d --wait`. Check `docker compose ps` for three healthy services. Unless explicitly stopped, the containers restart with Docker. A failed health check alone does not restart a running container.
2. Access the dashboard on that host or use an authenticated SSH tunnel such as `ssh -N -L 3300:127.0.0.1:3000 user@private-host`, then visit http://127.0.0.1:3300 on the laptop. Set up the profile and feeds through the dashboard. Confirm a local report before enabling the schedule.
3. Compose keeps its own private data under data/compose, separate from desktop credentials. Desktop OAuth is disabled in containers. If using Gmail reports, authorize on a trusted desktop and provision only the matching gmail-reports.json in data/compose via a private channel. Restrict access to that directory and allow token refresh writes. Verify your profile address and opt in to daily email on the host. Do not run simultaneous schedules for the same mailbox across databases.
4. Back up the PostgreSQL volume and private files securely. Test a host reboot and check Automation Settings for completed runs. To pause, use **Pause all** or `docker compose stop`. A powered-off host cannot run scheduled jobs.

## Troubleshooting

- For a port conflict, use scripts/server.py stop for this checkout and check data/api.log and data/ui.log. The launcher checks process identity before stopping anything.
- If a board fails, check its slug, network, rate limits and enabled state. An unsuccessful read preserves the last snapshot. Repeated requests may be throttled.
- If matching shows Keyword cosine, verify data/minilm contains model.onnx, tokenizer.json and revision.txt and install optional dependencies. Re-save your profile to recompute scores.
- If no results are recommended, check profile verification, eligibility details, job descriptions and preferences. Undisclosed compensation stays unknown.
- If a Windows policy blocks a package, consult your administrator. PDF processing here uses pypdf and ReportLab after Windows blocked the PyMuPDF native library.
- If Git flags ownership in the sandbox-created checkout, use a per-command exception only for this trusted path, such as `git -c safe.directory="C:/path/to/Apply-Pilot" status -sb`. No global Git settings were changed.

See [architecture](ARCHITECTURE.md), [implementation checklist](TODO.md), [roadmap](ROADMAP.md) and [handoff](PROGRESS.md).
