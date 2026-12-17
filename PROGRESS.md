# Implementation progress

## Engineering review

The original 32-test suite passed before remediation. Reproduced fragmented resume entries, mixed achievement and coursework fields, and a conflicting internship label using the candidate's local PDF and four fresh public board reads. All verification records use separate local storage. See the review report for final results.
Initialized an empty workspace on Windows with Python 3.12.10, Node 24.19.0, npm 11.17.0 and Git 2.56.0. Installed local dependencies and applied Alembic revision 291511c8cfc9. Docker CLI and documents/resume.pdf were absent.

Phase 1 implementation passed four backend tests, TypeScript and Next's production build. Loaded 63 real public jobs from Groww, Zeta, Atlan and Certa. MiniLM ran locally. Windows blocked PyMuPDF so the supported implementation uses pypdf and ReportLab. Python launchers support machines where PowerShell scripts are disabled.

Phase 2 passed six tests, including PDF and DOCX generation and receipt-based tracking, plus lint and type checking. Mobile and desktop discovery were verified with headless Edge.

Phase 3 passed eleven backend tests, including mocked submission, dry run, receipt validation, email classification, daily reporting and scheduling. No applications or messages were sent.

## Initial local verification · December 15, 2026

The production UI and API were started on 127.0.0.1 ports 3000 and 8000. The existing local preferences enable scheduled tasks in Assisted mode with DRY_RUN=true. Live outbound notifications are disabled. The initial public feed import and subsequent refresh both left 63 jobs, with no duplicates added during refresh. The daily report was written to generated/reports/2026-12-15.txt. Confirmed submissions remained zero.

Phase 4 added single-posting imports, public Greenhouse required-question checks, salary range handling, stricter experience filters, version pins, deployment files and the integration guide. A separate temporary-database test read a synthetic documents/resume.pdf at startup, verified a synthetic profile, ran actual MiniLM inference, scored a matching role 85 and a less relevant fixture 37, generated materials and validated a local practice form. These fixtures are absent from the real database.

### Verified commands

- `.\.venv\Scripts\python.exe -m pytest -q` passed 32 tests.
- `.\.venv\Scripts\python.exe -m ruff check backend scripts`, `-m pip check` and `-m alembic -c backend/alembic.ini check` passed with no pending schema changes.
- `npm.cmd --prefix frontend run lint`, `run typecheck` and `run build` succeeded. The optimized build uses Webpack with Next.js 16.
- `npm.cmd --prefix frontend run e2e` passed in headless Edge on isolated ports. The scenario exercised all 14 navigation destinations, a synthetic profile, local import, PDF preparation, autofill, zero submissions, tracking, reporting, keyboard navigation and dark mode.
- `.\.venv\Scripts\python.exe scripts/server.py start` and `stop` were exercised. A final start was followed by `node verify.mjs` from frontend, which loaded real discovery data at 1440 and 390 pixels. The local proxied health endpoint returned ok.
- Git exclusion checks covered the local database, resume, credentials, virtual environment, generated files and Playwright artifacts. No commit, push, account connection or external submission was made.

## Completed engineering review · December 15, 2026

See [the full verification matrix](docs/engineering-review.md). A local resume was tested in a temporary, isolated database. Profile verification was simulated there. The user's running workspace remains unverified, has 63 actual jobs from four sources, and records zero submissions or attempts. Daily reports now distinguish unverified profiles from zero eligible jobs. Local schedules run in Assisted mode with dry run on.

The current backend suite passed 51 tests. Both synthetic browser suites and the personal resume workflow passed. The latter scored 63 listings, moved a dry run to Needs Review and removed its private database afterwards. Reviewed PDF and DOCX pairs are in generated/review, ignored by Git. Searchable PDF parsing, ambiguous eligibility requirements and DOCX pagination still warrant human review.

Ruff, pip check, Alembic check, frontend lint and TypeScript passed. The production build, restart and desktop/mobile smoke checks passed. SQLite returned integrity ok with no foreign-key violations. The temporary Windows PostgreSQL 18.6 cluster passed migration, deduplication, dry-run preparation, rollback and restart checks using scripts/check_postgres.py. A minute-boundary test and the scheduled 21:00 report confirmed scheduler execution. Docker was unavailable. Credentialed integrations and actual submissions remain untested outside mocks.

Continue by reading AGENTS.md and README.md. Check the running local server before launching another one. Keep dry run on and use an isolated test database. Upload documents only through the user's local profile flow. Use the review items in TODO.md and ROADMAP.md, follow docs/integrations.md for credentials, and update this file after the next verified change.

## Repository preparation

The initial code was published on main. The detailed local report and private candidate files remain outside version control.

Prepared the application, tests, deployment files and documentation for GitHub. The public engineering review retains the verification matrix and omits personal results. Private inputs, generated reports, credentials, local model files and databases stay outside Git.

## Broader discovery and hiring drafts

Added recurring remote internship and entry-level searches from Himalayas and monthly Hacker News hiring posts via the public search API. A two-pass isolated search added 48 jobs and zero duplicates on the second pass. Both sources are also enabled in the local workspace. Added a hiring contact review page, local email export with optional tailored PDF, sent-folder attempt logging and an independent, single-recipient daily digest. Credentials are absent on this checkout. Live email remains disabled pending mailbox authorization.

The Google sign-in flow accepts a local Desktop OAuth client through Integrations. Google mailbox identity must match the verified profile. Delivery requires a separate toggle and a daily database reservation. A report cannot change the employer submission count. Missing mailbox access leaves a local report available. See [the connection instructions](docs/integrations.md#daily-email-to-me).

The final run passed 78 backend tests, Ruff, Alembic checks, both Playwright scenarios, TypeScript, ESLint, a production build and a local restart. Native PostgreSQL smoke checks also passed during this update. The dashboard, draft editor, setup panel and report preview fit 390 px and 1440 px screens. All six live sources synced twice with no duplicates on repeat. Matching now handles standalone experience requirements and checks technical role names more closely. OAuth, Gmail delivery and SMTP were simulated. No applicant data or email was sent to an employer.

## Follow-up reminders · December 17, 2026

Notifications now distinguishes overdue follow-ups from those due today and lists the oldest first. Clear a reminder or snooze it for one or seven days from today. The API checks the displayed date during the update so a stale action cannot overwrite a changed date. The existing follow-up field and application timeline store the result without a schema change.

All 82 pytest cases, Ruff, ESLint, TypeScript, the production build and both isolated Playwright scenarios passed. The synthetic workflow snoozed an overdue reminder and verified zero submissions. Live delivery, Docker and PostgreSQL were not exercised in this pass.

## Reviewed platform alerts

Added local parsing of direct LinkedIn, Indeed and Naukri links, stored with each notification by migration 28da6bc751ff. Job creation requires review. Gmail body access for new job alerts is an independent, off-by-default setting. Four focused synthetic alert tests passed, including both Gmail consent states.

## Approved application queue

Added an Ashby adapter for an employer-authorized posting and bound Lever and Ashby approvals to the preview hash. Twelve focused automation tests passed with synthetic data and mocked requests, covering stale previews, revoke, dry run, blocked or missing receipts and unexpected questions.

## Private host and report recovery

Compose now restarts services with Docker, checks the dashboard proxy and uses an isolated private data directory. Desktop OAuth is disabled inside containers. Missed reports can run later the same day with explicit opt-in. The application queue is excluded from recovery.

All 95 pytest cases, Ruff, ESLint, TypeScript, production build and both isolated Playwright scenarios passed. A synthetic SQLite migration preserved an existing notification, rolled back and upgraded again. Alembic checks and the temporary native PostgreSQL 18.6 smoke test passed. Compose YAML, restart, loopback and dry-run defaults were checked statically. Docker was unavailable. No external deployment, live mail, inbox reads or employer submission took place.
