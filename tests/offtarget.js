const fs=require('fs');
const script=fs.readFileSync(require('path').join(__dirname, '..', 'index.html'),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
function grab(name){
  const i=script.indexOf('function '+name+'(');
  if(i<0) throw new Error('missing '+name);
  let d=0,j=script.indexOf('{',i);
  for(let k=j;k<script.length;k++){ if(script[k]==='{')d++; else if(script[k]==='}'){d--; if(d===0) return script.slice(i,k+1);} }
}
const iupac=script.slice(script.indexOf('var IUPAC ='), script.indexOf('var CODONS ='));
const ggvar='var GG = { db:"danRer11", k:4, primaryOnly:true, cache:{} };';
const L=new Function(iupac+ggvar+grab('pamOK')+grab('isAltScaffold')+grab('pamFromHit')+grab('analyseHits')+
  'return {GG,pamOK,isAltScaffold,pamFromHit,analyseHits};')();

let pass=0,fail=0;
const t=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(ok)pass++; else{fail++;console.log('FAIL '+n+'\n  got  '+JSON.stringify(g)+'\n  want '+JSON.stringify(w));}};
const ta=(n,c,i='')=>{ if(c)pass++; else{fail++;console.log('FAIL '+n+' '+i);} };

// build a hit shaped exactly like the live API's: sbjct sits at offset 100 of a 220-char snippet
const L100='ACGTTGACGT'.repeat(10);
function hit(name,sbjct,pam,mis,strand='+',pos=1000){
  const tail=(pam+L100).slice(0,100);
  return {name,position:pos,position_end:pos+sbjct.length-1,strand,mis,del:0,ins:0,
          query:'N'.repeat(sbjct.length),sbjct,
          snippet:L100+sbjct+tail, snippet_pos:pos-100, snippet_end:pos+sbjct.length-1+100};
}

// --- PAM extraction, the thing that would silently corrupt everything ---
t('PAM read from snippet, + strand', L.pamFromHit(hit('chr1','GAGTTATAGCGAGGCCACAC','AGG',3)), 'AGG');
t('PAM read from snippet, - strand', L.pamFromHit(hit('chr1','CTGTAGCTTTGCTTGAACAC','TGG',4,'-')), 'TGG');
t('PAM null when sbjct absent from snippet',
  L.pamFromHit({name:'c',sbjct:'AAAAAAAAAAAAAAAAAAAA',snippet:'CCCCCCCCCC'}), null);
t('PAM null when snippet too short after match',
  L.pamFromHit({name:'c',sbjct:'ACGT',snippet:'TTTTACGTA'}), null);
t('PAM case-insensitive', L.pamFromHit({name:'c',sbjct:'acgtacgtacgtacgtacgt',
  snippet:'tttt'+'acgtacgtacgtacgtacgt'+'aggtttt'}), 'AGG');

// --- scaffold classification ---
ta('alt scaffold detected', L.isAltScaffold('chr1_KZ114997v1_alt'));
ta('random scaffold detected', L.isAltScaffold('chr4_random'));
ta('chrUn detected', L.isAltScaffold('chrUn_KN150525v1'));
ta('primary chromosome not flagged', !L.isAltScaffold('chr19'));
ta('plain chr1 not flagged', !L.isAltScaffold('chr1'));

// --- the base-editor-specific filter, on a CBE with window 4-10 ---
const ed={fam:'CBE',pam:'NGG',win:[4,10],peak:[4,8],id:'TCBE-Umax'};
const g={ed};
//                      pos: 1234567890
const withC   = 'AAAC'+'AAAAAA'+'AAAAAAAAAA';   // C at position 4 -> editable
const noC     = 'AAAA'+'AAAAAA'+'CCCCCCCCCC';   // Cs only at 11-20, outside the window
const perfect = 'GGGG'+'CCCCCC'+'GGGGGGGGGG';
const res = L.analyseHits(g,[
  hit('chr19', withC,   'AGG', 2),
  hit('chr5',  noC,     'TGG', 3),
  hit('chr7',  withC,   'AAA', 2),            // unusable PAM -> discarded
  hit('chr1_KZ1v1_alt', withC, 'CGG', 1),     // alt scaffold -> excluded
  hit('chr3',  perfect, 'GGG', 0)             // perfect match = on-target
]);
t('alt scaffolds counted', res.alt, 1);
t('unusable PAM counted', res.noPam, 1);
t('perfect matches counted', res.perfect, 1);
t('rows kept (alt and bad PAM excluded)', res.rows.length, 3);
const ed_rows = res.rows.filter(r=>r.mis>0 && r.editable.length);
t('exactly one editable off-target', ed_rows.length, 1);
t('editable position is C4', ed_rows[0].editable, [4]);
t('editable row is the right chromosome', ed_rows[0].name, 'chr19');
const noedit = res.rows.filter(r=>r.mis>0 && !r.editable.length);
t('the window-less hit is kept but not editable', noedit.length, 1);
t('and it is chr5', noedit[0].name, 'chr5');
ta('editable hits sort first', res.rows[0].editable.length>0);

// a C just outside the window must not count
const edge = L.analyseHits(g,[hit('chr9','AAA'+'C'+'AAAAAAAAAAAAAAAA','AGG',2)]);
t('C at position 4 is inside window 4-10', edge.rows[0].editable, [4]);
const before = L.analyseHits(g,[hit('chr9','AAC'+'AAAAAAAAAAAAAAAAA','AGG',2)]);
t('C at position 3 is outside window 4-10', before.rows[0].editable, []);
const after = L.analyseHits({ed:{fam:'CBE',pam:'NGG',win:[4,10],peak:[4,8]}},
  [hit('chr9','AAAAAAAAAA'+'C'+'AAAAAAAAA','AGG',2)]);
t('C at position 11 is outside window 4-10', after.rows[0].editable, []);

// ABE must look for A, not C
const abe={ed:{fam:'ABE',pam:'NGG',win:[3,9],peak:[4,8]}};
const abeRes=L.analyseHits(abe,[hit('chr2','CCA'+'CCCCCC'+'CCCCCCCCCC','AGG',2)]);
t('ABE finds A at position 3', abeRes.rows[0].editable, [3]);
const abeNone=L.analyseHits(abe,[hit('chr2','CCCCCCCCCCCCCCCCCCCC','AGG',2)]);
t('ABE finds no A when there is none', abeNone.rows[0].editable, []);

// a repetitive protospacer that also occurs in the left flank: the PAM must be
// read from the coordinate, not from the first textual match
const rep='CCCCCCCCCCCCCCCCCCCC';
const decoy={name:'chr6',position:1000,snippet_pos:900,strand:'+',mis:2,del:0,ins:0,
  sbjct:rep, snippet:rep+'A'.repeat(80)+rep+'AGG'+'T'.repeat(97)};
t('PAM taken from the coordinate, not the first textual match', L.pamFromHit(decoy), 'AGG');
const noCoord=Object.assign({},decoy); delete noCoord.position; delete noCoord.snippet_pos;
t('ambiguous match without coordinates returns null', L.pamFromHit(noCoord), null);
const uniqNoCoord={name:'c',sbjct:'GATTACAGATTACAGATTAC',
  snippet:'T'.repeat(100)+'GATTACAGATTACAGATTAC'+'CGG'+'T'.repeat(97)};
t('unique match without coordinates still works', L.pamFromHit(uniqNoCoord), 'CGG');

// relaxed PAM editors must accept what NGG rejects
const spry={ed:{fam:'CBE',pam:'NNN',win:[4,10],peak:[4,8]}};
const spryRes=L.analyseHits(spry,[hit('chr2',withC,'AAA',2)]);
t('SpRY accepts an AAA PAM', spryRes.rows.length, 1);
t('and NGG rejected the same hit', L.analyseHits(g,[hit('chr2',withC,'AAA',2)]).rows.length, 0);

// indels fold into the mismatch total
const ind=L.analyseHits(g,[Object.assign(hit('chr8',withC,'AGG',2),{del:1,ins:1})]);
t('indels add to the mismatch count', ind.rows[0].mis, 4);

// primaryOnly off keeps alt scaffolds
L.GG.primaryOnly=false;
const withAlt=L.analyseHits(g,[hit('chr1_KZ1v1_alt',withC,'CGG',1)]);
t('alt scaffold kept when the filter is off', withAlt.rows.length, 1);
ta('and it is flagged as alt', withAlt.rows[0].alt===true);
L.GG.primaryOnly=true;

// empty result set must not throw
t('no hits is not an error', L.analyseHits(g,[]).rows.length, 0);

console.log('\n'+pass+' passed, '+fail+' failed');
process.exit(fail?1:0);
