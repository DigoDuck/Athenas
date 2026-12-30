// Thin wrapper over fetch for the JSON API. Errors carry a readable message.
// Writes send the CSRF token from the cookie that /api/auth/me/ sets (DECISIONS.md D-044).
const csrfToken = () => document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)?.[1] ?? "";

// Resolves once the same person is back in through the sign-in App shows over the screen (D-060).
const signedInAgain = () =>
  new Promise((resolve) => {
    window.addEventListener("athenas:signed-in", resolve, { once: true });
    window.dispatchEvent(new Event("athenas:session-ended"));
  });

async function request(method, url, body, again = false, keepalive = false) {
  const headers = method === "GET" ? {} : { "X-CSRFToken": csrfToken() };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(url, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    keepalive,
  });
  // A 403 did nothing on the server, so the same request goes again after the sign-in and nothing
  // written on the screen is lost. Asking /me first also renews a missing CSRF cookie.
  // The sign-in screens only need the cookie: with no session there, /me answers 403 by design.
  if (response.status === 403 && !again && url !== "/api/auth/me/") {
    const signedOut = (await fetch("/api/auth/me/")).status === 403;
    if (signedOut && !url.startsWith("/api/auth/")) await signedInAgain();
    return request(method, url, body, true, keepalive);
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(errorMessage(data, response.status));
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

function errorMessage(data, status) {
  if (!data) return `Erro ${status}.`;
  if (data.detail) return data.detail;
  if (data.errors) return data.errors.join(" ") || `Erro ${status}.`;
  return Object.values(data).flat().join(" ");
}

export const api = {
  get: (url) => request("GET", url),
  // `keepalive` lets a small write outlive the page (a reload, a closed tab).
  post: (url, body, keepalive) => request("POST", url, body ?? {}, false, keepalive),
  put: (url, body) => request("PUT", url, body),
  patch: (url, body) => request("PATCH", url, body),
  delete: (url) => request("DELETE", url),
};
