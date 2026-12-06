import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, Activity, MousePointer2, GitBranch } from "lucide-react";
import { authenticate, restoreSession, type Profile } from "./session";
import { Brand } from "./ui";
import Demo from "./Demo";
import Theme from "./Theme";
import Wave from "./Wave";
import Workspace from "./Workspace";

function Landing() {
  return (
    <main className="landing">
      <header>
        <Brand />
        <nav>
          <a href="#/demo">Explore demo</a>
          <a className="lightBtn" href="#/login">
            Sign in ↗
          </a>
        </nav>
      </header>
      <section className="hero">
        <Wave />
        <div className="heroCopy">
          <h1>
            See what
            <br />
            visitors <em>do.</em>
          </h1>
          <p>Open-source website analytics for the people who build the web.</p>
          <div className="actions">
            <a className="primary" href="#/register">
              Create account <ArrowRight size={17} />
            </a>
            <a className="outline" href="#/demo">
              Explore demo
            </a>
          </div>
        </div>
      </section>
      <section className="features">
        {[
          [
            Activity,
            "Page analytics",
            "See which pages bring visitors in and where sessions end.",
          ],
          [
            MousePointer2,
            "Engagement",
            "Measure active time and the clicks that matter to your site.",
          ],
          [
            GitBranch,
            "Conversion funnels",
            "Follow a visit from the first page to a meaningful action.",
          ],
        ].map(([Icon, name, desc]) => {
          const Symbol = Icon as typeof Activity;
          return (
            <article key={String(name)}>
              <Symbol size={23} />
              <h2>{String(name)}</h2>
              <p>{String(desc)}</p>
            </article>
          );
        })}
      </section>
    </main>
  );
}
function Auth({
  register,
  restoring,
  done,
}: {
  register: boolean;
  restoring: boolean;
  done: (p: Profile) => void;
}) {
  const [error, E] = useState(""),
    [busy, B] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    B(true);
    E("");
    const d = new FormData(e.currentTarget);
    try {
      done(
        await authenticate(
          String(d.get("email")),
          String(d.get("password")),
          register,
        ),
      );
    } catch (err) {
      E(String((err as Error).message));
    } finally {
      B(false);
    }
  }
  return (
    <main className="auth">
      <aside>
        <Brand />
        <div className="authGrid" />
        <Wave />
        <h2>
          See what
          <br />
          visitors <em>do.</em>
        </h2>
      </aside>
      <section>
        <form onSubmit={submit} aria-busy={busy}>
          <small className="accent">PulseTrack / Workspace access</small>
          <h1>{register ? "Create account" : "Welcome back"}</h1>
          <p>
            {register
              ? "Start measuring your website."
              : "Sign in to your analytics workspace."}
          </p>
          <label>
            Email
            <input type="email" name="email" autoComplete="username" required />
          </label>
          <label>
            Password
            <input
              type="password"
              name="password"
              autoComplete={register ? "new-password" : "current-password"}
              required
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy || restoring}>
            {busy ? "Please wait…" : register ? "Create account" : "Sign in"}{" "}
            <ArrowRight size={17} />
          </button>
          <a className="secondary" href={register ? "#/login" : "#/register"}>
            {register ? "Already registered? Sign in" : "Create account"}
          </a>
          <a className="demoLink" href="#/demo">
            Explore the demo ↗
          </a>
        </form>
      </section>
    </main>
  );
}
function Routes() {
  const [route, R] = useState(location.hash.slice(2) || ""),
    [profile, P] = useState<Profile | null>(null),
    [ready, S] = useState(false),
    [error, E] = useState("");
  useEffect(() => {
    let active = true;
    const change = () => R(location.hash.slice(2) || "");
    const ended = () => {
      P(null);
      location.hash = "/login";
    };
    window.addEventListener("hashchange", change);
    window.addEventListener("session-ended", ended);
    restoreSession()
      .then((p) => {
        if (active) P(p);
      })
      .catch((e) => {
        if (active) E(e.message);
      })
      .finally(() => {
        if (active) S(true);
      });
    return () => {
      active = false;
      window.removeEventListener("hashchange", change);
      window.removeEventListener("session-ended", ended);
    };
  }, []);
  if (route === "demo") return <Demo />;
  if (!route) return <Landing />;
  if (!ready && !["login", "register"].includes(route))
    return (
      <main className="content" role="status">
        Checking session…
      </main>
    );
  if (profile)
    return (
      <Workspace
        profile={profile}
        page={["login", "register"].includes(route) ? "overview" : route}
      />
    );
  return (
    <>
      {error && (
        <p role="status">Session unavailable. You can try signing in.</p>
      )}
      <Auth
        register={route === "register"}
        restoring={!ready}
        done={(p) => {
          P(p);
          E("");
          location.hash = "/overview";
        }}
      />
    </>
  );
}

export default function App() {
  return (
    <>
      <Routes />
      <Theme />
    </>
  );
}
