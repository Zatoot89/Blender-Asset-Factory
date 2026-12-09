const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=require('node:path');
const code=fs.readFileSync(path.join(__dirname,'chapter.js'),'utf8').split('// CASE_UI_START')[0];
const C=vm.runInNewContext(code+'\nCASE');
let checks=0;function check(a,b){assert.equal(a,b);checks++;}
const all=new Set(Object.keys(C.evidence));
check(C.suspects.length,6);check(all.size,7);check(C.deductions.length,4);
const state=C.create();check(C.accuse(state,'vale',all),'locked');
for(const w of C.suspects){for(const room of C.suspects.map(s=>s.room).filter(r=>r!==w.room)){check(C.ask(state,w.id,0,room),false);}check(C.ask(state,w.id,0,w.room),true);check(C.interviewed(state,w.id),false);check(C.ask(state,w.id,1,w.room),true);check(C.interviewed(state,w.id),true);}
check(C.interviewCount(state),6);check(C.ready(state,all),false);
for(const d of C.deductions){check(C.solve(state,d.id,d.pair[0],d.pair[0],d.answer,all),'missing');check(C.solve(state,d.id,d.pair[0],d.pair[1],d.answer,new Set()),'missing');for(const a of all)for(const b of all)if(a!==b)for(let i=0;i<d.options.length;i++){const ok=d.pair.every(x=>[a,b].includes(x))&&i===d.answer;check(C.solve(state,d.id,a,b,i,all),ok?'correct':'incorrect');}check(state.solved.has(d.id),true);}
check(C.ready(state,all),true);for(const id of all){const missing=new Set(all);missing.delete(id);check(C.ready(state,missing),false);check(C.accuse(state,'vale',missing),'locked');}
for(const w of C.suspects.filter(x=>x.id!=='vale')){check(C.accuse(state,w.id,all),'incorrect');check(state.closed,false);}check(C.accuse(state,'vale',all),'correct');check(state.closed,true);check(C.accuse(state,'vale',all),'closed');check(state.attempts,6);const reset=C.create();check(C.interviewCount(reset),0);check(reset.solved.size,0);check(reset.closed,false);
console.log(JSON.stringify({status:'passed',assertions:checks,suspects:C.suspects.length,clues:all.size,deductions:C.deductions.length}));
