import sys,os; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
TAG=sys.argv[1]; URL=os.environ.get('URL_OVERRIDE',URL)
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        pg=open_page(b,w,fs,base_state('fruit'),url=URL); pg.evaluate("()=>{dismissActionToast(); render();}"); pg.wait_for_timeout(300)
        pg.screenshot(path=f'shots-v134/{TAG}-fruit-{w}@{int(fs*100)}.png')
        pg.evaluate("()=>{typeDigit('5');typeDigit('0');typeDigit('0');}"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'shots-v134/{TAG}-fruit-typed-{w}@{int(fs*100)}.png')
        pg.context.close()
    b.close()
