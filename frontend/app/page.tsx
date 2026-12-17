"use client";
import { useEffect, useRef, useState } from "react";
import {
  LayoutDashboard,
  BriefcaseBusiness,
  Sparkles,
  Bookmark,
  Layers3,
  Files,
  Mail,
  ClipboardList,
  CalendarDays,
  ChartNoAxesCombined,
  UserRound,
  SlidersHorizontal,
  Blocks,
  ScrollText,
  PanelLeft,
  Search,
  Bell,
  Sun,
  Moon,
  ChevronRight,
  Plus,
  RefreshCw,
  ArrowUpRight,
  Menu,
  Pause,
  Play,
  Send,
  CloudUpload,
  X,
} from "lucide-react";
import { Toaster, toast } from "sonner";
import {
  Workspace,
  State,
  Button,
  Listings,
  Modal,
  active,
  eligible,
  strong,
  Empty,
  date,
  time,
} from "../components/core";
import { Track, Tracker, Library, Calendar } from "../components/tracker";
import { Settings, Connections, Assistance } from "../components/automation";
import {
  EmailDrafts,
  EmailEditor,
  PersonalReports,
} from "../components/outreach";
import { Analytics } from "../components/analytics";
import Overview from "../components/overview";
import { Imports, ProfileForm, Boards, JobDetails } from "../components/forms";

const groups = [
  {
    name: "Workspace",
    pages: [
      ["Dashboard", LayoutDashboard],
      ["Job Discovery", BriefcaseBusiness],
      ["Recommended Jobs", Sparkles],
      ["Saved Jobs", Bookmark],
    ],
  },
  {
    name: "Manage",
    pages: [
      ["Applications", Layers3],
      ["Application Queue", ClipboardList],
      ["Interview Calendar", CalendarDays],
      ["Resume Manager", Files],
      ["Cover Letters", Mail],
      ["Email Drafts", Send],
      ["Analytics", ChartNoAxesCombined],
    ],
  },
  {
    name: "System",
    pages: [
      ["Candidate Profile", UserRound],
      ["Automation Settings", SlidersHorizontal],
      ["Integrations", Blocks],
      ["Activity Logs", ScrollText],
    ],
  },
] as const;
const pages = groups.flatMap((group) => [...group.pages]);
const route = () =>
  pages.find(
    (p) =>
      p[0].toLowerCase().replaceAll(" ", "-") ===
      location.hash.slice(1).split("?")[0],
  )?.[0] || "Dashboard";
export default function Home() {
  const [s, setS] = useState<State>(),
    [error, setError] = useState(false),
    [page, setPage] = useState<string>("Dashboard"),
    [view, setView] = useState(""),
    [busy, setBusy] = useState(false),
    [dark, setDark] = useState(false),
    [collapsed, collapse] = useState(false),
    [drawer, setDrawer] = useState(false),
    [dialog, modal] = useState(""),
    [postingUrl, setPostingUrl] = useState(""),
    [selected, open] = useState<number | null>(null),
    [q, setQ] = useState("");
  const file = useRef<HTMLInputElement>(null);
  async function load() {
    try {
      const r = await fetch("/api/state", { cache: "no-store" });
      if (!r.ok) throw Error();
      setS(await r.json());
      setError(false);
    } catch {
      setError(true);
    }
  }
  useEffect(() => {
    const hash = () => {
      setPage(route());
      setView(
        new URLSearchParams(location.hash.split("?")[1]).get("view") || "",
      );
      modal("");
      open(null);
      setDrawer(false);
      window.scrollTo(0, 0);
    };
    const keys = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setQ("");
        modal("search");
      }
      if (e.key === "Escape") setDrawer(false);
    };
    const initial = setTimeout(() => {
      hash();
      setDark(localStorage.theme === "dark");
      load();
    }, 0);
    const refresh = setInterval(() => {
      if (!document.hidden) load();
    }, 60000);
    window.addEventListener("hashchange", hash);
    window.addEventListener("keydown", keys);
    return () => {
      clearTimeout(initial);
      clearInterval(refresh);
      window.removeEventListener("hashchange", hash);
      window.removeEventListener("keydown", keys);
    };
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, [dark]);
  function go(p: string, filter = "") {
    location.hash =
      p.toLowerCase().replaceAll(" ", "-") + (filter ? "?view=" + filter : "");
    setView(filter);
    setPage(p);
    modal("");
    open(null);
    setDrawer(false);
  }
  async function mutate(path: string, body?: unknown, method = "POST") {
    setBusy(true);
    try {
      const file = body instanceof FormData;
      const r = await fetch("/api" + path, {
        method,
        headers: file ? {} : { "Content-Type": "application/json" },
        body: file ? body : JSON.stringify(body),
      });
      const data = await r.json().catch(() => ({
        detail: "Request failed. Check the backend and Activity Logs.",
      }));
      if (!r.ok) throw Error(data.detail || "Could not save");
      await load();
      if (/^(Failed|Error)/.test(data.message)) {
        toast.error(data.message);
        return false;
      }
      toast.success(data.message || "Updated");
      return true;
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Connection failed");
      return false;
    } finally {
      setBusy(false);
    }
  }
  const upload = () => file.current?.click(),
    importJob = () => {
      setPostingUrl("");
      modal("import");
    };
  if (!s)
    return (
      <main className="loading">
        {error ? (
          <section className="pad stack">
            <h2>Backend unavailable</h2>
            <p>Start ApplyPilot on port 8000 and try again.</p>
            <Button onClick={load}>Retry</Button>
          </section>
        ) : (
          <>
            {[1, 2, 3].map((i) => (
              <div key={i} className="skeleton" />
            ))}
          </>
        )}
      </main>
    );
  const job = s.jobs.find((j) => j.id === selected);
  const nav = groups.find((g) => g.pages.some((p) => p[0] === page));
  const notes = s.notifications.filter((n) => !n.dismissed),
    reminders = s.jobs
      .filter(
        (j) => j.application.follow_up && j.application.follow_up <= s.today,
      )
      .sort((a, b) =>
        a.application.follow_up.localeCompare(b.application.follow_up),
      );
  const all = s.jobs.filter(active),
    dashboard = page === "Dashboard";
  return (
    <Workspace.Provider
      value={{ s, go, open, mutate, busy, upload, importJob }}
    >
      <Toaster richColors theme={dark ? "dark" : "light"} />
      <input
        hidden
        type="file"
        ref={file}
        accept="application/pdf"
        onChange={async (e) => {
          const f = e.target.files?.[0];
          if (f) {
            const form = new FormData();
            form.set("file", f);
            e.target.value = "";
            if (await mutate("/resumes", form)) go("Candidate Profile");
          }
        }}
      />
      <div
        className={
          "shell " +
          (collapsed ? "collapsed " : "") +
          (drawer ? "expanded" : "")
        }
      >
        {drawer && (
          <button
            aria-label="Dismiss menu"
            className="cover"
            onClick={() => setDrawer(false)}
          />
        )}
        <aside>
          <button className="brand row" onClick={() => go("Dashboard")}>
            <span className="mark">
              <Send size={21} strokeWidth={2.4} />
            </span>
            <span>
              Apply<span>Pilot</span>
            </span>
          </button>
          <nav>
            {groups.map((g) => (
              <div key={g.name}>
                <h4>{g.name}</h4>
                {g.pages.map(([name, Icon]) => (
                  <button
                    key={name}
                    title={name}
                    aria-label={name}
                    aria-current={name === page ? "page" : undefined}
                    onClick={() => go(name)}
                  >
                    <Icon />
                    <span>{name}</span>
                    {name === "Saved Jobs" && s.jobs.some((j) => j.saved) && (
                      <b>{s.jobs.filter((j) => j.saved).length}</b>
                    )}
                  </button>
                ))}
              </div>
            ))}
          </nav>
          <button
            className="automation row"
            title="Automation settings"
            onClick={() => go("Automation Settings")}
          >
            {s.preferences.enabled ? <Play /> : <Pause />}
            <span>Automation {s.preferences.enabled ? "on" : "paused"}</span>
          </button>
          <button
            className="account row"
            title="Candidate profile"
            onClick={() => go("Candidate Profile")}
          >
            <span className="user">
              {s.profile.name ? s.profile.name.slice(0, 1) : <UserRound />}
            </span>
            <span>
              <strong>{s.profile.name || "My profile"}</strong>
              <small>
                {s.profile.verified ? "Verified" : "Setup incomplete"}
              </small>
            </span>
            <ChevronRight />
          </button>
        </aside>
        <div className="right">
          <header className="row">
            <button
              aria-label="Toggle sidebar"
              className="icon desk"
              onClick={() => collapse(!collapsed)}
            >
              <PanelLeft />
            </button>
            <button
              aria-label="Menu"
              className="icon mobile"
              onClick={() => setDrawer(true)}
            >
              <Menu />
            </button>
            <div className="crumb row">
              {nav?.name}
              <ChevronRight size={14} />
              <strong>{page}</strong>
            </div>
            <button
              className="command row"
              aria-label="Search workspace"
              onClick={() => {
                setQ("");
                modal("search");
              }}
            >
              <Search />
              <span>Search workspace…</span>
              <kbd>Ctrl K</kbd>
            </button>
            <button
              className="icon"
              aria-label="Switch theme"
              onClick={() => {
                setDark(!dark);
                localStorage.theme = dark ? "light" : "dark";
              }}
            >
              {dark ? <Sun /> : <Moon />}
            </button>
            <button
              aria-label="Notifications"
              className="icon relative"
              onClick={() => modal("notes")}
            >
              <Bell />
              {!!(notes.length + reminders.length) && <i />}
            </button>
          </header>
          <main className="stack">
            {error && <button onClick={load}>Connection lost · Retry</button>}
            <div className="row between wrap heading">
              <div>
                <h1>{page}</h1>
                <p>
                  {dashboard
                    ? new Date(s.today + "T12:00:00").toLocaleDateString(
                        "en-US",
                        {
                          weekday: "long",
                          month: "long",
                          day: "numeric",
                          year: "numeric",
                        },
                      )
                    : page === "Recommended Jobs"
                      ? "Eligible roles ranked by compatibility with your profile."
                      : page === "Job Discovery"
                        ? all.length + " open listings across your sources"
                        : ""}
                </p>
              </div>
              <div className="row wrap">
                {(dashboard || page === "Job Discovery") && (
                  <>
                    <Button variant="outline" onClick={importJob}>
                      <Plus />
                      Import job
                    </Button>
                    <Button
                      disabled={busy}
                      onClick={async () => {
                        const boards = s.boards.filter((b) => b.enabled);
                        if (!boards.length) return go("Integrations");
                        for (const b of boards)
                          await mutate("/boards/" + b.id + "/sync");
                      }}
                    >
                      <RefreshCw className={busy ? "spin" : ""} />
                      Sync jobs
                    </Button>
                  </>
                )}
                {page === "Resume Manager" && (
                  <Button onClick={upload}>
                    <CloudUpload />
                    Upload resume
                  </Button>
                )}
              </div>
            </div>
            {dashboard && <Overview />}
            {view && (
              <div className="row between">
                <strong>
                  {
                    {
                      all: "All discovered jobs, including expired",
                      high: "Eligible jobs with at least 80% compatibility",
                      sent: "Confirmed applications",
                    }[view]
                  }
                </strong>
                <Button variant="outline" onClick={() => go(page)}>
                  Clear filter
                </Button>
              </div>
            )}
            {page === "Job Discovery" && (
              <Listings
                key={page + view}
                jobs={view === "all" ? s.jobs : all}
              />
            )}
            {page === "Recommended Jobs" &&
              (s.profile.verified ? (
                <Listings
                  key={page + view}
                  jobs={all.filter(view === "high" ? strong : eligible)}
                />
              ) : (
                <section>
                  <Empty>
                    Verify your candidate details to see personalized
                    recommendations.
                    <Button
                      variant="soft"
                      onClick={() => go("Candidate Profile")}
                    >
                      Review profile
                    </Button>
                  </Empty>
                </section>
              ))}
            {page === "Saved Jobs" && (
              <Listings key={page} jobs={s.jobs.filter((j) => j.saved)} />
            )}
            {page === "Candidate Profile" && <ProfileForm key={s.revision} />}
            {page === "Integrations" && (
              <>
                <PersonalReports />
                <Boards />
                <Connections />
              </>
            )}
            {page === "Automation Settings" && <Settings />}
            {page === "Analytics" && <Analytics />}
            {page === "Applications" && (
              <Tracker key={view} sent={view === "sent"} />
            )}
            {page === "Application Queue" && <Tracker pending />}
            {page === "Resume Manager" && <Library />}
            {page === "Cover Letters" && <Library letters />}
            {page === "Email Drafts" && <EmailDrafts />}
            {page === "Interview Calendar" && <Calendar />}
            {page === "Activity Logs" && (
              <section className="pad">
                {s.logs.length ? (
                  s.logs.map((l) => (
                    <div className="entry" key={l.id}>
                      <strong>{l.event}</strong>
                      <p>
                        {time(l.created)} · {l.detail}
                      </p>
                    </div>
                  ))
                ) : (
                  <Empty>Imports, tasks and changes appear here.</Empty>
                )}
              </section>
            )}
          </main>
        </div>
      </div>
      {job && (
        <JobDetails j={job}>
          {job.draft && (
            <EmailEditor
              key={job.id + "-" + s.revision + job.draft.contacts[0].email}
              job={job}
              draft={job.draft}
            />
          )}
          <Track j={job} key={job.id + "-" + job.application.status}>
            <Assistance j={job} />
          </Track>
        </JobDetails>
      )}
      {dialog === "import" && (
        <Imports
          postingUrl={postingUrl}
          close={() => modal(postingUrl ? "notes" : "")}
        />
      )}
      {dialog === "search" && (
        <Modal title="Search workspace" close={() => modal("")}>
          <input
            autoFocus
            placeholder="Go to a page or job…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            className="w-full"
          />
          <div className="results">
            {pages
              .filter(([name]) => name.toLowerCase().includes(q.toLowerCase()))
              .map(([name, Icon]) => (
                <button key={name} onClick={() => go(name)}>
                  <Icon />
                  {name}
                </button>
              ))}
            {s.jobs
              .filter((j) =>
                (j.company + " " + j.title)
                  .toLowerCase()
                  .includes(q.toLowerCase()),
              )
              .slice(0, 10)
              .map((j) => (
                <button
                  key={j.id}
                  onClick={() => {
                    modal("");
                    open(j.id);
                  }}
                >
                  <ArrowUpRight />
                  {j.company} · {j.title}
                </button>
              ))}
          </div>
        </Modal>
      )}
      {dialog === "notes" && (
        <Modal title="Notifications" close={() => modal("")}>
          {!notes.length && !reminders.length && (
            <Empty>You’re up to date.</Empty>
          )}
          {reminders.map((j) => {
            const due = j.application.follow_up;
            const act = (action: "clear" | "tomorrow" | "week") =>
              mutate(`/applications/${j.application.id}/reminder`, {
                due,
                action,
              });
            return (
              <div
                key={j.id}
                className="entry stack"
                role="group"
                aria-label={`Follow up with ${j.company} · ${j.title}`}
              >
                <button
                  className="text-left"
                  onClick={() => {
                    modal("");
                    open(j.id);
                  }}
                >
                  <strong>
                    Follow up with {j.company} · {j.title}
                  </strong>
                </button>
                <p>
                  {due === s.today ? "Due today" : "Overdue"} ·{" "}
                  {date(due, true)}
                </p>
                <div className="row wrap">
                  <Button
                    variant="soft"
                    disabled={busy}
                    onClick={() => act("tomorrow")}
                  >
                    Snooze until tomorrow
                  </Button>
                  <Button
                    variant="soft"
                    disabled={busy}
                    onClick={() => act("week")}
                  >
                    Snooze 7 days
                  </Button>
                  <Button
                    variant="outline"
                    disabled={busy}
                    onClick={() => act("clear")}
                  >
                    Clear reminder
                  </Button>
                </div>
              </div>
            );
          })}
          {notes.map((n) => (
            <div className="entry" key={n.id}>
              <button
                aria-label="Dismiss"
                className="icon float-right"
                onClick={() => mutate("/notifications/" + n.id)}
              >
                <X />
              </button>
              <strong>
                {n.kind === "Daily report" || n.kind === "Job alert"
                  ? n.kind
                  : "Suggested status · " + n.kind}{" "}
                · {n.title}
              </strong>
              <p className="pre">{n.details}</p>
              {n.links.map(({ source, label, url }) => (
                <div key={url} className="row wrap entry">
                  <a
                    className="grow"
                    href={url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    {source} · {label || url} ↗
                  </a>
                  {s.jobs.some((j) => j.url === url) ? (
                    <strong>Already tracked</strong>
                  ) : (
                    <Button
                      variant="soft"
                      onClick={() => {
                        setPostingUrl(url);
                        modal("import");
                      }}
                    >
                      Review {source} job
                    </Button>
                  )}
                </div>
              ))}
              {n.kind === "Job alert" ? (
                <Button variant="soft" onClick={importJob}>
                  Import job
                </Button>
              ) : (
                n.kind !== "Daily report" && (
                  <Button variant="soft" onClick={() => go("Applications")}>
                    Review in tracker
                  </Button>
                )
              )}
            </div>
          ))}
        </Modal>
      )}
    </Workspace.Provider>
  );
}
