// Same-origin JSON client. Every request carries the X-Proebezeit header (same-origin proof for the
// server, security.py) and the HttpOnly launch cookie; nothing goes to any other host (CSP).
export class ApiError extends Error {
  constructor(code, message, status) {
    super(message || code);
    this.code = code;
    this.status = status;
  }
}

export async function api(path, { method = "GET", json, form } = {}) {
  const headers = { "X-Proebezeit": "1" };
  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form !== undefined) {
    body = form; // multipart; the browser sets the boundary
  }
  const res = await fetch(path, { method, headers, body, credentials: "same-origin", cache: "no-store",
    referrerPolicy: "no-referrer" });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.error || `HTTP_${res.status}`, data.message, res.status);
  return data;
}
