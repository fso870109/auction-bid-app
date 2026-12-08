import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
WANT={'must':'rgb(255, 92, 26)','watch':'rgb(255, 229, 0)','skip':'rgb(47, 98, 232)'}
TXT={'must':'rgb(26, 10, 0)','watch':'rgb(17, 17, 17)','skip':'rgb(255, 255, 255)'}
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((360,1.0),(320,1.3)):
        geo=[]
        for url in ("http://127.0.0.1:8825/",URL):
            pg=open_page(b,w,fs,base_state(),url=url)
            pg.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); render();}"); pg.wait_for_timeout(400)
            geo.append(pg.evaluate("()=>[...document.querySelectorAll('.note-screen .prio-toggle, .note-screen .prio-toggle button, .note-screen .keypad')].map(e=>{const r=e.getBoundingClientRect(); return [r.x,r.y,r.width,r.height].map(Math.round).join(',')})"))
            if url==URL:
                for v in ('must','watch','skip'):
                    pg.click(f'.note-screen .prio-toggle button[data-v="{v}"]'); pg.wait_for_timeout(120)
                    mid=pg.evaluate("()=>getComputedStyle(document.querySelector('.note-screen .seg-indicator')).backgroundColor")
                    pg.wait_for_timeout(600)
                    r=pg.evaluate(f"()=>{{const i=document.querySelector('.note-screen .seg-indicator'); const on=document.querySelector('.note-screen .prio-toggle button[data-v=\"{v}\"]'); const bi=getComputedStyle(i).backgroundImage; return [getComputedStyle(i).backgroundColor, getComputedStyle(on).color, bi.includes('gradient'), state.lastPriority||'']}}")
                    ok(f'{w}@{int(fs*100)} {v}: pill {WANT[v]} with gradient, text {TXT[v]}', r[0]==WANT[v] and r[1]==TXT[v] and r[2], r)
                    ok(f'{w}@{int(fs*100)} {v}: color fades (mid-animation differs from the end color)', mid!=WANT[v], mid)
                others=pg.evaluate("()=>[...document.querySelectorAll('.note-screen .prio-toggle button:not(.on)')].map(b=>getComputedStyle(b).color)")
                ok(f'{w}@{int(fs*100)} unpicked keep their own tint (美 orange, 普 yellow)', others==['rgb(255, 154, 110)','rgb(255, 240, 122)'], others)
            pg.context.close()
        ok(f'{w}@{int(fs*100)} 美/普/交貨 + keypad sizes/positions identical to v127', geo[0]==geo[1], geo)
    # the 抄號 colors must be the 拍賣中 chip colors (read live from the 拍賣中 screen)
    pg=open_page(b,360,1.0,base_state())
    live=pg.evaluate("""()=>{state.currentHalf='afternoon'; const d=state.day; state.lots=['must','watch','skip'].map((p,i)=>({id:'L'+i,day:d,half:'afternoon',machineId:'a3',number:2001+i,status:'pending',priority:p,qty:1,createdAt:i})); state.tab='live'; dismissActionToast(); render(); }""")
    pg.wait_for_timeout(600)
    live=pg.evaluate("""()=>{ const o={}; for(const p of ['must','watch','skip']){const t=document.querySelector('.lot-cell.prio-'+p+' .prio-tag'); o[p]=[getComputedStyle(t).backgroundColor,getComputedStyle(t).color];} return o;}""")
    pg.evaluate("()=>{state.tab='note'; render();}"); pg.wait_for_timeout(400)
    for v in ('must','watch','skip'):
        pg.click(f'.note-screen .prio-toggle button[data-v="{v}"]'); pg.wait_for_timeout(600)
        r=pg.evaluate(f"()=>[getComputedStyle(document.querySelector('.note-screen .seg-indicator')).backgroundColor, getComputedStyle(document.querySelector('.note-screen .prio-toggle button[data-v=\"{v}\"]')).color]")
        ok(f'{v}: 抄號 pill + text = 拍賣中 chip {live[v]}', r==live[v], r)
    pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
