import sys
sys.path.insert(0,'/workspace/auction-bid-app-notes')
from h import base_state, open_page, browser
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8816/'
R=[]
def ok(c,m):
    R.append(c); print(('PASS ' if c else 'FAIL ')+m)
def head(pg):
    return pg.evaluate("""()=>{
      const n=document.querySelector('.note-head .num');
      const keys=[...document.querySelectorAll('.keypad .key')];
      return {
        tag:!!(n&&n.querySelector('.zone-tag')),
        act:n&&n.getAttribute('data-act'),
        txt:(n&&n.textContent||'').replace(/\\s+/g,' ').trim(),
        pre:n&&n.querySelector('.zone-pre')&&n.querySelector('.zone-pre').textContent,
        last:keys.length?keys[keys.length-1].textContent.trim():'',
        lastAct:keys.length?keys[keys.length-1].getAttribute('data-act'):''
      };
    }""")
def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1")

with sync_playwright() as p:
    b=browser(p)
    for w,fs,tag in ((360,1.0,'360'),(412,412/390,'390')):
        # leftover 水果 5區 from before v134 must still be ignored → first digit is 0, not 5
        st=base_state('fruit', lotRegionByHalf={'fruit':'5','morning':'3'})
        pg=open_page(b,w,fs,st,url=URL)
        h=head(pg)
        ok(h['pre']=='0' and not h['tag'] and h['act'] is None and h['last']=='確認' and h['lastAct']=='save',
           f'{tag} 水果：第一碼 0、無選區標、不是選區按鈕、最後一鍵是確認 {h}')
        pg.locator('.note-head .num').click(); pg.wait_for_timeout(200)
        ok(pg.evaluate('modal') is None and pg.locator('.region-sheet').count()==0,
           f'{tag} 點號碼不會開選區')
        # 打 7 再按確認 = 0007 → 存 7
        pg.locator('.keypad .key[data-v="7"]').click(); pg.wait_for_timeout(150)
        ok(pg.evaluate('draftNum')=='0007', f'{tag} 打 7 顯示/草稿是 0007（現 {pg.evaluate("draftNum")}）')
        pg.locator('.keypad .key[data-act="save"]').click(); pg.wait_for_timeout(350)
        lots=pg.evaluate('state.lots.map(l=>({n:l.number,h:l.half,m:l.machineId}))')
        ok(lots and lots[-1]['n']==7 and lots[-1]['h']=='fruit' and lots[-1]['m']=='f1',
           f'{tag} 確認後存成 7／水果 {lots}')
        ok(pg.evaluate('draftNum')=='', f'{tag} 存完草稿清空')
        # 打 73 + 確認 = 73
        pg.locator('.keypad .key[data-v="7"]').click()
        pg.locator('.keypad .key[data-v="3"]').click(); pg.wait_for_timeout(120)
        ok(pg.evaluate('draftNum')=='0073', f'{tag} 打 73 → 0073')
        pg.locator('.keypad .key[data-act="save"]').click(); pg.wait_for_timeout(300)
        lots=pg.evaluate('state.lots.map(l=>l.number)')
        ok(lots[-1]==73, f'{tag} 確認存 73 {lots}')
        # autoSave4：打滿三碼自動存 735
        pg.evaluate('state.autoSave4=true; render()'); pg.wait_for_timeout(80)
        for d in '735':
            pg.locator(f'.keypad .key[data-v="{d}"]').click()
        pg.wait_for_timeout(300)
        lots=pg.evaluate('state.lots.map(l=>l.number)')
        ok(lots[-1]==735 and pg.evaluate('draftNum')=='', f'{tag} 打滿三碼自動存 735 {lots}')
        # ⌫
        pg.evaluate('state.autoSave4=false; render()'); pg.wait_for_timeout(80)
        for d in '12':
            pg.locator(f'.keypad .key[data-v="{d}"]').click()
        pg.locator('.keypad .key[data-act="back"]').click(); pg.wait_for_timeout(120)
        ok(pg.evaluate('draftNum')=='0001', f'{tag} ⌫ 退一碼 0012→0001（現 {pg.evaluate("draftNum")}）')
        # 空確認不存新筆
        n0=pg.evaluate('state.lots.length')
        pg.evaluate('clearDraft(); render()'); pg.wait_for_timeout(80)
        pg.locator('.keypad .key[data-act="save"]').click(); pg.wait_for_timeout(200)
        ok(pg.evaluate('state.lots.length')==n0, f'{tag} 沒打號碼按確認不新增')
        ok(not overflow(pg), f'{tag} 不溢出')
        # 上半場不變：未選區仍是清除、四碼自己打；已選 3 區則確認且前綴 3
        pg.evaluate("()=>{clearDraft(); state.currentHalf='morning'; state.lotRegionByHalf=Object.assign({},state.lotRegionByHalf,{morning:''}); render();}")
        pg.wait_for_timeout(200)
        h=head(pg)
        ok(h['tag'] and h['act']=='region-open' and h['last']=='清除' and h['pre'] in (None,''),
           f'{tag} 上半場未選區：仍是選區標＋清除 {h}')
        pg.evaluate("()=>{state.currentHalf='morning'; state.lotRegionByHalf.morning='3'; clearDraft(); render();}")
        pg.wait_for_timeout(200)
        h=head(pg)
        ok(h['tag'] and h['last']=='確認' and h['pre']=='3', f'{tag} 上半場 3 區：確認、前綴 3 {h}')
        pg.locator('.keypad .key[data-v="7"]').click(); pg.wait_for_timeout(100)
        ok(pg.evaluate('draftNum')=='3007', f'{tag} 上半場 3 區打 7＝3007（現 {pg.evaluate("draftNum")}）')
        # 下半場未選區不變
        pg.evaluate("()=>{clearDraft(); state.currentHalf='afternoon'; state.lotRegionByHalf.afternoon=''; render();}")
        pg.wait_for_timeout(200)
        h=head(pg)
        ok(h['tag'] and h['last']=='清除' and h['act']=='region-open', f'{tag} 下半場未選區仍是選區＋清除 {h}')
        # 兩指上下在水果仍不改「區」（隱含 0 不變、也不開選區）
        pg.evaluate("()=>{clearDraft(); state.currentHalf='fruit'; render();}")
        pg.wait_for_timeout(150)
        ok(pg.evaluate('lotRegion()')=='0', f'{tag} 水果 lotRegion 固定 0')
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v151/fruit-{tag}.png')
        pg.context.close()
    b.close()
print(f'{sum(R)}/{len(R)} passed'); sys.exit(0 if all(R) else 1)
