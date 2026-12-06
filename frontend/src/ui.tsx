import { title, type Row } from "./format";
export function Brand() {
  return (
    <a href="#/" className="brand" aria-label="PulseTrack home">
      <i aria-hidden="true">
        <b />
        <b />
        <b />
      </i>
      PulseTrack
    </a>
  );
}
export function Pages({ rows }: { rows: Row[] }) {
  return (
    <section className="card">
      <h2>Top pages</h2>
      {rows.length ? (
        <table>
          <thead>
            <tr>
              <th>Page path</th>
              <th>Views</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.page_path}>
                <td>
                  <code>{r.page_path}</code>
                </td>
                <td>{r.views}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>No page views in this period.</p>
      )}
    </section>
  );
}
export function Metrics({ items }: { items: [string, string | number][] }) {
  return (
    <div className="metrics">
      {items.map(([k, v]) => (
        <div className="card" key={k}>
          <small>{k}</small>
          <strong>{v}</strong>
        </div>
      ))}
    </div>
  );
}
export function Values({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span>—</span>;
  if (Array.isArray(value)) {
    if (!value.length) return <p>No results in this period.</p>;
    if (value.every((x) => x && typeof x === "object" && !Array.isArray(x))) {
      const keys = Array.from(new Set(value.flatMap((x) => Object.keys(x))));
      return (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {keys.map((k) => (
                  <th key={k}>{title(k)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {value.map((x, i) => (
                <tr key={i}>
                  {keys.map((k) => (
                    <td key={k}>
                      <Values value={x[k]} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    }
    return (
      <ul>
        {value.map((x, i) => (
          <li key={i}>
            <Values value={x} />
          </li>
        ))}
      </ul>
    );
  }
  if (typeof value === "object")
    return (
      <dl>
        {Object.entries(value).map(([k, v]) => (
          <div key={k}>
            <dt>{title(k)}</dt>
            <dd>
              <Values value={v} />
            </dd>
          </div>
        ))}
      </dl>
    );
  return <span>{String(value)}</span>;
}
export function Trend({ data }: { data: unknown }) {
  const rows = Array.isArray(data)
    ? data
    : Object.values(data ?? {}).find(Array.isArray);
  const points = rows?.map((v: Record<string, unknown>) => ({
    label: String(v.date ?? v.day ?? v.period ?? ""),
    value: Number(v.page_views ?? v.views ?? NaN),
  }));
  if (
    !points?.length ||
    points.some((v: { value: number }) => !Number.isFinite(v.value))
  )
    return (
      <section className="card">
        <h2>Daily activity</h2>
        <Values value={data} />
      </section>
    );
  const max = Math.max(1, ...points.map((v: { value: number }) => v.value));
  return (
    <section className="card">
      <h2>Daily page views</h2>
      <div className="plot" aria-label="Daily page views">
        {points.map((p: { label: string; value: number }, i: number) => (
          <div
            key={i}
            title={p.label + " · " + p.value + " views"}
            style={{ height: Math.max(1, (p.value / max) * 100) + "%" }}
          />
        ))}
      </div>
      <div className="axis">
        <small>{points[0].label}</small>
        <small>{points[points.length - 1].label}</small>
      </div>
      <details>
        <summary>View daily totals</summary>
        <Values value={data} />
      </details>
    </section>
  );
}
