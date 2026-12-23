const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'index.html'),'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];

// slice the pure logic: editor library -> end of scoring
const a = script.indexOf('var UMAX = [');
const b = script.indexOf('/* ===================== state');
if (a < 0 || b < 0) throw new Error('markers not found');
const pure = script.slice(a, b);

const sandbox = { window:{}, localStorage:null, document:null, console };
const fn = new Function('var S = {genome:"none"};' + pure + `
  return { UMAX, GENERIC, GENOMES, CODONS, clean, rc, pamOK, parseMarker, famForDir,
           findGuides, applyEdits, codonEffect, describeChange, score, pamTier, homopolymer,
           setGenome: g => { S.genome = g; }, provTag };
`);
const L = fn.call(sandbox);

let pass=0, fail=0;
function t(name, got, want){
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if(ok){pass++;} else {fail++; console.log('FAIL '+name+'\n  got  '+JSON.stringify(got)+'\n  want '+JSON.stringify(want));}
}
function ta(name, cond, info){
  if(cond){pass++;} else {fail++; console.log('FAIL '+name+(info?'  '+info:''));}
}

// ---- basics ----
t('clean strips FASTA', L.clean('>hdr\nacgt 123\nNNGG'), 'ACGTNNGG');
t('rc', L.rc('ATGC'), 'GCAT');
ta('pamOK NGG vs AGG', L.pamOK('AGG','NGG'));
ta('pamOK NGG vs AGA false', !L.pamOK('AGA','NGG'));
ta('pamOK NGN vs TGC', L.pamOK('TGC','NGN'));
ta('pamOK NRN vs AAT', L.pamOK('AAT','NRN'));
ta('pamOK NRN vs ACT false', !L.pamOK('ACT','NRN'));
t('homopolymer TTTT', L.homopolymer('AATTTTGG'), 'TTTT');
t('homopolymer none', L.homopolymer('AATTTGG'), null);

// ---- marker parsing ----
const mk = L.parseMarker('ATG[C>T]GGA');
t('marker seq', mk.seq, 'ATGCGGA');
t('marker index', mk.index, 3);
t('marker fam', mk.fam, 'CBE');
t('marker dir', mk.dir, 'C>T');
ta('marker base at index', mk.seq.charAt(mk.index)==='C');
const mk2 = L.parseMarker('ATG[T>C]GGA');
t('marker T>C fam', mk2.fam, 'ABE');
t('famForDir G>A', L.famForDir('G>A'), 'CBE');
t('famForDir A>G', L.famForDir('A>G'), 'ABE');

// ---- codon / translation sanity ----
t('CGA is Arg', L.CODONS['CGA'], 'R');
t('TGA is stop', L.CODONS['TGA'], '*');

// ---- the documented example: C19 -> T makes CGA(Arg7) a TGA stop ----
const EX = "ATGGCATCCGAGTTCAAGCGAGGCTACACCAAGAGGCTGAACTGCTCAGATGTGCCTCAGTTTGACAAGCTACAGGCTACGTGGAACCCAGAGTACAGCTGA";
t('example base 19 is C', EX.charAt(18), 'C');
const eff = L.codonEffect(EX, 0, 'CBE', '+', [18]);
t('example codon number', eff[0].codon, 7);
t('example from->to', eff[0].from + '>' + eff[0].to, 'R>*');
t('example codons', eff[0].fromCodon + '>' + eff[0].toCodon, 'CGA>TGA');
t('example description', L.describeChange(eff[0]), 'R7* (premature stop)');

// ---- findGuides: window placement must be exact ----
const eds = L.UMAX.concat(L.GENERIC);
const gs = L.findGuides(EX, 18, 'CBE', eds);
ta('example yields guides', gs.length>0, 'n='+gs.length);
let bad=0;
for(const g of gs){
  // the target must really sit at g.pos within the protospacer
  if(g.proto.charAt(g.pos-1) !== 'C') bad++;
  // pos must lie inside the editor's declared window
  if(g.pos < g.ed.win[0] || g.pos > g.ed.win[1]) bad++;
  // the PAM must match the editor's pattern
  if(!L.pamOK(g.pam, g.ed.pam)) bad++;
  // spacer always 20 nt
  if(g.proto.length !== 20) bad++;
  // bystanders must be C's inside the window, excluding the target position
  for(const w of g.bys){
    if(g.proto.charAt(w-1) !== 'C') bad++;
    if(w === g.pos) bad++;
    if(w < g.ed.win[0] || w > g.ed.win[1]) bad++;
  }
  // inPeak flag consistent
  const ip = g.pos >= g.ed.peak[0] && g.pos <= g.ed.peak[1];
  if(ip !== g.inPeak) bad++;
}
ta('all CBE guide invariants hold', bad===0, 'violations='+bad);

// ---- plus-strand coordinate mapping must round-trip ----
let mapbad=0;
for(const g of gs){
  if(g.strand === '+'){
    if(EX.charAt(g.targetPlus) !== 'C') mapbad++;
    for(const bp of g.bysPlus) if(EX.charAt(bp) !== 'C') mapbad++;
  } else {
    if(EX.charAt(g.targetPlus) !== 'G') mapbad++;
    for(const bp of g.bysPlus) if(EX.charAt(bp) !== 'G') mapbad++;
  }
}
ta('bystander plus-strand mapping correct', mapbad===0, 'violations='+mapbad);

// ---- antisense: pick a G, expect antisense guides and G->A on plus ----
let gIdx = -1;
for(let i=30;i<70;i++) if(EX.charAt(i)==='G'){ gIdx=i; break; }
const gsMinus = L.findGuides(EX, gIdx, 'CBE', eds);
ta('antisense guides found for a G', gsMinus.length>0, 'G at '+(gIdx+1)+' n='+gsMinus.length);
ta('antisense strand flagged', gsMinus.every(g=>g.strand==='-'));
let rcbad=0;
for(const g of gsMinus){
  if(g.proto.charAt(g.pos-1)!=='C') rcbad++;      // protospacer-strand base is C
  if(EX.charAt(g.targetPlus)!=='G') rcbad++;      // plus-strand base is G
}
ta('antisense invariants hold', rcbad===0, 'violations='+rcbad);

// applyEdits on antisense must write A on the plus strand
const edited = L.applyEdits(EX, 'CBE', '-', [gIdx]);
t('antisense edit writes A on plus strand', edited.charAt(gIdx), 'A');
const editedPlus = L.applyEdits(EX, 'CBE', '+', [18]);
t('sense CBE edit writes T', editedPlus.charAt(18), 'T');
const editedABE = L.applyEdits(EX, 'ABE', '+', [3]);
ta('sense ABE writes G where A', EX.charAt(3)!=='A' || editedABE.charAt(3)==='G');

// ---- ABE on an A ----
let aIdx=-1; for(let i=30;i<70;i++) if(EX.charAt(i)==='A'){aIdx=i;break;}
const gsA = L.findGuides(EX, aIdx, 'ABE', eds);
ta('ABE guides found', gsA.length>0, 'A at '+(aIdx+1)+' n='+gsA.length);
ta('ABE targets are A in protospacer', gsA.every(g=>g.proto.charAt(g.pos-1)==='A'));

// ---- wrong family returns nothing ----
t('ABE on a C returns none', L.findGuides(EX, 18, 'ABE', eds).length, 0);

// ---- published window values ----
const find = id => eds.find(e=>e.id===id);
t('BE4max window 4-8', find('BE4max').win, [4,8]);
t('ABEmax window 4-7 (Richter/Rees-Liu)', find('ABEmax').win, [4,7]);
t('ABE7.10 window 4-7 (Richter/Rees-Liu)', find('ABE7.10').win, [4,7]);
t('ABE8e window 4-8 (Richter 2020)', find('ABE8e').win, [4,8]);
t('ABE8e-SpRY window 4-8', find('ABE8e-SpRY').win, [4,8]);
t('ABE8e-NG window 4-8', find('ABE8e-NG').win, [4,8]);
t('A3A-BE3 window 2-13', find('A3A-BE3').win, [2,13]);
ta('ABE8.20 dropped (no primary source for its window)', find('ABE8.20')===undefined);
t('BE3 window 4-8', find('BE3').win, [4,8]);
t('SpG PAM is NGN', find('BE4max-SpG').pam, 'NGN');
t('Cas9-NG PAM is NGN', find('ABE8e-NG').pam, 'NGN');
t('ABE-Umax window 3-9', find('ABE-Umax').win, [3,9]);
t('TCBE-Umax window 4-10', find('TCBE-Umax').win, [4,10]);
t('TCBE-Umax-rest2 window 4-7', find('TCBE-Umax-rest2').win, [4,7]);

// peak must sit inside window for every profile
let pk=0;
for(const e of eds) if(e.peak[0] < e.win[0] || e.peak[1] > e.win[1] || e.peak[0] > e.peak[1]) { pk++; console.log('  bad peak:', e.id, e.win, e.peak); }
ta('every peak range sits inside its window', pk===0, 'offenders='+pk);

// ---- PAM tiering: generic SpRY = NRN > NYN; Umax SpRY = NGN > NAN > NYN ----
t('generic SpRY AAT is NRN', L.pamTier(find('BE4max-SpRY'),'AAT').tier, 'NRN');
t('generic SpRY AGT is NRN', L.pamTier(find('BE4max-SpRY'),'AGT').tier, 'NRN');
t('generic SpRY ACT is NYN', L.pamTier(find('BE4max-SpRY'),'ACT').tier, 'NYN');
t('umax SpRY AGT is NGN', L.pamTier(find('TCBE-Umax-SpRY'),'AGT').tier, 'NGN');
t('umax SpRY AAT is NAN', L.pamTier(find('TCBE-Umax-SpRY'),'AAT').tier, 'NAN');
t('umax SpRY ACT is NYN', L.pamTier(find('TCBE-Umax-SpRY'),'ACT').tier, 'NYN');

// ---- scoring runs and is explainable ----
const g0 = gs[0];
g0.score = L.score(g0, 0, EX, 'CBE');
ta('score is a finite number', Number.isFinite(g0.score), 'score='+g0.score);
ta('score breakdown present', Array.isArray(g0.parts) && g0.parts.length>0);
const sum = g0.parts.reduce((s,p)=>s+p[1],0);
t('breakdown sums to total', sum, g0.score);

// every guide's breakdown must reconcile
let sbad=0;
for(const g of gs){ const sc = L.score(g,0,EX,'CBE'); if(g.parts.reduce((s,p)=>s+p[1],0)!==sc) sbad++; }
ta('all score breakdowns reconcile', sbad===0, 'mismatches='+sbad);

// ---- edge cases ----
t('empty sequence no crash', L.findGuides('', 0, 'CBE', eds).length, 0);
t('target at index 0 no crash', L.findGuides('C'+EX, 0, 'CBE', eds).length >= 0, true);
t('short sequence', L.findGuides('ACGTC', 4, 'CBE', eds).length, 0);
t('N in sequence tolerated', L.clean('ACNNGT'), 'ACNNGT');
t('non-coding frame returns null', L.codonEffect(EX, -1, 'CBE', '+', [18]), null);

// ---- provenance penalty must run both ways, and only with a genome chosen ----
const umaxEd = eds.find(e=>e.id==='TCBE-Umax');
const mamEd  = eds.find(e=>e.id==='BE4max');
t('Umax editor tagged zebrafish', L.provTag(umaxEd), 'zebrafish');
t('standard editor tagged mammalian cells', L.provTag(mamEd), 'mammalian cells');
function scoreFor(ed, gid){
  L.setGenome(gid);
  const gl = L.findGuides(EX, 18, 'CBE', [ed]);
  if(!gl.length) return null;
  gl.forEach(x => { x.score = L.score(x, 0, EX, 'CBE'); });
  gl.sort((a,b)=>b.score-a.score);
  return gl[0].score;
}
const uNone = scoreFor(umaxEd,'none'),  mNone = scoreFor(mamEd,'none');
const uFish = scoreFor(umaxEd,'danRer11'), mFish = scoreFor(mamEd,'danRer11');
const uHum  = scoreFor(umaxEd,'hg38'),  mHum  = scoreFor(mamEd,'hg38');
ta('scores computed for every combination', [uNone,mNone,uFish,mFish,uHum,mHum].every(Number.isFinite),
   JSON.stringify([uNone,mNone,uFish,mFish,uHum,mHum]));
t('Umax unpenalised in zebrafish', uFish, uNone);
t('Umax penalised by 3 in human', uHum, uNone - 3);
t('standard editor unpenalised in human', mHum, mNone);
t('standard editor penalised by 3 in zebrafish', mFish, mNone - 3);
L.setGenome('dm6');
t('no penalty for an organism of neither class', scoreFor(umaxEd,'dm6'), uNone);
t('and none for the standard editor either', scoreFor(mamEd,'dm6'), mNone);
L.setGenome('none');
t('genome ids are unique', L.GENOMES.length, new Set(L.GENOMES.map(g=>g.id)).size);
ta('every genome with a gg key has an ensembl species',
   L.GENOMES.every(g => !g.gg || !!g.ens), JSON.stringify(L.GENOMES.filter(g=>g.gg&&!g.ens).map(g=>g.id)));
ta('every genome can be reached for coordinates or is sequence-only',
   L.GENOMES.every(g => g.id === 'none' || !!g.ens || !!g.ncbi),
   JSON.stringify(L.GENOMES.filter(g=>g.id!=='none'&&!g.ens&&!g.ncbi).map(g=>g.id)));
ta('an ncbi genome carries an assembly accession',
   L.GENOMES.every(g => !g.ncbi || /^GC[AF]_\d+\.\d+$/.test(g.ncbi)),
   JSON.stringify(L.GENOMES.filter(g=>g.ncbi).map(g=>[g.id,g.ncbi])));
ta('a genome with no off-target database explains itself',
   L.GENOMES.every(g => g.id === 'none' || !!g.gg || !!g.note),
   JSON.stringify(L.GENOMES.filter(g=>g.id!=='none'&&!g.gg&&!g.note).map(g=>g.id)));

console.log('\n'+pass+' passed, '+fail+' failed');
process.exit(fail?1:0);
