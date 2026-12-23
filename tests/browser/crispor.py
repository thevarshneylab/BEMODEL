import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHOTS = pathlib.Path(__file__).resolve().parent / 'screenshots'
SHOTS.mkdir(exist_ok=True)
from playwright.sync_api import sync_playwright
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1340,"height":1000})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file://" + str(ROOT) + "/index.html", wait_until="load"); pg.wait_for_timeout(600)

    # use the full editor set so relaxed-PAM editors appear
    pg.select_option("#setSel","all"); pg.wait_for_timeout(500)
    n = pg.locator("#guides .guide").count()
    chk("guides present with full set", n>0, "n=%d"%n)

    ngg_ok = relaxed_ok = True
    seen_ngg = seen_relaxed = 0
    for i in range(n):
        card = pg.locator("#guides .guide").nth(i)
        link = card.locator("a[href*='crispor']")
        href = link.get_attribute("href"); label = link.inner_text()
        pamtxt = card.locator(".pill").nth(2).inner_text()   # "TIER · SITE"
        if "set PAM to" in label:
            seen_relaxed += 1
            if "pam=" in href: relaxed_ok = False
        else:
            seen_ngg += 1
            if "pam=NGG" not in href: ngg_ok = False
    chk("NGG guides pre-fill pam=NGG", ngg_ok and seen_ngg>0, "n=%d"%seen_ngg)
    chk("relaxed-PAM guides send no pam param", relaxed_ok, "n=%d"%seen_relaxed)
    chk("no substituted NGN anywhere", "pam=NGN" not in pg.content())

    # editors tab: markers
    pg.locator("#t-editors").click(); pg.wait_for_timeout(400)
    et = pg.locator("#editorBox").inner_text()
    chk("approx marker shown", "approx" in et)
    chk("spill marker shown", "+9-14" in et, et[:0])
    chk("ABE8.20 removed", "ABE8.20" not in et)
    chk("ABE7.10 window now 4-7", "4–7" in et or "4-7" in et)
    chk("A3A-BE3 window now 2-13", "2–13" in et or "2-13" in et)
    chk("provenance banner present", "Where these numbers come from" in et)

    # find a relaxed-PAM guide and confirm its title explains the risk
    pg.locator("#t-guides").click(); pg.wait_for_timeout(300)
    tl = None
    for i in range(pg.locator("#guides .guide").count()):
        a = pg.locator("#guides .guide").nth(i).locator("a[href*='crispor']")
        if "set PAM to" in a.inner_text(): tl = a.get_attribute("title"); break
    chk("relaxed link warns about under-reporting", tl and "under-reported" in tl, str(tl)[:110])

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    pg.locator("#t-editors").click(); pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOTS) + "/shot-editors.png")
    b.close()
bad=[o for o in out if not o[1]]
for n,c,i in out:
    if not c: print("FAIL %s  %s"%(n,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
