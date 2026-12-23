import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHOTS = pathlib.Path(__file__).resolve().parent / 'screenshots'
SHOTS.mkdir(exist_ok=True)
from playwright.sync_api import sync_playwright
import json
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))

L100='ACGTTGACGT'*10
def hit(name,sbjct,pam,mis,strand='+',pos=1000):
    tail=(pam+L100)[:100]
    return {"name":name,"position":pos,"position_end":pos+len(sbjct)-1,"strand":strand,
            "mis":mis,"del":0,"ins":0,"query":"N"*len(sbjct),"sbjct":sbjct,
            "snippet":L100+sbjct+tail,"snippet_pos":pos-100,"snippet_end":pos+len(sbjct)-1+100}

CS   = "AAACCCCCCCAAAAAAAAAA"   # Cs at 4-10, inside any CBE window
NOCS = "AAAAAAAAAAAAAAAAAAAA"
PERF = "GGGGCCCCCCGGGGGGGGGG"
BODY = {"database":"Zebrafish genome, GRCz11/danRer11 (May, 2017)","error":"none","results":[
    hit("chr19",CS,"AGG",2,pos=5000),
    hit("chr5",NOCS,"TGG",3,pos=6000),
    hit("chr7",CS,"AAA",2,pos=7000),
    hit("chr1_KZ1v1_alt",CS,"CGG",1,pos=8000),
    hit("chr3",PERF,"GGG",0,pos=9000),
]}

with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1400,"height":1050})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    calls=[]
    pg.goto("file://" + str(ROOT) + "/index.html", wait_until="load"); pg.wait_for_timeout(600)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(400)

    chk("off-target bar present", pg.locator("#otK").count()==1 and pg.locator("#otPrimary").count()==1)
    chk("check-all button present", pg.locator("#otAll").count()==1)
    chk("per-card check button present", pg.locator('#guides [data-ot]').count()>0,
        "n=%d"%pg.locator('#guides [data-ot]').count())

    def route(r):
        calls.append(r.request.url)
        r.fulfill(status=200, content_type="application/json", body=json.dumps(BODY))
    pg.route("**gggenome.dbcls.jp/**", route)

    # click the first card's button
    pg.locator('#guides [data-ot]').first.click()
    pg.wait_for_timeout(900)
    chk("a request was made", len(calls)==1, str(calls[:1]))
    if calls:
        u=calls[0]
        chk("URL has the danRer11 db", "/danRer11/" in u, u)
        chk("URL has the mismatch count", "/4/" in u, u)
        chk("URL requests nogap", "/nogap/" in u, u)
        chk("URL requests json", u.endswith(".json"), u)
        chk("URL carries a 20-nt spacer", len(u.split("/")[-1].replace(".json",""))==20, u)

    box = pg.locator('#guides [data-otbox]').first
    txt = box.inner_text()
    chk("summary rendered", "off-target site" in txt, txt[:140])
    chk("perfect match excluded as on-target", "perfect match" in txt, txt[:200])
    chk("alt scaffold reported as excluded", "alternate scaffolds excluded" in txt, txt[:260])
    chk("unusable PAM reported", "lacking a usable PAM" in txt, txt[:300])
    rows = box.locator("tbody tr").count()
    chk("two off-target rows (alt and bad PAM dropped)", rows==2, "rows=%d"%rows)
    chk("editable count highlighted in a row", box.locator("tbody tr mark").count()>0,
        "marks=%d"%box.locator("tbody tr mark").count())
    chk("banner warns when something is editable", "warn" in (box.locator(".banner").first.get_attribute("class") or ""))

    # toggling primary-only must change the result, and must re-request (cache key includes it)
    pg.uncheck("#otPrimary"); pg.wait_for_timeout(200)
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("toggling primary-only re-requests", len(calls)==2, "calls=%d"%len(calls))
    rows2 = pg.locator('#guides [data-otbox]').first.locator("tbody tr").count()
    chk("alt scaffold now included", rows2==3, "rows=%d"%rows2)
    pg.check("#otPrimary"); pg.wait_for_timeout(200)

    # cached: same settings should not re-request
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(700)
    chk("repeat with same settings served from cache", len(calls)==2, "calls=%d"%len(calls))

    # mismatch setting flows into the URL
    pg.select_option("#otK","5"); pg.wait_for_timeout(200)
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("mismatch setting reaches the URL", "/5/" in calls[-1], calls[-1])
    pg.select_option("#otK","4"); pg.wait_for_timeout(200)

    # --- error paths, each on a fresh load so route state cannot carry over ---
    def fresh(handler, which):
        pg2 = b.new_page(viewport={"width":1400,"height":1050})
        pg2.goto("file://" + str(ROOT) + "/index.html", wait_until="load")
        pg2.wait_for_timeout(600)
        pg2.select_option("#genomeSel","danRer11")
        pg2.wait_for_timeout(400)
        pg2.route("**gggenome.dbcls.jp/**", handler)
        pg2.locator('#guides [data-ot]').nth(which).click()
        pg2.wait_for_timeout(1500)
        t = pg2.locator('#guides [data-otbox]').nth(which).inner_text()
        pg2.close()
        return t

    t2 = fresh(lambda r: r.abort(), 1)
    chk("network failure explained", "Off-target search unavailable" in t2, t2[:110])
    chk("failure names the host", "gggenome.dbcls.jp" in t2, t2[:200])
    chk("failure mentions the backend fallback", "your own endpoint" in t2, t2[:260])

    t3 = fresh(lambda r: r.fulfill(status=503, body="busy"), 2)
    chk("HTTP error surfaced", "HTTP 503" in t3, t3[:110])

    t4 = fresh(lambda r: r.fulfill(status=200, content_type="application/json",
        body=json.dumps({"database":"x","error":"invalid query","results":[]})), 3)
    chk("API error field surfaced", "invalid query" in t4, t4[:110])

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    pg.unroute("**gggenome.dbcls.jp/**")
    pg.route("**gggenome.dbcls.jp/**", route)
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    pg.screenshot(path=str(SHOTS) + "/shot-offtarget.png")
    b.close()
bad=[o for o in out if not o[1]]
for n,c,i in out:
    if not c: print("FAIL %s  %s"%(n,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
