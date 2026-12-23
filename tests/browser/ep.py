import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
from playwright.sync_api import sync_playwright
import json
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
URL="file://" + str(ROOT) + "/index.html"
L100='ACGTTGACGT'*10
def hit(name,sbjct,pam,mis,pos=1000):
    return {"name":name,"position":pos,"position_end":pos+len(sbjct)-1,"strand":"+","mis":mis,
            "del":0,"ins":0,"query":"N"*len(sbjct),"sbjct":sbjct,
            "snippet":L100+sbjct+(pam+L100)[:100],"snippet_pos":pos-100}
BODY={"database":"z","error":"none","results":[hit("chr19","AAACCCCCCCAAAAAAAAAA","AGG",2,5000)]}

with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1400,"height":1050})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    calls=[]
    import re
    def handler(r):
        u = r.request.url
        if "gggenome" in u:
            calls.append(u)
            r.fulfill(status=200, content_type="application/json", body=json.dumps(BODY))
        elif "ensembl" in u:
            calls.append(u)
            r.fulfill(status=200, content_type="text/plain", body="G"*60+"A"+"C"*61)
        else:
            r.continue_()
    pg.route(re.compile(r"^https?://"), handler)
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(600)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(400)

    chk("endpoint control present", pg.locator("#epIn").count()==1 and pg.locator("#epSave").count()==1)

    # default: public hosts
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("blank endpoint calls the public host", calls and "gggenome.dbcls.jp" in calls[-1], str(calls[-1:]))

    # rejects non-https
    pg.locator("#epBox summary").click(); pg.wait_for_timeout(150)
    pg.fill("#epIn","http://insecure.example"); pg.locator("#epSave").click(); pg.wait_for_timeout(250)
    chk("non-https endpoint rejected", "https:// URL" in pg.locator("#epMsg").inner_text(),
        pg.locator("#epMsg").inner_text()[:80])

    # accepts https and rewrites the gggenome URL
    pg.fill("#epIn","https://proxy.example.dev/"); pg.locator("#epSave").click(); pg.wait_for_timeout(250)
    chk("endpoint accepted", "proxy.example.dev" in pg.locator("#epMsg").inner_text(),
        pg.locator("#epMsg").inner_text()[:90])
    n0=len(calls)
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("saving the endpoint clears the cache so it re-requests", len(calls)>n0, "calls=%d"%len(calls))
    u=calls[-1]
    chk("gggenome routed through the endpoint", u.startswith("https://proxy.example.dev/gggenome/"), u)
    chk("trailing slash not doubled", "//gggenome" not in u.replace("https://",""), u)
    chk("db and params preserved", "/danRer11/4/nogap/" in u and u.endswith(".json"), u)
    chk("results still render through the endpoint",
        "off-target site" in pg.locator('#guides [data-otbox]').first.inner_text(),
        pg.locator('#guides [data-otbox]').first.inner_text()[:90])

    # ensembl routed too
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(200)
    pg.fill("#chrIn","19"); pg.fill("#bpIn","1234567")
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1400)
    eu=[c for c in calls if "ensembl" in c][-1]
    chk("ensembl routed through the endpoint", eu.startswith("https://proxy.example.dev/ensembl/"), eu)
    chk("ensembl path preserved", "sequence/region/danio_rerio/19:" in eu, eu)
    chk("assembly param preserved", "coord_system_version=GRCz11" in eu, eu)
    chk("coordinate fetch succeeded via endpoint",
        "Fetched" in pg.locator("#coordMsg").inner_text(), pg.locator("#coordMsg").inner_text()[:90])

    # persistence
    pg.reload(wait_until="load"); pg.wait_for_timeout(700)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(400)
    chk("endpoint persists across a reload", pg.locator("#epIn").input_value()=="https://proxy.example.dev/",
        pg.locator("#epIn").input_value())
    pg.locator("#epBox summary").click(); pg.wait_for_timeout(150)
    n2=len(calls)
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("still routed through the endpoint after reload",
        len(calls)>n2 and calls[-1].startswith("https://proxy.example.dev/gggenome/"), str(calls[-1:]))

    # clear
    pg.locator("#epClear").click(); pg.wait_for_timeout(250)
    chk("clear empties the field", pg.locator("#epIn").input_value()=="")
    n1=len(calls)
    pg.locator('[data-mode="seq"]').click(); pg.wait_for_timeout(150)
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("after clearing, public host again", "gggenome.dbcls.jp" in calls[-1], calls[-1])

    # help content
    pg.locator("#t-help").click(); pg.wait_for_timeout(300)
    h=pg.locator("#p-help").inner_text()
    chk("proxy contract documented", "/gggenome/" in h and "/ensembl/" in h)
    chk("worker snippet present", "Access-Control-Allow-Origin" in h)
    chk("explains the platform restriction", "no capability that grants one" in h, h[:0])
    chk("stale 'no off-target search' claim gone", "No genome-wide off-target search" not in h)

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
