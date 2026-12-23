/* Routing tests for tools/endpoint-worker.js. No network: fetch is stubbed,
   so each case asserts on the URL the Worker *would* have requested. The
   point of these is the refusals — a prefix map that can be escaped is an
   open proxy attributed to whoever deployed it. */
import worker from "../tools/endpoint-worker.js";

let pass = 0, fail = 0, asked = null;
const t = (n, g, w) => {
  if (JSON.stringify(g) === JSON.stringify(w)) pass++;
  else { fail++; console.log("FAIL " + n + "\n  got  " + JSON.stringify(g) + "\n  want " + JSON.stringify(w)); }
};

globalThis.fetch = async (href) => {
  asked = href;
  return new Response("ok", { status: 200, headers: { "Content-Type": "text/plain" } });
};

const call = async (path, init) => {
  asked = null;
  const res = await worker.fetch(new Request("https://ep.example.workers.dev" + path, init));
  return { status: res.status, asked, res };
};

/* the four documented prefixes forward verbatim */
let r = await call("/gggenome/danRer11/2/nogap/GCTGATGAAGCTGATGCTGA.json");
t("gggenome status", r.status, 200);
t("gggenome target", r.asked, "https://gggenome.dbcls.jp/danRer11/2/nogap/GCTGATGAAGCTGATGCTGA.json");

r = await call("/ensembl/sequence/region/danio_rerio/chr1:100..200?content-type=text/plain;coord_system_version=GRCz11");
t("ensembl target", r.asked,
  "https://rest.ensembl.org/sequence/region/danio_rerio/chr1:100..200?content-type=text/plain;coord_system_version=GRCz11");

r = await call("/ncbi-datasets/genome/accession/GCF_049306965.2/sequence_reports");
t("ncbi-datasets target", r.asked,
  "https://api.ncbi.nlm.nih.gov/datasets/v2alpha/genome/accession/GCF_049306965.2/sequence_reports");

r = await call("/ncbi-eutils/efetch.fcgi?db=nuccore&id=NC_133176.1&rettype=fasta&retmode=text");
t("ncbi-eutils target", r.asked,
  "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=NC_133176.1&rettype=fasta&retmode=text");

/* refusals */
r = await call("/evil/https://attacker.example/x");
t("unknown prefix refused", r.status, 404);
t("unknown prefix fetched nothing", r.asked, null);

r = await call("/");
t("bare root refused", r.status, 404);

for (const esc of [
  "/gggenome/../../etc/passwd",
  "/gggenome/..%2f..%2fetc%2fpasswd",
  "/gggenome//attacker.example/x",
  "/ensembl/../../../",
]) {
  const e = await call(esc);
  const escaped = !!(e.asked && !(
    e.asked.startsWith("https://gggenome.dbcls.jp/") ||
    e.asked.startsWith("https://rest.ensembl.org/")));
  t("no escape: " + esc, escaped, false);
  /* Three safe outcomes, and nothing else: 404 because the URL parser
     normalised "../" away and left an unknown prefix, 400 because the
     Worker caught an escape itself, or 200 on a path that stayed under
     its own upstream. A 3xx or a 200 to another host would be the bug. */
  t("no escape, sane status: " + esc, [200, 400, 404].includes(e.status), true);
}

r = await call("/gggenome/x.json", { method: "POST" });
t("POST refused", r.status, 405);
t("POST fetched nothing", r.asked, null);

r = await call("/gggenome/x.json", { method: "OPTIONS" });
t("preflight answered", r.status, 204);
t("preflight allows GET", r.res.headers.get("Access-Control-Allow-Methods"), "GET, OPTIONS");

/* a CORS header must be present on every answer, refusals included */
for (const p of ["/gggenome/x.json", "/evil/x", "/"]) {
  const c = await call(p);
  t("cors on " + p, !!c.res.headers.get("Access-Control-Allow-Origin"), true);
}

/* upstream status is passed through, not rewritten */
globalThis.fetch = async () => new Response("nope", { status: 404 });
r = await call("/gggenome/missing.json");
t("upstream 404 preserved", r.status, 404);

globalThis.fetch = async () => { throw new Error("ECONNREFUSED"); };
r = await call("/gggenome/x.json");
t("unreachable upstream is 502", r.status, 502);

console.log("\n" + pass + " passed, " + fail + " failed");
process.exit(fail ? 1 : 0);
