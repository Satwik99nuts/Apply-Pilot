# Integration configuration

Keep secrets in an ignored local .env file or an OS-managed environment. Restart the API after changes. The Integrations page reports which services are configured. Credentials and candidate records belong to a single trusted local account. Anyone with access to the local server can use it.

## Public discovery

Two optional searches run on the same discovery and refresh schedule as company boards. Click **Add Himalayas** and **Add HN Hiring** under Integrations, then sync. A fresh database remains empty until sources are added.

- [Himalayas](https://himalayas.app/api) searches internships and entry-level technology roles open to India. Each sync samples three internship pages and three job queries, including a rotating specialty. It uses fixed public terms and sends no candidate data. Results retain the provider's original application link. Its update timestamp is not a publication date. Rolling pages change, so absence from one search does not close a role. Check the original listing before applying.
- [Hacker News Search](https://hn.algolia.com/api) supplies top-level posts from the latest [Who is hiring? thread](https://news.ycombinator.com/submitted?id=whoishiring). Only supported headings with roles and India or potentially remote locations are considered. These are community posts, so check the poster, location, working hours and required experience yourself. Always review the source and contact an employer only when personally interested.

## Email Drafts

ApplyPilot reads addresses published in job descriptions and mail links. It looks for application instructions or recruitment mailboxes, filters common support and accommodation addresses and displays the original context. An address is a lead, never a verified identity. Inspect the source for restrictions, special subject lines, work samples, exact application method and required attachments. Unknown or obfuscated addresses are never guessed.

The draft list includes open, relevant roles with verified candidate facts. It omits closed, ineligible, previously attempted and senior roles. Some review-only listings have drafts even below the automatic shortlist threshold. These drafts do not change the shortlist or queue. A downloaded EML file opens as an unsent draft in compatible desktop mail apps. For webmail, copy the text and manually attach the reviewed resume. Edits apply to that export only. Use the Sent folder reference to log an existing attempt, then wait for a real employer acknowledgement before recording Applied.

## Daily email to me

The private daily report contains job links, screening outcomes, employer and role names, local actions and failures, receipts, hiring addresses and the current generated drafts. It goes only to the verified candidate mailbox. Leave DRY_RUN=true and ALLOW_NOTIFICATIONS=false for this feature. The personal report has its own opt-in. No employer receives the report. Keep the machine awake with the backend running at the scheduled time.

### Google sign-in on your Windows computer

1. Confirm your exact Google email in Candidate Profile and verify your profile. Install backend/optional.txt for fresh installations. Use the local Windows launcher for this browser flow.
2. Follow [Google's desktop OAuth setup](https://developers.google.com/workspace/gmail/api/quickstart/python) through client creation. Select a Google Cloud project, enable the Gmail API, configure the consent screen and add your own account as a test user if required. Create a **Desktop app** client and download the JSON. Keep this file private. You do not need the sample Python program.
3. Open **Integrations → Daily email to me → Connect my Gmail for reports**. Select that file, then choose **Sign in with Google**. The Google consent page opens in your default browser on the same computer. Use the verified profile address. The local app requests mailbox identity and [permission to send](https://developers.google.com/workspace/gmail/api/auth/scopes). It does not request inbox reading for reports. Close the callback tab and return to Integrations. Failed or cancelled sign-in can be retried after the three-minute timeout.
4. Click **Enable daily email** after the verified mailbox appears. Ensure Automation Settings has scheduling enabled. The default report time is 21:00 Asia/Kolkata. **Run daily report** uses today's one delivery and shows provider acceptance and message ID. Verify it in Gmail. A provider accepting a message cannot guarantee inbox placement.
5. Use **Disable daily email** to stop. To disconnect, also revoke access in [Google account connections](https://myaccount.google.com/connections). If the OAuth project is external and in Testing, [Google expires this refresh token after seven days](https://developers.google.com/identity/protocols/oauth2#expiration). Reconnect when prompted.

For command-line setup, save the desktop JSON as data/gmail-client.json and run `.\.venv\Scripts\python.exe scripts/gmail.py --reports`. Then enable daily email in the UI. The report grant lives in data/gmail-reports.json, separately from inbox authorization. Local files are unencrypted and ignored by Git. Never share credentials in chat or commits.

Alternatively configure implicit TLS SMTP in .env with PERSONAL_REPORTS_SMTP=true, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and REPORT_TO. The last address and SMTP_USER must both match your verified profile email. Restart and enable daily email. Gmail takes precedence if both are linked. Keep provider credentials private.

A unique daily reservation protects against duplicate sends across repeats and restarts. On an uncertain result, inspect your mailbox before taking action. Delivery stays blocked for that India calendar day. Authentication or configuration failures before reservation allow retry. Local reports remain available under generated/reports and in Integrations. The older aggregate channels below never receive these detailed drafts.

The [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html) supplies listings with the content parameter. [Lever Postings](https://github.com/lever/postings-api) uses global postings in batches of 100. [Ashby Job Postings](https://developers.ashbyhq.com/docs/public-job-posting-api) uses listed postings with compensation requested. [RSS](https://www.rssboard.org/rss-specification) and [Atom](https://www.rfc-editor.org/rfc/rfc4287) accept a public HTTPS feed URL. Only add sources you may use. Preview the employer's own listing before applying.

Use Integrations → Add board and enter the company and the public slug. This workspace started with Certa (Ashby, `certa`), Atlan (Ashby, `atlan`), Groww (Greenhouse, `groww`) and Zeta (Lever, `zeta`). A new database starts empty. Sync jobs refreshes all enabled boards. A successful complete snapshot can expire absent jobs. Feed rotation alone never expires an RSS entry. Check source health after a failed sync. The reader limits requests per host, retries transient failures, caps response size and skips redirects. No login, scraping, challenge handling or platform browser sessions are used.

Import job → Posting link accepts a public jobs.lever.co, jobs.ashbyhq.com, boards.greenhouse.io or job-boards.greenhouse.io posting. It uses the documented public board endpoint and saves the selected posting only. Other companies and sites such as LinkedIn, Naukri and Workday can be entered manually with the URL and description, or from authorized email alerts and CSV. New boards from single-link imports are disabled until explicitly enabled.

CSV is UTF-8 with headers. Required columns are `company,title`. Optional columns are `description,location,employment,arrangement,skills,experience,graduation,compensation,amount,posted,deadline,url,external_id,required`. Dates use YYYY-MM-DD. Use a pipe between list items for skills, graduation years and required questions. Enter amount as INR per month for internships or INR per year for other employment. Omit unknown values. Import at most 1,000 rows or 5 MB. Invalid rows roll back the batch.

## Email and notifications

### Reviewed job alerts

Import a .eml file up to 3 MB in Integrations for local classification. Messages never confirm submissions or change stages. Open Notifications and select **Review** beside a posting. Check the link and actual listing, then enter the employer, title, location and description. The app pre-fills the posting URL and leaves facts for you to verify. Returning to Notifications shows tracked links.

The parser recognizes up to 25 unique direct HTTPS links per message, including LinkedIn jobs/view links, Indeed viewjob links with a job key and Naukri job-listings links with a numeric ID. It reads HTML anchors and plain text without resolving redirects, loading images or logging into job sites. Review the original alert for unsupported links and other listings. Pasting a supported URL into Manual entry also removes tracking parameters and labels the source.

Optional Gmail requires a Google project with the Gmail API enabled. Follow the [desktop OAuth quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python), download a desktop client to data/gmail-client.json, install backend/optional.txt and run `.\.venv\Scripts\python.exe scripts/gmail.py` interactively. Grant read-only access. Set GMAIL_ENABLED=true and restart. The token stays in data/gmail-token.json. Use Integrations to read suggestions or run the queue. The client reads up to 150 likely messages from seven days via [list](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list) and [metadata](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get). Short snippets can miss context. Disable the flag and revoke access from your Google account to disconnect.

Optional **Read complete new Gmail job alerts** in Automation Settings adds a [raw message request](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages) for newly processed job alert subjects up to 3 MB. This may download attachments as part of the raw message. Only the subject, snippet, message identifier and supported posting links with labels are retained. Existing suggestions are skipped. Import an older alert as .eml to reprocess it. The separate report grant cannot read the inbox.

Outbound aggregate notifications require both ALLOW_NOTIFICATIONS=true and DRY_RUN=false. Only aggregate daily counts are sent. Configure TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID for the [Telegram Bot API](https://core.telegram.org/bots/api#sendmessage) or SMTP_HOST, SMTP_PORT (implicit TLS, default 465), SMTP_USER, SMTP_PASSWORD and REPORT_TO for mail. A manual report run can also deliver a summary when enabled. Check recipients first. If one channel fails after the other succeeds, retrying may duplicate a notification.

## Application modes

Manual provides original links and tracking. Assisted is the default and creates local materials and a practice form. The preview uses only the current verified profile and saved answers. Check questions on the actual site. The app never types into arbitrary third-party forms. Unknown or custom questions, identity verification, legal declarations, work rights and CAPTCHAs require you to finish on the employer site. Record a manual submission only with a genuine receipt.

Automatic mode supports the [Lever application API](https://github.com/lever/postings-api#apply-to-a-job-posting) only for a board whose administrator has explicitly authorized this use. A public listing does not grant that permission. Keep DRY_RUN=true for development. In a separately authorized environment, configure LEVER_APPROVED_BOARD, LEVER_API_KEY and LEVER_BASIC_FORM_CONFIRMED=true only after the administrator confirms that the basic name, email, optional phone, PDF resume and comments payload meets all required fields and consent rules. Keep the board enabled. Automatic mode plus DRY_RUN=false exposes an approval button for supported packets. Review the packet first. Approval authorizes a future queue run to send that exact application. The employer may automatically email the candidate. Revoke approval before the queue runs to cancel it.

Lever requires HTTP 200, ok=true and applicationId to confirm delivery.

For Ashby, the employer must explicitly authorize the exact job posting and confirm that name, email and a PDF alone meet all requirements including consent. Configure ASHBY_APPROVED_BOARD with the public board slug, ASHBY_APPROVED_POSTING with the posting UUID, ASHBY_API_KEY with the employer-provisioned key and ASHBY_BASIC_FORM_CONFIRMED=true. Only use credentials with appropriate [Ashby permissions](https://developers.ashbyhq.com/docs/authentication). The queue uses [jobPosting.info](https://developers.ashbyhq.com/reference/jobpostinginfo) to check the published posting and form before sending. Additional questions require manual completion. The [multipart application](https://developers.ashbyhq.com/docs/creating-a-custom-careers-page) excludes phone and cover letter. An unblocked [successful response](https://developers.ashbyhq.com/reference/applicationformsubmit) with a submitted form instance ID is required to confirm delivery.

Both providers require Automatic mode, live configuration, an enabled source, eligible status and approval of the exact preview. API callers must pass the preview_hash returned by the packet endpoint in the approval JSON. Old approvals require fresh review after this update. An attempted send consumes capacity and is never automatically replayed, including on timeout or rate limiting. Check the employer's site and any receipt before taking further action. Pausing prevents future schedules and clears approvals. Already started requests cannot be recalled.

## Local models

The [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) describes the Sentence Transformer used for optional local inference. scripts/embeddings.py downloads its tokenizer and ONNX weights from one revision. Matching uses mean pooling and normalized cosine similarity. The app reads files locally and falls back to token cosine without them. Never load model files from an untrusted source.

To request writing suggestions, configure OLLAMA_MODEL with an installed local model and run [Ollama](https://docs.ollama.com/api/generate) on loopback port 11434. The preview asks for confirmation before sharing a letter with that local service. Suggestions stay separate from saved materials. Use a local-only model. No paid AI keys are required.
