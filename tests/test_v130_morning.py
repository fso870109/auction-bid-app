import sys,os; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
URL=os.environ.get('URL_OVERRIDE',URL)
HEAD=os.environ.get("HEAD_URL","http://127.0.0.1:8825/")
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
LIST="()=>{const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')]; return {names:bs.map(b=>b.dataset.name), groups:[...new Set(bs.map(b=>b.dataset.group))], heads:[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-group-h')].map(h=>h.textContent)}}"
GEO="()=>['.note-head .num','.prio-toggle','.keypad','.note-screen .item-pick-wrap','.note-screen .item-pick','#item-search','.tabbar, .bottom-nav, nav'].map(s=>{const e=document.querySelector(s); if(!e) return s+':none'; const r=e.getBoundingClientRect(); return s+':'+[r.x,r.y,r.width,r.height].map(Math.round).join(',')})"
def setnum(pg,region='',num=''):
    pg.evaluate(f"()=>{{state.lotRegionByHalf=state.lotRegionByHalf||{{}}; state.lotRegionByHalf[state.currentHalf]='{region}'; draftNum='{num}'; regionDigits=''; dismissActionToast(); render();}}"); pg.wait_for_timeout(250)
with sync_playwright() as p:
    b=browser(p)
    pg=open_page(b,412,1.0,base_state('morning'),url=URL)
    ok('version v130 or later', int(pg.evaluate('APP_VERSION')[1:])>=130)
    full=pg.evaluate("()=>{const v=visibleCrops('morning',''); return {bulk:v.filter(c=>c.g==='大宗'&&!isHiddenGridParent(c)).map(c=>c.l), leafy:v.filter(c=>c.g==='水菜'&&!isHiddenGridParent(c)).map(c=>c.l)}}")
    setnum(pg); none=pg.evaluate(LIST)
    ok('上半場 no 區, nothing typed: full list (大宗 + 水菜)', none['groups']==['大宗','水菜'] and len(none['names'])==len(full['bulk'])+len(full['leafy']), [none['groups'],len(none['names'])])
    regions=pg.evaluate("()=>regionChoices('morning').map(r=>r.d||r.digit||r)")
    print('   上半場 區 choices:', regions)
    cases=[('1區','1',''),('3區','3',''),('typed 1','','1'),('typed 10','','10'),('typed 3','','3'),('typed 32 (第二台)','','32'),('typed 35 (第三台)','','35'),('typed 3999','','3999'),('1區 + 1007','1','1007'),('3區 + 3507','3','3507')]
    for name,reg,num in cases:
        setnum(pg,reg,num); r=pg.evaluate(LIST)
        want='大宗' if (num or reg).startswith('1') else '水菜'
        # v165 (Frank 12/11 「包裝娃娃菜是在3開頭」): 包裝娃娃菜 (button group stays 大宗) follows the
        # 3 開頭 list: shown first in the 3 開頭 / 3 區 list, not in the 1 開頭 / 1 區 list.
        if want=='大宗':
            exp=[n for n in full['bulk'] if n!='包裝娃娃菜']; wgroups=['大宗']
        else:
            exp=['包裝娃娃菜']+list(full['leafy']); wgroups=['大宗','水菜']
        ok(f'{name}: only {want}, same order as before', r['groups']==wgroups and r['names']==exp and r['heads']==[want], [r['groups'],r['heads'],r['names'][:5]])
    for name,reg,num in [('typed 2','','2'),('typed 5','','5')]:
        setnum(pg,reg,num); r=pg.evaluate(LIST)
        ok(f'{name}: full list kept', r['groups']==['大宗','水菜'] and len(r['names'])==len(none['names']), r['groups'])
    setnum(pg,'',''); r=pg.evaluate(LIST); ok('cleared again: full list', r==none)
    # typed digit wins over 區 (typing 3 with 1區 → toggling handled by region pad; ensure first char rules)
    # search still reaches everything
    setnum(pg,'3','')
    pg.fill('#item-search','高麗'); pg.dispatch_event('#item-search','input'); pg.wait_for_timeout(300)
    r=pg.evaluate(LIST); ok('3區 + search 高麗 finds 大宗 高麗菜', '高麗菜' in r['names'], r['names'])
    pg.fill('#item-search',''); pg.dispatch_event('#item-search','input'); pg.wait_for_timeout(300)
    # lot sheet picker is never filtered
    pg.evaluate("()=>{const d=state.day; state.lots=[{id:'Z1',day:d,half:'morning',machineId:'m2',number:3005,status:'pending',priority:'watch',qty:1,createdAt:1}]; render(); openPickItemForLot('Z1');}"); pg.wait_for_timeout(300)
    sh=pg.evaluate("()=>[...new Set([...document.querySelectorAll('.item-pick-wrap.in-sheet .item-btn')].map(b=>b.dataset.group).filter(Boolean))]")
    ok('lot sheet picker (改品項) still lists both groups', '大宗' in sh and '水菜' in sh, sh)
    pg.evaluate("()=>{modal=null; state.lots=[]; render();}")
    # scroll resets when the filter switches; stays when not
    setnum(pg,'',''); pg.evaluate("()=>document.querySelector('.note-screen .item-pick').scrollTop=500"); pg.wait_for_timeout(50)
    setnum(pg,'','3'); st1=pg.evaluate("()=>document.querySelector('.note-screen .item-pick').scrollTop")
    pg.evaluate("()=>document.querySelector('.note-screen .item-pick').scrollTop=120"); pg.wait_for_timeout(50)
    setnum(pg,'','32'); st2=pg.evaluate("()=>document.querySelector('.note-screen .item-pick').scrollTop")
    ok('list starts at top when it switches to 水菜; stays put while typing more digits', st1==0 and st2==120, [st1,st2])
    # real flow: 1區, type 7, tap 高麗菜 → saves 1007 on 第一台
    pg.evaluate("()=>{state.lots=[]; setLotRegion('1'); dismissActionToast(); render();}"); pg.wait_for_timeout(300)
    r=pg.evaluate(LIST); ok('setLotRegion(1) → 大宗 only', r['groups']==['大宗'], r['groups'])
    pg.click('.keypad button:has-text("7")'); pg.wait_for_timeout(200)
    pg.click('.note-screen .item-btn[data-name="高麗菜"]'); pg.wait_for_timeout(400)
    sel=pg.evaluate("()=>document.querySelectorAll('.item-btn').length && [...document.querySelectorAll('.item-btn')].map(b=>b.textContent.trim()).slice(0,3)")
    if pg.evaluate("()=>!!variantPick"):
        pg.evaluate("()=>{const b=document.querySelector('.item-pick-wrap:not(.in-sheet) .item-btn[data-act=\"pick-item\"]'); b.click();}"); pg.wait_for_timeout(300)
    lots=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,findCrop(l.item)&&findCrop(l.item).l])")
    ok('1區 7 + 高麗菜 saves 1007 第一台', lots and lots[0][0]==1007 and lots[0][1]=='m1' and lots[0][2]=='高麗菜', lots)
    pg.context.close()
    # 下半場 / 水果 unchanged with a 區 picked
    for half,reg in (('afternoon','5'),('afternoon','2'),('fruit','1'),('fruit','3')):
        res=[]
        for url in (HEAD,URL):
            pg=open_page(b,412,1.0,base_state(half),url=url); setnum(pg,reg,reg+'00'); res.append(pg.evaluate(LIST)); pg.context.close()
        ok(f'{half} {reg}區: list identical to v129', res[0]==res[1], [len(res[0]['names']),len(res[1]['names'])])
    # geometry: nothing else moves vs v129, across sizes, for none / 1區 / 3區
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        for reg in ('','1','3'):
            g=[]
            for url in (HEAD,URL):
                pg=open_page(b,w,fs,base_state('morning'),url=url); setnum(pg,reg,''); g.append(pg.evaluate(GEO)); pg.context.close()
            ok(f'{w}@{int(fs*100)} 上半場 {reg or "no"}區: number box / 美普交貨 / keypad / list frame identical to v129', g[0]==g[1], g)
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
