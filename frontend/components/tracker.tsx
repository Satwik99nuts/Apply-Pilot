import { useEffect, useState } from "react";
import {
  Download,
  FilePlus2,
  Columns3,
  Table2,
  ArrowRight,
  CalendarDays,
} from "lucide-react";
import {
  useApp,
  Button,
  Field,
  Empty,
  Badge,
  Modal,
  Listings,
  Job,
  Resume,
  queue,
  time,
  date,
} from "./core";

function Downloads({ path }: { path: string }) {
  return (
    <div className="row">
      {["pdf", "docx"].map((fmt) => (
        <a
          key={fmt}
          className="btn outlineBtn"
          href={"/api/" + path + "/" + fmt}
        >
          <Download />
          {fmt.toUpperCase()}
        </a>
      ))}
    </div>
  );
}
function History({ j }: { j: Job }) {
  const [list, setList] = useState<
    { id: number; created: string; note: string; status: string }[]
  >([]);
  useEffect(() => {
    fetch("/api/applications/" + j.application.id + "/history")
      .then((r) => r.json())
      .then(setList)
      .catch(() => setList([]));
  }, [j]);
  return (
    <details>
      <summary>Application timeline</summary>
      {list.map((h) => (
        <div key={h.id} className="entry">
          <strong>{h.status}</strong>
          <p>
            {time(h.created)} · {h.note}
          </p>
        </div>
      ))}
    </details>
  );
}
export function Track({ j, children }: { j: Job; children?: React.ReactNode }) {
  const { s, mutate, go, busy } = useApp();
  const a = j.application;
  const [status, setStatus] = useState(a.status);
  const letter = s.letters.find((l) => l.resume_id === a.resume_id);
  const [peek, preview] = useState(false);
  return (
    <>
      <section className="pad stack">
        <h2>Application materials</h2>
        {j.source === "Greenhouse" &&
          !a.submitted &&
          !["Expired", "Withdrawn"].includes(a.status) && (
            <Button
              variant="outline"
              disabled={busy}
              onClick={() => mutate("/jobs/" + j.id + "/questions")}
            >
              Check Greenhouse form
            </Button>
          )}
        {!!j.required.length && (
          <div>
            <strong>Additional required questions</strong>
            {j.required.map((q) => (
              <p key={q}>
                {q} ·{" "}
                {s.answers.some((v) => v.question === q)
                  ? "Answer saved"
                  : "Needs your input"}
              </p>
            ))}
            <Button variant="soft" onClick={() => go("Cover Letters")}>
              Open answer bank
            </Button>
          </div>
        )}
        {a.resume_id && (
          <>
            <div className="row wrap">
              <strong>Resume v{a.resume_id}</strong>
              <Downloads path={"resumes/" + a.resume_id} />
              <Button variant="soft" onClick={() => preview(true)}>
                Preview packet
              </Button>
            </div>
            {peek && (
              <Modal
                wide
                title="Application preview"
                close={() => preview(false)}
              >
                <Packet resume={s.resumes.find((r) => r.id === a.resume_id)!} />
              </Modal>
            )}
          </>
        )}
        {s.preferences.mode === "Manual" ? (
          <p>Manual mode · Use the original listing to apply.</p>
        ) : !s.profile.verified ? (
          <Button variant="soft" onClick={() => go("Candidate Profile")}>
            Verify profile to prepare materials <ArrowRight />
          </Button>
        ) : (
          !a.submitted &&
          !a.attempted &&
          !["Expired", "Withdrawn"].includes(a.status) && (
            <form
              className="row wrap"
              onSubmit={async (e) => {
                e.preventDefault();
                const data = new FormData(e.currentTarget);
                await mutate("/jobs/" + j.id + "/prepare", {
                  template: data.get("template"),
                  one_page: data.has("one"),
                });
              }}
            >
              <select name="template" aria-label="Resume template">
                {[
                  "Auto",
                  "AI/ML",
                  "Backend",
                  "Full-stack",
                  "Data engineering",
                  "Software engineering",
                ].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
              <label className="row">
                <input name="one" type="checkbox" defaultChecked />
                One page
              </label>
              <Button disabled={busy}>
                <FilePlus2 />
                {letter ? "New version" : "Prepare materials"}
              </Button>
            </form>
          )
        )}
        {children}
      </section>
      <form
        className="card pad stack"
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          mutate(
            "/applications/" + a.id,
            {
              status,
              notes: f.get("notes"),
              follow_up: f.get("follow_up") || null,
              confirmation: f.get("confirmation") || "",
              interview: f.get("interview") || null,
              interview_notes: f.get("interview_notes") || "",
            },
            "PUT",
          );
        }}
      >
        <h2>Track application</h2>
        {a.attempted && !a.submitted && (
          <p>
            Attempt recorded {time(a.attempted)}. Check for an employer receipt
            before marking this as Applied. Further attempts are blocked.
          </p>
        )}
        <div className="two">
          <Field label="Status">
            <select
              name="status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              {s.states.map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </Field>
          <Field label="Follow-up reminder">
            <input name="follow_up" type="date" defaultValue={a.follow_up} />
          </Field>
        </div>
        {!a.submitted && s.states.slice(5, 12).includes(status) && (
          <Field label="Employer confirmation or receipt">
            <input
              name="confirmation"
              minLength={4}
              required
              placeholder="Only record an application you actually submitted"
            />
          </Field>
        )}
        {a.submitted && (
          <p>
            Confirmed {time(a.submitted)} · {a.confirmation}
          </p>
        )}
        {status === "Interview Scheduled" && (
          <div className="two">
            <Field label="Add interview · local time">
              <input name="interview" type="datetime-local" />
            </Field>
            <Field label="Round or location">
              <input name="interview_notes" />
            </Field>
          </div>
        )}
        <Field label="Private notes">
          <textarea name="notes" rows={3} defaultValue={a.notes} />
        </Field>
        <Button disabled={busy}>Save tracking</Button>
      </form>
      <History j={j} />
    </>
  );
}
export function Tracker({
  pending = false,
  sent = false,
}: {
  pending?: boolean;
  sent?: boolean;
}) {
  const { s, open } = useApp();
  const [board, setBoard] = useState(false);
  const jobs = pending
    ? s.jobs.filter(queue)
    : sent
      ? s.jobs.filter((j) => j.application.submitted)
      : s.jobs;
  return (
    <>
      <div className="row between wrap">
        <div className="row">
          <Button
            variant={board ? "ghost" : "soft"}
            onClick={() => setBoard(false)}
          >
            <Table2 />
            Table
          </Button>
          <Button
            variant={board ? "soft" : "ghost"}
            onClick={() => setBoard(true)}
          >
            <Columns3 />
            Kanban
          </Button>
        </div>
        <a href="/api/export" className="btn outlineBtn">
          <Download />
          Export tracker
        </a>
      </div>
      {board ? (
        <div className="kanban">
          {s.states
            .filter((v) => !pending || s.states.slice(1, 5).includes(v))
            .map((status) => {
              const items = jobs.filter((j) => j.application.status === status);
              return (
                <div key={status}>
                  <div className="row between">
                    <Badge value={status} />
                    <small>{items.length}</small>
                  </div>
                  {items.map((j) => (
                    <button
                      className="card"
                      key={j.id}
                      onClick={() => open(j.id)}
                    >
                      <strong>{j.title}</strong>
                      <small>
                        {j.company} · {date(j.created)}
                      </small>
                    </button>
                  ))}
                </div>
              );
            })}
        </div>
      ) : (
        <Listings jobs={jobs} tracker />
      )}
    </>
  );
}
function Packet({ resume: r }: { resume: Resume }) {
  const { s } = useApp();
  const [feedback, setFeedback] = useState("");
  const letter = s.letters.find((l) => l.resume_id === r.id);
  return (
    <div className="stack">
      <h2>Resume v{r.id}</h2>
      <Downloads path={"resumes/" + r.id} />
      <p className="pre">{r.content}</p>
      {letter && (
        <>
          <h2>Cover letter</h2>
          <Downloads path={"letters/" + letter.id} />
          <p className="pre">{letter.body}</p>
          {s.config.ollama && (
            <>
              <Button
                variant="soft"
                onClick={async () => {
                  if (
                    confirm(
                      "Send this letter to your local Ollama instance for editing suggestions?",
                    )
                  ) {
                    setFeedback("Reviewing…");
                    try {
                      const res = await fetch(
                        "/api/letters/" + letter.id + "/suggest",
                        { method: "POST" },
                      );
                      const result = await res.json();
                      setFeedback(result.suggestion || result.detail);
                    } catch {
                      setFeedback("Ollama unavailable");
                    }
                  }
                }}
              >
                Review with local Ollama
              </Button>
              <p className="pre">{feedback}</p>
            </>
          )}
          <h2>Draft answers</h2>
          {Object.entries(letter.answers).map(([q, a]) => (
            <div key={q}>
              <strong>{q}</strong>
              <p>{a || "Candidate answer required"}</p>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
export function Library({ letters = false }: { letters?: boolean }) {
  const { s, go, open } = useApp();
  const [peek, preview] = useState<Resume | null>(null);
  const [against, compare] = useState(0);
  const list = s.resumes.filter((r) => !letters || r.job_id);
  const other = s.resumes.find((r) => r.id === against);
  return (
    <>
      <section className="pad stack">
        <h2>{letters ? "Letters and answers" : "Resume versions"}</h2>
        {list.length ? (
          list.map((r) => (
            <div className="row entry wrap" key={r.id}>
              <div className="grow">
                <h3>{r.name}</h3>
                <small>
                  v{r.id} · {time(r.created)} ·{" "}
                  {r.details.template || "Uploaded PDF"}
                </small>
              </div>
              {r.job_id && (
                <Button variant="ghost" onClick={() => open(r.job_id)}>
                  View job
                </Button>
              )}
              <Button
                variant="outline"
                onClick={() => {
                  preview(r);
                  compare(s.resumes.find((o) => o.id !== r.id)?.id || 0);
                }}
              >
                {letters ? "View letter & answers" : "View & compare"}
              </Button>
            </div>
          ))
        ) : (
          <Empty>
            {letters
              ? "Prepare a job to create a letter and answer drafts."
              : "Upload your PDF or prepare a resume from a verified profile."}
            <Button variant="soft" onClick={() => go("Job Discovery")}>
              Browse jobs
            </Button>
          </Empty>
        )}
      </section>
      {peek && (
        <Modal title={peek.name} wide close={() => preview(null)}>
          {peek.details.changes?.map((v) => (
            <p key={v}>{v}</p>
          ))}
          <div className={!letters && other ? "two mt-5" : "mt-5"}>
            <Packet resume={peek} />
            {!letters && other && (
              <div>
                <Field label="Compare with">
                  <select
                    value={against}
                    onChange={(e) => compare(+e.target.value)}
                  >
                    {s.resumes
                      .filter((r) => r.id !== peek.id)
                      .map((r) => (
                        <option key={r.id} value={r.id}>
                          v{r.id} · {r.name}
                        </option>
                      ))}
                  </select>
                </Field>
                <p className="pre mt-5">{other.content}</p>
              </div>
            )}
          </div>
        </Modal>
      )}
      {letters && <Bank />}
    </>
  );
}
function Bank() {
  const { s, mutate } = useApp();
  const [q, setQ] = useState("");
  const questions = Array.from(
    new Set([
      ...s.answers.map((a) => a.question),
      ...s.letters.flatMap((l) => Object.keys(l.answers)),
      "When can you join?",
      "Work authorization",
      "Relocation",
      "Salary expectations",
    ]),
  );
  return (
    <form
      className="card pad stack"
      onSubmit={(e) => {
        e.preventDefault();
        mutate(
          "/answers",
          Object.fromEntries(new FormData(e.currentTarget)),
          "PUT",
        );
      }}
    >
      <h2>Application answer bank</h2>
      <p>
        Use exact question text. Save only answers you approve. Sensitive
        declarations and availability are never inferred.
      </p>
      <Field label="Question">
        <input
          list="questions"
          name="question"
          required
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Choose or enter a question"
        />
        <datalist id="questions">
          {questions.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </datalist>
      </Field>
      <Field label="Your answer">
        <textarea
          key={q}
          name="answer"
          required
          rows={3}
          defaultValue={s.answers.find((a) => a.question === q)?.answer}
        />
      </Field>
      <Button>Save answer</Button>
      {s.answers.map((v) => (
        <button
          type="button"
          className="entry text-left"
          key={v.id}
          onClick={() => setQ(v.question)}
        >
          <strong>{v.question}</strong>
          <p>{v.answer}</p>
        </button>
      ))}
    </form>
  );
}
export function Calendar() {
  const { s, open } = useApp();
  const [offset, move] = useState(0);
  const first = new Date(s.today + "T12:00:00");
  first.setDate(1);
  first.setMonth(first.getMonth() + offset);
  const events = s.interviews
    .map((i) => ({
      ...i,
      job: s.jobs.find((j) => j.application.id === i.application_id)!,
    }))
    .sort((a, b) => a.start.localeCompare(b.start));
  const month =
    first.getFullYear() + "-" + String(first.getMonth() + 1).padStart(2, "0");
  return (
    <section className="pad stack">
      <div className="row between wrap">
        <h2>
          {first.toLocaleString("en-US", { month: "long", year: "numeric" })}
        </h2>
        <div className="row">
          <Button variant="outline" onClick={() => move(offset - 1)}>
            Previous
          </Button>
          <Button variant="soft" onClick={() => move(0)}>
            Today
          </Button>
          <Button variant="outline" onClick={() => move(offset + 1)}>
            Next
          </Button>
        </div>
      </div>
      <div className="calendar">
        {["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map((d) => (
          <strong key={d}>{d}</strong>
        ))}
        {Array.from({ length: first.getDay() }, (_, i) => (
          <div key={"pad" + i} />
        ))}
        {Array.from(
          {
            length: new Date(
              first.getFullYear(),
              first.getMonth() + 1,
              0,
            ).getDate(),
          },
          (_, i) => {
            const day = month + "-" + String(i + 1).padStart(2, "0");
            return (
              <div key={day} className={day === s.today ? "soft" : ""}>
                {i + 1}
                {events
                  .filter((v) => v.start.startsWith(day))
                  .map((v) => (
                    <button key={v.id} onClick={() => open(v.job.id)}>
                      {v.start.slice(11, 16)} {v.job.company}
                    </button>
                  ))}
              </div>
            );
          },
        )}
      </div>
      <h2 className="row">
        <CalendarDays size={18} /> Interviews
      </h2>
      {events.length ? (
        events.map((v) => (
          <button
            key={v.id}
            className="entry text-left"
            onClick={() => open(v.job.id)}
          >
            <strong>
              {v.job.company} · {v.job.title}
            </strong>
            <p>
              {time(v.start)} · {v.notes}
            </p>
          </button>
        ))
      ) : (
        <Empty>
          Set an application to Interview Scheduled and add a time to see it
          here.
        </Empty>
      )}
    </section>
  );
}
