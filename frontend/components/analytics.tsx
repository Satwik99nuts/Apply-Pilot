import {
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  Tooltip,
  XAxis,
  YAxis,
  Cell,
} from "recharts";
import { useState } from "react";
import { useApp, Empty, eligible, offered, interviewed } from "./core";
import { Metrics, Activity, Outcomes, palette } from "./overview";

function count(items: string[]) {
  const map = new Map<string, number>();
  for (const item of items) map.set(item, (map.get(item) || 0) + 1);
  return Array.from(map, ([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 8);
}
function Bars({
  title,
  values,
}: {
  title: string;
  values: { name: string; value: number }[];
}) {
  return (
    <section className="pad stack">
      <h2>{title}</h2>
      {values.some((v) => v.value) ? (
        <ResponsiveContainer
          width="100%"
          height={Math.max(170, values.length * 35)}
        >
          <BarChart data={values} layout="vertical" margin={{ right: 15 }}>
            <CartesianGrid horizontal={false} stroke="var(--line)" />
            <XAxis
              type="number"
              allowDecimals={false}
              stroke="var(--muted)"
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              dataKey="name"
              type="category"
              width={132}
              stroke="var(--muted)"
              tickFormatter={(n) => (n.length > 21 ? n.slice(0, 19) + "…" : n)}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: "var(--hover)" }}
              contentStyle={{ background: "var(--card)", borderRadius: 12 }}
            />
            <Bar dataKey="value" radius={[0, 4, 4, 0]} barSize={14}>
              {values.map((v, i) => (
                <Cell key={v.name} fill={palette[i % palette.length]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <Empty>More activity is needed for this chart.</Empty>
      )}
    </section>
  );
}
export function Analytics() {
  const { s } = useApp();
  const [stat, setStat] = useState("Discovered");
  const jobs = s.jobs,
    applied = jobs.filter((j) => j.application.submitted),
    interviews = new Set(
      applied.filter(interviewed).map((j) => j.application.id),
    );
  const months = Array.from(
    new Set(applied.map((j) => j.application.submitted.slice(0, 7))),
  )
    .sort()
    .slice(-8);
  const funnel = [
    ["Discovered", jobs.length],
    ["Eligible", jobs.filter(eligible).length],
    ["Prepared", jobs.filter((j) => j.application.resume_id).length],
    ["Applied", applied.length],
    ["Interviewed", interviews.size],
    ["Offers", applied.filter(offered).length],
  ] as const;
  return (
    <>
      <Metrics />
      <Outcomes />
      <Activity />
      <div className="two">
        <Bars
          title="Job match distribution"
          values={count(
            jobs
              .filter((j) => j.match.score !== null)
              .map((j) => j.match.category),
          )}
        />
        <Bars
          title="Application funnel"
          values={funnel.map(([name, value]) => ({ name, value }))}
        />
        <Bars title="Top roles" values={count(jobs.map((j) => j.title))} />
        <Bars
          title="Frequently missing skills"
          values={count(
            s.profile.verified ? jobs.flatMap((j) => j.match.missing) : [],
          )}
        />
        <div className="stack">
          <select
            aria-label="Source metric"
            value={stat}
            onChange={(e) => setStat(e.target.value)}
          >
            {["Discovered", "Eligible", "Applied", "Interviewed"].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
          <Bars
            title="Source performance"
            values={count(
              jobs
                .filter((j) =>
                  stat === "Eligible"
                    ? eligible(j)
                    : stat === "Applied"
                      ? j.application.submitted
                      : stat === "Interviewed"
                        ? interviews.has(j.application.id)
                        : true,
                )
                .map((j) => j.source),
            )}
          />
        </div>
        <Bars
          title="Interview conversion by application month (%)"
          values={months.map((name) => {
            const group = applied.filter((j) =>
              j.application.submitted.startsWith(name),
            );
            return {
              name,
              value: Math.round(
                (100 *
                  group.filter((j) => interviews.has(j.application.id))
                    .length) /
                  group.length,
              ),
            };
          })}
        />
      </div>
    </>
  );
}
