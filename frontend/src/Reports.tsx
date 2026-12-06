import { useEffect, useState, type FormEvent } from "react";
import { api } from "./session";
import { Pages, Values, Metrics, Trend } from "./ui";

import { dateBounds, title, type Row } from "./format";
import FunnelSteps from "./FunnelSteps";
type Schema = {
  maxItems?: number;
  enum?: string[];
  type?: string;
  format?: string;
  default?: unknown;
  items?: Schema;
  anyOf?: Schema[];
  $ref?: string;
  properties?: Record<string, Schema>;
  required?: string[];
};
type Param = { name: string; in: string; required?: boolean; schema: Schema };
type Op = {
  parameters?: Param[];
  requestBody?: { content: Record<string, { schema: Schema }> };
};
type Spec = {
  paths: Record<string, Record<string, Op>>;
  components?: { schemas?: Record<string, Schema> };
};
let spec: Promise<Spec> | undefined;
function contract(): Promise<Spec> {
  return (spec ??= fetch("/openapi.json")
    .then(async (r) => {
      if (!r.ok) throw Error("Could not load FastAPI report definitions.");
      return r.json();
    })
    .catch((e) => {
      spec = undefined;
      throw e;
    }));
}
function resolve(s: Schema, d: Spec): Schema {
  if (s.$ref)
    return resolve(d.components?.schemas?.[s.$ref.split("/").pop()!] ?? {}, d);
  if (s.anyOf) return resolve(s.anyOf.find((x) => x.type !== "null") ?? {}, d);
  return s;
}
type Field = { name: string; schema: Schema; required: boolean; body: boolean };
type Setup = { method: string; fields: Field[] };
export default function Reports({
  id,
  report,
  start,
  end,
}: {
  id: number;
  report: string;
  start: string;
  end: string;
}) {
  const [setup, S] = useState<Setup | null>(null),
    [params, P] = useState<Record<string, string>>({}),
    [data, D] = useState<unknown>(),
    [error, E] = useState(""),
    [attempt, A] = useState(0);
  useEffect(() => {
    let active = true;
    contract()
      .then((d) => {
        const path = Object.keys(d.paths).find((p) =>
          p.endsWith("/analytics/" + report),
        );
        if (!path)
          throw Error("This report is unavailable in your running API.");
        const method = d.paths[path].get ? "get" : "post",
          op = d.paths[path][method];
        const fields: Field[] = (op.parameters ?? [])
          .filter((p) => p.in === "query")
          .map((p) => ({
            name: p.name,
            schema: resolve(p.schema, d),
            required: !!p.required,
            body: false,
          }));
        const body = op.requestBody?.content["application/json"]?.schema;
        if (body) {
          const s = resolve(body, d);
          for (const [name, v] of Object.entries(s.properties ?? {}))
            fields.push({
              name,
              schema: resolve(v, d),
              required: !!s.required?.includes(name),
              body: true,
            });
        }
        for (const field of fields) {
          const item = field.schema.items;
          if (item) {
            const resolved = resolve(item, d);
            field.schema = {
              ...field.schema,
              items: {
                ...resolved,
                properties:
                  resolved.properties &&
                  Object.fromEntries(
                    Object.entries(resolved.properties).map(([key, val]) => [
                      key,
                      resolve(val, d),
                    ]),
                  ),
              },
            };
          }
        }
        if (active) S({ method, fields });
      })
      .catch((e) => {
        if (active) E(e.message);
      });
    return () => {
      active = false;
    };
  }, [report, attempt]);
  const timeKind = (f: Field) =>
    /^(start|start_date|start_at|from|date_from|from_date|since|end|end_date|end_at|to|date_to|to_date|until)$/i.test(
      f.name,
    );
  const extras = setup?.fields.filter((f) => !timeKind(f)) ?? [];
  useEffect(() => {
    if (!setup) return;
    const ctrl = new AbortController(),
      q = new URLSearchParams(),
      body: Record<string, unknown> = {};
    let incomplete = false;
    for (const f of setup.fields) {
      let value: unknown = params[f.name];
      if (timeKind(f)) {
        const first = /^(start|from|since|date_from)/i.test(f.name);
        const bounds = dateBounds(start, end);
        value =
          f.schema.format === "date"
            ? first
              ? start
              : end
            : first
              ? bounds.start
              : bounds.end;
      }
      if (value == null || value === "") {
        if (f.required && f.schema.default == null) incomplete = true;
        continue;
      }
      if (f.schema.type === "array") {
        value = JSON.parse(String(value));
      }
      if (["integer", "number"].includes(f.schema.type ?? ""))
        value = Number(value);
      if (f.body) body[f.name] = value;
      else if (Array.isArray(value))
        value.forEach((v) =>
          q.append(
            f.name,
            typeof v === "object" ? JSON.stringify(v) : String(v),
          ),
        );
      else q.set(f.name, String(value));
    }
    if (incomplete) return;
    api(`/websites/${id}/analytics/${report}?${q}`, {
      signal: ctrl.signal,
      method: setup.method.toUpperCase(),
      ...(setup.method === "post"
        ? {
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }
        : {}),
    })
      .then((r) => r.json())
      .then((v) => {
        if (!ctrl.signal.aborted) {
          D(v);
          E("");
        }
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) E(e.message);
      });
    return () => ctrl.abort();
  }, [setup, id, report, start, end, params, attempt]);
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const entries = Object.fromEntries(
      Array.from(new FormData(e.currentTarget), ([k, v]) => [k, String(v)]),
    );
    for (const f of extras) {
      if (f.schema.type === "array" && entries[f.name]) {
        try {
          if (!Array.isArray(JSON.parse(entries[f.name]))) throw Error();
        } catch {
          E("Enter a JSON array for " + title(f.name));
          return;
        }
      }
    }
    if (JSON.stringify(entries) === JSON.stringify(params) && !error) return;
    E("");
    P(entries);
  }
  const needs = extras.some(
    (f) => f.required && f.schema.default == null && !params[f.name],
  );
  return (
    <>
      {extras.length > 0 && (
        <details className="parameters" open={needs || undefined}>
          <summary>{title(report.replaceAll("-", " "))} settings</summary>
          <form onSubmit={submit}>
            {extras.map((f) =>
              report === "funnel" &&
              (f.schema.type === "array" || /steps/i.test(f.name)) ? (
                <FunnelSteps
                  key={f.name}
                  name={f.name}
                  site={id}
                  start={start}
                  end={end}
                  item={f.schema.items}
                  maximum={f.schema.maxItems}
                />
              ) : (
                <label key={f.name}>
                  {title(f.name)}
                  <input
                    name={f.name}
                    required={f.required}
                    defaultValue={String(
                      params[f.name] ?? f.schema.default ?? "",
                    )}
                    placeholder={
                      f.schema.type === "array" ? "JSON array" : undefined
                    }
                  />
                </label>
              ),
            )}
            <button>Apply</button>
          </form>
        </details>
      )}
      {error ? (
        <div role="alert">
          {error}{" "}
          <button
            onClick={() => {
              E("");
              A(attempt + 1);
            }}
          >
            Retry
          </button>
        </div>
      ) : needs ? (
        <p>Choose your report settings to see results.</p>
      ) : data === undefined ? (
        <p role="status">Loading report…</p>
      ) : ["overview", "visitors", "bounce-rate"].includes(report) &&
        data &&
        typeof data === "object" &&
        Object.values(data).every((v) => typeof v === "number") ? (
        <Metrics
          items={Object.entries(data).map(([k, v]) => [title(k), v as number])}
        />
      ) : report === "daily" ? (
        <Trend data={data} />
      ) : report === "top-pages" ? (
        <Pages rows={data as Row[]} />
      ) : (
        <section className="card">
          <h2>{title(report.replaceAll("-", " "))}</h2>
          <Values value={data} />
        </section>
      )}
    </>
  );
}
