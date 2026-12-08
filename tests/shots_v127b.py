import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
OUT='/workspace/auction-bid-app/'
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((360,1.0),(320,1.3)):
        tag=f"{w}-font{int(fs*100)}"
        pg=open_page(b,w,fs,base_state())
        pg.evaluate("()=>{state.currentHalf='afternoon'; state.lots=[]; state.lotRegionByHalf={}; dismissActionToast(); render();}"); pg.wait_for_timeout(400)
        pg.screenshot(path=OUT+f'screenshot-v127-note-noregion-{tag}.png')
        pg.click('.note-screen .zone-btn'); pg.wait_for_timeout(250); pg.click('.zone-choice[data-v="5"]'); pg.wait_for_timeout(200)
        pg.evaluate("()=>dismissActionToast()"); pg.wait_for_timeout(400)
        pg.screenshot(path=OUT+f'screenshot-v127-note-5region-{tag}.png')
        print(tag, pg.evaluate("()=>{const z=document.querySelector('.zone-btn').getBoundingClientRect(), t=document.querySelector('.note-prio-row .prio-toggle').getBoundingClientRect(); return [lotRegion(), Math.round(z.width), Math.round(z.height), Math.round(t.width), Math.round(t.height)]}"))
        pg.context.close()
