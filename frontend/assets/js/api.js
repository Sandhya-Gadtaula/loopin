// The only file that talks to the backend.
// The access token lives in memory (never localStorage). The refresh token is an
// HttpOnly cookie that JavaScript cannot read.
const BASE = "/api/v1";
let accessToken = null;

export class ApiError extends Error {
  constructor(status, error) {
    super(error?.message || "Something went wrong. Try again.");
    this.status = status;
    this.code = error?.code;
    this.fields = error?.fields || {};
  }
}

async function send(path, { method = "GET", body } = {}) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let response;
  try {
    response = await fetch(BASE + path, { method, headers, body: body && JSON.stringify(body) });
  } catch {
    throw new ApiError(0, { code: "offline", message: "Can't reach LOOPIN. Check your connection and try again." });
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, data?.error);
  if (data?.access_token) accessToken = data.access_token;
  return data;
}

// The lock stops two tabs using the same one-time refresh token at once.
export function refreshSession() {
  const run = () => send("/auth/refresh", { method: "POST" });
  return navigator.locks ? navigator.locks.request("loopin-refresh", run) : run();
}

// Use for every signed-in request: renews an expired access token once, then retries.
export async function api(path, options) {
  try {
    return await send(path, options);
  } catch (error) {
    if (error.status !== 401 || error.code !== "not_authenticated") throw error;
    try {
      await refreshSession();
    } catch (refreshError) {
      if (refreshError.status === 401) location.replace("/login.html");
      throw refreshError;
    }
    return send(path, options);
  }
}

export const register = (body) => send("/auth/register", { method: "POST", body });
export const login = (body) => send("/auth/login", { method: "POST", body });
export const logout = () => send("/auth/logout", { method: "POST" });
export const currencies = () => send("/meta/currencies");
