import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
from playwright.sync_api import sync_playwright
import json, re
out=[]
def chk(n,c,i=""): out.append((n,bool(c),i))
URL="file://" + str(ROOT) + "/index.html"

REPORT={"reports":[
 {"chr_name":"1","refseq_accession":"NC_133176.1","role":"assembled-molecule"},
 {"chr_name":"2","refseq_accession":"NC_133177.1","role":"assembled-molecule"},
 {"chr_name":"19","refseq_accession":"NC_133194.1","role":"assembled-molecule"},
 {"chr_name":"Un","refseq_accession":"NW_999.1","role":"unplaced-scaffold"}]}
FASTA=">NC_133177.1 Danio rerio chromosome 2\n" + "G"*60 + "A" + "C"*60 + "\n"

with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1440,"height":1200})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    calls=[]
    def handler(r):
        u=r.request.url
        if "ncbi-datasets" in u:
            calls.append(u); r.fulfill(status=200, content_type="application/json", body=json.dumps(REPORT))
        elif "ncbi-eutils" in u:
            calls.append(u); r.fulfill(status=200, content_type="text/plain", body=FASTA)
        elif "ensembl" in u or "gggenome" in u:
            calls.append(u); r.fulfill(status=200, content_type="text/plain", body="A"*121)
        else: r.continue_()
    pg.route(re.compile(r"^https?://"), handler)
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(800)

    labels = pg.locator("#genomeSel option").all_inner_texts()
    chk("GRCz12tu offered", any("GRCz12tu (current)" in l for l in labels), str(labels))

    pg.select_option("#genomeSel","GRCz12tu"); pg.wait_for_timeout(700)
    chk("note explains the assembly", "ZFIN" in pg.locator("#genomeNote").inner_text(),
        pg.locator("#genomeNote").inner_text()[:100])

    # off-target must be off, with the right reason
    chk("off-target disabled on GRCz12tu", pg.locator('#guides [data-ot]').first.is_disabled())
    t = pg.locator('#guides [data-ot]').first.get_attribute("title") or ""
    chk("reason names GGGenome", "GGGenome has no database" in t, t[:110])
    chk("reason names the assembly", "GRCz12tu" in t, t[:110])
    chk("bar says not available", "not available" in pg.locator("#otGenome").inner_text(),
        pg.locator("#otGenome").inner_text())

    # without an endpoint, coordinate mode must refuse with instructions
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(250)
    pg.fill("#chrIn","2"); pg.fill("#bpIn","31310958")
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(800)
    m = pg.locator("#coordMsg").inner_text()
    chk("refuses without an endpoint", "needs the data endpoint" in m, m[:110])
    chk("names both NCBI paths", "/ncbi-datasets/" in m and "/ncbi-eutils/" in m, m[:220])
    chk("no NCBI call was made", len([c for c in calls if "ncbi" in c])==0, str(calls))

    # with an endpoint set, it resolves the accession then fetches
    pg.locator("#epBox summary").click(); pg.wait_for_timeout(200)
    pg.fill("#epIn","https://proxy.example.dev"); pg.locator("#epSave").click(); pg.wait_for_timeout(300)
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(250)
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1800)
    ds=[c for c in calls if "ncbi-datasets" in c]; eu=[c for c in calls if "ncbi-eutils" in c]
    chk("sequence report requested", len(ds)==1, str(ds))
    chk("report path carries the assembly accession", ds and "GCF_049306965.2" in ds[0], str(ds[:1]))
    chk("region requested", len(eu)==1, str(eu))
    chk("region used the resolved accession", eu and "id=NC_133177.1" in eu[0], str(eu[:1]))
    chk("region carries the coordinates", eu and "seq_start=31310898" in eu[0] and "seq_stop=31311018" in eu[0], str(eu[:1]))
    m2 = pg.locator("#coordMsg").inner_text()
    chk("fetch reported success", "Fetched" in m2 and "GRCz12tu" in m2, m2[:140])
    chk("sequence loaded", len(pg.locator("#seqIn").input_value())==121,
        str(len(pg.locator("#seqIn").input_value())))
    chk("centre base selected", pg.locator("#posIn").input_value()=="61", pg.locator("#posIn").input_value())

    # the accession map is cached: a second fetch must not re-request the report
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(200)
    pg.fill("#bpIn","31310960"); pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1500)
    chk("accession map cached", len([c for c in calls if "ncbi-datasets" in c])==1,
        "n=%d"%len([c for c in calls if "ncbi-datasets" in c]))

    # an unknown chromosome must be named, not silently wrong
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(200)
    pg.fill("#chrIn","42"); pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1500)
    m3 = pg.locator("#coordMsg").inner_text()
    chk("unknown chromosome refused", "no chromosome" in m3.lower(), m3[:130])
    chk("lists the known chromosomes", "1, 19, 2" in m3 or "19" in m3, m3[:200])
    chk("unplaced scaffolds excluded", "Un" not in m3.split("Known:")[-1] if "Known:" in m3 else True, m3[-90:])

    # GRCz11 must still go to Ensembl
    pg.locator('[data-mode="seq"]').click(); pg.wait_for_timeout(200)
    pg.select_option("#genomeSel","danRer11"); pg.wait_for_timeout(600)
    n0=len([c for c in calls if "ensembl" in c])
    pg.locator('[data-mode="coord"]').click(); pg.wait_for_timeout(250)
    pg.fill("#chrIn","19"); pg.fill("#bpIn","1234567")
    pg.locator("#fetchBtn").click(); pg.wait_for_timeout(1500)
    chk("GRCz11 still uses Ensembl", len([c for c in calls if "ensembl" in c])>n0)
    chk("off-target re-enabled on GRCz11",
        not pg.locator('#guides [data-ot]').first.is_disabled())

    # proxy contract documented
    pg.locator("#t-help").click(); pg.wait_for_timeout(400)
    h = pg.locator("#p-help").inner_text()
    chk("contract lists ncbi-datasets", "/ncbi-datasets/" in h)
    chk("contract lists ncbi-eutils", "/ncbi-eutils/" in h)
    chk("worker snippet routes NCBI", "api.ncbi.nlm.nih.gov" in h and "eutils.ncbi.nlm.nih.gov" in h)
    chk("explains why accessions are not hardcoded", "wrong chromosome" in h, h[:0])

    chk("no JS errors", not errs, "; ".join(errs[:3]))
    b.close()
bad=[o for o in out if not o[1]]
for n_,c,i in out:
    if not c: print("FAIL %s  %s"%(n_,i))
print("\n%d passed, %d failed"%(len(out)-len(bad), len(bad)))
