import { useState } from "react";
import {
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import {
  BriefcaseBusiness,
  Mail,
  BadgeCheck,
  Sparkles,
  Send,
  ArrowRight,
  FileUp,
  ChevronRight,
} from "lucide-react";
import {
  useApp,
  offered,
  interviewed,
  responded,
  active,
  eligible,
  strong,
  queue,
  JobRows,
  Button,
  byScore,
  date,
  Empty,
} from "./core";

export const palette = [
  "#6656eb",
  "#36b6ad",
  "#f5ac47",
  "#559bed",
  "#e379a0",
  "#9771df",
];
export function series(dates: string[], today: string, count: number) {
  return Array.from({ length: count }, (_, i) => {
    const d = new Date(today + "T12:00:00Z");
    d.setUTCDate(d.getUTCDate() - count + 1 + i);
    const day = d.toISOString().slice(0, 10);
    return { day, value: dates.filter((v) => v.slice(0, 10) === day).length };
  });
}
function Trend({ dates, color }: { dates: string[]; color: string }) {
  const { s } = useApp();
  const points = series(dates, s.today, 10);
  const max = Math.max(1, ...points.map((p) => p.value));
  const path = points
    .map(
      ({ value }, i) =>
        (i ? "L" : "M") + i * 10 + " " + (28 - (24 * value) / max),
    )
    .join(" ");
  return (
    <svg viewBox="0 0 92 34" className="spark" aria-hidden>
      <defs>
        <linearGradient id={"g" + color.slice(1)} x1="0" y1="0" x2="0" y2="1">
          <stop stopColor={color} stopOpacity=".2" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path
        d={path + "L90 34 L0 34 Z"}
        fill={"url(#g" + color.slice(1) + ")"}
      />
      <path
        d={path}
        stroke={color}
        fill="none"
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}
export function Metrics() {
  const { s, go } = useApp();
  const stats = [
    {
      name: "Jobs discovered",
      filter: s.jobs,
      icon: BriefcaseBusiness,
      color: "#6856ed",
      page: "Job Discovery",
    },
    {
      name: "Eligible jobs",
      filter: s.jobs.filter(eligible),
      icon: BadgeCheck,
      color: "#159e83",
      page: "Recommended Jobs",
    },
    {
      name: "High matches",
      filter: s.jobs.filter(strong),
      icon: Sparkles,
      color: "#dc8b24",
      page: "Recommended Jobs",
    },
    {
      name: "Applications sent",
      filter: s.jobs.filter((j) => j.application.submitted),
      icon: Send,
      color: "#4285ee",
      page: "Applications",
    },
  ];
  return (
    <div className="metrics">
      {stats.map((x, i) => {
        const dates = x.filter.map((j) =>
          i === 3 ? j.application.submitted : j.created,
        );
        const ready = s.profile.verified || i === 0 || i === 3;
        return (
          <button
            key={x.name}
            className="card metric"
            onClick={() => go(x.page, ["all", "", "high", "sent"][i])}
          >
            <div className="row">
              <span
                className="tile"
                style={{ color: x.color, background: x.color + "16" }}
              >
                <x.icon size={18} />
              </span>
              {x.name}
            </div>
            <div className="row between">
              <b>{ready ? x.filter.length : "—"}</b>
              {ready && <Trend dates={dates} color={x.color} />}
            </div>
            <small>
              {ready
                ? i === 2
                  ? "Eligible · 80% or higher"
                  : dates.filter((v) => v.startsWith(s.today)).length +
                    " added today"
                : "Verify profile to match"}
            </small>
          </button>
        );
      })}
    </div>
  );
}
export function Activity() {
  const { s } = useApp();
  const [days, setDays] = useState(7);
  const sent = series(
    s.jobs.map((j) => j.application.submitted),
    s.today,
    days,
  );
  const data = series(
    s.jobs.map((j) => j.created),
    s.today,
    days,
  ).map((p, i) => ({
    day: date(p.day),
    Discovered: p.value,
    Applied: sent[i].value,
  }));
  return (
    <section className="pad">
      <div className="row between">
        <h2>Job activity</h2>
        <select
          aria-label="Activity range"
          value={days}
          onChange={(e) => setDays(+e.target.value)}
        >
          {[7, 14, 30].map((d) => (
            <option key={d} value={d}>
              Last {d} days
            </option>
          ))}
        </select>
      </div>
      <div className="row legend">
        <i />
        Discovered
        <i style={{ background: palette[1] }} />
        Applied
      </div>
      <ResponsiveContainer width="100%" height={205}>
        <AreaChart
          data={data}
          margin={{ top: 12, right: 16, left: -24, bottom: 0 }}
        >
          <defs>
            <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
              <stop stopColor={palette[0]} stopOpacity=".25" />
              <stop offset="100%" stopColor={palette[0]} stopOpacity=".015" />
            </linearGradient>
          </defs>
          <CartesianGrid
            stroke="var(--line)"
            vertical={false}
            strokeDasharray="4 4"
          />
          <XAxis
            dataKey="day"
            stroke="var(--muted)"
            axisLine={false}
            tickLine={false}
            tickMargin={10}
            minTickGap={15}
          />
          <YAxis
            allowDecimals={false}
            stroke="var(--muted)"
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            contentStyle={{
              background: "var(--card)",
              borderColor: "var(--line)",
              borderRadius: 10,
            }}
          />
          <Area
            type="monotone"
            dataKey="Discovered"
            strokeWidth={2.6}
            stroke={palette[0]}
            fill="url(#fill)"
          />
          <Area
            type="monotone"
            dataKey="Applied"
            strokeWidth={2.5}
            stroke={palette[1]}
            fill="none"
          />
        </AreaChart>
      </ResponsiveContainer>
    </section>
  );
}
function Sources() {
  const { s, go } = useApp();
  const data = Array.from(new Set(s.jobs.map((j) => j.source)))
    .map((name) => ({
      name,
      value: s.jobs.filter((j) => j.source === name).length,
    }))
    .sort((a, b) => b.value - a.value);
  return (
    <section className="pad">
      <div className="row between">
        <h2>Job sources</h2>
        <button
          aria-label="Manage integrations"
          className="icon"
          onClick={() => go("Integrations")}
        >
          <ChevronRight />
        </button>
      </div>
      {data.length ? (
        <>
          <div className="donut">
            <div>
              <b>{s.jobs.length}</b>
              <small>Total jobs</small>
            </div>
            <ResponsiveContainer width="100%" height={158}>
              <PieChart>
                <Pie
                  data={data}
                  dataKey="value"
                  innerRadius={56}
                  outerRadius={74}
                  paddingAngle={3}
                  cornerRadius={4}
                  stroke="none"
                >
                  {data.map((d, i) => (
                    <Cell key={d.name} fill={palette[i]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: 10 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          {data.map((d, i) => (
            <div className="source row" key={d.name}>
              <i style={{ background: palette[i] }} />
              {d.name}
              <strong>{d.value}</strong>
              <small>{Math.round((d.value / s.jobs.length) * 100)}%</small>
            </div>
          ))}
        </>
      ) : (
        <Empty>Add a board in Integrations to start discovering jobs.</Empty>
      )}
    </section>
  );
}
export function Outcomes() {
  const { s } = useApp();
  const sent = s.jobs.filter((j) => j.application.submitted),
    interviews = sent.filter(interviewed),
    offers = sent.filter(offered);
  const rate = (n: number) =>
    sent.length ? Math.round((100 * n) / sent.length) + "%" : "—";
  return (
    <section className="outcomes">
      {[
        ["Pending", s.jobs.filter(queue).length],
        ["Interviews", interviews.length],
        ["Offers", offers.length],
        ["Response rate", rate(sent.filter(responded).length)],
        ["Interview conversion", rate(interviews.length)],
      ].map(([name, v]) => (
        <div key={name}>
          <small>{name}</small>
          <b>{v}</b>
        </div>
      ))}
    </section>
  );
}
export default function Overview() {
  const { s, go, upload } = useApp();
  const verify = !!s.resumes.length || !!s.profile.name;
  const drafts = s.jobs.filter((j) => j.draft).length;
  const waiting = s.jobs.filter(
    (j) => j.application.attempted && !j.application.submitted,
  ).length;
  return (
    <>
      <Metrics />
      {s.profile.verified && (drafts > 0 || waiting > 0) && (
        <div className="banner row wrap">
          <span className="bannerIcon">
            <Mail />
          </span>
          <div className="grow">
            <h3>
              {drafts} unsent hiring {drafts === 1 ? "draft" : "drafts"} ·{" "}
              {waiting} awaiting a receipt
            </h3>
            <p>
              {s.preferences.email_reports &&
              s.report_channel &&
              s.preferences.enabled
                ? "Daily email scheduled for " +
                  s.preferences.schedule.report +
                  " · " +
                  s.preferences.zone
                : "Daily email is off. Check the address and instructions before using each draft."}
            </p>
          </div>
          <Button variant="outline" onClick={() => go("Integrations")}>
            Report settings
          </Button>
          <Button onClick={() => go("Email Drafts")}>
            Review drafts <ArrowRight />
          </Button>
        </div>
      )}
      {!s.profile.verified && (
        <div className="banner row">
          <span className="bannerIcon">
            <Sparkles />
          </span>
          <div>
            <h3>
              {verify
                ? "Review your candidate profile"
                : "Unlock personalized job matches"}
            </h3>
            <p>
              {verify
                ? "Confirm your details to start scoring opportunities."
                : "Upload your resume to see match scores and tailored recommendations."}
            </p>
          </div>
          <svg aria-hidden viewBox="0 0 250 84" className="flight">
            <path
              d="M0 65 Q 25 30,80 49 C160 87,150 5,113 28 S158 93,208 34"
              stroke="#9886f9"
              strokeWidth="1.6"
              strokeDasharray="5 5"
              fill="none"
            />
            <path d="M192 23L239 8L220 51L213 32Z" fill="#8774fa" />
            <path d="M213 32L239 8L208 29Z" fill="white" />
            <path d="M208 29L209 42L213 32L239 8Z" fill="#4935c6" />
          </svg>
          <Button onClick={verify ? () => go("Candidate Profile") : upload}>
            <FileUp />
            {verify ? "Verify profile" : "Upload resume"}
          </Button>
        </div>
      )}
      <div className="graphs">
        <Activity />
        <Sources />
      </div>
      <section>
        <div className="row strip between">
          <h2>
            {s.profile.verified ? "Top opportunities" : "Recent opportunities"}
          </h2>
          <button className="link row" onClick={() => go("Job Discovery")}>
            View all <ArrowRight size={15} />
          </button>
        </div>
        <JobRows jobs={s.jobs.filter(active).sort(byScore).slice(0, 5)} />
      </section>
      <Outcomes />
    </>
  );
}
