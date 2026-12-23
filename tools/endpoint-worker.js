/*
 * BEmodel data endpoint — Cloudflare Worker.
 *
 * A published page cannot open a connection to a third-party host, and
 * NCBI sends no CORS headers in any case. This Worker is the proxy the
 * page's "Data endpoint" field points at. Deploy it, paste its URL into
 * that field, and the off-target search and the GRCz12tu coordinate
 * lookup start working.
 *
 *   npm i -g wrangler
 *   wrangler deploy tools/endpoint-worker.js --name bemodel-endpoint --compatibility-date 2026-01-01
 *
 * The page sends a path prefix and nothing else; the rest of the path and
 * the query string are forwarded verbatim. The four prefixes below are the
 * whole contract, and they are a fixed map, not a parameter: a request for
 * any other prefix is refused rather than forwarded. Without that, the
 * Worker would be an open proxy that anyone could point anywhere and that
 * would be attributed to you.
 */

const UPSTREAM = {
  "gggenome":      "https://gggenome.dbcls.jp/",
  "ensembl":       "https://rest.ensembl.org/",
  "ncbi-datasets": "https://api.ncbi.nlm.nih.gov/datasets/v2alpha/",
  "ncbi-eutils":   "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/",
};

/* Set this to your page's origin to stop other sites using your quota.
   "*" is fine while testing. A published artifact's origin is shown in the
   browser's address bar when you open it. */
const ALLOW_ORIGIN = "*";

/* NCBI asks that automated requests identify themselves. Put a real address
   here: if a job misbehaves they mail you rather than blocking the range. */
const CONTACT = "";

function cors(extra) {
  return Object.assign({
    "Access-Control-Allow-Origin": ALLOW_ORIGIN,
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Accept",
    "Access-Control-Max-Age": "86400",
  }, extra || {});
}

function refuse(status, message) {
  return new Response(JSON.stringify({ error: message }) + "\n", {
    status,
    headers: cors({ "Content-Type": "application/json" }),
  });
}

export default {
  async fetch(request) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors() });
    }
    if (request.method !== "GET") {
      return refuse(405, "Only GET is forwarded.");
    }

    const url = new URL(request.url);
    const slash = url.pathname.indexOf("/", 1);
    const prefix = url.pathname.slice(1, slash < 0 ? undefined : slash);
    const rest = slash < 0 ? "" : url.pathname.slice(slash + 1);

    const base = Object.prototype.hasOwnProperty.call(UPSTREAM, prefix)
      ? UPSTREAM[prefix]
      : null;
    if (!base) {
      return refuse(404, "Unknown prefix. Serves: " + Object.keys(UPSTREAM).join(", "));
    }

    /* Build the target from the fixed base, so no path can escape it. */
    const target = new URL(rest, base);
    if (!target.href.startsWith(base)) {
      return refuse(400, "Path escapes its upstream.");
    }
    target.search = url.search;
    if (CONTACT && prefix.startsWith("ncbi-") && !target.searchParams.has("email")) {
      target.searchParams.set("email", CONTACT);
    }

    const headers = { "Accept": request.headers.get("Accept") || "*/*" };
    if (CONTACT) headers["User-Agent"] = "BEmodel/0.1 (" + CONTACT + ")";

    let upstream;
    try {
      upstream = await fetch(target.href, { headers, redirect: "follow" });
    } catch (err) {
      return refuse(502, "Upstream unreachable: " + (err && err.message || err));
    }

    /* Pass the upstream's status through unchanged. The page distinguishes a
       real 404 from a transport failure, and rewriting the status here would
       make an empty result look like an error, or the reverse. */
    const out = new Headers(cors({
      "Content-Type": upstream.headers.get("Content-Type") || "application/octet-stream",
      "Cache-Control": "public, max-age=3600",
    }));
    return new Response(upstream.body, { status: upstream.status, headers: out });
  },
};
