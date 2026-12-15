# Integration configuration

Keep secrets in an ignored local .env file or an OS-managed environment. Restart the API after changes. The Integrations page reports which services are configured. Credentials and candidate records belong to a single trusted local account. Anyone with access to the local server can use it.

## Public discovery

The [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html) supplies listings with the content parameter. [Lever Postings](https://github.com/lever/postings-api) uses global postings in batches of 100. [Ashby Job Postings](https://developers.ashbyhq.com/docs/public-job-posting-api) uses listed postings with compensation requested. [RSS](https://www.rssboard.org/rss-specification) and [Atom](https://www.rfc-editor.org/rfc/rfc4287) accept a public HTTPS feed URL. Only add sources you may use. Preview the employer's own listing before applying.

Use Integrations → Add board and enter the company and the public slug. This workspace started with Certa (Ashby, `certa`), Atlan (Ashby, `atlan`), Groww (Greenhouse, `groww`) and Zeta (Lever, `zeta`). A new database starts empty. Sync jobs refreshes all enabled boards. A successful complete snapshot can expire absent jobs. Feed rotation alone never expires an RSS entry. Check source health after a failed sync. The reader limits requests per host, retries transient failures, caps response size and skips redirects. No login, scraping, challenge handling or platform browser sessions are used.

Import job → Posting link accepts a public jobs.lever.co, jobs.ashbyhq.com, boards.greenhouse.io or job-boards.greenhouse.io posting. It uses the documented public board endpoint and saves the selected posting only. Other companies and sites such as LinkedIn, Naukri and Workday can be entered manually with the URL and description, or from authorized email alerts and CSV. New boards from single-link imports are disabled until explicitly enabled.

CSV is UTF-8 with headers. Required columns are `company,title`. Optional columns are `description,location,employment,arrangement,skills,experience,graduation,compensation,amount,posted,deadline,url,external_id,required`. Dates use YYYY-MM-DD. Use a pipe between list items for skills, graduation years and required questions. Enter amount as INR per month for internships or INR per year for other employment. Omit unknown values. Import at most 1,000 rows or 5 MB. Invalid rows roll back the batch.

## Email and notifications

Import a .eml file in Integrations for local classification. Messages never confirm submissions or change stages. Open the bell for suggestions and copy details from alerts into a reviewed job import.

Optional Gmail requires a Google project with the Gmail API enabled. Follow the [desktop OAuth quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python), download a desktop client to data/gmail-client.json, install backend/optional.txt and run `.\.venv\Scripts\python.exe scripts/gmail.py` interactively. Grant read-only access. Set GMAIL_ENABLED=true and restart. The token stays in data/gmail-token.json. Use Integrations to read suggestions or run the queue. The client reads up to 150 likely messages from seven days via [list](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list) and [metadata](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get). Short snippets can miss context. Disable the flag and revoke access from your Google account to disconnect.

Outbound report delivery requires both ALLOW_NOTIFICATIONS=true and DRY_RUN=false. Only aggregate daily counts are sent. Configure TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID for the [Telegram Bot API](https://core.telegram.org/bots/api#sendmessage) or SMTP_HOST, SMTP_PORT (implicit TLS, default 465), SMTP_USER, SMTP_PASSWORD and REPORT_TO for mail. A manual report run can also deliver a summary when enabled. Check recipients first. If one channel fails after the other succeeds, retrying may duplicate a notification.

## Application modes

Manual provides original links and tracking. Assisted is the default and creates local materials and a practice form. The preview uses only the current verified profile and saved answers. Check questions on the actual site. The app never types into arbitrary third-party forms. Unknown or custom questions, identity verification, legal declarations, work rights and CAPTCHAs require you to finish on the employer site. Record a manual submission only with a genuine receipt.

Automatic mode supports the [Lever application API](https://github.com/lever/postings-api#apply-to-a-job-posting) only for a board whose administrator has explicitly authorized this use. A public listing does not grant that permission. Keep DRY_RUN=true for development. In a separately authorized environment, configure LEVER_APPROVED_BOARD, LEVER_API_KEY and LEVER_BASIC_FORM_CONFIRMED=true only after the administrator confirms that the basic name, email, optional phone, PDF resume and comments payload meets all required fields and consent rules. Keep the board enabled. Automatic mode plus DRY_RUN=false exposes an approval button for supported packets. Review the packet first. Approval authorizes a future queue run to send that exact application. The employer may automatically email the candidate. Revoke approval before the queue runs to cancel it.

Only replies with HTTP 200, ok=true and applicationId confirm delivery. An attempted send consumes capacity and is never automatically replayed, including on timeout or rate limiting. Check the employer's site and any receipt before taking further action. Pausing prevents future schedules and clears approvals. Already started requests cannot be recalled.

## Local models

The [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) describes the Sentence Transformer used for optional local inference. scripts/embeddings.py downloads its tokenizer and ONNX weights from one revision. Matching uses mean pooling and normalized cosine similarity. The app reads files locally and falls back to token cosine without them. Never load model files from an untrusted source.

To request writing suggestions, configure OLLAMA_MODEL with an installed local model and run [Ollama](https://docs.ollama.com/api/generate) on loopback port 11434. The preview asks for confirmation before sharing a letter with that local service. Suggestions stay separate from saved materials. Use a local-only model. No paid AI keys are required.
