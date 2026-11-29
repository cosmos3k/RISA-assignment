export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}

async function req<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    const headers: Record<string, string> = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    try { const code = localStorage.getItem("sponsoros.access"); if (code && path.startsWith("/api/")) headers["X-Access-Code"] = code; } catch { /* storage unavailable */ }
    res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError("Cannot reach the SponsorOS server. If you are running it locally, start it with ./start.sh, then press Retry.", 0);
  }
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    if (res.status === 401) window.dispatchEvent(new CustomEvent("sponsoros:access-required"));
    try {
      const j = await res.json();
      if (typeof j.detail === "string") msg = j.detail;
      else if (j.detail && typeof j.detail === "object" && !Array.isArray(j.detail) && j.detail.message) msg = j.detail.message;
      else if (Array.isArray(j.detail)) msg = j.detail.map((d: any) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
    } catch { /* keep default */ }
    throw new ApiError(msg, res.status);
  }
  return res.json();
}

export const api = {
  get: <T = any>(p: string) => req<T>("GET", p),
  post: <T = any>(p: string, b?: unknown) => req<T>("POST", p, b ?? {}),
  patch: <T = any>(p: string, b: unknown) => req<T>("PATCH", p, b),
  put: <T = any>(p: string, b: unknown) => req<T>("PUT", p, b),
  del: <T = any>(p: string) => req<T>("DELETE", p),
};

export const qs = (o: Record<string, any>) => {
  const p = new URLSearchParams();
  Object.entries(o).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") p.set(k, String(v)); });
  const s = p.toString();
  return s ? `?${s}` : "";
};
