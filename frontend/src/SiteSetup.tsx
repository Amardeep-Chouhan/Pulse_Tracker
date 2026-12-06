import Guide from "./Guide";
import { useState, type FormEvent } from "react";
import { api, post } from "./session";
export type Site = {
  id: number;
  domain: string;
  public_id: string;
  verified_at: string | null;
};
type Challenge = {
  record_name: string;
  record_value: string;
  file_url: string;
  file_content: string;
};
export default function SiteSetup({
  site,
  refresh,
}: {
  site?: Site;
  refresh: (id?: number) => void;
}) {
  const [challenge, C] = useState<Challenge>(),
    [method, M] = useState("file"),
    [msg, N] = useState(""),
    [busy, B] = useState(false);
  const [origin, O] = useState(
    import.meta.env.VITE_TRACKER_ORIGIN || (import.meta.env.DEV ? "http://127.0.0.1:8000" : window.location.origin),
  );
  async function act(fn: () => Promise<void>) {
    B(true);
    N("");
    try {
      await fn();
    } catch (e) {
      N((e as Error).message);
    } finally {
      B(false);
    }
  }
  function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const url = String(new FormData(e.currentTarget).get("url"));
    void act(async () => {
      const s = await (await api("/websites", post({ url }))).json();
      refresh(s.id);
    });
  }
  const base = "/websites/" + site?.id;
  let snippet = "";
  try {
    const u = new URL(origin);
    if (["http:", "https:"].includes(u.protocol) && site)
      snippet =
        '<script defer src="' +
        u.origin +
        '/static/tracker.js" data-website-id="' +
        site.public_id +
        '"></script>';
  } catch {
    /* Wait for a valid origin. */
  }
  async function copy(s: string) {
    await navigator.clipboard.writeText(s);
    N("Copied to clipboard.");
  }
  return (
    <>
      <section className="card">
        <h2>Add website</h2>
        <form onSubmit={add} className="inline">
          <label>
            Website URL
            <input
              required
              type="url"
              name="url"
              placeholder="https://your-website.com"
            />
          </label>
          <button className="primary" disabled={busy}>
            Add website
          </button>
        </form>
      </section>
      {site && (
        <section className="card">
          <small>{site.domain}</small>
          <h2>{site.verified_at ? "Install tracker" : "Verify ownership"}</h2>
          {site.verified_at ? (
            <>
              <label>
                Public address of your PulseTrack API
                <input value={origin} onChange={(e) => O(e.target.value)} />
              </label>
              <p>
                Use your public HTTPS API address for visitor tracking.
                Localhost works on your computer.
              </p>
              <pre>{snippet}</pre>
              <button
                disabled={!snippet || busy}
                onClick={() => act(() => copy(snippet))}
              >
                Copy snippet
              </button>
              <p>
                Add the snippet to your site’s shared layout and visit a page.
              </p>
              <button
                disabled={busy}
                onClick={() =>
                  act(async () => {
                    const rows = await (
                      await api(base + "/analytics/top-pages?limit=1")
                    ).json();
                    N(
                      rows.length
                        ? "First page view received."
                        : "Waiting for the first page view.",
                    );
                  })
                }
              >
                Check installation
              </button>
            </>
          ) : (
            <>
              <div className="tabs">
                {["file", "dns"].map((m) => (
                  <button
                    key={m}
                    aria-pressed={method === m}
                    onClick={() => M(m)}
                  >
                    {m === "file" ? "Verification file" : "DNS record"}
                  </button>
                ))}
              </div>
              {challenge ? (
                <>
                  <p>
                    {method === "file"
                      ? "Publish the following content at"
                      : "Create a TXT record with this name"}
                  </p>
                  <pre>
                    {method === "file"
                      ? challenge.file_url
                      : challenge.record_name}
                  </pre>
                  <pre>
                    {method === "file"
                      ? challenge.file_content
                      : challenge.record_value}
                  </pre>
                  <div className="actions">
                    <button
                      onClick={() =>
                        act(() =>
                          copy(
                            method === "file"
                              ? challenge.file_content
                              : challenge.record_value,
                          ),
                        )
                      }
                    >
                      Copy value
                    </button>
                    <button
                      disabled={busy}
                      className="primary"
                      onClick={() =>
                        act(async () => {
                          await api(
                            base +
                              (method === "file" ? "/verify-file" : "/verify"),
                            post(),
                          );
                          refresh(site.id);
                        })
                      }
                    >
                      Verify ownership
                    </button>
                  </div>
                </>
              ) : (
                <button
                  disabled={busy}
                  onClick={() =>
                    act(async () =>
                      C(
                        await (
                          await api(base + "/verification-challenge", post())
                        ).json(),
                      ),
                    )
                  }
                >
                  Get verification instructions
                </button>
              )}
            </>
          )}
        </section>
      )}
      {msg && <p role="status">{msg}</p>}
      <Guide />
    </>
  );
}
