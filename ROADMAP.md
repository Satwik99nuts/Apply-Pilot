# Roadmap

## Next local improvements

- Evaluate extraction with user-approved, redacted resumes and a labeled collection of job requirements. Add OCR and robust multiline project grouping. Validate PDF font coverage for non-Latin scripts.
- Add user-confirmed answers to complex eligibility conditions such as backlogs, work rights, deadlines and academic thresholds. Keep eligibility distinct from similarity.
- Expand reviewed job alert imports with platform-specific permitted formats. Improve historical analytics for offers, intermediate stages and reopened jobs.
- Paginate the state API and load documents on demand as histories grow. Consider pgvector for large collections after profiling.
- Improve calendar editing, reminder snoozing and failure notifications.

## Integrations and deployment

- Validate Docker Compose and PostgreSQL in a Docker-capable environment. Add CI for Windows and Linux.
- Test user-authorized Gmail, local Ollama, SMTP and Telegram only with explicit configuration. Check final document appearance in the candidate's word processor.
- Validate any live Lever integration with the hiring team's documented permissions and supported fields before enabling it. Additional providers need first-party submission access.
- Before hosting outside a trusted local machine, add authenticated access, encrypted storage, retention policies and operational monitoring. Consider a dedicated queue worker when workload justifies it.
