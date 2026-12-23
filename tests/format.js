const fs = require('fs');
const script = fs.readFileSync(require('path').join(__dirname, '..', 'index.html'),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
function grab(name){
  const i = script.indexOf('function '+name+'(');
  let d=0, j=script.indexOf('{', i);
  for(let k=j;k<script.length;k++){ if(script[k]==='{')d++; else if(script[k]==='}'){d--; if(d===0) return script.slice(i,k+1);} }
}
const L = new Function(grab('toCSV')+grab('splitRow')+'return {toCSV,splitRow};')();

/* Extract the live comment filter from runBatch rather than restating it.
   A copy here would keep passing after the page regressed, which is the one
   thing this assertion exists to catch. */
function grabBatchFilter(){
  const at = script.indexOf('function runBatch(');
  if(at < 0) return null;
  const cb = script.indexOf('.filter(function(l){', at);
  if(cb < 0 || cb > at + 400) return null;
  const open = script.indexOf('{', cb + 18);
  let d = 0;
  for(let k = open; k < script.length; k++){
    if(script[k] === '{') d++;
    else if(script[k] === '}'){ d--; if(d === 0) return script.slice(open + 1, k); }
  }
  return null;
}
const filtSrc = grabBatchFilter();
const filt = filtSrc ? new Function('l', filtSrc) : null;

let pass=0,fail=0;
const t=(n,g,w)=>{ if(JSON.stringify(g)===JSON.stringify(w))pass++; else {fail++;console.log('FAIL '+n+'\n  got  '+JSON.stringify(g)+'\n  want '+JSON.stringify(w));} };

t('live comment filter extracted from runBatch', typeof filt, 'function');

// the ACTUAL template now emitted by the page
const tmpl = L.toCSV([
  ["# Either put an inline [X>Y] marker in the sequence and leave edit/position blank"],
  ["# or give edit (A>G / T>C / C>T / G>A) together with a 1-based position."],
  ["# frame: 0 / 1 / 2 for the index of the first base of codon 1; blank for non-coding."],
  ["# Lines beginning with # are ignored."],
  ["name","sequence","edit","position","frame"],
  ["example_marker","ATGGCATCCGAGTTCAAGCGAGGCTACACCAAGAGG[C>T]TGAACTGCTCAGATGTG","","","0"],
  ["example_explicit","ATGGCATCCGAGTTCAAGCGAGGCTACACCAAGAGGCTGAACTGCTCAGATGTG","C>T","19","0"]
]);
let kept = tmpl.split(/\r?\n/).filter(filt);
t('all 4 comments dropped', kept.length, 3);
const hdr = kept[0].toLowerCase();
t('header detected', /\bname\b/.test(hdr) && /\bseq/.test(hdr), true);
kept = kept.slice(1);
t('marker row sequence', L.splitRow(kept[0])[1], 'ATGGCATCCGAGTTCAAGCGAGGCTACACCAAGAGG[C>T]TGAACTGCTCAGATGTG');
t('explicit edit col', L.splitRow(kept[1])[2], 'C>T');
t('explicit position col', L.splitRow(kept[1])[3], '19');
t('explicit frame col', L.splitRow(kept[1])[4], '0');

// a quoted comment with commas still gets dropped
t('quoted comma comment dropped', ['"# a, b, c"','x,y'].filter(filt), ['x,y']);
// a real quoted data field starting with a letter survives
t('quoted data kept', ['"nameA",ATG'].filter(filt), ['"nameA",ATG']);

// download extensions
const allowed = new Set('gif png jpg jpeg webp mp4 webm mov txt json md docx pptx epub csv ttf html svg pdf xlsx zip fig ics mp3 m4a tif tiff otf woff2 psd ai sketch step stp stl 3mf'.split(' '));
const names = [...script.matchAll(/download\(\s*"([^"]+)"/g)].map(m=>m[1]);
t('four download targets', names.length, 4);
t('scan export is among them', names.some(n=>/scan/.test(n)), true);
for(const n of names) t('ext allowed: '+n, allowed.has(n.split('.').pop()), true);
// no blob/anchor download path left
t('no blob URL download', /createObjectURL/.test(script), false);
t('uses downloads capability', /claude\.use\("downloads"\)/.test(script), true);

console.log('\n'+pass+' passed, '+fail+' failed');
process.exit(fail?1:0);
