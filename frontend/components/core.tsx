import * as Dialog from "@radix-ui/react-dialog";
import {
  X,
  BriefcaseBusiness,
  ArrowUpRight,
  Bookmark,
  Search,
  MapPin,
  Ban,
} from "lucide-react";
import { cva } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import {
  createContext,
  useContext,
  useState,
  type ComponentProps,
  type ReactNode,
} from "react";

export type Profile = {
  name: string;
  email: string;
  phone: string;
  location: string;
  graduation: number | null;
  years: number | null;
  verified: boolean;
  skills: string[];
  education: string[];
  projects: string[];
  experience: string[];
  internships: string[];
  languages: string[];
  frameworks: string[];
  certifications: string[];
  achievements: string[];
  coursework: string[];
};
export type Preferences = {
  roles: string[];
  locations: string[];
  remote_worldwide: boolean;
  modes: string[];
  salary: number;
  stipend: number;
  max_experience: number;
  exclude_unpaid: boolean;
  limit: number;
  threshold: number;
  weights: Record<string, number>;
  mode: string;
  enabled: boolean;
  email_reports: boolean;
  gmail_alert_links: boolean;
  recover_reports: boolean;
  zone: string;
  schedule: Record<string, string>;
};
export type Job = {
  draft: {
    subject: string;
    body: string;
    contacts: { email: string; evidence: string; explicit: boolean }[];
  } | null;
  id: number;
  company: string;
  title: string;
  description: string;
  location: string;
  employment: string;
  arrangement: string;
  skills: string[];
  experience: number | null;
  graduation: number[];
  compensation: string;
  amount: number | null;
  deadline: string | null;
  posted: string | null;
  url: string;
  external_id: string;
  required: string[];
  source: string;
  created: string;
  saved: boolean;
  match: {
    score: number | null;
    category: string;
    matched: string[];
    missing: string[];
    projects: string[];
    eligibility: string;
    reasons: string[];
    reject: string[];
    review: string[];
    unknown: string[];
    pay: string;
    parts: Record<string, number>;
    confidence: string;
  };
  application: {
    id: number;
    status: string;
    notes: string;
    follow_up: string;
    resume_id: number | null;
    submitted: string;
    attempted: string;
    approval: string;
    confirmation: string;
    stages: string[];
  };
};
export type Resume = {
  id: number;
  created: string;
  job_id: number | null;
  name: string;
  revision: number;
  content: string;
  details: { changes?: string[]; template?: string };
};
export type State = {
  google_reports: {
    desktop: boolean;
    waiting: boolean;
    has_client: boolean;
    message: string;
  };
  report_channel: string;
  today: string;
  profile: Profile;
  revision: number;
  sources: Record<string, Record<string, string>>;
  preferences: Preferences;
  states: string[];
  jobs: Job[];
  engine: string;
  boards: {
    id: number;
    company: string;
    kind: string;
    token: string;
    enabled: boolean;
    checked: string;
    health: string;
  }[];
  resumes: Resume[];
  logs: {
    id: number;
    created: string;
    level: string;
    event: string;
    detail: string;
  }[];
  tasks: {
    id: number;
    name: string;
    status: string;
    message: string;
    created: string;
  }[];
  answers: { id: number; question: string; answer: string }[];
  letters: {
    id: number;
    resume_id: number;
    body: string;
    answers: Record<string, string>;
  }[];
  interviews: {
    id: number;
    application_id: number;
    start: string;
    notes: string;
  }[];
  notifications: {
    links: { source: string; url: string; label: string }[];
    id: number;
    kind: string;
    title: string;
    details: string;
    dismissed: boolean;
  }[];
  config: Record<string, boolean>;
};
export type Actions = {
  s: State;
  go: (page: string, view?: string) => void;
  open: (id: number | null) => void;
  mutate: (path: string, body?: unknown, method?: string) => Promise<boolean>;
  busy: boolean;
  upload: () => void;
  importJob: () => void;
};
export const Workspace = createContext<Actions>(null!);
export const useApp = () => useContext(Workspace);
export const button = cva("btn", {
  variants: {
    variant: {
      default: "primary",
      outline: "outlineBtn",
      ghost: "ghost",
      soft: "soft",
    },
  },
  defaultVariants: { variant: "default" },
});
export function Button({
  className,
  variant,
  ...props
}: ComponentProps<"button"> & {
  variant?: "default" | "outline" | "ghost" | "soft";
}) {
  return (
    <button {...props} className={twMerge(button({ variant }), className)} />
  );
}
export function Modal({
  title,
  close,
  children,
  wide = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(v) => {
        if (!v) close();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="veil" />
        <Dialog.Content
          aria-describedby={undefined}
          className={"modal " + (wide ? "wide" : "")}
        >
          <div className="row between stickyHead">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close className="icon" aria-label="Close">
              <X />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <BriefcaseBusiness />
      {children}
    </div>
  );
}
export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="field">
      {label}
      {children}
    </label>
  );
}
export function date(v?: string | null, full = false) {
  return v
    ? new Date(v.slice(0, 10) + "T12:00:00").toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: full ? "numeric" : undefined,
      })
    : "—";
}
export function time(v: string) {
  return v ? date(v) + " · " + v.slice(11, 16) : "Never";
}
export function pay(j: Job) {
  return (
    j.compensation ||
    (j.amount !== null
      ? "₹" +
        j.amount.toLocaleString("en-IN") +
        (j.employment.toLowerCase().includes("intern") ? "/mo" : "/yr")
      : "Unknown")
  );
}
export const active = (j: Job) => j.application.status !== "Expired";
export const eligible = (j: Job) =>
  active(j) && j.match.eligibility === "Eligible";
export const queue = (j: Job) =>
  ["Preparing", "Ready to Apply", "Needs Review", "Shortlisted"].includes(
    j.application.status,
  );
export const strong = (j: Job) => eligible(j) && (j.match.score ?? 0) >= 80;
export const offered = (j: Job) =>
  j.application.stages.some((v) => ["Offer Received", "Accepted"].includes(v));
export const interviewed = (j: Job) =>
  j.application.stages.some((v) =>
    ["Interview Scheduled", "Interview Completed"].includes(v),
  );
export const responded = (j: Job) =>
  j.application.stages.some((v) => ["Assessment", "Rejected"].includes(v)) ||
  interviewed(j) ||
  offered(j);
export const byScore = (a: Job, b: Job) =>
  Number(eligible(b)) - Number(eligible(a)) ||
  Number(a.match.eligibility === "Ineligible") -
    Number(b.match.eligibility === "Ineligible") ||
  (b.match.score ?? 0) - (a.match.score ?? 0) ||
  a.match.review.length - b.match.review.length ||
  (b.posted || "").localeCompare(a.posted || "");
export function Badge({ value }: { value: string }) {
  return (
    <span
      className={
        "badge " +
        ([
          "Applied",
          "Eligible",
          "Completed",
          "Accepted",
          "Offer Received",
          "Ready to Apply",
        ].includes(value)
          ? "good"
          : ["Ineligible", "Failed", "Expired", "Rejected"].includes(value)
            ? "bad"
            : value.includes("Review") || value === "Unconfirmed"
              ? "warn"
              : "")
      }
    >
      {value}
    </span>
  );
}
export function Avatar({ name }: { name: string }) {
  return (
    <span className={"avatar tone" + (name.charCodeAt(0) % 5)}>
      {name.slice(0, 1).toUpperCase()}
    </span>
  );
}
export function JobRows({
  jobs,
  tracker = false,
}: {
  jobs: Job[];
  tracker?: boolean;
}) {
  const { open, mutate } = useApp();
  if (!jobs.length)
    return (
      <Empty>No jobs here yet. Import a listing or update your filters.</Empty>
    );
  return (
    <div className="tableWrap">
      <table>
        <thead>
          <tr>
            <th>Role & company</th>
            <th>Location</th>
            <th>{tracker ? "Follow-up" : "Source"}</th>
            <th>{tracker ? "Status" : "Match"}</th>
            <th aria-label="Actions" />
          </tr>
        </thead>
        <tbody>
          {jobs.map((j) => (
            <tr key={j.id} onClick={() => open(j.id)}>
              <td>
                <button className="row jobName">
                  <Avatar name={j.company} />
                  <span>
                    <strong>{j.title}</strong>
                    <small>
                      {j.company} ·{" "}
                      {j.employment || j.arrangement || "Type unknown"}
                    </small>
                  </span>
                </button>
              </td>
              <td>
                <span className="row muted">
                  <MapPin size={14} />
                  {j.location || "Unknown"}
                </span>
              </td>
              <td>
                {tracker ? (
                  date(j.application.follow_up)
                ) : (
                  <SourceName job={j} />
                )}
              </td>
              <td>
                {tracker ? (
                  <Badge value={j.application.status} />
                ) : j.match.eligibility === "Ineligible" ? (
                  <span className="row muted">
                    <Ban size={14} /> Ineligible
                  </span>
                ) : j.match.score === null ? (
                  <span className="muted">Unscored</span>
                ) : (
                  <Badge value={j.match.score + "% · " + j.match.eligibility} />
                )}
              </td>
              <td>
                <div className="row">
                  <button
                    className="icon"
                    aria-label={j.saved ? "Unsave" : "Save job"}
                    onClick={(e) => {
                      e.stopPropagation();
                      mutate("/jobs/" + j.id + "/save");
                    }}
                  >
                    <Bookmark fill={j.saved ? "var(--accent)" : "none"} />
                  </button>
                  {j.url && (
                    <a
                      className="icon"
                      href={j.url}
                      aria-label="Original listing"
                      target="_blank"
                      rel="noreferrer"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <ArrowUpRight />
                    </a>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function SourceName({ job }: { job: Job }) {
  return job.source === "Himalayas" ? (
    <a
      href="https://himalayas.app"
      className="underline"
      target="_blank"
      rel="noreferrer"
      onClick={(e) => e.stopPropagation()}
    >
      Himalayas
    </a>
  ) : (
    <>{job.source}</>
  );
}
export function Listings({
  jobs,
  tracker = false,
}: {
  jobs: Job[];
  tracker?: boolean;
}) {
  const [q, setQ] = useState(""),
    [filter, setFilter] = useState("All"),
    [sort, setSort] = useState("Best match"),
    [page, setPage] = useState(0);
  const { s } = useApp();
  const items = jobs
    .filter(
      (j) =>
        [j.title, j.company, j.location, j.source, ...j.skills]
          .join(" ")
          .toLowerCase()
          .includes(q.toLowerCase()) &&
        (filter === "All" ||
          (tracker
            ? j.application.status === filter
            : j.match.eligibility === filter)),
    )
    .sort(
      sort === "Best match"
        ? byScore
        : sort === "Newest"
          ? (a, b) => (b.posted || "").localeCompare(a.posted || "")
          : sort === "Deadline"
            ? (a, b) => (a.deadline || "z").localeCompare(b.deadline || "z")
            : (a, b) => a.company.localeCompare(b.company),
    );
  const pg = Math.min(page, Math.max(0, Math.ceil(items.length / 15) - 1));
  return (
    <section>
      <div className="row strip wrap">
        <label className="searchField">
          <Search />
          <input
            placeholder="Search roles, skills, companies…"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(0);
            }}
          />
        </label>
        <select
          aria-label="Filter"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
            setPage(0);
          }}
        >
          {[
            "All",
            ...(tracker ? s.states : ["Eligible", "Review", "Ineligible"]),
          ].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
        <select
          aria-label="Sort"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          {["Best match", "Newest", "Company", "Deadline"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </div>
      <JobRows jobs={items.slice(pg * 15, pg * 15 + 15)} tracker={tracker} />
      <div className="row strip between">
        <small>
          {items.length} results · Page {pg + 1}
        </small>
        <div className="row">
          <Button
            variant="outline"
            disabled={pg === 0}
            onClick={() => setPage(pg - 1)}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            disabled={(pg + 1) * 15 >= items.length}
            onClick={() => setPage(pg + 1)}
          >
            Next
          </Button>
        </div>
      </div>
    </section>
  );
}
