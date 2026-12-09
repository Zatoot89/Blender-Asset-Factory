"""Patch the verified offline Explorer 001, preserving embedded GLB bytes."""
import argparse, base64, hashlib, json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
s=a.baseline.read_text(encoding='utf-8')
asset=re.search(r'<script id="embedded-assets" type="application/json">(.*?)</script>',s,re.S)
assert asset, 'missing assets'
embedded=json.loads(asset[1]);raw=base64.b64decode(embedded['assets/mansion.glb']);nav=json.loads(base64.b64decode(embedded['assets/navigation.json']))
assert hashlib.sha256(raw).hexdigest()=='99b5dec0aa09e068b5a2bf6d85c8db4a13e0bc9b48d4667aa6025d4bf45176d2'
assert nav['triangles']==29678 and len(nav['clues'])==7
changes=[]
def replace(old,new):
 global s
 assert s.count(old)==1, f'Expected one marker: {old[:85]}'
 s=s.replace(old,new,1);changes.append(old[:70])
replace('EXPLORER 001','CHAPTER 001')
replace('The Ashbourne Estate</p><p class="desc">A house full of secrets. Seven pieces of evidence. Walk its halls, climb the imperial staircase and build your case.','The Ashbourne Murder</p><p class="desc">Ashbourne Estate, October 1893. Lord Edmund is dead. Six witnesses remain inside. Find the seven pieces of evidence, compare their testimony, and establish a case before accusing anyone.')
replace('Explore the estate. Recover seven pieces of evidence.</p>','Investigate Lord Edmund’s death. Interview six witnesses.</p>')
replace('<span><kbd>Tab</kbd> CASE FILE</span>','<span><kbd>I</kbd> INTERVIEW</span><span><kbd>Tab</kbd> CASE FILE</span>')
replace('<div class="keys">','<button id="witnessBtn" class="witness-trigger" hidden>INTERVIEW</button><div class="keys">')
replace('<p id="noteCount">0 of 7 pieces of evidence recovered.</p><div id="entries"></div><p class="micro">Evidence is recorded when inspected. This prototype does not yet include a suspect or accusation system.</p>', '''<div id="caseProgress" class="case-progress" aria-live="polite"></div><nav id="caseTabs" aria-label="Case file sections"><button data-tab="evidence">Evidence</button><button data-tab="suspects">Witnesses</button><button data-tab="deductions">Deductions</button><button data-tab="timeline">Timeline</button><button data-tab="accuse">Accuse</button></nav><p id="noteCount">0 of 7 pieces of evidence recovered.</p><div id="entries"></div><div id="caseBody"></div>''')
css=(ROOT/'chapter.css').read_text()
replace('</style></head><body>',css+'\n</style></head><body>')
replace('found.clear();selected=null;','found.clear();caseReset();selected=null;')
replace("'Explore the estate. Recover seven pieces of evidence.';}","'Explore the estate. Recover seven pieces of evidence.';caseRefresh();}")
replace("if(!started)return;if(['Tab','ArrowUp'", "if(!started)return;if(notes&&e.code==='Tab')return;if(notes&&e.code!=='Escape')return;if(e.code==='KeyI'&&!e.repeat){openWitness();return;}if(['Tab','ArrowUp'")
replace("if(now>toastUntil)$('toast').hidden=true;renderer.render", "if(now>toastUntil)$('toast').hidden=true;caseTick();renderer.render")
replace('try{const res=await localAsset(\'assets/navigation.json\');',(ROOT/'chapter.js').read_text()+"\ntry{const res=await localAsset('assets/navigation.json');")
replace('meta=await res.json();nav=makeNavigation(meta);','meta=await res.json();caseApply(meta);nav=makeNavigation(meta);')
replace('found:found.size,glError:', 'found:found.size,interviews:CASE.interviewCount(caseState),deductions:caseState.solved.size,closed:caseState.closed,attempts:caseState.attempts,glError:')
# Closing case updates witness button even without a room change.
replace("if(room!==caseRoomLast){caseRoomLast=room;", "if(caseState.closed)$('witnessBtn').hidden=true;if(room!==caseRoomLast){caseRoomLast=room;")
# Do not rebuild the board on each frame. Existing notebook updates only on opening and inspections.
a.out.mkdir(parents=True,exist_ok=True);dest=a.out/'WHO_DID_IT_Chapter_001.html';dest.write_text(s,encoding='utf-8')
asset2=re.search(r'<script id="embedded-assets" type="application/json">(.*?)</script>',s,re.S)
assert asset2[1]==asset[1]
report={'baseline_sha256':hashlib.sha256(a.baseline.read_bytes()).hexdigest(),'preserved_glb_sha256':hashlib.sha256(raw).hexdigest(),'triangles':nav['triangles'],'clue_meshes':len(nav['clues']),'patches':len(changes),'html_bytes':dest.stat().st_size,'suspects':'text-only room-based interviews','save_mode':'session only'}
(a.out/'build_validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
