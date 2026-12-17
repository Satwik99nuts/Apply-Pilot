import { useState } from "react";
import {
  Upload,
  FileText,
  ExternalLink,
  RefreshCw,
  Plus,
  Link as LinkIcon,
} from "lucide-react";
import {
  useApp,
  Button,
  Field,
  Modal,
  Job,
  SourceName,
  Empty,
  Badge,
  date,
  pay,
  time,
} from "./core";

export function ProfileForm() {
  const { s, mutate, upload, busy } = useApp();
  const p = s.profile;
  const single = [
    "name",
    "email",
    "phone",
    "location",
    "graduation",
    "years",
  ] as const;
  const lists = [
    "skills",
    "languages",
    "frameworks",
    "education",
    "experience",
    "internships",
    "projects",
    "certifications",
    "achievements",
    "coursework",
  ] as const;
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        const data = { ...p, verified: f.has("verified") };
        for (const k of single) {
          const value = String(f.get(k) || "");
          if (k === "graduation" || k === "years")
            data[k] = value ? +value : null;
          else data[k] = value;
        }
        for (const k of lists)
          data[k] = String(f.get(k) || "")
            .split("\n")
            .map((i) => i.trim())
            .filter(Boolean);
        mutate("/profile", data, "PUT");
      }}
    >
      <section className="pad stack">
        <div className="row between wrap">
          <h2>Candidate details</h2>
          <Button type="button" variant="outline" onClick={upload}>
            <Upload />
            Replace resume
          </Button>
        </div>
        <p>
          Check each extracted fact against your resume. Edits replace the
          current profile and preserve the uploaded PDF.
        </p>
        <div className="two">
          {single.map((k) => (
            <Field
              key={k}
              label={
                k === "years"
                  ? "Years of experience"
                  : k === "graduation"
                    ? "Graduation year"
                    : k
              }
            >
              <input
                name={k}
                defaultValue={p[k] ?? ""}
                type={
                  k === "email"
                    ? "email"
                    : ["graduation", "years"].includes(k)
                      ? "number"
                      : "text"
                }
                step={k === "years" ? 0.1 : 1}
              />
            </Field>
          ))}
        </div>
      </section>
      <section className="pad stack">
        <h2>Qualifications</h2>
        <p>
          Enter one item per line. Keep each project or experience with its own
          description.
        </p>
        <div className="two">
          {lists.map((k) => (
            <Field label={k} key={k}>
              <textarea name={k} rows={4} defaultValue={p[k].join("\n")} />
            </Field>
          ))}
        </div>
        <details>
          <summary>Fact sources</summary>
          {Object.entries(s.sources).map(([key, v]) => (
            <div key={key}>
              {Object.entries(v).map(([fact, source]) => (
                <p key={fact}>
                  {key} · {fact} — {source}
                </p>
              ))}
            </div>
          ))}
        </details>
        <label className="row">
          <input type="checkbox" name="verified" defaultChecked={p.verified} />I
          verified these facts for matching and application materials.
        </label>
        <Button disabled={busy}>Save profile</Button>
      </section>
    </form>
  );
}
export function Imports({
  close,
  postingUrl = "",
}: {
  close: () => void;
  postingUrl?: string;
}) {
  const { mutate, busy } = useApp();
  const [csv, setCsv] = useState(false);
  const [link, setLink] = useState(false);
  return (
    <Modal title="Import jobs" close={close}>
      <div className="row tabs wrap">
        <Button
          variant={!csv && !link ? "soft" : "ghost"}
          onClick={() => {
            setCsv(false);
            setLink(false);
          }}
        >
          Manual entry
        </Button>
        <Button
          variant={link ? "soft" : "ghost"}
          onClick={() => {
            setCsv(false);
            setLink(true);
          }}
        >
          Posting link
        </Button>
        <Button
          variant={csv ? "soft" : "ghost"}
          onClick={() => {
            setCsv(true);
            setLink(false);
          }}
        >
          CSV file
        </Button>
      </div>
      {link ? (
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault();
            if (
              await mutate(
                "/import-link",
                Object.fromEntries(new FormData(e.currentTarget)),
              )
            )
              close();
          }}
        >
          <p>
            Fetch one job through its official Greenhouse, Ashby or Lever API.
            New boards stay disabled until you enable them.
          </p>
          <Field label="Company">
            <input name="company" required />
          </Field>
          <Field label="Public posting link">
            <input type="url" required name="url" placeholder="https://" />
          </Field>
          <Button disabled={busy}>Import posting</Button>
        </form>
      ) : (
        <>
          <form
            key={String(csv)}
            className="stack"
            onSubmit={async (e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              const d = Object.fromEntries(
                [...form.entries()].filter(([, v]) => v),
              );
              if (
                await mutate(
                  csv ? "/csv" : "/jobs",
                  csv
                    ? form
                    : {
                        ...d,
                        required: String(d.required || "")
                          .split("\n")
                          .filter(Boolean),
                      },
                )
              )
                close();
            }}
          >
            {csv ? (
              <>
                <p>
                  Use title and company headers. Optional columns include url,
                  description, location, employment, compensation, deadline,
                  posted, experience and skills. Separate skills with | and use
                  YYYY-MM-DD for dates.
                </p>
                <input type="file" name="file" required accept=".csv" />
              </>
            ) : (
              <>
                <Field label="Application URL">
                  <input
                    type="url"
                    name="url"
                    defaultValue={postingUrl}
                    placeholder="https://…"
                  />
                </Field>
                <p>
                  LinkedIn, Indeed and Naukri direct links are saved locally.
                  Verify the company, title and description against the posting
                  before importing.
                </p>
                <div className="two">
                  <Field label="Job title">
                    <input name="title" required />
                  </Field>
                  <Field label="Company">
                    <input name="company" required />
                  </Field>
                  <Field label="Location">
                    <input name="location" />
                  </Field>
                  <Field label="Pay and period">
                    <input
                      name="compensation"
                      placeholder="INR per year or month"
                    />
                  </Field>
                  <Field label="Posted">
                    <input type="date" name="posted" />
                  </Field>
                  <Field label="Deadline">
                    <input type="date" name="deadline" />
                  </Field>
                </div>
                <Field label="Job description">
                  <textarea
                    name="description"
                    rows={5}
                    placeholder="Paste the posting here. Links are saved without scraping."
                  />
                </Field>
                <Field label="Required application questions">
                  <textarea name="required" placeholder="One per line" />
                </Field>
              </>
            )}
            <Button disabled={busy}>
              <Upload />
              Import {csv ? "CSV" : "job"}
            </Button>
          </form>
        </>
      )}
    </Modal>
  );
}
export function Boards() {
  const { s, busy, mutate } = useApp();
  return (
    <>
      <section className="pad stack">
        <h2>Job boards</h2>
        {[
          {
            kind: "Himalayas",
            token: "IN",
            company: "India and worldwide",
            hint: "Remote technology roles and internships open to India. Six public searches per sync.",
          },
          {
            kind: "HN Hiring",
            token: "whoishiring",
            company: "Who is hiring?",
            hint: "Direct posts from the latest monthly hiring thread. Verify locations and requirements manually.",
          },
        ].map(({ hint, ...board }) =>
          s.boards.some((b) => b.kind === board.kind) ? null : (
            <div key={board.kind} className="row entry wrap">
              <div className="grow">
                <strong>{board.kind}</strong>
                <p>{hint}</p>
              </div>
              <Button
                variant="soft"
                disabled={busy}
                onClick={() => mutate("/boards", board)}
              >
                Add {board.kind}
              </Button>
            </div>
          ),
        )}
        {s.boards.map((b) => (
          <div key={b.id} className="row entry wrap">
            <span className="tile">
              <LinkIcon />
            </span>
            <div className="grow">
              <h3>
                {b.company} · {b.kind}
              </h3>
              <small>
                {b.health} · {time(b.checked)}
              </small>
            </div>
            <Button
              variant="ghost"
              onClick={() => mutate("/boards/" + b.id + "/toggle")}
            >
              {b.enabled ? "Disable" : "Enable"}
            </Button>
            <Button
              variant="outline"
              disabled={!b.enabled || busy}
              onClick={() => mutate("/boards/" + b.id + "/sync")}
            >
              <RefreshCw />
              Sync
            </Button>
          </div>
        ))}
        {!s.boards.length && (
          <Empty>Add a public company board to discover opportunities.</Empty>
        )}
      </section>
      <form
        className="pad stack card"
        onSubmit={async (e) => {
          e.preventDefault();
          const el = e.currentTarget;
          if (await mutate("/boards", Object.fromEntries(new FormData(el))))
            el.reset();
        }}
      >
        <h2>Connect a company board</h2>
        <div className="two">
          <Field label="Board type">
            <select name="kind">
              {["Ashby", "Lever", "Greenhouse", "RSS"].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </Field>
          <Field label="Company">
            <input name="company" required />
          </Field>
        </div>
        <Field label="Public board slug or HTTPS feed URL">
          <input
            name="token"
            placeholder="Company slug, e.g. certa on Ashby"
            required
          />
        </Field>
        <Button disabled={busy}>
          <Plus />
          Add board
        </Button>
      </form>
    </>
  );
}
export function JobDetails({
  j,
  children,
}: {
  j: Job;
  children?: React.ReactNode;
}) {
  const { open, mutate } = useApp();
  const m = j.match;
  return (
    <Modal title={j.title} close={() => open(null)} wide>
      <div className="stack">
        <div className="row wrap">
          <strong>{j.company}</strong> · {j.location || "Location unknown"} ·{" "}
          <SourceName job={j} />
          <Badge value={j.application.status} />
        </div>
        <div className="row wrap">
          {j.url && (
            <a
              className="btn primary"
              href={j.url}
              target="_blank"
              rel="noreferrer"
            >
              Original listing <ExternalLink />
            </a>
          )}
          <Button
            variant="outline"
            onClick={() => mutate("/jobs/" + j.id + "/save")}
          >
            {j.saved ? "Remove bookmark" : "Save job"}
          </Button>
        </div>
        <section className="pad stack">
          <div className="row between">
            <h2>
              {m.score === null ? "Unscored" : m.score + "% · " + m.category}
            </h2>
            <Badge value={m.eligibility} />
          </div>
          <p>
            Compatibility only · {m.confidence} confidence · {pay(j)} · {m.pay}
          </p>
          <p>
            {j.employment || "Type unknown"} · {j.arrangement || "Mode unknown"}{" "}
            ·{" "}
            {j.experience === null
              ? "Experience unknown"
              : j.experience + "+ years"}{" "}
            · Batches {j.graduation.join(", ") || "unknown"}
          </p>
          <p>
            Posted {date(j.posted, true)} · Deadline {date(j.deadline, true)}
          </p>
          {Object.entries({
            Matches: m.matched,
            "Missing skills": m.missing,
            Projects: m.projects,
            Reasons: m.reasons,
            "Needs review": m.review,
            Excluded: m.reject,
            Unknown: m.unknown,
          }).map(([label, list]) =>
            list.length ? (
              <div key={label}>
                <strong>{label}</strong>
                <p>{list.join(" · ")}</p>
              </div>
            ) : null,
          )}
          {m.score !== null && (
            <details>
              <summary>Score breakdown</summary>
              {Object.entries(m.parts).map(([name, value]) => (
                <p key={name}>
                  {name} · {value} points
                </p>
              ))}
            </details>
          )}
        </section>
        {children}
        <details>
          <summary>
            <FileText size={15} /> Description ·{" "}
            {j.external_id || "Manual import"}
          </summary>
          <p className="pre">{j.description || "No description provided"}</p>
        </details>
      </div>
    </Modal>
  );
}
