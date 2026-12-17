# ApplyPilot engineering review

## Follow-up verification · Discovery and personal reports

The expanded suite passed 78 backend tests and both synthetic browser workflows. The deployed local build was also checked at 390 px and 1440 px. The two new public connectors returned 48 jobs in the verification snapshot. Repeat discovery preserved unique job and application records. The original results below describe the earlier four-board run.

The draft workflow shows published addresses and supporting text, supports tailored PDF attachments in unsent email files and distinguishes reported attempts from employer receipts. Tests covered ambiguous addresses, contact exclusions, stale files, employer receipts, duplicate prevention, daily task execution, mailbox identity checks and a simulated provider timeout. Gmail sign-in and message delivery used mocks. Live verification still needs an authorized Google desktop client and a user-enabled daily delivery. Detailed personal results remain local.

**15 December 2026 · Windows · Local Assisted mode · Dry run**

The core workflow passed with a local candidate PDF, the installed MiniLM model and public jobs. No application, email or notification was sent. The test used a temporary profile. The running workspace still requires the candidate to verify their own facts. The app remains a single-user tool intended for loopback.

## Evidence from the live workflow

The final verification passed 51 backend tests, three browser scenarios, the frontend production build, TypeScript, ESLint, Ruff, dependency checks and Alembic schema checks. The dashboard, proxied health endpoint, API health endpoint and API documentation all returned HTTP 200 after restart. The test-only database directories and rendered check images were removed after review.

The browser uploaded a local PDF into an isolated database. The test simulated profile verification in that database and left the original PDF, production profile, answer bank and submission history unchanged. The repository excludes candidate documents, profile details, scores and generated drafts.

Two reads of each official public feed returned 63 active listings. The second read added zero duplicates. Certa returned 12 jobs through Ashby, Atlan 10 through Ashby, Zeta 32 through Lever and Groww 9 through Greenhouse. These counts describe the test snapshot.

All 63 scores were within bounds and agreed with their component totals after rounding. The score weights were technical skills (30), projects (20), experience (15), semantic similarity (15), location (10), compensation (5) and freshness (5). Eligibility checks run separately. A role can clear mandatory checks with a modest similarity score. Ranking quality depends on extracted requirements and candidate corrections. The score does not predict hiring outcomes.

The browser saved an eligible public listing, prepared documents and answers, compared versions, checked autofilled contact fields against the PDF profile, validated the local form, ran the queue and generated a report. The packet entered Needs Review for manual completion. The test recorded **zero attempted and zero confirmed submissions**. Undisclosed requirements still need human review.

## Feature-by-feature results

| Feature | Verification and result |
| --- | --- |
| Dashboard | Passed. Empty database started at zero. KPI values were compared with API records before and after imports, verification and a synthetic confirmation. Cards now open matching subsets for all jobs, high matches and confirmed submissions. |
| Job Discovery | Passed against four public boards. Search, sorts, pagination, bookmarks, CSV input, canonical links and dry-run form routing exercised. Bad CSV rolls back the entire batch. Direct supported link import and page boundaries also have fixture coverage. |
| Recommended Jobs | Passed. No personal scores until profile verification. Tested weighted components, unknown compensation, India and remote conditions, bonds, graduation years, experience, expiry and salary ranges. |
| Saved Jobs | Passed. Bookmark and remove updated the API and list. |
| Applications | Passed. Single application per job, Kanban, table, notes, timeline, confirmation guard and CSV download. Tests used synthetic receipts for post-submission stages only. |
| Application Queue | Passed. Local preview verified fields and missing answers. Stale, missing and closed packets were blocked. Ineligible or unsupported automatic work stays for review. |
| Interview Calendar | Passed. Resaving the same slot no longer duplicates it. Tested month navigation, follow-up reminder and record opening. Historical interview and offer milestones survive later status changes. |
| Resume Manager | Passed with the real PDF and synthetic fixtures. Fixed fragmented projects, recovered internship entries and separated coursework, certifications and achievements. Verified the graduation year and left total employment duration unspecified. Replacement retained original versions. |
| Tailored resumes | Passed. All five templates tested. The real one-page PDF was rendered and inspected. Its extracted text matches the DOCX after whitespace normalization. Separate project headings and ASCII bullets prevent corrupted extracted characters. |
| Cover Letters | Passed. Reviewed the personalized letter, answer drafts, answer bank saves and PDF/DOCX downloads. The one-page letter and DOCX contain matching text. Unanswered sensitive questions still require candidate input. |
| Analytics | Passed for the exercised charts, range and source filters and history-based metrics. Trends depend on local records. A fresh profile cannot provide meaningful historic rates. |
| Candidate Profile | Passed. Upload, structured fields, verification, saved changes, source labels and invalidation of outdated documents tested. Parser remains heuristic. Verify unfamiliar layouts and scanned files manually. |
| Automation Settings | Passed. Save, pause, enable, run now, failed-task retry, persisted schedule, task uniqueness and daily limits exercised. A real clock tick executed a scheduled report once. Repeating the tick produced no duplicate. The live installation also logged a scheduled report at 21:00 India time. |
| Integrations | Live public reads passed. RSS parsing, Greenhouse question mapping, network retries and Gmail, SMTP, Telegram, Ollama and Lever delivery adapters were tested with fixtures or mock transports. No credentialed provider was contacted for a live operation. |
| Activity Logs and notifications | Passed. Job and task history, local email classification, notification dismissal, reminders and reports exercised. Mail suggestions cannot silently confirm an application. |
| Navigation and responsive UI | Passed. All 14 destinations opened. Tested command palette, theme switch, sidebar, dialogs, and desktop and 390 px mobile viewports. Conditional live approval actions stayed disabled. |
| Backend and storage | Passed. SQLite integrity returned ok, foreign key check returned no violations. 63 jobs, matches and applications each. PostgreSQL 18.6 passed isolated migration, duplicate prevention, packet generation, rollback and restart checks. |
| Docker | Unverified. Docker Desktop and CLI were unavailable. A native PostgreSQL run does not validate container startup. |

## Defects fixed during the review

- Resume parsing previously split wrapped lines into unrelated projects, missed embedded internships and merged mixed sections. It now keeps dates, employers, headings and bullets together, rejoins hyphenated words and normalizes more technologies.
- The matcher had counted Series C funding as the C language, used the full-time label from an internship's feed metadata, and treated compensation comparisons for freshers as evidence of zero required years. It now distinguishes those cases, flags extensive experience and excludes irrelevant language references.
- Duplicate links using ATS application suffixes or alternate Greenhouse hosts could create extra records. Canonical paths now resolve to the original job. Conflicting CSV fields fail validation before partial commits.
- Tracker metrics previously lost interviews, offers and responses after later status changes. The UI now uses recorded status history and prevents duplicate calendar entries for a repeated save.
- Profile or job edits could leave a packet apparently ready. Preparation now records the listing signature. Approval and validation recheck the revision, required answers and artifact availability. Missing downloads return 404. Closed applications cannot return to the active queue.
- A long sync could block the scheduler's minute check. A separate serial worker now handles due tasks. Unverified daily reports label matching as pending instead of claiming zero eligible jobs.
- The native Psycopg wrapper was blocked on this Windows host. The app can use the installed PostgreSQL client with the pure Python driver. Rerunning the PostgreSQL test passed.
- Checked application source for placeholder handlers, seeded production jobs and randomized metrics. No fabricated production listings or dashboard values were found. The sole bare pass in matching handles an invalid optional date. This review sampled interactive paths and failure conditions, with no claim of exhaustive branch coverage.

## How to reproduce

Run from the repository root with the installed virtual environment and dependencies. The Playwright scenarios use Edge and start isolated services on ports 3107 and 8107. Stop an existing Next development process before running them.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check backend scripts
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini check
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_postgres.py
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run e2e
npm.cmd --prefix frontend run build
```

For a separate personal run, first place a resume at documents/resume.pdf or set APPLYPILOT_REVIEW_RESUME to its absolute local path. Install the optional local model dependencies and weights. Run `npm.cmd --prefix frontend run e2e:personal`. This makes public job feed reads and checks the local form with dry run enforced. It requires at least one eligible job. Supply APPLYPILOT_REVIEW_EXPORT=yes only if a private copy of the generated files is wanted. Test traces are off for this scenario. The test database is removed on exit. Keep exports private and inspect them before any use.

## Remaining limits

No real employer submission, credentialed OAuth, outbound notifications, external browser autofill or third-party login was attempted. Use the employer site for unsupported steps. The controlled delivery adapter requires explicit authorization, configuration and per-packet approval. Absence of a rejection rule does not confirm eligibility. Docker, network outages beyond the controlled fixtures, other operating systems and a long-running production load test remain outside the verified evidence.
