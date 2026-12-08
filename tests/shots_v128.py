import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
OUT='/workspace/auction-bid-app/'
names={'must':'mei','watch':'pu','skip':'jiaohuo'}
with sync_playwright() as p:
    b=browser(p)
    pg=open_page(b,360,1.0,base_state())
    pg.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); render();}"); pg.wait_for_timeout(500)
    for v in ('must','watch','skip'):
        pg.click(f'.note-screen .prio-toggle button[data-v="{v}"]'); pg.wait_for_timeout(130)
        mid=pg.evaluate("()=>getComputedStyle(document.querySelector('.note-screen .seg-indicator')).backgroundColor")
        pg.wait_for_timeout(600)
        end=pg.evaluate("()=>{const i=document.querySelector('.note-screen .seg-indicator'); return [i.dataset.v, getComputedStyle(i).backgroundColor, [...document.querySelectorAll('.note-screen .prio-toggle button')].map(b=>getComputedStyle(b).color)]}")
        print(v,'mid',mid,'end',end)
        pg.screenshot(path=OUT+f'screenshot-v128-prio-{names[v]}-360-font100.png')
    pg.context.close()
    pg=open_page(b,320,1.3,base_state())
    pg.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); render();}"); pg.wait_for_timeout(500)
    pg.click('.note-screen .prio-toggle button[data-v="skip"]'); pg.wait_for_timeout(700)
    pg.screenshot(path=OUT+'screenshot-v128-prio-jiaohuo-320-font130.png')
    pg.context.close()
