const POST_HEADERS: Record<string, string> = { "X-Requested-With": "dash" };

export function getApiBase(): string {
  if (typeof window === "undefined") {
    return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8050";
  }
  // When running Next.js dev server on :3000, send requests to Flask on :8050
  if (window.location.port === "3000") {
    return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8050";
  }
  // When served directly from Flask on :8050 or production reverse proxy
  return "";
}

export function query(params: Record<string, any> = {}): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (Array.isArray(v)) {
      if (v.length > 0) q.set(k, v.join(","));
    } else if (v !== "" && v !== null && v !== undefined) {
      q.set(k, String(v));
    }
  }
  const s = q.toString();
  return s ? "?" + s : "";
}

async function parse(
  res: Response,
): Promise<{ status: number; ok: boolean; body: any }> {
  if (res.status === 401) {
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("velar:unauthorized"));
    }
    return { status: 401, ok: false, body: { error: "login required" } };
  }
  let body: any = {};
  try {
    body = await res.json();
  } catch (_) {
    // empty body
  }
  return { status: res.status, ok: res.ok, body };
}

/** GET /api/<path>. Throws Error with the server's message on failure. */
export async function get<T = any>(
  path: string,
  params?: Record<string, any>,
): Promise<T> {
  const cleanPath = path.startsWith("/") ? path.slice(1) : path;
  const base = getApiBase();
  const url = `${base}${cleanPath.startsWith("api/") ? "/" : "/api/"}${cleanPath}${query(params)}`;

  const res = await fetch(url, {
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  const parsed = await parse(res);
  if (!parsed.ok) {
    throw new Error(
      (parsed.body && parsed.body.error) || `HTTP ${parsed.status}`,
    );
  }
  return parsed.body as T;
}

/** POST helpers return the response body or { error } on failure (never throws). */
export async function post<T = any>(path: string, body?: any): Promise<T> {
  try {
    const cleanPath = path.startsWith("/") ? path.slice(1) : path;
    const base = getApiBase();
    const url = `${base}${cleanPath.startsWith("api/") ? "/" : "/api/"}${cleanPath}`;

    const headers: Record<string, string> =
      body === undefined
        ? { ...POST_HEADERS }
        : { ...POST_HEADERS, "Content-Type": "application/json" };

    const res = await fetch(url, {
      method: "POST",
      credentials: "include",
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const parsed = await parse(res);
    return (parsed.body || {}) as T;
  } catch (_) {
    return { error: "Cannot reach the server" } as unknown as T;
  }
}
