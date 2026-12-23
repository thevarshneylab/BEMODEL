import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHOTS = pathlib.Path(__file__).resolve().parent / 'screenshots'
SHOTS.mkdir(exist_ok=True)
from playwright.sync_api import sync_playwright
URL="file://" + str(ROOT) + "/index.html"
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1280,"height":950})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(500)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(400)

    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(150)
    chk("coordinate pane visible", pg.locator("#paneCoord").is_visible())

    # validation: empty input
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(200)
    chk("empty input validated", "1-based position" in pg.locator("#coordMsg").inner_text(),
        pg.locator("#coordMsg").inner_text()[:90])

    # SUCCESS PATH: stub Ensembl so the whole flow can be exercised
    pg.route("**rest.ensembl.org/**", lambda route: route.fulfill(
        status=200, content_type="text/plain",
        # 121 nt, 'A' exactly at the centre (index 60)
        body="G"*60 + "A" + "CGTACGTACGTAGGTTCAGGACCCAGGTACCCAGGTTACCCAGGAACCCAGGTTACCCAGG"))
    pg.fill("#chrIn","19"); pg.fill("#bpIn","1234567")
    pg.select_option("#dirSel","A>G")
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1200)
    msg = pg.locator("#coordMsg").inner_text()
    chk("fetch reported success", "Fetched" in msg and "GRCz11" in msg, msg[:140])
    chk("family switched to ABE", pg.locator("#famSel").input_value()=="ABE", pg.locator("#famSel").input_value())
    chk("centre base selected", pg.locator("#posIn").input_value()=="61", pg.locator("#posIn").input_value())
    chk("sequence loaded into box", len(pg.locator("#seqIn").input_value())==122,
        str(len(pg.locator("#seqIn").input_value())))
    chk("switched to guides tab", pg.locator("#p-guides").is_visible())
    chk("guides produced from fetched region", pg.locator("#guides .guide").count()>0,
        "n=%d"%pg.locator("#guides .guide").count())

    # REFERENCE MISMATCH PATH: declare C>T where the reference has A
    pg.locator('[data-mode="coord"]').click()
    pg.select_option("#dirSel","C>T")
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1200)
    m2 = pg.locator("#coordMsg").inner_text()
    chk("reference mismatch warned", "not the C" in m2 and "reference base" in m2.lower(), m2[:170])

    # FAILURE PATH: network error
    pg.unroute("**rest.ensembl.org/**")
    pg.route("**rest.ensembl.org/**", lambda route: route.abort())
    pg.select_option("#dirSel","A>G")
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1500)
    m3 = pg.locator("#coordMsg").inner_text()
    chk("failure explained", "Could not reach Ensembl" in m3, m3[:120])
    chk("failure offers the paste fallback", "Sequence mode" in m3, m3[:220])
    chk("fetch button re-enabled after failure", not pg.locator("#fetchBtn").is_disabled())

    # HTTP error path
    pg.unroute("**rest.ensembl.org/**")
    pg.route("**rest.ensembl.org/**", lambda route: route.fulfill(status=400, body="bad region"))
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1200)
    m4 = pg.locator("#coordMsg").inner_text()
    chk("HTTP error surfaced", "HTTP 400" in m4, m4[:120])

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    pg.screenshot(path=str(SHOTS) + "/shot-coord.png")
    b.close()
bad=[o for o in out if not o[1]]
for n,c,i in out:
    if not c: print("FAIL %s  %s"%(n,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
