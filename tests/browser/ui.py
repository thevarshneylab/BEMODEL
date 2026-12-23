import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHOTS = pathlib.Path(__file__).resolve().parent / 'screenshots'
SHOTS.mkdir(exist_ok=True)
from playwright.sync_api import sync_playwright
import json, pathlib

URL = "file://" + str(ROOT) + "/index.html"
out = []
def chk(name, cond, info=""):
    out.append((name, bool(cond), info))

with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width":1280,"height":1000})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append("console."+m.type+": "+m.text) if m.type=="error" else None)
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(700)

    # boot state: example preloaded, C19 selected, guides rendered
    chk("no JS errors on load", not errors, "; ".join(errors[:3]))
    chk("guide cards rendered", pg.locator("#guides .guide").count() > 0,
        "n=%d" % pg.locator("#guides .guide").count())
    chk("guide count badge set", pg.locator("#cntGuides").inner_text().strip() != "")
    banner = pg.locator("#targetLine").inner_text()
    chk("banner names base 19", "19" in banner, banner[:90])
    chk("banner shows R7 stop", "R7*" in banner, banner[:120])

    # the top card must show a score and a breakdown that opens
    chk("top card has score pill", pg.locator("#guides .guide").first.locator(".pill.score").count() == 1)
    pg.locator("#guides .guide").first.locator("details.why summary").click()
    pg.wait_for_timeout(120)
    chk("score breakdown opens", pg.locator("#guides .guide").first.locator("details.why table").is_visible())

    # tabs
    for tab, panel in [("t-table","p-table"),("t-editors","p-editors"),
                       ("t-summary","p-summary"),("t-help","p-help"),("t-batch","p-batchres")]:
        pg.locator("#"+tab).click(); pg.wait_for_timeout(120)
        chk("tab %s shows its panel" % tab, pg.locator("#"+panel).is_visible())

    # sequence map: bases render and clicking one retargets
    pg.wait_for_timeout(200)
    nb = pg.locator("#track .base").count()
    chk("sequence track rendered", nb == 102, "bases=%d" % nb)
    chk("target base highlighted", pg.locator("#track .base.istarget").count() == 1)
    chk("overlay selector populated", pg.locator("#mapGuide option").count() > 0)
    # click base 40 (index 39)
    pg.locator('#track .base[data-i="39"]').click(); pg.wait_for_timeout(250)
    chk("jump-to-base field followed the click", pg.locator("#posIn").input_value() == "40",
        pg.locator("#posIn").input_value())

    # editors tab content
    pg.locator("#t-editors").click(); pg.wait_for_timeout(150)
    pg.select_option("#setSel", "umax"); pg.wait_for_timeout(300)
    rows_umax = pg.locator("#editorBox tbody tr").count()
    chk("umax editor table populated", rows_umax >= 17, "rows=%d" % rows_umax)
    # switch to umax+generic and confirm it grows
    pg.select_option("#setSel", "all"); pg.wait_for_timeout(300)
    rows_all = pg.locator("#editorBox tbody tr").count()
    chk("generic editors add profiles", rows_all > rows_umax, "%d -> %d" % (rows_umax, rows_all))
    chk("editor count badge", pg.locator("#cntEd").inner_text().strip() == str(rows_all),
        pg.locator("#cntEd").inner_text())

    # custom editor add
    pg.fill("#cName","test-ABE"); pg.fill("#cPam","NGN")
    pg.fill("#cW1","4"); pg.fill("#cW2","9"); pg.fill("#cP1","5"); pg.fill("#cP2","7")
    pg.locator("#cAdd").click(); pg.wait_for_timeout(300)
    chk("custom editor added", "test-ABE" in pg.locator("#editorBox").inner_text())
    # invalid custom editor rejected
    pg.fill("#cName","bad"); pg.fill("#cPam","XQ"); pg.fill("#cW1","4"); pg.fill("#cW2","9")
    pg.locator("#cAdd").click(); pg.wait_for_timeout(200)
    chk("bad PAM rejected", "IUPAC" in pg.locator("#cMsg").inner_text(), pg.locator("#cMsg").inner_text()[:80])
    pg.locator("#cClear").click(); pg.wait_for_timeout(200)

    # inline marker in sequence mode
    pg.select_option("#setSel","umax"); pg.wait_for_timeout(150)
    pg.fill("#seqIn","ATGGCATCCGAGTTCAAGCGAGGCTACACCAAGAGGCTGAACTG[C>T]TCAGATGTGCCTCAGTTTGACAAGCTACAGGCTACGTGGAACCCAGAGTACAGCTGA")
    pg.wait_for_timeout(400)
    chk("marker set the family to CBE", pg.locator("#famSel").input_value() == "CBE",
        pg.locator("#famSel").input_value())
    chk("marker set position 45", pg.locator("#posIn").input_value() == "45",
        pg.locator("#posIn").input_value())

    # filters
    pg.locator("#t-guides").click(); pg.wait_for_timeout(150)
    before = pg.locator("#guides .guide").count()
    pg.check("#fCondense"); pg.wait_for_timeout(250)
    cond = pg.locator("#guides .guide").count()
    chk("condense reduces or equals", cond <= before, "%d -> %d" % (before, cond))
    ids = pg.locator("#guides .guide .ename").all_inner_texts()
    chk("condense gives one row per editor", len(ids) == len(set(ids)))
    pg.uncheck("#fCondense"); pg.wait_for_timeout(200)
    pg.select_option("#fBys","0"); pg.wait_for_timeout(250)
    zero_ok = True
    for i in range(pg.locator("#guides .guide").count()):
        if "clean" not in pg.locator("#guides .guide").nth(i).inner_text(): zero_ok=False
    chk("bystander=none filter keeps only clean guides", zero_ok)
    pg.select_option("#fBys","all"); pg.wait_for_timeout(200)

    # batch mode
    pg.locator('[data-mode="batch"]').click(); pg.wait_for_timeout(150)
    pg.locator("#batchExample").click(); pg.wait_for_timeout(200)
    pg.locator("#runBatch").click(); pg.wait_for_timeout(800)
    chk("batch switched to results tab", pg.locator("#p-batchres").is_visible())
    brows = pg.locator("#batchBox tbody tr").count()
    chk("batch produced rows", brows >= 3, "rows=%d" % brows)
    chk("batch count badge", pg.locator("#cntBatch").inner_text().strip() == "3",
        pg.locator("#cntBatch").inner_text())
    bt = pg.locator("#batchBox").inner_text()
    chk("batch has no error text", "could not" not in bt.lower() and "not the" not in bt.lower(), bt[:160])
    pg.check("#bAllRows"); pg.wait_for_timeout(400)
    chk("show-all expands batch rows", pg.locator("#batchBox tbody tr").count() > brows,
        "%d -> %d" % (brows, pg.locator("#batchBox tbody tr").count()))

    # a deliberately wrong batch row must be reported, not silently dropped
    pg.locator('[data-mode="batch"]').click()
    pg.fill("#batchIn","bad_row\tATGGCATCC\tA>G\t3\t0\nno_marker\tATGGCATCCGAGTTCAAGCGAGG\t\t\t")
    pg.locator("#runBatch").click(); pg.wait_for_timeout(600)
    bt2 = pg.locator("#batchBox").inner_text()
    chk("wrong declared base reported", "not the A" in bt2 or "is G, not" in bt2 or "not the" in bt2, bt2[:200])
    chk("missing marker reported", "marker" in bt2.lower(), bt2[:200])

    # downloads disabled outside the artifact runtime (no window.claude here)
    chk("download button disabled without capability", pg.locator("#dlTsv").is_disabled())

    # summary
    pg.locator("#t-summary").click(); pg.wait_for_timeout(200)
    chk("summary has stat cards", pg.locator("#summaryBox .stat").count() > 0,
        "n=%d" % pg.locator("#summaryBox .stat").count())

    chk("no JS errors overall", not errors, "; ".join(errors[:4]))

    # screenshots, light and dark
    pg.locator('[data-mode="seq"]').click()
    pg.locator("#exampleBtn").click(); pg.wait_for_timeout(500)
    pg.screenshot(path=str(SHOTS) + "/shot-guides.png", full_page=False)
    pg.wait_for_timeout(200)
    pg.screenshot(path=str(SHOTS) + "/shot-map.png", full_page=False)
    pg.locator("#themeBtn").click(); pg.wait_for_timeout(400)
    pg.locator("#t-guides").click(); pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOTS) + "/shot-dark.png", full_page=False)
    pg.set_viewport_size({"width":390,"height":844}); pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOTS) + "/shot-mobile.png", full_page=False)
    b.close()

ok = sum(1 for _,c,_ in out if c); bad = [o for o in out if not o[1]]
for n,c,i in out:
    if not c: print("FAIL %s  %s" % (n, i))
print("\n%d passed, %d failed" % (ok, len(bad)))
