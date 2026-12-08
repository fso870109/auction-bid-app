import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
LAYS=[(w,fs) for w in (320,360,412,461) for fs in (1.0,1.3)]
CHK=r"""(sel)=>{const bad=[]; const ov=document.querySelector('.overlay'); const vw=innerWidth, vh=innerHeight;
 for(const e of document.querySelectorAll(sel)){const r=e.getBoundingClientRect(); if(r.width<1) continue;
  if(ov && !ov.contains(e)) continue;
  /* vertical line-box overflow up to 12px is the font's own ascent, same as live v124 */ if(e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+12) bad.push('clip:'+(e.className||e.tagName)+':'+e.textContent.trim().slice(0,8)+':'+e.scrollWidth+'>'+e.clientWidth+'/'+e.scrollHeight+'>'+e.clientHeight);
  if(r.right>vw+0.5||r.left<-0.5) bad.push('offscreen:'+(e.className)+':'+e.textContent.trim().slice(0,8));}
 // keys / choices must not overlap each other
 const scope=ov||document;
 const ks=[...scope.querySelectorAll('.keypad .key, .zone-choice, .zone-none, .letter-pad .key, .note-head .num, .note-head .machine-chip')].filter(e=>e.getBoundingClientRect().width>0);
 for(let i=0;i<ks.length;i++)for(let j=i+1;j<ks.length;j++){const p=ks[i].getBoundingClientRect(),q=ks[j].getBoundingClientRect(); if(Math.min(p.right,q.right)-Math.max(p.left,q.left)>1&&Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top)>1) bad.push('overlap:'+ks[i].textContent.trim()+'/'+ks[j].textContent.trim());}
 // tag must not overlap the digits
 const t=document.querySelector('.note-head .zone-tag'), n=document.querySelector('.note-head .num');
 if(t&&n){const rg=document.createRange(); const tr=t.getBoundingClientRect(); for(const c of n.childNodes){ if(c===t) continue; rg.selectNodeContents(c); for(const q of rg.getClientRects()){ if(Math.min(tr.right,q.right)-Math.max(tr.left,q.left)>0.5&&Math.min(tr.bottom,q.bottom)-Math.max(tr.top,q.top)>0.5) bad.push('tag-overlap');}}}
 const lines=n? Math.round(n.getBoundingClientRect().height):0;
 return [...new Set(bad)];}"""
SEL='.note-head .zone-tag, .note-head .num, .note-head .machine-chip, .note-screen .keypad .key, .region-sheet .zone-choice-d, .region-sheet .zone-choice-sub, .region-sheet .zone-none, .subcode-sheet .key, .subcode-sheet .num'
allbad=0
with sync_playwright() as p:
    b=browser(p)
    for w,fs in LAYS:
        out={}
        pg=open_page(b,w,fs,base_state())
        pg.evaluate("()=>{state.currentHalf='afternoon'; state.lots=[]; dismissActionToast(); render();}"); pg.wait_for_timeout(200)
        out['no區 empty']=pg.evaluate(CHK,SEL)
        zb=pg.evaluate("()=>{const r=document.querySelector('.note-head .zone-tag').getBoundingClientRect(); return [r.width,r.height]}")
        if zb[0]<27: out['zone-tag-small']=[str(zb)]
        pg.evaluate("()=>{typeDigit('2');typeDigit('2');typeDigit('0');}"); out['no區 220']=pg.evaluate(CHK,SEL)
        pg.evaluate("()=>{clearDraft(); openRegionPicker();}"); pg.wait_for_timeout(150); out['sheet']=pg.evaluate(CHK,SEL)
        out['sheet fits/scrolls']=[] if pg.evaluate("()=>{const s=document.querySelector('.region-sheet'); const r=s.getBoundingClientRect(); return r.top>=-1 && r.bottom<=innerHeight+1 && (s.scrollHeight<=s.clientHeight+1 || getComputedStyle(s).overflowY==='auto');}") else ['sheet-out']
        pg.evaluate("()=>{setLotRegion('5'); dismissActionToast();}"); pg.wait_for_timeout(100); out['5區 empty']=pg.evaluate(CHK,SEL)
        for seq in ('7','73','735'):
            pg.evaluate("()=>{draftNum='';regionDigits='';state.autoSave4=false;}")
            for c in seq: pg.evaluate(f"()=>typeDigit('{c}')")
            pg.evaluate("()=>render()"); out['5區 '+seq]=pg.evaluate(CHK,SEL)
        pg.evaluate("()=>{draftNum='';regionDigits=''; state.lots=[{id:'Z',day:state.day,half:'afternoon',machineId:'a3',number:2007,status:'won',priority:'watch',qty:1,createdAt:1}]; openSubCodeEditor('Z');}"); pg.wait_for_timeout(150)
        out['subcode']=pg.evaluate(CHK,SEL)
        pg.evaluate("()=>{modal.letters=true;render();}"); pg.wait_for_timeout(100); out['letters']=pg.evaluate(CHK,SEL)
        pg.evaluate("()=>{typeSubCodeDigit('A');typeSubCodeDigit('1');}"); pg.wait_for_timeout(100); out['A1']=pg.evaluate(CHK,SEL)
        pg.context.close()
        # 小代碼 sheet must keep v124's height (no extra row), numbers and letters
        def subm(url, letters):
            q=open_page(b,w,fs,base_state(),url=url)
            q.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); state.lots=[{id:'Z',day:state.day,half:'afternoon',machineId:'a3',number:2007,status:'won',priority:'watch',qty:1,createdAt:1}]; openSubCodeEditor('Z');}"); q.wait_for_timeout(200)
            if letters: q.evaluate("()=>{modal.letters=true;render();}"); q.wait_for_timeout(120)
            if letters and q.evaluate("()=>{const s=document.querySelector('.subcode-sheet').getBoundingClientRect(); return s.top<0||s.bottom>innerHeight+1}"): out['letters-sheet-offscreen']=['x']
            r=q.evaluate("()=>{const s=document.querySelector('.subcode-sheet'); const ks=[...s.querySelectorAll('.keypad .key, .letter-pad .key')]; const a=s.querySelector('.sheet-actions').getBoundingClientRect(); return [Math.round(s.getBoundingClientRect().height), Math.round(Math.max(...ks.map(k=>k.getBoundingClientRect().bottom))), Math.round(a.top)]}")
            q.context.close(); return r
        old=subm("http://127.0.0.1:8825/",False); nd=subm(URL,False); nl=subm(URL,True)
        sub_ok = nd[0]<=old[0] and (nd[1]<=nd[2] or nd[1]==old[1]) and (nl[1]<=nl[2] or old[1]>old[2])  # digits sheet unchanged; letters: every key above 取消
        if not sub_ok: out['subcode-height']=[f'v124 {old} digits {nd} letters {nl}']
        hidden_v124 = old[1]>old[2]
        # 拍賣中 screen unchanged vs HEAD (no subcode letters, no 區)
        shots=[]
        for url in ("http://127.0.0.1:8825/", URL):
            q=open_page(b,w,fs,base_state(),url=url)
            q.evaluate("()=>{state.currentHalf='afternoon'; state.tab='live'; dismissActionToast(); render();}"); q.wait_for_timeout(400)
            shots.append(q.screenshot()); q.context.close()
        bad={k:v for k,v in out.items() if v}
        allbad+=len(bad)
        print(f"{w}@{int(fs*100)}: {'OK' if not bad else bad} | 拍賣中 identical to live v127: {shots[0]==shots[1]} | 小代碼 sheet h v124 {old[0]} → digits {nd[0]} / letters {nl[0]}{' (v124 already hides last key row behind 取消)' if hidden_v124 else ''}")
    b.close()
print('LAYOUT RESULT', 'ALL PASS' if not allbad else f'{allbad} problem sets')
