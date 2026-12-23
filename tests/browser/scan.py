import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHOTS = pathlib.Path(__file__).resolve().parent / 'screenshots'
SHOTS.mkdir(exist_ok=True)
from playwright.sync_api import sync_playwright
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
URL="file://" + str(ROOT) + "/index.html"
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1440,"height":1100})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(700)

    # --- tab exists and renders ---
    chk("Scan tab present", pg.locator("#t-scan").count()==1)
    pg.locator("#t-scan").click(); pg.wait_for_timeout(900)
    chk("scan panel visible", pg.locator("#p-scan").is_visible())
    chk("stats strip rendered", pg.locator("#scanresults .scanstats div").count()==4,
        "n=%d"%pg.locator("#scanresults .scanstats div").count())
    rows = pg.locator("#scanresults tbody tr").count()
    chk("scan produced rows", rows>0, "rows=%d"%rows)
    chk("row count badge set", pg.locator("#cntScan").inner_text().strip()!="")

    # both families on by default -> Family column present
    heads = [h.strip().lower() for h in pg.locator("#scanresults thead th").all_inner_texts()]
    chk("Family column shown with two families", "family" in heads, str(heads))
    chk("expected columns", heads[0]=="base" and "consequence" in heads and "best editor" in heads, str(heads))

    # --- stats must reconcile with the table ---
    def stat(label):
        d=pg.locator("#scanresults .scanstats div")
        for i in range(d.count()):
            if d.nth(i).locator("span").inner_text().strip().lower()==label.lower():
                return d.nth(i).locator("b").inner_text()
        return None
    editable = stat("Editable"); withg = stat("With a guide"); nog = stat("No guide")
    chk("editable stat present", editable is not None, str(editable))
    chk("with-guide equals row count when filter is Any", withg==str(rows), "%s vs %d"%(withg,rows))
    chk("no-guide = editable - with-guide",
        int(editable.split()[0]) - int(withg) == int(nog), "%s %s %s"%(editable,withg,nog))

    # --- every row's consequence class must match its text ---
    bad=0
    for i in range(min(rows,40)):
        tr=pg.locator("#scanresults tbody tr").nth(i)
        cls=tr.locator("td").nth(3).get_attribute("class") or ""
        txt=tr.locator("td").nth(3).inner_text()
        if "nonsense" in cls and "stop" not in txt.lower(): bad+=1
        if "silent" in cls and "silent" not in txt.lower(): bad+=1
    chk("consequence class matches its text", bad==0, "mismatches=%d"%bad)

    # --- consequence filter ---
    pg.select_option("#scanCons","nonsense"); pg.wait_for_timeout(700)
    n_non = pg.locator("#scanresults tbody tr").count()
    allstop = True
    for i in range(n_non):
        if "stop" not in pg.locator("#scanresults tbody tr").nth(i).locator("td").nth(3).inner_text().lower():
            allstop=False
    chk("premature-stop filter keeps only stops", allstop and n_non>0, "n=%d"%n_non)
    chk("filter narrows the set", n_non <= rows, "%d <= %d"%(n_non,rows))
    pg.select_option("#scanCons","silent"); pg.wait_for_timeout(700)
    n_sil = pg.locator("#scanresults tbody tr").count()
    chk("silent filter returns a different set", n_sil!=n_non, "%d vs %d"%(n_sil,n_non))
    pg.select_option("#scanCons","any"); pg.wait_for_timeout(700)

    # --- family toggles ---
    pg.uncheck("#scanABE"); pg.wait_for_timeout(800)
    heads2 = [h.strip().lower() for h in pg.locator("#scanresults thead th").all_inner_texts()]
    chk("Family column dropped with one family", "family" not in heads2, str(heads2))
    cbe_rows = pg.locator("#scanresults tbody tr").count()
    only_cbe = all(pg.locator("#scanresults tbody tr").nth(i).locator("td").nth(1).inner_text()[0] in "CG"
                   for i in range(min(cbe_rows,30)))
    chk("CBE-only scan lists only C/G bases", only_cbe, "rows=%d"%cbe_rows)
    pg.uncheck("#scanCBE"); pg.wait_for_timeout(500)
    chk("no families selected is explained", "tick at least one" in pg.locator("#scanresults").inner_text(),
        pg.locator("#scanresults").inner_text()[:80])
    pg.check("#scanABE"); pg.check("#scanCBE"); pg.wait_for_timeout(900)

    # --- click-through to the Guides view ---
    first = pg.locator("#scanresults tbody tr").first
    pos = first.locator("td").nth(0).inner_text().split()[0]
    fam = first.get_attribute("data-fam")
    first.click(); pg.wait_for_timeout(800)
    chk("click-through switches to Guides", pg.locator("#p-guides").is_visible())
    chk("click-through sets the position", pg.locator("#posIn").input_value()==pos,
        "%s vs %s"%(pg.locator("#posIn").input_value(), pos))
    chk("click-through sets the family", pg.locator("#famSel").input_value()==fam,
        "%s vs %s"%(pg.locator("#famSel").input_value(), fam))
    chk("guides rendered for that base", pg.locator("#guides .guide").count()>0)

    # --- hover preview on the sequence map ---
    pg.wait_for_timeout(200)
    target = pg.locator('#track .base[data-i="18"]')
    target.hover(); pg.wait_for_timeout(500)
    cards = pg.locator("body > div").evaluate_all(
        "els => els.filter(e => e.style.position==='fixed' && e.style.display==='block').map(e => e.innerText)")
    chk("hover shows a preview card", len(cards)==1, "cards=%d"%len(cards))
    if cards:
        t = cards[0]
        chk("preview names the position", t.startswith("19 "), t[:40])
        chk("preview shows the change arrow", "\u2192" in t, t[:40])
        chk("preview names an editor", "Umax" in t or "BE" in t, t[:120])
        chk("preview invites a click", "click to open" in t, t[:200])
    # a base the current family cannot edit
    pg.locator('#track .base[data-i="0"]').hover(); pg.wait_for_timeout(400)
    c2 = pg.locator("body > div").evaluate_all(
        "els => els.filter(e => e.style.position==='fixed' && e.style.display==='block').map(e => e.innerText)")
    # a base of the other family now previews in ITS family and says it will switch
    chk("other-family base previews rather than refusing",
        c2 and "Not editable" not in c2[0] and "switches to" in c2[0],
        (c2[0][:90] if c2 else "none"))
    # leaving the track hides it
    pg.locator("h1").hover(); pg.wait_for_timeout(400)
    c3 = pg.locator("body > div").evaluate_all(
        "els => els.filter(e => e.style.position==='fixed' && e.style.display==='block').length")
    chk("preview hides on leaving the track", c3==0, "visible=%s"%c3)
    # hover must not change the selection
    before = pg.locator("#posIn").input_value()
    pg.locator('#track .base[data-i="40"]').hover(); pg.wait_for_timeout(350)
    chk("hover does not commit a target", pg.locator("#posIn").input_value()==before,
        "%s vs %s"%(pg.locator("#posIn").input_value(), before))

    # --- export ---
    pg.locator("#t-scan").click(); pg.wait_for_timeout(900)
    tsv = pg.evaluate("() => { const r = scanTable ? scanTable() : null; return r ? [r.length, r[0].join('|')] : null; }") \
          if False else None
    chk("download button exists", pg.locator("#scanDl").count()==1)
    chk("copy button exists", pg.locator("#scanCopy").count()==1)

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    pg.screenshot(path=str(SHOTS) + "/shot-scan.png")
    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
