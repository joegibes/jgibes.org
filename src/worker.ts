interface AssetFetcher {
  fetch(request: Request | URL | string): Promise<Response>;
}

export interface Env {
  ASSETS: AssetFetcher;
}

const SECURITY_HEADERS: ReadonlyArray<readonly [string, string]> = [
  ["X-Content-Type-Options", "nosniff"],
  ["Referrer-Policy", "strict-origin-when-cross-origin"],
  ["Permissions-Policy", "camera=(), microphone=(), geolocation=()"],
  ["Strict-Transport-Security", "max-age=31536000; includeSubDomains"],
];

function withSecurityHeaders(response: Response): Response {
  const headers = new Headers(response.headers);
  for (const [name, value] of SECURITY_HEADERS) {
    headers.set(name, value);
  }

  const isNullBodyStatus =
    response.status === 204 ||
    response.status === 205 ||
    response.status === 304;

  return new Response(isNullBodyStatus ? null : response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (url.hostname.toLowerCase() === "www.jgibes.org") {
      url.protocol = "https:";
      url.hostname = "jgibes.org";

      const redirectResponse = new Response(null, {
        status: 301,
        headers: {
          Location: url.toString(),
        },
      });

      return withSecurityHeaders(redirectResponse);
    }

    const assetResponse = await env.ASSETS.fetch(request);
    return withSecurityHeaders(assetResponse);
  },
};
