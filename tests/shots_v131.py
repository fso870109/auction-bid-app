import sys,os; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
D='/workspace/auction-bid-app-notes/shots-v131/'; os.makedirs(D,exist_ok=True)
MARK="""()=>{document.querySelectorAll('.item-btn .var-n, .plan-var-nudge .var-hit').forEach(e=>{e.style.outline='2px solid #ff2d55'; e.style.background='rgba(255,45,85,.35)';});}"""
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        for ver,url in (('before-v130',"http://127.0.0.1:8825/"),('after-v131',URL)):
            pg=open_page(b,w,fs,base_state('afternoon'),url=url)
            pg.evaluate("()=>{dismissActionToast(); render(); const b=document.querySelector('.note-screen .item-btn[data-name=\"南瓜\"]'); b.scrollIntoView({block:'start'}); const l=document.querySelector('.note-screen .item-pick'); l.scrollTop-=8;}"); pg.wait_for_timeout(250)
            pg.screenshot(path=D+f'note-{ver}-{w}-font{int(fs*100)}.png')
            if ver.startswith('after'):
                pg.evaluate(MARK); pg.wait_for_timeout(100); pg.screenshot(path=D+f'note-after-v131-hitarea-{w}-font{int(fs*100)}.png')
            pg.evaluate("()=>{openPlan(); planGridOpen=true; planGridTab='gourd'; render(); const b=document.querySelector('.plan-add .item-btn[data-name=\"南瓜\"]'); b.scrollIntoView({block:'center'});}"); pg.wait_for_timeout(300)
            pg.screenshot(path=D+f'plan-{ver}-{w}-font{int(fs*100)}.png')
            if ver.startswith('after'):
                pg.evaluate(MARK); pg.wait_for_timeout(100); pg.screenshot(path=D+f'plan-after-v131-hitarea-{w}-font{int(fs*100)}.png')
            pg.context.close()
    b.close()
