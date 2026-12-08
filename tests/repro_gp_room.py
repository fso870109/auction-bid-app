# Two phones in the SAME room + global progress, against the LOCAL sync server only.
import sys,time; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
APP=os.environ.get("APP","http://127.0.0.1:8830/")
def cur(pg,mid): return pg.evaluate(f"()=>{{const a=state.progressAnchors.morning['{mid}']; return [currentOf('{mid}','morning'), a&&a.number, a&&!!a.paused]}}")
with sync_playwright() as p:
    b=browser(p)
    A=open_page(b,412,1.0,base_state('morning',syncDisplayName='阿明'),url=APP)
    A.evaluate("()=>createSyncRoom()"); time.sleep(2)
    code=A.evaluate("()=>state.syncRoom"); print('room', bool(code))
    B=open_page(b,412,1.0,base_state('morning',syncDisplayName='阿華'),url=APP)
    B.evaluate(f"()=>joinSyncRoom('{code}',{{hasName:true}})"); time.sleep(3)
    print('B in room:', B.evaluate("()=>!!state.syncRoom && !state.syncPending"), 'status', B.evaluate("()=>typeof syncStatus!=='undefined'?syncStatus:''"))
    res=[]
    for i,mid in enumerate(['m1','m2','m3']*3):
        n={'m1':1100,'m2':3100,'m3':3600}[mid]+i*7
        A.evaluate(f"()=>{{setProgress('{mid}',{n},'morning'); render();}}"); time.sleep(2.5)
        res.append([mid,n,cur(A,mid),cur(B,mid)])
    for r in res: print(r, 'B frozen' if r[3][2] else 'B running')
    time.sleep(30)
    print('+30s', [[m,cur(A,m),cur(B,m)] for m in ('m1','m2','m3')])
    b.close()
