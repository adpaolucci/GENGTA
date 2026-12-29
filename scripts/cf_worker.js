// GENGTA Cloudflare Workers Static Assets router.
// With assets.html_handling = "none" and assets.run_worker_first = false,
// every concrete asset (including /downloads/gengta-offline.html) is served
// directly from static assets without .html-stripping 307 redirects.
// Only unmatched paths reach this Worker: "/" maps to "/index.html" (HTTP 200),
// and all other unknown paths return branded "/404.html" (HTTP 404).

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy":
    "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()",
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests",
};

function applySingleHeaders(baseHeaders, cacheControl) {
  const headers = new Headers(baseHeaders);
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) {
    headers.set(k, v);
  }
  headers.set("Cache-Control", cacheControl);
  return headers;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/") {
      const target = new URL("/index.html", url);
      const res = await env.ASSETS.fetch(new Request(target, request));
      const headers = applySingleHeaders(
        res.headers,
        "public, max-age=300, stale-while-revalidate=3600"
      );
      return new Response(res.body, {
        status: res.status,
        statusText: res.statusText,
        headers,
      });
    }

    const notFoundUrl = new URL("/404.html", url);
    const res404 = await env.ASSETS.fetch(new Request(notFoundUrl, request));
    const headers404 = applySingleHeaders(res404.headers, "public, max-age=60");
    return new Response(res404.body, {
      status: 404,
      statusText: "Not Found",
      headers: headers404,
    });
  },
};
