import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
from playwright.sync_api import sync_playwright
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1440,"height":1200})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file://" + str(ROOT) + "/index.html", wait_until="load"); pg.wait_for_timeout(800)

    labels = pg.locator("#genomeSel option").all_inner_texts()
    chk("zebrafish marked superseded", any("GRCz11 (superseded)" in l for l in labels), str(labels))
    chk("mouse marked superseded", any("GRCm38 (superseded)" in l for l in labels), str(labels))
    chk("human not marked", any(l.strip()=="Human · GRCh38" for l in labels), str(labels))

    chk("no note with no genome", pg.locator("#genomeNote").is_hidden())

    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(600)
    chk("note appears for zebrafish", pg.locator("#genomeNote").is_visible())
    t = pg.locator("#genomeNote").inner_text()
    chk("names the replacements", "GRCz12tu" in t and "GRCz13ab" in t, t[:120])
    chk("explains why it is pinned", "GGGenome" in t and "Ensembl" in t, t[:200])
    chk("says pasted sequence is unaffected", "pasted sequence" in t.lower(), t[-160:])
    chk("warns coordinates do not transfer", "will not line up" in t, t[:260])

    pg.select_option("#genomeSel","hg38"); pg.wait_for_timeout(600)
    chk("no note for a current assembly", pg.locator("#genomeNote").is_hidden())
    chk("assembly still shown for human", pg.locator("#asmShow").inner_text()=="GRCh38",
        pg.locator("#asmShow").inner_text())

    pg.select_option("#genomeSel","mm10"); pg.wait_for_timeout(600)
    chk("note appears for mouse", pg.locator("#genomeNote").is_visible())
    chk("mouse note names GRCm39", "GRCm39" in pg.locator("#genomeNote").inner_text(),
        pg.locator("#genomeNote").inner_text()[:120])

    # the superseded genome must still work
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(700)
    chk("off-target still enabled on GRCz11", not pg.locator('#guides [data-ot]').first.is_disabled())
    chk("crispor org still danRer11",
        "org=danRer11" in (pg.locator("#guides .guide").first.locator("a[href*='crispor']").get_attribute("href") or ""))

    pg.locator("#t-help").click(); pg.wait_for_timeout(400)
    h = pg.locator("#p-help").inner_text()
    chk("help explains the assembly situation", "Which assembly the genome features use" in h)
    chk("help names GRCz12tu", "GRCz12tu" in h)
    chk("help notes the quarter-of-the-time caveat", "quarter of the time" in h, h[:0])

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
