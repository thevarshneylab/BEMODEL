import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
from playwright.sync_api import sync_playwright
import json
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
URL="file://" + str(ROOT) + "/index.html"

def scenario(b, main_handler, probe_resolves, which):
    pg=b.new_page(viewport={"width":1400,"height":1050})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(600)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(400)
    seen={"n":0}
    def route(r):
        seen["n"]+=1
        # first call = the real request, second = the no-cors probe
        if seen["n"]==1: main_handler(r)
        else:
            if probe_resolves: r.fulfill(status=200, body="")
            else: r.abort()
    pg.route("**gggenome.dbcls.jp/**", route)
    pg.locator('#guides [data-ot]').nth(which).click()
    pg.wait_for_timeout(2500)
    t=pg.locator('#guides [data-otbox]').nth(which).inner_text()
    pg.close()
    return t, seen["n"], errs

with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])

    # CORS-style failure: request rejected, but host reachable
    t,n,e = scenario(b, lambda r: r.abort(), True, 1)
    chk("probe was fired after a network-style failure", n==2, "requests=%d"%n)
    chk("CORS diagnosis given", "without the header a browser needs" in t, t[:200])
    chk("CORS diagnosis names it as CORS", "CORS restriction" in t, t[:240])
    chk("CORS diagnosis offers the proxy remedy", "endpoint of your own" in t, t[:300])
    chk("CORS diagnosis says no genome needed", "no genome or index needed" in t, t[:340])
    chk("no JS errors (cors case)", not e, "; ".join(e[:2]))

    # Hard block: neither request nor probe gets out
    t,n,e = scenario(b, lambda r: r.abort(), False, 1)
    chk("blocked diagnosis given", "could not open a connection" in t, t[:200])
    chk("blocked diagnosis names third-party hosts", "third-party hosts" in t, t[:280])
    chk("no JS errors (blocked case)", not e, "; ".join(e[:2]))

    # HTTP error must NOT trigger the probe: the host plainly answered
    t,n,e = scenario(b, lambda r: r.fulfill(status=503, body="busy"), True, 2)
    chk("HTTP error skips the probe", n==1, "requests=%d"%n)
    chk("HTTP error still reported", "HTTP 503" in t, t[:140])
    chk("HTTP error gives no CORS verdict", "CORS restriction" not in t, t[:200])

    # API error field must also skip the probe
    t,n,e = scenario(b, lambda r: r.fulfill(status=200, content_type="application/json",
        body=json.dumps({"database":"x","error":"invalid query","results":[]})), True, 3)
    chk("API error skips the probe", n==1, "requests=%d"%n)
    chk("API error still reported", "invalid query" in t, t[:140])

    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
