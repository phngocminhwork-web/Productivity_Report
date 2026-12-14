const UPSTREAM = "https://guam-integrated-sas-legs.trycloudflare.com";
const KEY_RE = /^(?:machines\.json|bao_cao_ca\.csv|[A-Za-z0-9_]+\.json\.gz)$/;
const CONTENT_TYPES = {
  "machines.json": "application/json",
  "bao_cao_ca.csv": "text/csv; charset=utf-8",
};

function contentType(key) {
  return CONTENT_TYPES[key] || (key.endsWith(".json.gz") ? "application/gzip" : "application/octet-stream");
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/snapshot/")) {
      const key = decodeURIComponent(url.pathname.slice("/snapshot/".length));
      if (!KEY_RE.test(key)) {
        return new Response("Bad key", { status: 400 });
      }
      if (!env.FACTORY_API_KEY || request.headers.get("X-API-Key") !== env.FACTORY_API_KEY) {
        return new Response("Unauthorized", { status: 401 });
      }
      if (request.method === "PUT") {
        await env.SNAPSHOT_KV.put(key, await request.arrayBuffer(), {
          metadata: { contentType: request.headers.get("content-type") || contentType(key) },
        });
        return Response.json({ ok: true, key });
      }
      if (request.method === "GET") {
        const item = await env.SNAPSHOT_KV.getWithMetadata(key, { type: "arrayBuffer" });
        if (!item || !item.value) {
          return new Response("Not found", { status: 404 });
        }
        return new Response(item.value, { headers: { "Content-Type": item.metadata?.contentType || contentType(key) } });
      }
      return new Response("Method not allowed", { status: 405 });
    }
    const target = new URL(UPSTREAM);
    url.protocol = target.protocol;
    url.host = target.host;
    const init = {
      method: request.method,
      headers: request.headers,
      redirect: "follow",
    };
    if (!["GET", "HEAD"].includes(request.method)) {
      init.body = request.body;
    }
    return fetch(url, init);
  },
};
