import { useEffect, useState, useCallback } from "react";
import { api, post } from "./session";
import { dateBounds, type Row } from "./format";

export default function Export({
  id,
  start,
  end,
}: {
  id: number;
  start: string;
  end: string;
}) {
  const [job, setJob] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  const [link, setLink] = useState("");
  const filename = `top-pages-${id}-${start}-to-${end}.csv`;
  const deliver = useCallback(
    (blob: Blob) => {
      const url = URL.createObjectURL(blob);
      setLink(url);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      setMessage(
        "CSV prepared. If the download did not start, select Save CSV.",
      );
    },
    [filename],
  );
  const base = "/websites/" + id + "/exports";
  useEffect(
    () => () => {
      if (link) URL.revokeObjectURL(link);
    },
    [link],
  );
  useEffect(() => {
    if (!job) return;
    const c = new AbortController();
    let timer = 0;
    const began = Date.now();
    async function poll() {
      try {
        const status = await (
          await api(base + "/" + job, { signal: c.signal })
        ).json();
        if (c.signal.aborted) return;
        if (status.status === "processing") {
          if (Date.now() - began > 30000)
            setMessage(
              "The export is still queued. Check the Docker worker or use Download top pages CSV.",
            );
          timer = window.setTimeout(poll, 1800);
          return;
        }
        if (status.status !== "ready")
          throw Error("The export worker could not finish this report.");
        const result = await api(base + "/" + job + "/download", {
          signal: c.signal,
        });
        if (!result.headers.get("content-type")?.includes("text/csv"))
          throw Error(
            "The download endpoint returned an unexpected file type.",
          );
        const file = await result.blob();
        if (c.signal.aborted) return;
        deliver(file);

        setBusy(false);
      } catch (e) {
        if (!c.signal.aborted) {
          setMessage((e as Error).message);
          setBusy(false);
        }
      }
    }
    void poll();
    return () => {
      c.abort();
      clearTimeout(timer);
    };
  }, [base, job, deliver]);
  async function prepare() {
    setBusy(true);
    setJob("");

    setLink("");
    setMessage("Requesting export…");
    try {
      const r = await api(
        base + "/top-pages",
        post({ ...dateBounds(start, end), limit: 10 }),
      );
      const j = await r.json();
      setJob(j.export_id);
      setMessage("Waiting for the export worker…");
    } catch (e) {
      setMessage((e as Error).message);
      setBusy(false);
    }
  }
  async function direct() {
    setJob("");
    setBusy(true);
    setMessage("Reading the Top Pages report…");
    setLink("");

    try {
      const q = new URLSearchParams({ ...dateBounds(start, end), limit: "10" });
      const rows: Row[] = await (
        await api("/websites/" + id + "/analytics/top-pages?" + q)
      ).json();
      const lines = rows.map(
        (r) => '"' + r.page_path.replaceAll('"', '""') + '",' + r.views,
      );
      deliver(
        new Blob([["page_path,views", ...lines, ""].join("\r\n")], {
          type: "text/csv;charset=utf-8",
        }),
      );
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card">
      <h2>Top pages CSV</h2>
      <p>
        Export up to ten page paths and their view counts for this website and
        date range.
      </p>
      <div className="actions">
        {link ? (
          <a className="primary" download={filename} href={link}>
            Save CSV
          </a>
        ) : (
          <button className="primary" disabled={busy && !job} onClick={direct}>
            Download top pages CSV
          </button>
        )}
        <button disabled={busy} onClick={prepare}>
          Export with worker
        </button>
      </div>
      <p role="status">{message}</p>
    </section>
  );
}
