import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Files,
  Users,
  Activity,
  GitBranch,
  Download,
  Globe,
  UserRound,
  Menu,
  ArrowUpRight,
  ChartColumn,
  CalendarDays,
} from "lucide-react";
import { api, logout, type Profile } from "./session";
import { Brand } from "./ui";
import SiteSetup, { type Site } from "./SiteSetup";
import Reports from "./Reports";
import Export from "./Export";

const navigation = [
  {
    id: "overview",
    label: "Overview",
    icon: LayoutDashboard,
    reports: [
      "overview",
      "visitors",
      "bounce-rate",
      "daily",
      "top-pages",
      "session-report",
    ],
  },
  {
    id: "pages",
    label: "Pages",
    icon: Files,
    reports: ["top-pages", "session-report"],
  },
  {
    id: "visitors",
    label: "Visitors",
    icon: Users,
    reports: ["visitors", "session-report"],
  },
  {
    id: "engagement",
    label: "Engagement",
    icon: Activity,
    reports: ["engagement", "bounce-rate", "events"],
  },
  { id: "funnels", label: "Funnels", icon: GitBranch, reports: ["funnel"] },
  {
    id: "comparison",
    label: "Comparisons",
    icon: ChartColumn,
    reports: ["comparison"],
  },
  { id: "exports", label: "Exports", icon: Download, reports: [] },
  { id: "websites", label: "Websites", icon: Globe, reports: [] },
  { id: "account", label: "Account", icon: UserRound, reports: [] },
];
export default function Workspace({
  page,
  profile,
}: {
  page: string;
  profile: Profile;
}) {
  const current = navigation.find((n) => n.id === page) ?? navigation[0];
  const [sites, S] = useState<Site[]>([]),
    [id, I] = useState<number>(),
    [loading, L] = useState(true),
    [err, E] = useState(""),
    [rev, R] = useState(0),
    [menu, M] = useState(false);
  const [start, A] = useState(() =>
      new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10),
    ),
    [end, B] = useState(() => new Date().toISOString().slice(0, 10));
  useEffect(() => {
    const c = new AbortController();
    api("/websites", { signal: c.signal })
      .then((r) => r.json())
      .then((list: Site[]) => {
        if (!c.signal.aborted) {
          S(list);
          I((old) => (list.some((s) => s.id === old) ? old : list[0]?.id));
          L(false);
          E("");
        }
      })
      .catch((e) => {
        if (!c.signal.aborted) {
          E(e.message);
          L(false);
        }
      });
    return () => c.abort();
  }, [rev]);
  const site = sites.find((s) => s.id === id);
  return (
    <div className="shell">
      <aside className={"sidebar " + (menu ? "opened" : "")}>
        <Brand />
        <button
          className="mobileMenu"
          aria-label="Toggle navigation"
          aria-expanded={menu}
          onClick={() => M(!menu)}
        >
          <Menu />
        </button>
        <nav>
          {navigation.map((n) => (
            <a
              key={n.id}
              className={current.id === n.id ? "active" : ""}
              href={"#/" + n.id}
              onClick={() => M(false)}
            >
              <n.icon size={17} />
              {n.label}
            </a>
          ))}
        </nav>
        <a className="sideFoot" href="#/demo">
          Public demo <ArrowUpRight size={16} />
        </a>
      </aside>
      <main className="workspace">
        <div className="worktop">
          <small>Workspace / {current.label}</small>
          <span>{profile.email}</span>
        </div>
        <div className="workbody">
          <h1>{current.label}</h1>
          {current.id === "account" ? (
            <Account email={profile.email} />
          ) : (
            <>
              {err && (
                <p role="alert">
                  {err} <button onClick={() => R(rev + 1)}>Retry</button>
                </p>
              )}
              {sites.length > 0 && (
                <div className="filters">
                  <label>
                    <span>
                      <Globe size={14} />
                      Website
                    </span>
                    <select
                      value={id ?? ""}
                      onChange={(e) => I(Number(e.target.value))}
                    >
                      {sites.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.domain}
                        </option>
                      ))}
                    </select>
                  </label>
                  {current.id !== "websites" && (
                    <>
                      <label>
                        <span>
                          <CalendarDays size={14} />
                          From · UTC
                        </span>
                        <input
                          type="date"
                          value={start}
                          max={end}
                          onChange={(e) => A(e.target.value)}
                        />
                      </label>
                      <label>
                        Through · UTC
                        <input
                          type="date"
                          value={end}
                          min={start}
                          onChange={(e) => B(e.target.value)}
                        />
                      </label>
                    </>
                  )}
                </div>
              )}
              {loading ? (
                <p>Loading websites…</p>
              ) : current.id === "websites" ? (
                <SiteSetup
                  key={id}
                  site={site}
                  refresh={(next) => {
                    if (next) I(next);
                    R(rev + 1);
                  }}
                />
              ) : !site ? (
                <section className="card">
                  <h2>Add your first website</h2>
                  <p>Register a domain to start collecting analytics.</p>
                  <a className="primary" href="#/websites">
                    Add website
                  </a>
                </section>
              ) : !start || !end || start > end ? (
                <p role="alert">Choose a valid date range.</p>
              ) : current.id === "exports" ? (
                <Export
                  key={[id, start, end].join()}
                  id={site.id}
                  start={start}
                  end={end}
                />
              ) : (
                current.reports.map((report) => (
                  <Reports
                    key={[report, id, start, end].join()}
                    id={site.id}
                    report={report}
                    start={start}
                    end={end}
                  />
                ))
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
function Account({ email }: { email: string }) {
  const [error, E] = useState(""),
    [busy, B] = useState(false);
  async function leave(all: boolean) {
    B(true);
    E("");
    try {
      await logout(all);
    } catch (e) {
      E((e as Error).message);
    } finally {
      B(false);
    }
  }
  return (
    <section className="card">
      <div className="identity">
        <i>{email.slice(0, 2).toUpperCase()}</i>
        <div>
          <small>Signed in as</small>
          <h2>{email}</h2>
        </div>
      </div>
      <hr />
      <h2>Session</h2>
      <p>Manage access to your PulseTrack account.</p>
      <div className="actions">
        <button
          disabled={busy}
          className="primary"
          onClick={() => leave(false)}
        >
          Sign out
        </button>
        <button
          disabled={busy}
          onClick={() => {
            if (window.confirm("Sign out of PulseTrack on all devices?"))
              void leave(true);
          }}
        >
          Sign out of all devices
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
