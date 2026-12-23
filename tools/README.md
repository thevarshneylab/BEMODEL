# tools

Three things that support the page but do not run inside it.

## `endpoint-worker.js` — the data endpoint

A published page cannot open a connection to a third-party host, and NCBI sends
no CORS headers to anyone. So the page's built-in GGGenome off-target search and
its GRCz12tu coordinate lookup both need a proxy. This Worker is it.

```
npm i -g wrangler
wrangler deploy tools/endpoint-worker.js --name bemodel-endpoint --compatibility-date 2026-01-01
```

Paste the deployed URL into *Data endpoint* at the top of the page. It forwards
four fixed prefixes and refuses everything else:

| Request to your endpoint | Forwarded to |
| --- | --- |
| `/gggenome/…` | `https://gggenome.dbcls.jp/` |
| `/ensembl/…` | `https://rest.ensembl.org/` |
| `/ncbi-datasets/…` | `https://api.ncbi.nlm.nih.gov/datasets/v2alpha/` |
| `/ncbi-eutils/…` | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/` |

The prefix map is fixed on purpose. A proxy that takes its destination from the
request is an open proxy, and the traffic through it is attributed to whoever
deployed it. Set `CONTACT` to a real address before you point it at NCBI, and
narrow `ALLOW_ORIGIN` from `*` to your page's origin once it works.

`tests/endpoint.mjs` covers the routing and, more to the point, the refusals:
unknown prefixes, path traversal, non-GET methods, and that a 404 upstream
arrives as a 404 rather than being rewritten into something that reads as an
error. `node test.js` runs it.

## `offtarget-scan.c` — genome-scale scanning

The scan the page cannot do. A 2-bit packed genome, a PAM-first filter, and
XOR-fold-popcount mismatch counting, batched so that every guide is compared at
each PAM site in a single pass over the genome.

```
gcc -O3 -march=native -o offtarget-scan tools/offtarget-scan.c
./offtarget-scan
```

Measured on zebrafish-like sequence (38.6% GC, GRCz11's 1,373,454,788 bp):
102.3 M PAM sites, 7.17 s for one guide, 9.90 s for twenty, 0.144 s marginal
per additional guide — a 14.5× saving from batching rather than scanning once
per guide. At 50% GC the same code sees 171.6 M PAM sites and takes 13.0 s.

These are single-core figures for the matching itself. They say the approach is
tractable; they are not a claim about a deployed service, which also has to
hold the packed genome (327 MB for GRCz11) and answer concurrently.

## `reachability-probe.py` — what a page can actually reach

Loads a page from a local origin and attempts a no-cors request, which
distinguishes the two failures that both surface in a browser as "Failed to
fetch": a host that answered without CORS headers, and a host the page could not
open a connection to at all. This is what established that the off-target search
needs the proxy above rather than a CORS fix.

```
pip install playwright && playwright install chromium
python3 tools/reachability-probe.py
```
