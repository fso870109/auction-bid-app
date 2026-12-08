import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
URL=os.environ.get('URL_OVERRIDE',URL)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
NEW=['黑木耳','筊白筍','櫛瓜','黃櫛瓜']
with sync_playwright() as p:
    b=browser(p)
    pg=open_page(b,412,1.0,base_state(),url=URL)
    ok('version v129 or later', int(pg.evaluate("APP_VERSION")[1:])>=129)
    r=pg.evaluate("""(NEW)=>{const o={};for(const h of ['fruit','morning','afternoon']){const html=renderItemPicker(h,{});
        const d=document.createElement('div'); d.innerHTML=html;
        o[h]=NEW.map(n=>[...d.querySelectorAll('.item-btn')].filter(b=>b.dataset.name===n).length);}
      o.groups=NEW.map(n=>{const c=findCrop(n); return c?[c.h,c.g,c.l]:null});
      o.plan=planGridCrops? visibleCrops('afternoon','').filter(c=>NEW.includes(c.l)).map(c=>c.l):[];
      o.planM=visibleCrops('morning','').filter(c=>NEW.includes(c.l)||c.n==='濕木耳').map(c=>c.l);
      o.searchM=['木耳','筊白','茭白','櫛瓜','美人腿'].map(q=>visibleCrops('morning',q).map(c=>c.l).join('|'));
      o.searchA=['木耳','濕木耳','筊白','茭白','美人腿','櫛瓜','黃櫛','夏南瓜'].map(q=>visibleCrops('afternoon',q).map(c=>c.l).join('|'));
      return o;}""",NEW)
    ok('下半場 picker: each of 4 appears exactly once as its own button', r['afternoon']==[1,1,1,1], r)
    ok('上半場 picker: none of the 4', r['morning']==[0,0,0,0], r)
    ok('水果 picker: none of the 4', r['fruit']==[0,0,0,0], r)
    ok('catalog: all 4 are 下半場 瓜果 with their own names', r['groups']==[['a','瓜果',n] for n in NEW], r['groups'])
    ok('備註 picker 下半場 has all 4', sorted(r['plan'])==sorted(NEW), r['plan'])
    ok('備註 picker 上半場 has none (濕木耳 gone too)', r['planM']==[], r['planM'])
    ok('上半場 search finds none', all(x=='' for x in r['searchM']), r['searchM'])
    ok('下半場 search finds them by old names too', r['searchA'][0]=='黑木耳' and r['searchA'][1]=='黑木耳' and r['searchA'][2]=='筊白筍' and r['searchA'][3]=='筊白筍' and r['searchA'][4]=='筊白筍' and set(r['searchA'][5].split('|'))=={'櫛瓜','黃櫛瓜'} and r['searchA'][6]=='黃櫛瓜' and r['searchA'][7]=='櫛瓜', r['searchA'])
    z=pg.evaluate("""()=>{const pump=findCrop('南瓜','afternoon'); const k=findCrop('櫛瓜'), y=findCrop('黃櫛瓜');
      const order=visibleCrops('afternoon','').filter(c=>c.g==='瓜果').map(c=>c.l);
      return {pumpVars:(pump.s||[]).map(v=>v.l), pumpSig:significantVariants(pump).map(v=>v.l), pickVars:pickerVariants(pump,'').map(v=>v.l),
        k:[k.n,k.v,(k.s||[]).map(v=>v.c)], y:[y.n,y.v,(y.s||[]).map(v=>v.c)], kIdx:order.indexOf('櫛瓜'), yIdx:order.indexOf('黃櫛瓜'), n:order.length, order,
        s:['青如意','黃如意','如意','櫛瓜','青節瓜','黃節瓜'].map(q=>visibleCrops('afternoon',q).map(c=>c.l).sort().join('|')),
        sm:['青如意','黃如意','如意','櫛瓜'].map(q=>visibleCrops('morning',q).length),
        old:['南瓜-青如意','南瓜 青如意','南瓜-黃如意','南瓜 黃如意','青如意','黃如意'].map(n=>[itemDisplayName(n),itemCellName(n),findCrop(n,'afternoon')&&findCrop(n,'afternoon').l]),
        active:[itemIsActive(pump,'南瓜-青如意'), itemIsActive(k,'南瓜-青如意'), itemIsActive(y,'南瓜-黃如意'), itemIsActive(pump,'南瓜-栗子小黑')]};}""")
    ok('南瓜 no longer lists 青如意/黃如意 (not listed twice)', '青如意' not in z['pumpVars'] and '黃如意' not in z['pumpVars'] and '青如意' not in z['pickVars'], z['pumpVars'])
    ok('南瓜 keeps its other varieties', '木瓜形阿成' in z['pumpVars'] and '栗子小黑' in z['pumpVars'], z['pumpVars'])
    ok('櫛瓜 = 桃農 FT5, 430263 kg; 黃櫛瓜 = FT3, 1344 kg', z['k']==['櫛瓜',430263,['FT5']] and z['y']==['黃櫛瓜',1344,['FT3']], [z['k'],z['y']])
    ok('they sort by volume (櫛瓜 mid-list, 黃櫛瓜 near the end, not forced last)', 0<z['kIdx']<z['yIdx'] and z['kIdx']<z['n']//2, [z['kIdx'],z['yIdx'],z['n']])
    ok('search 青如意/黃如意/如意/櫛瓜/節瓜 finds them', z['s']==['櫛瓜','黃櫛瓜','櫛瓜|黃櫛瓜','櫛瓜|黃櫛瓜','櫛瓜','黃櫛瓜'], z['s'])
    ok('上半場 search 如意/櫛瓜 finds nothing', z['sm']==[0,0,0,0], z['sm'])
    ok('old 南瓜-青如意/黃如意 records show as 櫛瓜/黃櫛瓜', [x[0] for x in z['old']]==['櫛瓜','櫛瓜','黃櫛瓜','黃櫛瓜','櫛瓜','黃櫛瓜'] and [x[2] for x in z['old']]==['櫛瓜','櫛瓜','黃櫛瓜','黃櫛瓜','櫛瓜','黃櫛瓜'], z['old'])
    ok('old 南瓜-青如意 lights 櫛瓜, not 南瓜', z['active']==[False,True,True,True], z['active'])
    print('   瓜果 order:', ' '.join(z['order']))
    # old stored names still resolve
    d=pg.evaluate("()=>['濕木耳','木耳','濕木耳-盒裝','茭白筍','茭白筍-帶殼','茭白筍-去殼','美人腿','櫛瓜','黃櫛瓜'].map(n=>[itemDisplayName(n), halfOfItemName(n)])")
    ok('old names display under new buttons', [x[0] for x in d]==['黑木耳','黑木耳','黑木耳 盒裝','筊白筍','筊白筍 帶殼','筊白筍 去殼','筊白筍','櫛瓜','黃櫛瓜'], d)
    ok('old names now belong to 下半場', all(x[1]=='afternoon' for x in d), d)
    # real taps on the 抄號 screen grid
    pg.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); render();}"); pg.wait_for_timeout(300)
    vis=pg.evaluate("(NEW)=>NEW.map(n=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(x=>x.dataset.name===n); return b?b.dataset.act:''})",NEW)
    ok('抄號 screen 下半場 grid shows all 4', all(vis), vis)
    picked=[]
    for n in NEW:
        pg.evaluate("()=>{if(typeof unlockItem==='function') unlockItem(); draftItem=''; draftNum=''; variantPick=null; render();}"); pg.wait_for_timeout(150)
        pg.evaluate("(n)=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(x=>x.dataset.name===n); b.scrollIntoView({block:'center'});}",n)
        pg.click(f'.note-screen .item-btn[data-name="{n}"]'); pg.wait_for_timeout(250)
        sheet=pg.evaluate("()=>[...document.querySelectorAll('.item-btn')].map(b=>b.textContent.trim()).filter(t=>/帶殼|去殼/.test(t))")
        if sheet:
            pg.click('.item-btn[data-name="茭白筍-帶殼"]'); pg.wait_for_timeout(250)
        picked.append([n, pg.evaluate("()=>draftItem"), sheet])
    ok('tapping each sets that item (v131: a tap picks the item itself, 細項 only from the ▾)', [x[1] for x in picked]==['黑木耳','筊白筍','櫛瓜','黃櫛瓜'], picked)
    pg.context.close()
    # migration from an old (v128) save
    old=base_state('morning', itemsMigratedV17=True,itemsMigratedV21=True,itemsMigratedV46=True,itemsMigratedV67=True,itemsMigratedV85=True,itemsMigratedV86=True,itemsMigratedV108=True,itemsMigratedV120=True,
        customItemsByHalf={'fruit':[],'morning':['櫛瓜','黃櫛瓜','美人腿','菜X'],'afternoon':[]},
        itemCountsByHalf={'fruit':{},'morning':{'濕木耳':5,'高麗菜':2,'櫛瓜':1},'afternoon':{'濕木耳':1}},
        itemOrderByHalf={'morning':{'大宗':['濕木耳','高麗菜']},'afternoon':{}})
    d0=datetime.date.today().isoformat()
    old['lots']=[{'id':'X1','day':d0,'half':'morning','machineId':'m1','number':3001,'status':'won','priority':'watch','qty':1,'item':'濕木耳','createdAt':1},
                 {'id':'X2','day':d0,'half':'afternoon','machineId':'a1','number':2001,'status':'won','priority':'watch','qty':1,'item':'茭白筍-帶殼','createdAt':2}]
    pg=open_page(b,412,1.0,old,url=URL)
    m=pg.evaluate("()=>({c:state.customItemsByHalf, n:state.itemCountsByHalf, o:state.itemOrderByHalf, f:state.itemsMigratedV129, lots:state.lots.map(l=>[l.id,l.item,l.half,itemDisplayName(l.item)])})")
    ok('custom 櫛瓜/黃櫛瓜/美人腿 left 上半場 (other customs kept)', m['c']['morning']==['菜X'], m['c'])
    ok('no duplicate custom in 下半場 (they are buttons now)', m['c']['afternoon']==[], m['c'])
    ok('usage counts moved to 下半場', m['n']['afternoon'].get('濕木耳')==6 and m['n']['afternoon'].get('櫛瓜')==1 and '濕木耳' not in m['n']['morning'] and m['n']['morning'].get('高麗菜')==2, m['n'])
    ok('saved 上半場 order drops 濕木耳', m['o']['morning']['大宗']==['高麗菜'], m['o'])
    ok('old lots untouched, show new names', m['lots']==[['X1','濕木耳','morning','黑木耳'],['X2','茭白筍-帶殼','afternoon','筊白筍 帶殼']], m['lots'])
    ok('flag set', m['f'] is True)
    pg.context.close()
    # screenshots: 下半場 picker, large text
    os.makedirs('/workspace/auction-bid-app-notes/shots-v129',exist_ok=True)
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        pg=open_page(b,w,fs,base_state(),url=URL)
        pg.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); render();}"); pg.wait_for_timeout(300)
        pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(x=>x.dataset.name==='筊白筍'); b.scrollIntoView({block:'center'}); document.querySelectorAll('.note-screen .item-btn').forEach(x=>{if(['黑木耳','筊白筍','櫛瓜','黃櫛瓜'].includes(x.dataset.name)) x.style.outline='3px dashed #ff2d55';});}")
        pg.wait_for_timeout(200)
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v129/afternoon-picker-{w}-font{int(fs*100)}.png')
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
