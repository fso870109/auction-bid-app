# v164: 上半場 大宗 包裝娃娃菜 button gets its own color (lemon #c8d14a, was the same cream as 大白菜),
# and its label shows the full name on two tidy lines 包裝 / 娃娃菜 (was 包裝娃娃 / 菜, clipped on
# narrow screens with large font). Button size/position unchanged; 翡翠娃娃菜 untouched. Frank 12/11.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
# v175: 包裝娃娃菜 moved from 上半場大宗 (after 大白菜) to 上半場水菜 (after 芥菜), Frank 12/17 「包裝娃娃菜也是水菜區的東西」.
# This file checks the old 大宗 placement, so it is superseded; colour / label / 3xxx / drag are covered by test_v175_custom_color.py.
if not os.environ.get('RUN_SUPERSEDED'):
    print('SKIP superseded by v175 (tests/test_v175_custom_color.py)'); sys.exit(0)
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/v164-shots'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
INFO="""()=>{const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')];
 const g=n=>bs.find(b=>b.dataset.name===n); const c=g('包裝娃娃菜');
 const R=e=>{const x=e.getBoundingClientRect(); return [Math.round(x.left),Math.round(x.top),Math.round(x.width),Math.round(x.height)]};
 const bg=n=>getComputedStyle(g(n)).backgroundColor;
 const rows={}; const rg=document.createRange(); const sp=c.querySelector('.lbl-brk')||c;
 const walk=(n)=>{for(const ch of n.childNodes){ if(ch.nodeType===3){for(let i=0;i<ch.length;i++){rg.setStart(ch,i);rg.setEnd(ch,i+1);const k=Math.round(rg.getBoundingClientRect().top/3);rows[k]=(rows[k]||'')+ch.textContent[i];}} else if(ch.nodeType===1&&ch.tagName!=='BR') walk(ch);} };
 walk(sp);
 const all=bs.map(b=>[b.dataset.name,R(b)]);
 return {rect:R(c), cab:R(g('大白菜')), kol:R(g('高麗菜')), rad:R(g('白蘿蔔')), car:R(g('胡蘿蔔')),
   color:bg('包裝娃娃菜'), nb:{大白菜:bg('大白菜'),白蘿蔔:bg('白蘿蔔'),胡蘿蔔:bg('胡蘿蔔'),高麗菜:bg('高麗菜')},
   cls:c.className, text:c.textContent.trim(), lines:Object.values(rows),
   clip:c.scrollHeight>c.clientHeight+1||c.scrollWidth>c.clientWidth+1, fs:getComputedStyle(c).fontSize,
   radFs:getComputedStyle(g('白蘿蔔')).fontSize, all}}"""
JADE="""()=>[...document.querySelectorAll('.item-btn')].filter(b=>b.dataset.name==='芥菜-翡翠娃娃菜').map(b=>[b.textContent.trim(),b.className,getComputedStyle(b).backgroundColor,!!b.querySelector('.lbl-brk')])"""
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(390,1.0),(360,1.0),(360,1.15),(320,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v164+', int(pg.evaluate('APP_VERSION')[1:])>=164, pg.evaluate('APP_VERSION'))
        i=pg.evaluate(INFO)
        ok(f'{tag} 包裝娃娃菜 has its own peel color (lemon)', 'peel-lemon' in i['cls'] and i['color']=='rgb(200, 209, 74)', [i['cls'],i['color']])
        ok(f'{tag} color differs from all 4 neighbours (大白菜/白蘿蔔/胡蘿蔔/高麗菜)', all(v!=i['color'] for v in i['nb'].values()), i['nb'])
        ok(f'{tag} button text is full name 包裝娃娃菜', i['text']=='包裝娃娃菜', i['text'])
        ok(f'{tag} label lines are 包裝 / 娃娃菜', i['lines']==['包裝','娃娃菜'], i['lines'])
        ok(f'{tag} label not clipped', not i['clip'], i)
        ok(f'{tag} same size as 大白菜 above / 白蘿蔔 right', i['rect'][2:]==i['cab'][2:]==i['rad'][2:], [i['rect'],i['cab'],i['rad']])
        # position: same column as 大白菜 (above), same row as 白蘿蔔 (right)
        ok(f'{tag} directly under 高麗菜 (same column), same row as 白蘿蔔', abs(i['rect'][0]-i['kol'][0])<=1 and abs(i['rect'][1]-i['rad'][1])<=1, [i['rect'],i['kol'],i['rad']])
        ok(f'{tag} gap below 高麗菜 equals gap below 大白菜→白蘿蔔 column', abs((i['rect'][1]-i['kol'][1])-(i['rad'][1]-i['cab'][1]))<=1, [i['rect'],i['kol'],i['rad'],i['cab']])
        pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(b=>b.dataset.name==='包裝娃娃菜'); b.scrollIntoView({block:'center'});}"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SH}/test-{w}@{int(fs*100)}.png')
        pg.evaluate("()=>{variantPick='芥菜'; render();}"); pg.wait_for_timeout(300)
        j=pg.evaluate(JADE)
        ok(f'{tag} 翡翠娃娃菜 unchanged (paleGreen, plain label)', len(j)==1 and j[0][0]=='翡翠娃娃菜' and 'peel-paleGreen' in j[0][1] and not j[0][3], j)
        ok(f'{tag} no page errors', not errs, errs[:3])
        pg.close()
print('ALL PASS' if not fails else f'{len(fails)} FAIL')
sys.exit(1 if fails else 0)
