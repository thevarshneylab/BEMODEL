# BEmodel

A browser-based sgRNA designer for modelling variants with cytosine and adenine
base editors. Pick a base, pick the change you want to make, and BEmodel places
that base inside each editor's published editing window, reports the bystander
edits that come with it, translates the result, and ranks the guides.

Everything runs in the page. `index.html` is self-contained — no build step, no
server, no dependencies. Open it from disk and it works.

## What it does

**Four ways in.** Paste a sequence; fetch a genomic region by coordinate; or
load a batch of targets from a spreadsheet. The sequence track is on the main
page: hover a base to see the guides that would edit it, click to commit.

**Editor families switch themselves.** Select a C or G and BEmodel moves to
CBE; select an A or T and it moves to ABE. Every canonical base editor makes a
transition, never a transversion, so the family follows from the base.

**Scan the whole sequence.** One row per editable base: the change it makes,
the codon-level consequence, the best editor for it, the spacer and PAM, how
many bystanders come along, and how many guides exist. Filter it, sort it,
click through to the single-base view, export it.

**32 editor profiles.** 17 Umax-family editors characterised in zebrafish
embryos, 15 standard editors characterised in mammalian cell culture. Each
profile carries its provenance, and the score penalises an editor whose window
was measured in a different organism from the genome you selected — in both
directions. Add your own profiles with your own windows and PAMs.

**Nine assemblies**, human through *Xenopus*, with notes where an assembly has
been superseded. Zebrafish is offered as both GRCz11 and GRCz12tu.

**Codon consequences.** Set a reading frame and BEmodel applies the target edit
and its bystanders together before translating, so a guide that looks silent on
the target base but introduces a bystander missense is reported as such.

**Off-target.** A CRISPOR hand-off with the spacer, genome and PAM filled in.
Published artifacts cannot open a connection to a third-party host, so the
built-in GGGenome search needs a proxy; deploy `tools/endpoint-worker.js`, paste
its URL under *Data endpoint*, and both the search and the GRCz12tu coordinate
lookup start working. `tools/offtarget-scan.c` is the genome-scale scan the page
cannot do, with its measured throughput.

## Editing windows

Windows are given as protospacer positions counted from the PAM-distal end of a
20-nt spacer, with the PAM at positions 21–23. They are read from the primary
papers, not from secondary sources, and an editor whose window could not be
sourced to a primary paper is not in the table. Profiles whose window is an
approximation are flagged in the UI.

The two Umax families come from:

- Qin W. *et al.* ABE-ultramax for high-efficiency biallelic adenine base
  editing in zebrafish. *Nat Commun* **15**, 5613 (2024).
  [10.1038/s41467-024-49943-1](https://doi.org/10.1038/s41467-024-49943-1)
- Qin W. *et al.* *Nat Biomed Eng* (2026).
  [10.1038/s41551-025-01607-1](https://doi.org/10.1038/s41551-025-01607-1)

The standard editors come from Komor 2016, Gaudelli 2017, Koblan 2018, Gehrke
2018, Thuronyi 2019, Richter 2020, Walton 2020 and Nishimasu 2018; each profile
names its source in the Editors tab.

## Limits

BEmodel places a base in a window and tells you what the window implies. It
does not predict efficiency: a guide that scores well here can still edit
poorly. Windows are population averages from the paper's own assay in the
paper's own organism, cell type and delivery method; your context differs.
Bystander editing is reported as *possible*, not as *predicted* — the ratio
between target and bystander varies by sequence context and is not modelled.
Off-target assessment is not done in the page. Validate guides experimentally.

The Method & limits tab in the tool states all of this alongside the results,
which is where it belongs.

## Tests

```
node test.js                  # 156 assertions, dependency-free
python3 tests/browser/ui.py   # one browser suite (needs playwright + chromium)
```

`test.js` runs the four suites under `tests/`. Three of them read `index.html`
directly and exercise window placement, PAM matching with IUPAC codes, bystander
mapping, codon consequences, scoring, the genome table, CSV formatting and the
off-target filter; the fourth exercises the proxy's routing and refusals with
`fetch` stubbed, so it needs no network.

These read the page rather than restating it. Where a test needs a predicate
that lives inline in the page — the batch comment filter, for one — it extracts
that predicate's source from `index.html` and fails loudly if it can no longer
find it, because a copy kept in the test file would go on passing after the page
regressed, which is the one thing the assertion exists to catch.

The 13 suites under `tests/browser/` drive the real page in Chromium: input
modes, the scan table, the hover track, the editor auto-switch, coordinate
fetch, scoring, and the endpoint panel. CI runs both on every push.

## Licence

MIT. See `LICENSE`.

## Citing

Cite the papers the editor parameters come from, listed above and in the tool.
`CITATION.cff` has the machine-readable form.
