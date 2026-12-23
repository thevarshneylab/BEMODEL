import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
from playwright.sync_api import sync_playwright
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1400,"height":1000})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file://" + str(ROOT) + "/index.html", wait_until="load"); pg.wait_for_timeout(600)

    chk("min-score control present", pg.locator("#fScore").count()==1)
    base = pg.locator("#guides .guide").count()
    chk("guides present", base>0, "n=%d"%base)

    def scores():
        return [int(t) for t in pg.locator("#guides .guide .pill.score").all_inner_texts()]

    all_s = scores()
    chk("scores readable", len(all_s)==base and all(isinstance(x,int) for x in all_s))

    for thr in ["30","50","70"]:
        pg.select_option("#fScore", thr); pg.wait_for_timeout(300)
        got = scores()
        expect = [x for x in all_s if x >= int(thr)]
        chk("threshold %s keeps exactly the right guides"%thr, len(got)==len(expect),
            "kept=%d expected=%d"%(len(got),len(expect)))
        chk("threshold %s: none below it"%thr, all(x>=int(thr) for x in got),
            "min=%s"%(min(got) if got else "n/a"))
    pg.select_option("#fScore","all"); pg.wait_for_timeout(300)
    chk("Any restores full list", len(scores())==base)

    # combines with another filter rather than replacing it
    pg.select_option("#fScore","30"); pg.select_option("#fBys","0"); pg.wait_for_timeout(350)
    combo = pg.locator("#guides .guide").count()
    txts = pg.locator("#guides .guide").all_inner_texts()
    chk("combines with bystander filter", all("clean" in t for t in txts) and all(x>=30 for x in scores()),
        "n=%d"%combo)
    pg.select_option("#fBys","all"); pg.select_option("#fScore","all"); pg.wait_for_timeout(300)

    # count badge reflects the filter
    pg.select_option("#fScore","70"); pg.wait_for_timeout(300)
    badge = pg.locator("#cntGuides").inner_text()
    chk("count badge tracks the filter", badge.startswith(str(len(scores()))+"/"), badge)
    pg.select_option("#fScore","all"); pg.wait_for_timeout(250)

    # exports honour it too
    pg.select_option("#fScore","50"); pg.wait_for_timeout(300)
    n_shown = pg.locator("#guides .guide").count()
    rows = pg.evaluate("() => { const t=document.querySelectorAll('#tableBox tbody tr'); return t.length; }")
    chk("table view honours the filter", rows==n_shown, "table=%d cards=%d"%(rows,n_shown))
    pg.select_option("#fScore","all"); pg.wait_for_timeout(250)

    # attribution fix
    pg.locator("#t-help").click(); pg.wait_for_timeout(300)
    ht = pg.locator("#p-help").inner_text()
    chk("no 'both Umax papers' claim", "both Umax papers" not in ht)
    chk("hedged attribution present", "the Umax papers used CRISPOR or Cas-OFFinder" in ht, ht[:0])

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    b.close()
bad=[o for o in out if not o[1]]
for n,c,i in out:
    if not c: print("FAIL %s  %s"%(n,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
