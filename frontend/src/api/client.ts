export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

let csrfToken: string | null = null;
let onUnauthorized: (() => void) | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

export function setUnauthorizedHandler(fn: () => void): void {
  onUnauthorized = fn;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (csrfToken && !["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers.set("X-CSRF-Token", csrfToken);
  }

  const res = await fetch(path, {
    ...options,
    method,
    headers,
    credentials: "same-origin",
  });

  if (res.status === 401 && path !== "/api/login" && path !== "/api/me" && onUnauthorized) {
    onUnauthorized();
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const payload = (await res.json()) as { detail?: string | { msg: string }[] };
      if (Array.isArray(payload.detail)) {
        msg = payload.detail.map((d) => d.msg.replace(/^Value error, /, "")).join(". ");
      } else if (payload.detail) {
        msg = payload.detail;
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(res.status, msg);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
