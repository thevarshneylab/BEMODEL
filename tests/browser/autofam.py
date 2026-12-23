import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
from playwright.sync_api import sync_playwright
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
URL="file://" + str(ROOT) + "/index.html"
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1440,"height":1200})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(800)

    bases = pg.locator("#track .base").evaluate_all(
        "els => els.map(e => [+e.getAttribute('data-i'), e.textContent])")
    byletter = {}
    for i,ch in bases: byletter.setdefault(ch, []).append(i)
    chk("example has all four bases", all(k in byletter for k in "ACGT"), str(list(byletter)))

    def fam(): return pg.locator("#famSel").input_value()
    def banner(): return pg.locator("#targetLine").inner_text()

    # start in CBE (the example's default)
    chk("starts on cytosine", fam()=="CBE", fam())

    # clicking each base type must land on the right family and give real guides
    for letter, want in [("A","ABE"),("T","ABE"),("C","CBE"),("G","CBE")]:
        idx = byletter[letter][len(byletter[letter])//2]
        pg.locator('#track .base[data-i="%d"]' % idx).click(); pg.wait_for_timeout(700)
        chk("clicking %s selects %s" % (letter, want), fam()==want, "got %s" % fam())
        chk("clicking %s sets the position" % letter,
            pg.locator("#posIn").input_value()==str(idx+1), pg.locator("#posIn").input_value())
        bt = banner()
        chk("no wrong-family warning for %s" % letter,
            "pick an A" not in bt and "pick a C" not in bt, bt[:110])
        chk("%s yields guides" % letter, pg.locator("#guides .guide").count()>0,
            "n=%d"%pg.locator("#guides .guide").count())
        # the change direction must be right
        want_change = {"A":"A\u2192G","T":"T\u2192C","C":"C\u2192T","G":"G\u2192A"}[letter]
        chk("%s shows %s" % (letter, want_change), want_change in bt, bt[:110])

    # the jump-to-base field switches family too
    gi = byletter["G"][len(byletter["G"])//2]   # mid-sequence: room for a protospacer either side
    pg.select_option("#famSel","ABE"); pg.wait_for_timeout(400)
    pg.fill("#posIn", str(gi+1)); pg.wait_for_timeout(700)
    chk("typing a position switches family", fam()=="CBE", fam())
    chk("typed position gives guides", pg.locator("#guides .guide").count()>0)

    # hover previews in the base's own family even when it differs
    pg.select_option("#famSel","ABE"); pg.wait_for_timeout(500)
    ci = byletter["C"][len(byletter["C"])//2]
    pg.locator('#track .base[data-i="%d"]' % ci).hover(); pg.wait_for_timeout(600)
    cards = pg.locator("body > div").evaluate_all(
        "els => els.filter(e => e.style.position==='fixed' && e.style.display==='block').map(e=>e.innerText)")
    chk("hovering a C while in ABE still previews", len(cards)==1, "cards=%d"%len(cards))
    if cards:
        t=cards[0]
        chk("preview uses the C direction", "C\u2192T" in t, t[:60])
        chk("preview warns it will switch", "switches to" in t, t[:140])
        chk("preview is not a refusal", "Not editable" not in t, t[:90])
    # and the footprint is drawn for that family
    shaded = pg.locator("#track .base").evaluate_all(
        "els => els.filter(e => e.classList.contains('inwin')||e.classList.contains('inpeak')).length")
    chk("footprint drawn for the other family", shaded>0, "n=%d"%shaded)

    # hovering must still not commit
    chk("hover did not switch the family", fam()=="ABE", fam())
    pg.locator('#track .base[data-i="%d"]' % ci).click(); pg.wait_for_timeout(700)
    chk("clicking then does switch it", fam()=="CBE", fam())

    # N is not editable
    pg.fill("#seqIn","ATGNNNCCCAAAGGGTTTCCCAAAGGGTTTCCCAAAGGGTTTCCC"); pg.wait_for_timeout(700)
    ns = pg.locator("#track .base").evaluate_all(
        "els => els.filter(e => e.textContent==='N').map(e => +e.getAttribute('data-i'))")
    if ns:
        before = fam()
        pg.locator('#track .base[data-i="%d"]' % ns[0]).hover(); pg.wait_for_timeout(500)
        c2 = pg.locator("body > div").evaluate_all(
            "els => els.filter(e => e.style.position==='fixed' && e.style.display==='block').map(e=>e.innerText)")
        chk("N reported as not editable", c2 and "Not an editable base" in c2[0], (c2[0][:60] if c2 else "none"))
        pg.locator('#track .base[data-i="%d"]' % ns[0]).click(); pg.wait_for_timeout(500)
        chk("clicking N leaves the family alone", fam()==before, "%s vs %s"%(fam(),before))

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
