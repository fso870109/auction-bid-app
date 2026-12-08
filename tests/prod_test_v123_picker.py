# v123/v124 選品項 交貨／零賣 picker test, updated to the v124 rule:
# an item is matched by name AND purpose, so tapping 青江菜 while 交貨 is on adds a NEW 交貨 entry
# (the old v123 expectation "已有的 青江菜 +1 不改用途" bumped the 零賣 entry; that was the bug Frank hit).
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h_prod import *
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
def plans(pg): return pg.evaluate("()=>state.planItems.filter(p=>!p.done).map(p=>[p.text,p.qty,planPurposeOf(p)]).sort()")
def tap(pg,name):
    pg.locator('.plan-add .plan-grid-list .item-btn', has_text=name).first.click(); pg.wait_for_timeout(120)
with sync_playwright() as p:
    b=browser(p); pg=open_page(b,360,1.0,base_state())
    pg.evaluate("()=>{dismissActionToast(); const d=todayStr(); state.planItems=[{id:'P1',text:'青江菜',qty:2,purpose:'retail',forDay:d,done:false,doneOn:'',createdOn:d,doneBy:'',lockCount:0}]; delete state.planAddPurpose; openPlan(); planGridOpen=true; planGridTab='leafy'; render();}"); pg.wait_for_timeout(300)
    ok('switch defaults to 零賣', pg.evaluate("()=>planAddPurpose()")=='retail' and pg.locator('.plan-addpur-seg .retail.on').count()==1)
    tap(pg,'青江菜')
    ok('零賣 on: 青江菜 bumps the 零賣 entry to 3', plans(pg)==[['青江菜',3,'retail']], plans(pg))
    pg.click('.plan-addpur-seg [data-v="delivery"]'); pg.wait_for_timeout(120)
    ok('switch to 交貨 is remembered on this phone', pg.evaluate("()=>planAddPurpose()")=='delivery')
    tap(pg,'青江菜')
    ok('交貨 on: 青江菜 adds a separate 交貨 entry, 零賣 entry untouched', plans(pg)==[['青江菜',1,'delivery'],['青江菜',3,'retail']], plans(pg))
    tap(pg,'青江菜')
    ok('交貨 on again: bumps the 交貨 entry only', plans(pg)==[['青江菜',2,'delivery'],['青江菜',3,'retail']], plans(pg))
    tap(pg,'地瓜葉')
    ok('new item while 交貨 on is 交貨', ['地瓜葉',1,'delivery'] in plans(pg), plans(pg))
    pg.evaluate("()=>{planGridOpen=false; render();}"); pg.wait_for_timeout(200)
    heads=pg.evaluate("()=>[...document.querySelectorAll('.plan-group-head')].map(e=>e.textContent.replace(/\\s+/g,''))")
    ok('備註 list split into 交貨 then 零賣', len(heads)>=2 and heads[0].startswith('交貨') and heads[1].startswith('零賣'), heads)
    ok('交貨 group lists 2 entries, 零賣 1', heads[0]=='交貨2' and heads[1]=='零賣1', heads)
    pg.context.close(); b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
