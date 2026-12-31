// Used only by Cloudflare Pages. Pages are served from Cloudflare; anything under /api/
// is forwarded to the backend, so the browser sees ONE address. That keeps the login
// cookie working and means no CORS setup. Set BACKEND_URL in the Pages settings.
const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "same-origin",
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname.startsWith("/api/")) {
      if (!env.BACKEND_URL) return fail(500, "BACKEND_URL is not set in Cloudflare.");
      const target = new URL(url.pathname + url.search, env.BACKEND_URL);
      try {
        // Copies the method, headers, cookies and body.
        return await fetch(new Request(target, request), { redirect: "manual" });
      } catch {
        return fail(502, "Can't reach the server. Try again in a minute.");
      }
    }

    const page = await env.ASSETS.fetch(request);
    const response = new Response(page.body, page);
    for (const [name, value] of Object.entries(SECURITY_HEADERS)) response.headers.set(name, value);
    return response;
  },
};

function fail(status, message) {
  return Response.json({ error: { code: "gateway", message, fields: {} } }, { status });
}
