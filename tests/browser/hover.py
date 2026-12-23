import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
from playwright.sync_api import sync_playwright
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
URL="file://" + str(ROOT) + "/index.html"
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1440,"height":1100})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(700)
    pg.wait_for_timeout(200)

    def shaded():
        return pg.locator("#track .base").evaluate_all(
            "els => els.filter(e => e.classList.contains('inwin') || e.classList.contains('inpeak'))"
            "        .map(e => +e.getAttribute('data-i'))")
    def marked():
        return pg.locator("#track .base.hovertarget").evaluate_all(
            "els => els.map(e => +e.getAttribute('data-i'))")

    committed = shaded()
    chk("a committed guide is shaded at rest", len(committed)>0, "n=%d"%len(committed))

    # pick a base the CURRENT family can actually edit (default family is CBE)
    cands = pg.locator("#track .base").evaluate_all(
        "els => els.filter(e => 'CG'.includes(e.textContent) && +e.getAttribute('data-i') !== 18)"
        "        .map(e => +e.getAttribute('data-i'))")
    chk("found an editable base to hover", len(cands)>0, "n=%d"%len(cands))
    EDIT = cands[len(cands)//2]

    # hover a different editable base -> footprint moves
    pg.locator('#track .base[data-i="%d"]' % EDIT).hover(); pg.wait_for_timeout(450)
    hov = shaded()
    chk("hovering marks the hovered base", marked()==[EDIT], str(marked()))
    chk("footprint moves on hover", hov!=committed, "same=%s"%(hov==committed))
    chk("hovered footprint is a contiguous window",
        len(hov)>0 and (max(hov)-min(hov)+1)==len(hov), str(hov))
    chk("hovered base lies inside its own footprint", EDIT in hov, "base=%d footprint=%s"%(EDIT,hov))

    # the committed selection must not change
    chk("hover does not move the target",
        pg.locator("#track .base.istarget").evaluate_all("els=>els.map(e=>+e.getAttribute('data-i'))")==[18],
        str(pg.locator("#track .base.istarget").evaluate_all("els=>els.map(e=>+e.getAttribute('data-i'))")))
    chk("jump-to-base unchanged by hover", pg.locator("#posIn").input_value()=="19",
        pg.locator("#posIn").input_value())

    # moving away restores the committed shading
    pg.locator("h1").hover(); pg.wait_for_timeout(450)
    chk("footprint restored on mouse-out", shaded()==committed, "%s vs %s"%(shaded()[:6],committed[:6]))
    chk("hover marker cleared", marked()==[], str(marked()))

    # a base with no guide, and a non-editable base, must not leave stale shading
    pg.locator('#track .base[data-i="0"]').hover(); pg.wait_for_timeout(400)
    chk("non-editable base clears the footprint", shaded()==[], str(shaded()[:6]))
    pg.locator("h1").hover(); pg.wait_for_timeout(400)
    chk("restored again after a non-editable base", shaded()==committed)

    # clicking still commits
    pg.locator('#track .base[data-i="%d"]' % EDIT).click(); pg.wait_for_timeout(600)
    chk("click commits the target", pg.locator("#posIn").input_value()==str(EDIT+1),
        pg.locator("#posIn").input_value())
    newcommit = shaded()
    pg.locator('#track .base[data-i="18"]').hover(); pg.wait_for_timeout(450)
    pg.locator("h1").hover(); pg.wait_for_timeout(450)
    chk("new commitment survives a later hover", shaded()==newcommit)

    # the card still appears alongside the footprint
    pg.locator('#track .base[data-i="%d"]' % EDIT).hover(); pg.wait_for_timeout(450)
    cards = pg.locator("body > div").evaluate_all(
        "els => els.filter(e => e.style.position==='fixed' && e.style.display==='block').map(e=>e.innerText)")
    chk("card shown with the footprint", len(cards)==1 and cards[0].startswith(str(EDIT+1)+" "),
        (cards[0][:40] if cards else "none"))

    # sweeping many bases must stay responsive and leave no residue
    import time
    t0=time.time()
    for i in range(20, 60, 2):
        pg.locator('#track .base[data-i="%d"]'%i).hover()
    sweep=time.time()-t0
    chk("sweeping 20 bases stays quick", sweep < 12, "%.1fs"%sweep)
    pg.locator("h1").hover(); pg.wait_for_timeout(500)
    chk("no residue after a sweep", shaded()==newcommit and marked()==[],
        "shaded=%d marked=%s"%(len(shaded()), marked()))

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
