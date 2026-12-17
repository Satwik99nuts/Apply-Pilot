import { useState, useEffect } from "react";
import {
  Copy,
  Download,
  Mail,
  Clock,
  ArrowUpRight,
  FileText,
} from "lucide-react";
import { toast } from "sonner";
import {
  useApp,
  Button,
  Badge,
  Empty,
  Field,
  Job,
  time,
  Modal,
  byScore,
  SourceName,
} from "./core";

export function EmailDrafts() {
  const { s, open, go } = useApp();
  const [filter, setFilter] = useState("All drafts");
  const jobs = s.jobs.filter((j) => j.draft).sort(byScore);
  const invited = jobs.filter((j) => j.draft?.contacts[0].explicit);
  const pending = s.jobs.filter(
    (j) => j.application.attempted && !j.application.submitted,
  );
  const receipts = s.jobs.filter((j) => j.application.submitted);
  const lists = {
    "All drafts": jobs,
    "Applications invited": invited,
    "Awaiting receipt": pending,
    Confirmed: receipts,
  };
  const list = lists[filter as keyof typeof lists];
  return (
    <>
      <section className="pad stack">
        <div className="row between wrap">
          <div>
            <h2>Hiring contacts</h2>
            <p>
              These addresses appear in job postings. Verify the employer and
              the instructions before sharing a resume.
            </p>
          </div>
          <Button variant="outline" onClick={() => go("Integrations")}>
            <Clock />
            Daily email settings
          </Button>
        </div>
        <div className="row wrap">
          {Object.entries(lists).map(([name, values]) => (
            <Button
              key={name}
              aria-pressed={filter === name}
              variant={filter === name ? "soft" : "ghost"}
              onClick={() => setFilter(name)}
            >
              {name} · {values.length}
            </Button>
          ))}
        </div>
        <p>
          {filter === "Awaiting receipt" || filter === "Confirmed"
            ? "Includes all application channels. Open a job for its timeline and receipt."
            : "Drafts use your current verified profile. Opening or downloading a draft never submits an application."}
        </p>
        {list.map((j) => (
          <div className="entry row wrap" key={j.id}>
            <div className="grow">
              <h3>{j.title}</h3>
              <p>
                {j.company} · <SourceName job={j} /> ·{" "}
                {j.location || "Check location"}
              </p>
              {j.draft ? (
                <>
                  <strong>{j.draft.contacts[0].email}</strong>
                  <small>
                    {j.draft.contacts[0].explicit
                      ? "Application instructions found"
                      : "Hiring mailbox only · check the application method"}
                  </small>
                </>
              ) : (
                <p>
                  {j.application.submitted
                    ? "Receipt recorded · " + j.application.confirmation
                    : "Attempt logged · " + time(j.application.attempted)}
                </p>
              )}
            </div>
            <Badge
              value={j.draft ? j.match.eligibility : j.application.status}
            />
            <Button variant="outline" onClick={() => open(j.id)}>
              {j.draft ? "Review draft" : "View timeline"}
              <ArrowUpRight />
            </Button>
          </div>
        ))}
        {!list.length && (
          <Empty>
            {!s.profile.verified
              ? "Verify your profile to generate drafts."
              : s.preferences.mode === "Manual"
                ? "Select Assisted mode to generate drafts."
                : filter === "All drafts"
                  ? "No suitable open role has a published hiring address. Check your sources or sync jobs."
                  : "No records in this group."}
          </Empty>
        )}
      </section>
    </>
  );
}

export function EmailEditor({
  job,
  draft,
}: {
  job: Job;
  draft: NonNullable<Job["draft"]>;
}) {
  const { mutate, busy } = useApp();
  const [recipient, setRecipient] = useState(draft.contacts[0].email);
  const [subject, setSubject] = useState(draft.subject);
  const [body, setBody] = useState(draft.body);
  const [attach, setAttach] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [reference, setReference] = useState("");
  const contact =
    draft.contacts.find((c) => c.email === recipient) || draft.contacts[0];
  const path = "/jobs/" + job.id;
  const resume = job.application.resume_id;
  const download = async () => {
    setDownloading(true);
    try {
      const response = await fetch("/api" + path + "/email-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          recipient: contact.email,
          subject,
          body,
          resume: attach ? resume : null,
        }),
      });
      if (!response.ok)
        throw Error(
          (await response.json()).detail || "Check your email fields",
        );
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await response.blob());
      link.download = "draft-" + job.id + ".eml";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      toast.success("Unsent draft downloaded");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not export draft");
    } finally {
      setDownloading(false);
    }
  };
  return (
    <section className="pad stack">
      <div className="row between wrap">
        <h2>Hiring email draft</h2>
        <Badge value="Unsent" />
      </div>
      <Field label="Published contact">
        <select
          value={contact.email}
          onChange={(e) => setRecipient(e.target.value)}
        >
          {draft.contacts.map((c) => (
            <option key={c.email}>{c.email}</option>
          ))}
        </select>
      </Field>
      <div className="evidence">
        <strong>
          {contact.explicit
            ? "Application instructions found"
            : "Hiring mailbox only · confirm applications are welcome"}
        </strong>
        <p className="pre">{contact.evidence}</p>
      </div>
      <Field label="Email subject">
        <input
          value={subject}
          maxLength={998}
          onChange={(e) => setSubject(e.target.value)}
        />
      </Field>
      <Field label="Email body">
        <textarea
          rows={8}
          maxLength={20000}
          value={body}
          onChange={(e) => setBody(e.target.value)}
        />
      </Field>
      {resume ? (
        <label className="row">
          <input
            type="checkbox"
            checked={attach}
            onChange={(e) => setAttach(e.target.checked)}
          />
          Attach tailored resume v{resume} to the downloaded draft
        </label>
      ) : (
        <p>Use Prepare materials below to include a job-specific PDF.</p>
      )}
      <div className="row wrap">
        <Button
          variant="outline"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(body);
              toast.success("Email body copied");
            } catch {
              toast.error("Select the email text to copy it manually.");
            }
          }}
        >
          <Copy />
          Copy body
        </Button>
        <Button
          disabled={busy || downloading || !subject.trim() || !body.trim()}
          onClick={download}
        >
          <Download />
          Download unsent .eml
        </Button>
      </div>
      <p>
        Edits apply to this download only. The daily report uses the generated
        text. Review the address, requested subject and attachments in your mail
        app before sending.
      </p>
      <details>
        <summary>Already sent it yourself?</summary>
        <form
          className="stack entry"
          onSubmit={async (e) => {
            e.preventDefault();
            if (
              confirm(
                "Record your existing sent email and block repeat attempts for this job? This will not send mail.",
              )
            )
              await mutate(path + "/record-email", {
                recipient: contact.email,
                reference,
              });
          }}
        >
          <Field label="Sent message ID or reference">
            <input
              required
              minLength={4}
              maxLength={250}
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
          </Field>
          <p>
            Use the reference from your Sent folder. An employer receipt is
            still needed to confirm an application.
          </p>
          <Button variant="outline" disabled={busy}>
            Record existing email attempt
          </Button>
        </form>
      </details>
    </section>
  );
}

export function PersonalReports() {
  const { s, mutate, busy } = useApp();
  const [preview, setPreview] = useState(false);
  const pref = s.preferences;
  const report = s.notifications.find((n) => n.kind === "Daily report");
  const last = s.tasks.find((t) => t.name === "delivery");
  const [connecting, setConnecting] = useState(false);
  const waiting = connecting || s.google_reports.waiting;
  useEffect(() => {
    if (!waiting) return;
    const interval = setInterval(async () => {
      try {
        const r = await fetch("/api/reports/google", { cache: "no-store" });
        if (r.ok && !(await r.json()).waiting) window.location.reload();
      } catch {
        clearInterval(interval);
        toast.error("Reload Integrations to check the sign-in result.");
      }
    }, 2500);
    return () => clearInterval(interval);
  }, [waiting]);
  return (
    <section className="pad stack">
      <div className="row between wrap">
        <h2 className="row">
          <Mail size={18} />
          Daily email to me
        </h2>
        <Badge
          value={
            pref.email_reports
              ? s.report_channel
                ? pref.enabled
                  ? "Scheduled"
                  : "Schedule paused"
                : "Reconnect mailbox"
              : "Off"
          }
        />
      </div>
      <p>
        At {pref.schedule.report} in {pref.zone}, get the sources checked, new
        roles, actions, failures, receipts and open hiring drafts. Only your
        verified address can receive this private report. It can run during
        application dry runs. No employers are contacted.
      </p>
      {s.report_channel && (
        <strong className="pre">
          {s.report_channel} · {s.profile.email}
        </strong>
      )}
      {s.google_reports.message && (
        <p role="status">{s.google_reports.message}</p>
      )}
      {!s.google_reports.desktop && (
        <p>
          Desktop sign-in is disabled on this host. Use the private host guide
          to connect or renew a Gmail report grant.
        </p>
      )}
      {s.google_reports.desktop && s.report_channel !== "SMTP" && (
        <details>
          <summary>
            {s.report_channel
              ? "Reconnect Google account"
              : "Connect my Gmail for reports"}
          </summary>
          <form
            className="stack entry"
            onSubmit={async (e) => {
              e.preventDefault();
              const data = new FormData(e.currentTarget);
              if (!(data.get("file") as File)?.size) data.delete("file");
              if (await mutate("/reports/google", data)) setConnecting(true);
            }}
          >
            <p>
              1. Confirm your Google address on Candidate Profile. In Google
              Cloud, enable Gmail API, add your account as a test user and
              download a Desktop OAuth client JSON. Keep the file on your
              computer.
            </p>
            <a
              className="underline"
              href="https://developers.google.com/workspace/gmail/api/quickstart/python"
              target="_blank"
              rel="noreferrer"
            >
              Google desktop OAuth setup
            </a>
            <Field
              label={
                s.google_reports.has_client
                  ? "Desktop OAuth client · optional override"
                  : "Desktop OAuth client JSON"
              }
            >
              <input
                type="file"
                accept=".json"
                name="file"
                required={!s.google_reports.has_client}
              />
            </Field>
            <p>
              2. Sign in on this computer with your verified address. Google
              will ask for permission to identify your mailbox and send email.
              ApplyPilot uses this connection only to email your own daily
              report.
            </p>
            <Button
              variant="outline"
              disabled={
                waiting || busy || !s.profile.verified || !s.profile.email
              }
            >
              {waiting ? "Waiting for Google…" : "Sign in with Google"}
            </Button>
            <p>
              3. Turn on daily email below after the address is verified. If the
              Google consent screen is in Testing, you may need to reconnect
              after seven days.
            </p>
          </form>
        </details>
      )}
      <div className="row wrap">
        <Button
          variant="outline"
          disabled={busy || (!s.report_channel && !pref.email_reports)}
          onClick={() =>
            mutate(
              "/preferences",
              { ...pref, email_reports: !pref.email_reports },
              "PUT",
            )
          }
        >
          {pref.email_reports ? "Disable daily email" : "Enable daily email"}
        </Button>
        <Button
          disabled={busy}
          onClick={() => {
            if (
              !pref.email_reports ||
              confirm(
                "Generate today's report and send one copy to your linked mailbox? This uses today's single email delivery.",
              )
            )
              mutate("/tasks/report");
          }}
        >
          {pref.email_reports ? "Run daily report" : "Generate local report"}
        </Button>
        {report && (
          <Button variant="ghost" onClick={() => setPreview(true)}>
            <FileText />
            View last report
          </Button>
        )}
      </div>
      {last && (
        <p className="pre">
          {time(last.created)} · {last.status} · {last.message}
        </p>
      )}
      {report && preview && (
        <Modal title="Daily report" wide close={() => setPreview(false)}>
          <p className="pre">{report.details}</p>
        </Modal>
      )}
    </section>
  );
}
