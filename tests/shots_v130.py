import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
D='/workspace/auction-bid-app-notes/shots-v130/'; os.makedirs(D,exist_ok=True)
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        for tag,reg in (('none',''),('zone1','1'),('zone3','3')):
            for ver,url in (('v130',URL),('v129',"http://127.0.0.1:8825/")):
                if ver=='v129' and tag=='none': continue
                pg=open_page(b,w,fs,base_state('morning'),url=url)
                pg.evaluate(f"()=>{{state.lotRegionByHalf={{morning:'{reg}'}}; dismissActionToast(); render();}}"); pg.wait_for_timeout(300)
                pg.screenshot(path=D+f'morning-{tag}-{ver}-{w}-font{int(fs*100)}.png'); pg.context.close()
    b.close()
