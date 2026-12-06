export type Profile = { email: string };
let token = "";
let pending: Promise<string> | undefined;
export async function checked(r: Response) {
  if (r.ok) return r;
  const data = await r.json().catch(() => ({}));
  const detail = data.detail;
  throw new Error(
    typeof detail === "string"
      ? detail
      : Array.isArray(detail)
        ? detail.map((x) => x.msg).join(". ")
        : `Request failed (${r.status})`,
  );
}
function refresh() {
  pending ??= fetch("/api/v1/auth/refresh", { method: "POST" })
    .then(async (r) => {
      if (r.status === 401) return (token = "");
      await checked(r);
      return (token = (await r.json()).access_token);
    })
    .finally(() => {
      pending = undefined;
    });
  return pending;
}
export async function api(path: string, options: RequestInit = {}) {
  const send = (jwt: string) => {
    const headers = new Headers(options.headers);
    headers.set("Authorization", "Bearer " + jwt);
    return fetch("/api/v1" + path, { ...options, headers });
  };
  const used = token;
  let r = await send(used);
  if (r.status === 401) {
    const fresh = token !== used ? token : await refresh();
    if (fresh) r = await send(fresh);
    if (!fresh || r.status === 401)
      window.dispatchEvent(new Event("session-ended"));
  }
  return checked(r);
}
export const post = (data?: unknown): RequestInit => ({
  method: "POST",
  ...(data === undefined
    ? {}
    : {
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      }),
});
export async function authenticate(
  email: string,
  password: string,
  register: boolean,
): Promise<Profile> {
  if (register)
    await checked(
      await fetch("/api/v1/auth/register", post({ email, password })),
    );
  const r = await checked(
    await fetch("/api/v1/auth/login", post({ email, password })),
  );
  token = (await r.json()).access_token;
  return (await api("/auth/me")).json();
}
export async function restoreSession(): Promise<Profile | null> {
  if (!(await refresh())) return null;
  return (await api("/auth/me")).json();
}
export async function logout(all: boolean) {
  await api("/auth/" + (all ? "logout_from_all_devices" : "logout"), post());
  token = "";
  window.dispatchEvent(new Event("session-ended"));
}
