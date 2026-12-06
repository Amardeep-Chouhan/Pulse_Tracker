import { useEffect, useId, useState } from "react";
import { api } from "./session";
import { dateBounds } from "./format";

export type StepSchema = {
  type?: string;
  properties?: Record<string, StepSchema>;
  required?: string[];
  enum?: string[];
  default?: unknown;
};
type Props = {
  name: string;
  site: number;
  start: string;
  end: string;
  item?: StepSchema;
  maximum?: number;
};
export default function FunnelSteps({
  name,
  site,
  start,
  end,
  item,
  maximum = 3,
}: Props) {
  const [steps, setSteps] = useState<Record<string, string>[]>([{}, {}]);
  const [events, setEvents] = useState<string[]>([]);
  const [paths, setPaths] = useState<string[]>([]);
  const list = useId();
  useEffect(() => {
    const ctrl = new AbortController();
    const query = new URLSearchParams(dateBounds(start, end));
    const root = "/websites/" + site + "/analytics/";
    api(root + "events?" + query, { signal: ctrl.signal })
      .then((r) => r.json())
      .then((data) => {
        if (
          !ctrl.signal.aborted &&
          data &&
          typeof data === "object" &&
          !Array.isArray(data)
        )
          setEvents(
            Object.keys(data).filter((k) => typeof data[k] === "number"),
          );
      })
      .catch(() => {});
    api(root + "top-pages?" + query, { signal: ctrl.signal })
      .then((r) => r.json())
      .then((rows) => {
        if (!ctrl.signal.aborted && Array.isArray(rows))
          setPaths(rows.map((r) => r.page_path).filter(Boolean));
      })
      .catch(() => {});
    return () => ctrl.abort();
  }, [site, start, end]);
  const object = item?.type === "object" || !!item?.properties;
  const fields = object
    ? Object.entries(item?.properties ?? {})
    : [["event_name", {}] as [string, StepSchema]];
  const fieldLabel = (key: string) =>
    key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
  const payload = steps.map((step) =>
    object
      ? Object.fromEntries(Object.entries(step).filter(([, v]) => v !== ""))
      : (step.event_name ?? ""),
  );
  return (
    <fieldset>
      <legend>Steps in order</legend>
      <p>
        Choose what a visitor does first and what you hope they do next in the
        same session.
      </p>
      <datalist id={list + "events"}>
        {events.map((e) => (
          <option key={e} value={e} />
        ))}
      </datalist>
      <datalist id={list + "paths"}>
        {paths.map((p) => (
          <option key={p} value={p} />
        ))}
      </datalist>
      {steps.map((step, index) => (
        <fieldset key={index}>
          <legend>Step {index + 1}</legend>
          {fields.map(([key, definition]) => {
            const update = (value: string) =>
              setSteps((old) =>
                old.map((s, i) => (i === index ? { ...s, [key]: value } : s)),
              );
            const required = !object || item?.required?.includes(key);
            return (
              <label key={key}>
                {fieldLabel(key)}
                {definition.enum ? (
                  <select
                    required={required}
                    value={step[key] ?? ""}
                    onChange={(e) => update(e.target.value)}
                  >
                    <option value="">Choose…</option>
                    {definition.enum.map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                ) : (
                  <input
                    required={required}
                    list={list + (key.includes("path") ? "paths" : "events")}
                    value={step[key] ?? ""}
                    onChange={(e) => update(e.target.value)}
                    placeholder={
                      key.includes("path")
                        ? "/products"
                        : "Choose or enter a recorded value"
                    }
                  />
                )}
              </label>
            );
          })}
        </fieldset>
      ))}
      <input type="hidden" name={name} value={JSON.stringify(payload)} />
      {steps.length < Math.min(3, maximum) && (
        <button type="button" onClick={() => setSteps([...steps, {}])}>
          Add third step
        </button>
      )}
      {steps.length > 2 && (
        <button type="button" onClick={() => setSteps(steps.slice(0, -1))}>
          Remove last step
        </button>
      )}
    </fieldset>
  );
}
