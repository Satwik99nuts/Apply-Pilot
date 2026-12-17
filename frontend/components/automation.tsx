import { useState } from "react";
import { Pause, Play, RefreshCw, Save, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { useApp, Field, Button, Modal, Badge, Empty, Job, time } from "./core";
const names: Record<string, string> = {
  discover: "Discover jobs",
  shortlist: "Match and shortlist",
  prepare: "Prepare materials",
  refresh: "Refresh listings",
  queue: "Process queue",
  report: "Daily report",
  delivery: "Personal email delivery",
  inbox: "Gmail sync",
};
export function Settings() {
  const { s, mutate, busy } = useApp();
  const c = s.preferences;
  const [values, setValues] = useState(c);
  const [roles, setRoles] = useState(c.roles.join(", ")),
    [locations, setLocations] = useState(c.locations.join(", "));
  const split = (v: string) =>
    v
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
  const update = (body: typeof c) => mutate("/preferences", body, "PUT");
  const num = (
    k: "salary" | "stipend" | "max_experience" | "limit" | "threshold",
    title: string,
  ) => (
    <Field label={title}>
      <input
        required
        type="number"
        min={k === "limit" ? 1 : 0}
        step={k === "max_experience" ? 0.5 : 1}
        value={values[k]}
        onChange={(e) => setValues({ ...values, [k]: +e.target.value })}
      />
    </Field>
  );
  return (
    <>
      <section className="pad stack">
        <div className="row between wrap">
          <div>
            <h2>{c.enabled ? "Automation enabled" : "Automation paused"}</h2>
            <p>
              {c.mode} mode ·{" "}
              {s.config.dry
                ? "Application dry run"
                : "Live integrations enabled"}{" "}
              · {c.zone}
            </p>
          </div>
          <Button
            disabled={busy}
            onClick={() => update({ ...c, enabled: !c.enabled })}
          >
            {c.enabled ? (
              <>
                <Pause />
                Pause all
              </>
            ) : (
              <>
                <Play />
                Enable schedule
              </>
            )}
          </Button>
        </div>
        <p>
          Keep the computer awake and the backend running. Pausing stops future
          scheduled runs. Run now uses saved settings and works while paused.
          {c.email_reports
            ? " Your daily email is enabled separately."
            : " Daily email is off. Set it up in Integrations."}
        </p>
      </section>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          update({
            ...values,
            roles: split(roles),
            locations: split(locations),
            enabled: c.enabled,
          });
        }}
      >
        <section className="pad stack">
          <h2>Schedule</h2>
          <label className="row">
            <input
              type="checkbox"
              checked={values.recover_reports}
              onChange={(e) =>
                setValues({ ...values, recover_reports: e.target.checked })
              }
            />
            Run today’s missed report when scheduling resumes
          </label>
          <p>
            If today’s scheduled time has passed, the next minute check can
            generate a report and send it through enabled channels. Failed runs
            and application submissions are never retried here.
          </p>
          <label className="row">
            <input
              type="checkbox"
              checked={values.gmail_alert_links}
              onChange={(e) =>
                setValues({ ...values, gmail_alert_links: e.target.checked })
              }
            />
            Read complete new Gmail job alerts to extract posting links
          </label>
          <p>
            Requires separate read-only Gmail access. During inbox sync,
            ApplyPilot reads matching alerts up to 3 MB, keeping only the
            subject, snippet and supported links. Review each job in
            Notifications before importing.
          </p>
          <div className="two">
            <Field label="Application mode">
              <select
                value={values.mode}
                onChange={(e) => setValues({ ...values, mode: e.target.value })}
              >
                {["Manual", "Assisted", "Automatic"].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </Field>
            <Field label="IANA time zone">
              <input
                required
                value={values.zone}
                onChange={(e) => setValues({ ...values, zone: e.target.value })}
              />
            </Field>
            {num("limit", "Daily submission limit · max 100")}
            {num("threshold", "Shortlist score · 0 to 100")}
          </div>
          {values.mode === "Automatic" && (
            <p>
              Automatic mode requires an authorized Lever or Ashby board, an
              approved basic form and your separate approval for each exact
              packet. Other applications go to review.
            </p>
          )}
          {Object.entries(values.schedule).map(([k, v]) => (
            <div className="row entry wrap" key={k}>
              <strong className="grow">{names[k]}</strong>
              <input
                type="time"
                aria-label={names[k]}
                required
                value={v}
                onChange={(e) =>
                  setValues({
                    ...values,
                    schedule: { ...values.schedule, [k]: e.target.value },
                  })
                }
              />
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => {
                  if (
                    k === "report" &&
                    c.email_reports &&
                    !confirm(
                      "Send today's report with open drafts to your linked mailbox? This uses today's single delivery.",
                    )
                  )
                    return;
                  if (
                    k !== "queue" ||
                    s.config.dry ||
                    c.mode !== "Automatic" ||
                    confirm("Process approved live submissions now?")
                  )
                    mutate("/tasks/" + k);
                }}
              >
                <Play />
                Run now
              </Button>
            </div>
          ))}
        </section>
        <section className="pad stack">
          <h2>Job preferences</h2>
          <Field label="Target roles · comma separated">
            <textarea
              rows={4}
              value={roles}
              onChange={(e) => setRoles(e.target.value)}
            />
          </Field>
          <Field label="Locations · comma separated">
            <input
              value={locations}
              onChange={(e) => setLocations(e.target.value)}
            />
          </Field>
          <div className="two">
            {num("salary", "Minimum annual salary · INR")}
            {num("stipend", "Minimum monthly stipend · INR")}
            {num("max_experience", "Maximum required experience · years")}
          </div>
          <div className="row wrap">
            {["Remote", "Hybrid", "Onsite"].map((k) => (
              <label className="row" key={k}>
                <input
                  type="checkbox"
                  checked={values.modes.includes(k)}
                  onChange={(e) =>
                    setValues({
                      ...values,
                      modes: e.target.checked
                        ? [...values.modes, k]
                        : values.modes.filter((v) => v !== k),
                    })
                  }
                />
                {k}
              </label>
            ))}
          </div>
          <label className="row">
            <input
              type="checkbox"
              checked={values.remote_worldwide}
              onChange={(e) =>
                setValues({ ...values, remote_worldwide: e.target.checked })
              }
            />
            International remote roles accepting Indian applicants
          </label>
          <label className="row">
            <input
              type="checkbox"
              checked={values.exclude_unpaid}
              onChange={(e) =>
                setValues({ ...values, exclude_unpaid: e.target.checked })
              }
            />
            Exclude unpaid internships
          </label>
        </section>
        <section className="pad stack">
          <h2>
            Matching weights ·{" "}
            {Object.values(values.weights).reduce((a, b) => a + b, 0)} / 100
          </h2>
          <p>
            Similarity engine · {s.engine}. Scores measure compatibility, not
            hiring probability.
          </p>
          <div className="two">
            {Object.entries(values.weights).map(([k, v]) => (
              <Field key={k} label={k}>
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={v}
                  onChange={(e) =>
                    setValues({
                      ...values,
                      weights: { ...values.weights, [k]: +e.target.value },
                    })
                  }
                />
              </Field>
            ))}
          </div>
        </section>
        <div className="saveBar">
          <Button disabled={busy}>
            <Save />
            Save settings
          </Button>
        </div>
      </form>
      <section className="pad stack">
        <h2>Execution history</h2>
        {s.tasks.length ? (
          s.tasks.map((t) => (
            <div className="row entry wrap" key={t.id}>
              <Badge value={t.status} />
              <div className="grow">
                <strong>{names[t.name]}</strong>
                <p>
                  {time(t.created)} · {t.message}
                </p>
              </div>
              {t.status === "Failed" && (
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => {
                    if (
                      (s.config.dry &&
                        !(t.name === "report" && c.email_reports)) ||
                      confirm("Retry this task with the current live settings?")
                    )
                      mutate("/tasks/" + t.name);
                  }}
                >
                  <RefreshCw />
                  Retry
                </Button>
              )}
            </div>
          ))
        ) : (
          <Empty>Run a task to see its history.</Empty>
        )}
      </section>
    </>
  );
}
type PacketData = {
  provider: string;
  external_id: string;
  preview_hash: string;
  form: Record<string, string>;
  questions: Record<string, string>;
  missing: string[];
  permitted: boolean;
  resume: number;
  letter: number;
  board: string;
};
export function Assistance({ j }: { j: Job }) {
  const { s, busy, mutate } = useApp();
  const [data, set] = useState<PacketData>();
  const a = j.application;
  const path = "/applications/" + a.id;
  if (
    !a.resume_id ||
    a.submitted ||
    a.attempted ||
    ["Expired", "Withdrawn"].includes(a.status) ||
    s.preferences.mode === "Manual"
  )
    return null;
  return (
    <>
      <div className="row wrap">
        <Button
          variant="soft"
          onClick={async () => {
            try {
              const r = await fetch("/api" + path + "/packet");
              const value = await r.json();
              if (!r.ok) throw Error(value.detail);
              set(value);
            } catch (e) {
              toast.error(
                e instanceof Error ? e.message : "Cannot load packet",
              );
            }
          }}
        >
          <ShieldCheck />
          Autofill preview
        </Button>
        {a.approval && (
          <Button variant="outline" onClick={() => mutate(path + "/revoke")}>
            Revoke approval
          </Button>
        )}
      </div>
      {data && (
        <Modal title="Autofill preview" close={() => set(undefined)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              mutate(path + "/dry-run");
            }}
          >
            <p>
              Local practice form · Nothing leaves your computer. Edit your
              profile or answer bank and prepare again to change these fields.
            </p>
            {Object.entries({ ...data.form, ...data.questions }).map(
              ([k, v]) => (
                <Field label={k} key={k}>
                  {k === "comments" ? (
                    <textarea name={k} rows={6} value={v} readOnly />
                  ) : (
                    <input name={k} readOnly value={v} />
                  )}
                </Field>
              ),
            )}
            <p>
              <a href={`/api/resumes/${data.resume}/pdf`}>
                Review attached resume v{data.resume}
              </a>
              {data.form.comments && " · Cover letter included in comments"}
            </p>
            {data.permitted && (
              <p>
                {data.provider} · {data.board} · Posting {data.external_id}
                {data.provider === "Ashby" &&
                  " · Only name, email and PDF will be sent."}
              </p>
            )}
            {data.missing.length > 0 && (
              <p>Required answers missing · {data.missing.join(", ")}</p>
            )}
            <Button disabled={busy || !!data.missing.length}>
              Validate dry run
            </Button>
            {!s.config.dry &&
            data.permitted &&
            a.status === "Ready to Apply" &&
            j.match.eligibility === "Eligible" &&
            s.preferences.mode === "Automatic" &&
            !a.approval ? (
              <Button
                type="button"
                variant="outline"
                disabled={busy || !!data.missing.length}
                onClick={async () => {
                  if (
                    confirm(
                      "Approve sending this exact packet to " +
                        data.board +
                        " through " +
                        data.provider +
                        " on the next queue run?",
                    ) &&
                    (await mutate(path + "/approve", {
                      preview_hash: data.preview_hash,
                    }))
                  )
                    set(undefined);
                }}
              >
                Approve live {data.provider} submission
              </Button>
            ) : (
              <p>
                {a.approval
                  ? "Approved for queue processing"
                  : "Complete the application on the original site. Automatic submission is unavailable for this packet."}
              </p>
            )}
          </form>
        </Modal>
      )}
    </>
  );
}
export function Connections() {
  const { s, mutate, busy } = useApp();
  const details = [
    [
      "gmail",
      "Gmail · read only",
      "Use scripts/gmail.py with a desktop OAuth client and set GMAIL_ENABLED=true.",
    ],
    [
      "telegram",
      "Telegram summaries",
      "Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.",
    ],
    [
      "smtp",
      "Email summaries",
      "Set SMTP_HOST, SMTP_USER, SMTP_PASSWORD and REPORT_TO.",
    ],
    [
      "lever",
      "Lever submission",
      "Requires explicit board permission and a confirmed basic form. Configure only with the board administrator.",
    ],
    [
      "ashby",
      "Ashby submission",
      "Requires employer authorization for one posting, a confirmed name, email and PDF form, and your approval of the exact packet.",
    ],
    [
      "ollama",
      "Local editing suggestions",
      "Set OLLAMA_MODEL to a locally installed model.",
    ],
  ];
  return (
    <section className="pad stack">
      <h2>Optional connections</h2>
      <p>
        Keep credentials in the project .env file. Restart the API after
        changes. Aggregate alerts are{" "}
        {s.config.notifications ? "enabled" : "off"}. Submission dry run is{" "}
        {s.config.dry ? "on" : "off"}.
      </p>
      {details.map(([key, name, hint]) => (
        <div key={key} className="entry">
          <div className="row between">
            <strong>{name}</strong>
            <Badge value={s.config[key] ? "Configured" : "Off"} />
          </div>
          <p>{hint}</p>
        </div>
      ))}
      <Button
        disabled={!s.config.gmail || busy}
        onClick={() => mutate("/tasks/inbox")}
      >
        Read Gmail suggestions
      </Button>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          mutate("/inbox", new FormData(e.currentTarget));
        }}
      >
        <Field label="Import a job alert or application message locally">
          <input name="file" required type="file" accept=".eml" />
        </Field>
        <p>
          Open Notifications to review LinkedIn, Indeed and Naukri links. No
          posting is opened or imported automatically.
        </p>
        <Button variant="outline">Classify email</Button>
      </form>
    </section>
  );
}
