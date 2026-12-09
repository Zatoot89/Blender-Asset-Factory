"""End-to-end Chapter 001 test, using real offline Chromium WebGL2."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser();p.add_argument('html',type=Path);p.add_argument('out',type=Path);p.add_argument('--chromium');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
r={'tests':[],'errors':[],'screenshots':[]}
def check(name,ok):
 r['tests'].append({'name':name,'passed':bool(ok)});assert ok,name
def capture(page,name):
 page.wait_for_timeout(100);page.screenshot(path=str(a.out/(name+'.png')));r['screenshots'].append(name+'.png')
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=a.chromium,headless=True,args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--no-sandbox'])
  ctx=browser.new_context(viewport={'width':1280,'height':800},offline=True,device_scale_factor=1)
  page=ctx.new_page();page.on('pageerror',lambda e:r['errors'].append(str(e)));page.on('console',lambda m:r['errors'].append(m.text) if m.type=='error' else None)
  page.goto(a.html.resolve().as_uri()+'?qa=1',wait_until='domcontentloaded',timeout=20000)
  page.wait_for_function("window.__qa || document.getElementById('loadStatus').textContent.startsWith('Unable')",timeout=20000)
  check('Offline WebGL startup',page.evaluate('!!window.__qa'))
  check('Unchanged geometry',page.evaluate('__qa.stats().triangles===29678'))
  capture(page,'00_title');page.locator('#start').click();page.evaluate('__qa.enter()')
  page.wait_for_function('__qa.stats().frames>0');capture(page,'01_foyer')
  page.keyboard.press('Tab');page.locator('[data-tab=accuse]').click();check('Accusation initially locked','Before accusing' in page.locator('#caseBody').inner_text());page.locator('[data-tab=suspects]').click()
  check('Out-of-room interview is disabled',page.locator('[data-suspect=hart] [data-question="0"]').is_disabled());page.locator('#close').click();page.evaluate('__qa.enter()')
  for name,x,y,z,yaw,pitch in [('vale',0,-4.5,0,0,.12),('hart',-8,-1.65,0,-1.15,0),('julian',8,2,0,1.4,0),('thomas',12.2,9,0,0,.12),('clara',8,-4.8,0,2.1,0),('eleanor',-8.1,.85,4.7,-1.55,0)]:
   check('Route to '+name,page.evaluate('([x,y,z])=>__qa.routeTo(x,y,z)',[x,y,z]));page.evaluate('([a,b])=>__qa.look(a,b)',[yaw,pitch]);page.keyboard.press('KeyI');card=page.locator('[data-suspect='+name+']');card.locator('[data-question="0"]').click();card.locator('[data-question="1"]').click();check('Interview '+name,card.locator('.testimony').count()==2);check('No GL errors '+name,page.evaluate('__qa.stats().glError===0'))
   if name in ('hart','eleanor'):capture(page,'interview_'+name)
   page.locator('#close').click();page.evaluate('__qa.enter()')
  check('Six complete interviews',page.evaluate('__qa.stats().interviews===6'))
  for i in range(7):
   check('Reach clue '+str(i+1),page.evaluate('i=>__qa.seekClue(i)',i));page.keyboard.press('KeyE');check('Collect clue '+str(i+1),page.evaluate('__qa.stats().found')==i+1)
  page.keyboard.press('Tab');page.locator('[data-tab=evidence]').click();check('Seven recorded items',page.locator('#entries .entry').count()==7 and '7 of 7' in page.locator('#noteCount').inner_text());capture(page,'02_evidence')
  page.locator('[data-tab=timeline]').click();check('Complete chronology',page.locator('.timeline-row').count()==9);capture(page,'03_timeline')
  page.locator('[data-tab=deductions]').click();check('Four deductions available',page.locator('.deduction-card select[data-field=a]').count()==4);capture(page,'04_deduction_board')
  for id,a1,b,choice in [('opportunity','1','5','0'),('alibi','4','5','1'),('motive','6','7','2'),('redherring','2','3','0')]:
   card=page.locator('[data-deduction='+id+']');card.locator('[data-field=a]').select_option(a1);card.locator('[data-field=b]').select_option(b);card.locator('[data-field=inference]').select_option(str((int(choice)+1)%3));card.get_by_role('button',name='Establish deduction').click();check('Reject incorrect '+id,'does not establish' in card.inner_text());card.locator('[data-field=inference]').select_option(choice);card.get_by_role('button',name='Establish deduction').click();check('Establish '+id,'ESTABLISHED' in card.inner_text())
  check('Four established deductions',page.evaluate('__qa.stats().deductions===4'));capture(page,'05_deductions_established')
  page.locator('[data-tab=accuse]').click();page.locator('#accused').select_option('hart');page.get_by_role('button',name='Submit accusation').click();check('Reject incorrect accusation',page.evaluate('__qa.stats().closed===false && __qa.stats().attempts===1'));page.locator('#accused').select_option('vale');page.get_by_role('button',name='Submit accusation').click();check('Close case on supported accusation',page.evaluate('__qa.stats().closed===true && __qa.stats().attempts===2'));capture(page,'06_case_closed')
  page.locator('#reset').click();check('Restart clears all progress',page.evaluate('(()=>{const s=__qa.stats();return s.found===0&&s.interviews===0&&s.deductions===0&&!s.closed&&s.attempts===0})()'));check('No browser errors',not r['errors']);r['stats']=page.evaluate('__qa.stats()');browser.close()
 r['status']='passed'
except Exception as exc:
 r['status']='failed';r['failure']=str(exc);raise
finally:
 (a.out/'browser_validation.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
