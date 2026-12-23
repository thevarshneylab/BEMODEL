import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
SHOTS = pathlib.Path(__file__).resolve().parent / 'screenshots'
SHOTS.mkdir(exist_ok=True)
from playwright.sync_api import sync_playwright
import json, re
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
URL="file://" + str(ROOT) + "/index.html"
L100='ACGTTGACGT'*10
def hit(name,sb,pam,mis,pos=1000):
    return {"name":name,"position":pos,"position_end":pos+len(sb)-1,"strand":"+","mis":mis,"del":0,"ins":0,
            "query":"N"*len(sb),"sbjct":sb,"snippet":L100+sb+(pam+L100)[:100],"snippet_pos":pos-100}
BODY={"database":"x","error":"none","results":[hit("chr1","AAACCCCCCCAAAAAAAAAA","AGG",2,5000)]}

with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1440,"height":1100})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    calls=[]
    def handler(r):
        u=r.request.url
        if "gggenome" in u:
            calls.append(u); r.fulfill(status=200,content_type="application/json",body=json.dumps(BODY))
        elif "ensembl" in u:
            calls.append(u); r.fulfill(status=200,content_type="text/plain",body="G"*60+"A"+"C"*61)
        else: r.continue_()
    pg.route(re.compile(r"^https?://"), handler)
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(700)

    # --- no zebrafish in the tool's own identity ---
    head = pg.locator("header.top").inner_text()
    chk("title is organism-neutral", "Zebrafish" not in head and "Umax" not in head, head[:90])
    chk("header names the tool", "BEmodel" in head, head[:60])
    chk("header mentions base editing", "base editing" in head.lower(), head[:90])
    chk("subtitle says any organism", "any organism" in head, head[:160])
    chk("subtitle says modelling variants", "Model variants" in head, head[:160])

    # --- genome selector ---
    chk("genome selector present", pg.locator("#genomeSel").count()==1)
    labels = pg.locator("#genomeSel option").all_inner_texts()
    chk("nine genomes offered", len(labels)==9, "n=%d"%len(labels))
    chk("current zebrafish build offered", any("GRCz12tu" in l for l in labels), str(labels))
    chk("defaults to sequence-only", pg.locator("#genomeSel").input_value()=="none",
        pg.locator("#genomeSel").input_value())
    chk("human offered", any("Human" in l for l in labels), str(labels))
    chk("zebrafish still offered", any("Zebrafish" in l for l in labels), str(labels))

    # --- with no genome, both remote features are disabled with a reason ---
    chk("off-target buttons disabled without a genome", pg.locator('#guides [data-ot]').first.is_disabled())
    chk("check-all disabled without a genome", pg.locator("#otAll").is_disabled())
    chk("bar says to choose a genome", "choose a genome" in pg.locator("#otGenome").inner_text().lower(),
        pg.locator("#otGenome").inner_text())
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(200)
    chk("coordinate fetch disabled without a genome", pg.locator("#fetchBtn").is_disabled())

    # --- choose human: Ensembl species and GGGenome db must both follow ---
    pg.locator('[data-mode="seq"]').click(); pg.wait_for_timeout(150)
    pg.select_option("#genomeSel","hg38"); pg.wait_for_timeout(500)
    chk("off-target enabled once a genome is chosen", not pg.locator('#guides [data-ot]').first.is_disabled())
    chk("bar names the genome", "GRCh38" in pg.locator("#otGenome").inner_text(),
        pg.locator("#otGenome").inner_text())
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("GGGenome db is hg38", calls and "/hg38/" in calls[-1], str(calls[-1:]))
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(200)
    chk("assembly shown in coordinate mode", pg.locator("#asmShow").inner_text()=="GRCh38",
        pg.locator("#asmShow").inner_text())
    pg.fill("#chrIn","7"); pg.fill("#bpIn","1000000"); pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1400)
    eu=[c for c in calls if "ensembl" in c][-1]
    chk("Ensembl species is homo_sapiens", "homo_sapiens" in eu, eu)
    chk("Ensembl assembly is GRCh38", "coord_system_version=GRCh38" in eu, eu)

    # --- switch to zebrafish: everything follows ---
    pg.locator('[data-mode="seq"]').click(); pg.wait_for_timeout(150)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(500)
    n0=len(calls)
    pg.locator('#guides [data-ot]').first.click(); pg.wait_for_timeout(900)
    chk("changing genome invalidates the cache", len(calls)>n0, "calls=%d"%len(calls))
    chk("GGGenome db is danRer11", "/danRer11/" in calls[-1], calls[-1])

    # --- CRISPOR org tracks the genome ---
    href = pg.locator("#guides .guide").first.locator("a[href*='crispor']").get_attribute("href")
    chk("CRISPOR org is danRer11", "org=danRer11" in href, href)
    pg.select_option("#genomeSel","hg38"); pg.wait_for_timeout(500)
    href2 = pg.locator("#guides .guide").first.locator("a[href*='crispor']").get_attribute("href")
    chk("CRISPOR org follows to hg38", "org=hg38" in href2, href2)
    pg.select_option("#genomeSel","none"); pg.wait_for_timeout(500)
    href3 = pg.locator("#guides .guide").first.locator("a[href*='crispor']").get_attribute("href")
    chk("CRISPOR org omitted with no genome", "org=" not in href3, href3)

    # --- provenance tags ---
    pg.select_option("#setSel","all"); pg.wait_for_timeout(500)
    pg.locator("#t-editors").click(); pg.wait_for_timeout(400)
    et=pg.locator("#editorBox").inner_text()
    chk("zebrafish provenance tag shown", "zebrafish" in et, et[:0])
    chk("mammalian provenance tag shown", "mammalian cells" in et, et[:0])
    chk("the word 'generic' is gone as a tag", "generic" not in et.lower(), et[:0])

    # --- the provenance penalty must run in BOTH directions ---
    pg.locator("#t-guides").click(); pg.wait_for_timeout(200)
    def _idx(edid):
        names = pg.locator("#guides .guide .ename").evaluate_all(
            "els => els.map(e => (e.childNodes[0] ? e.childNodes[0].textContent : '').trim())")
        return names.index(edid) if edid in names else -1
    def score_of(edid):
        i=_idx(edid)
        if i<0: return None
        return int(pg.locator("#guides .guide").nth(i).locator(".pill.score").inner_text())
    def reasons(edid):
        i=_idx(edid)
        if i<0: return ""
        # the breakdown sits in a collapsed <details>, so read textContent not inner_text
        return pg.locator("#guides .guide").nth(i).locator("details.why").evaluate("e => e.textContent")
    # reset to a known CBE target (the coordinate fetch above left the page in ABE mode)
    pg.locator('[data-mode="seq"]').click(); pg.wait_for_timeout(150)
    pg.locator("#exampleBtn").click(); pg.wait_for_timeout(600)
    pg.select_option("#setSel","all"); pg.wait_for_timeout(500)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(600)
    z_umax, z_gen = score_of("TCBE-Umax"), score_of("BE4max")
    r_gen_z = reasons("BE4max")
    pg.select_option("#genomeSel","hg38"); pg.wait_for_timeout(600)
    h_umax, h_gen = score_of("TCBE-Umax"), score_of("BE4max")
    r_umax_h = reasons("TCBE-Umax")
    chk("scores available for both editors", None not in (z_umax,z_gen,h_umax,h_gen),
        str((z_umax,z_gen,h_umax,h_gen)))
    if None not in (z_umax,z_gen,h_umax,h_gen):
        chk("generic editor penalised in zebrafish", z_gen == h_gen - 3, "zf=%s human=%s"%(z_gen,h_gen))
        chk("Umax editor penalised in human", h_umax == z_umax - 3, "zf=%s human=%s"%(z_umax,h_umax))
    chk("penalty explained for generic under zebrafish", "mammalian cells, not this organism" in r_gen_z, r_gen_z[:0])
    chk("penalty explained for Umax under human", "zebrafish, not this organism" in r_umax_h, r_umax_h[:0])
    pg.select_option("#genomeSel","none"); pg.wait_for_timeout(600)
    chk("no penalty either way without a genome",
        score_of("TCBE-Umax")==z_umax and score_of("BE4max")==h_gen,
        "%s %s"%(score_of("TCBE-Umax"), score_of("BE4max")))

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    pg.screenshot(path=str(SHOTS) + "/shot-general.png")
    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
