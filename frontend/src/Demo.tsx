import { useState } from "react";
import { Brand, Metrics, Pages, Trend } from "./ui";

const daily = [
  4260, 5380, 4820, 6120, 5740, 4380, 5620, 5950, 4720, 6980, 5860, 6340, 5320,
  8460,
];
const paths = [
  "/",
  "/products",
  "/collections",
  "/products/studio-pack",
  "/cart",
  "/checkout",
  "/order-complete",
];
const shares = [0.3, 0.24, 0.16, 0.12, 0.09, 0.06, 0.03];
const format = (n: number) => n.toLocaleString("en-US");
function Rankings({ name, rows }: { name: string; rows: [string, number][] }) {
  return (
    <section className="card">
      <h2>{name}</h2>
      {rows.map(([key, value]) => (
        <div className="ranking" key={key}>
          <div>
            <span>{key}</span>
            <b>{format(value)}</b>
          </div>
          <meter
            min="0"
            max={Math.max(...rows.map((r) => r[1]))}
            value={value}
          />
        </div>
      ))}
    </section>
  );
}
export default function Demo() {
  const [days, setDays] = useState(14);
  const series = daily.slice(-days),
    total = series.reduce((a, b) => a + b, 0),
    sessions = Math.round(total * 0.52),
    unique = Math.round(sessions * 0.82),
    returned = Math.round(unique * 0.27);
  const pages = paths.map((page_path, i) => ({
    page_path,
    views: Math.floor(total * shares[i]),
  }));
  pages[0].views += total - pages.reduce((a, p) => a + p.views, 0);
  const part = (fraction: number) => Math.round(sessions * fraction);
  const priorTotal =
    days === 7 ? daily.slice(0, 7).reduce((a, b) => a + b, 0) : 68450;
  return (
    <>
      <header className="bar">
        <Brand />
        <a href="#/login">Sign in ↗</a>
      </header>
      <main className="content demoPage">
        <div className="pageIntro">
          <div>
            <small className="accent">Demo workspace · illustrative data</small>
            <h1>Your website</h1>
            <p>Traffic and engagement for your storefront.</p>
          </div>
          <label>
            Reporting period
            <select value={days} onChange={(e) => setDays(+e.target.value)}>
              <option value={14}>Nov 1–14 · 14 days</option>
              <option value={7}>Nov 8–14 · 7 days</option>
            </select>
          </label>
        </div>
        <Metrics
          items={[
            ["Page views", format(total)],
            ["Unique visitors", format(unique)],
            ["Sessions", format(sessions)],
            ["Returning visitors", format(returned)],
            ["Bounce rate", "32%"],
            ["Avg. active time", "1m 42s"],
          ]}
        />
        <Trend
          data={series.map((views, i) => ({
            date: "Nov " + (15 - days + i),
            views,
          }))}
        />
        <div className="reportGrid">
          <Pages rows={pages} />
          <Rankings
            name="Traffic sources · sessions"
            rows={[
              ["Organic search", part(0.43)],
              ["Direct / unknown", part(0.31)],
              ["Referral", part(0.18)],
              ["Social", sessions - part(0.43) - part(0.31) - part(0.18)],
            ]}
          />
          <Rankings
            name="Purchase funnel · sessions"
            rows={[
              ["1. Viewed a product", part(0.6)],
              ["2. Added to cart", part(0.24)],
              ["3. Completed checkout", part(0.12)],
            ]}
          />
          <Rankings
            name="Named clicks"
            rows={[
              ["View product", part(0.85)],
              ["Add to cart", part(0.36)],
              ["Start checkout", part(0.21)],
            ]}
          />
          <Rankings
            name="Leading entry pages · sessions"
            rows={[
              ["/", part(0.46)],
              ["/products", part(0.28)],
              ["/collections", part(0.15)],
            ]}
          />
          <Rankings
            name="Leading exit pages · sessions"
            rows={[
              ["/products", part(0.34)],
              ["/cart", part(0.22)],
              ["/", part(0.17)],
            ]}
          />
        </div>
        <section className="card">
          <h2>Previous period comparison</h2>
          <p>
            {format(total)} page views this period and {format(priorTotal)} in
            the preceding {days} days.
          </p>
          <strong className="accent">
            +{((total / priorTotal - 1) * 100).toFixed(1)}% page views
          </strong>
        </section>
      </main>
    </>
  );
}
