# ApplyPilot architecture

A single-user local service runs one FastAPI worker and one Next.js server. The browser talks to the backend through a same-origin rewrite. SQLite is the default store. PostgreSQL is available through SQLAlchemy. Documents and exports live outside the web root.

```mermaid
flowchart LR
  Browser --> Next --> FastAPI
  FastAPI --> Services
  Scheduler --> Services
  Services --> SQL[(SQLite or PostgreSQL)]
  Services --> Files[Private files]
  Services --> Boards[Public job APIs]
```

Discovery, profile parsing, matching and application preparation share transactional services. Candidate facts require verification before use in materials. The application state machine keeps matching advice separate from submission evidence.

## Storage and invariants

```mermaid
erDiagram
  CANDIDATES ||--o{ SKILLS : has
  CANDIDATES ||--o{ EDUCATION : has
  CANDIDATES ||--o{ EXPERIENCE : has
  CANDIDATES ||--o{ PROJECTS : has
  CANDIDATES ||--o{ RESUMES : owns
  COMPANIES ||--o{ JOBS : publishes
  SOURCES ||--o{ LISTINGS : exposes
  JOBS ||--o{ LISTINGS : consolidates
  JOBS ||--|| MATCHES : evaluated
  JOBS ||--|| APPLICATIONS : tracked
  JOBS o|--o{ RESUMES : targeted
  RESUMES ||--o| LETTERS : accompanies
  RESUMES o|--o{ APPLICATIONS : selected
  APPLICATIONS ||--o{ HISTORY : records
  APPLICATIONS ||--o{ INTERVIEWS : schedules
```

The personal installation has one candidate and one preferences record. Contact details, secondary fact groups, provenance, normalized job attributes and match explanations use JSON where field shapes vary. Skills, education, experience and projects are candidate-owned relational rows. Original resumes preserve raw extracted text and the parsed snapshot. Generated resumes store the profile revision, selected template, immutable artifact path and changes. Answers use exact question text as a unique key. Each letter stores a snapshot of answers for that packet.

Source type and token identify a board. Board and external ID identify an occurrence. Canonical links remove common tracking parameters. A normalized company, title and location fingerprint assists cross-source matching when a link is missing or text matches. Different jobs with similar titles can still require manual judgment. Only successfully fetched full snapshots retire missing listings. The tracker keeps expired records for history. Job, score, saved, status and time indexes support local lookups. The current dashboard reads a complete snapshot and paginates client-side, suitable for a personal collection.

Each job has one match and one application, both unique by job ID. A match update never counts as an application. Unverified profiles produce null scores. Eligibility applies separate rules, including explicit experience, graduation windows, compensation floors, location and expired postings. Review flags cover ambiguous terms and bonds. Extraction uses heuristics. Absence of detected exclusions cannot prove legal eligibility. Prefer the source posting.

Seven configurable weights sum to 100. Skill coverage, highest project cosine, experience compatibility, profile cosine, location, compensation and posting freshness default to 30, 20, 15, 15, 10, 5 and 5 points respectively. Known posting freshness decays linearly over 30 days. Missing dates, pay and experience receive neutral partial credit. The MiniLM encoder uses an in-process cache, normalized vectors and CPU inference. Token cosine is the offline fallback. No embedding service receives personal information.

## API flows

```mermaid
sequenceDiagram
    participant U as Dashboard
    participant A as FastAPI
    participant D as Local store
    participant P as Public job board
    U->>A: POST /api/resumes
    A->>D: Archive original and unverified facts
    U->>A: PUT /api/profile
    A->>D: Save revision and recompute matches
    U->>A: POST /api/tasks/discover
    A->>P: GET published jobs
    P-->>A: Public posting metadata
    A->>D: Deduplicate, score and update status
    U->>A: POST /api/jobs/{id}/prepare
    A->>D: Write PDF, DOCX, letter, answers and history
    U->>A: GET /api/applications/{id}/packet
    A-->>U: Verified fields and missing questions
    U->>A: POST /api/applications/{id}/dry-run
    A->>D: Audit local validation only
```

GET /api/state supplies dashboard data. Mutations run in SQLAlchemy transactions. Files are outside the public frontend tree and only returned through ID and format lookups. Preparation writes files before committing the related rows, so a crash can leave orphan files. Back up the database and artifacts together. The local homepage has no demo mode. TestClient uses a temporary SQLite store, and Playwright uses separate ports and storage.

## Scheduling and delivery

One APScheduler instance polls the saved schedule each minute. A process lock serializes tasks. A unique local date and task key rejects repeated scheduled execution across restarts. Manual runs have independent IDs. Task reservations are committed before work. Startup marks interrupted tasks failed for inspection. Notifications have unique message identifiers, and reports use one notice per India date. Activity logs store structured event details. API keys and document bodies stay out of these log messages.

Assisted queue processing moves unsupported work to Needs Review. Optional automatic Lever delivery requires an administrator-approved board, basic-form confirmation, an eligible match and explicit packet approval. A hash binds approval to fields, job identifiers, resume version and attachment bytes. Profile, posting or material changes invalidate approval. The worker commits an attempt before the network request. Missing confirmation prevents a second send and leaves the record for manual reconciliation. The system favors avoiding duplicate applications over replaying ambiguous requests. Manual confirmations are candidate-attested. Gmail suggestions never update the tracker directly.
