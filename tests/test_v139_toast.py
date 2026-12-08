# v139: slim 復原 toast. Shots + geometry on 抄號 / 拍賣中 / 備註 at 412@100 and 320@130.
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
URL=os.environ.get('URL_OVERRIDE',URL)
TAG=os.environ.get('TAG','after')
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v139')
CHECK=os.environ.get('CHECK','1')=='1'
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
GEO="""()=>{const t=document.getElementById('toast'); const r=t.getBoundingClientRect(); const s=t.querySelector('span'); const b=t.querySelector('button');
  const cs=getComputedStyle(t);
  const under=[...document.querySelectorAll('#app button, #app [data-act]')].filter(e=>!t.contains(e)).map(e=>[e,e.getBoundingClientRect()]).filter(([e,q])=>q.width>0&&q.height>0&&q.bottom>r.top&&q.top<r.bottom&&q.right>r.left&&q.left<r.right);
  // a tap in the toast body (away from 復原) must reach the button underneath
  const bb=t.querySelector('button'); const br=bb?bb.getBoundingClientRect():null;
  // compare what a tap hits with the toast shown vs. hidden, on a grid over the toast (outside 復原)
  const pts=[]; for(let y=r.top+3; y<r.bottom-2; y+=7) for(let x=r.left+3; x<r.right-3; x+=9) if(!br||x<br.left-1||x>br.right+1||y<br.top-1||y>br.bottom+1) pts.push([x,y]);
  const shown=pts.map(([x,y])=>document.elementFromPoint(x,y));
  const vis=t.style.visibility; t.style.visibility='hidden'; const base=pts.map(([x,y])=>document.elementFromPoint(x,y)); t.style.visibility=vis;
  const pass=pts.map((_,i)=>shown[i]===base[i]);
  return {h:Math.round(r.height), top:Math.round(r.top), w:Math.round(r.width), font:s?parseFloat(getComputedStyle(s).fontSize):0, lines:s?Math.round(s.getBoundingClientRect().height/parseFloat(getComputedStyle(s).lineHeight||'24')):0,
    spanFull: s? s.scrollWidth<=s.clientWidth+1 : true, text:s?s.textContent:'',
    btnH:b?Math.round(b.getBoundingClientRect().height):0, btnW:b?Math.round(b.getBoundingClientRect().width):0, btnFont:b?parseFloat(getComputedStyle(b).fontSize):0,
    btnHit: b? (()=>{const q=b.getBoundingClientRect(); const h=document.elementFromPoint(q.left+q.width/2,q.top+q.height/2); return h===b||b.contains(h);})() : false,
    under: under.length, passAll: pass.every(Boolean), pe: cs.pointerEvents};}"""
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        for screen in ('note','live','plan'):
            st=base_state('morning')
            pg=open_page(b,w,fs,st,url=URL)
            ver=pg.evaluate('APP_VERSION')
            if screen=='live':
                pg.evaluate("()=>{state.tab='live'; render();}")
            elif screen=='plan':
                pg.evaluate("()=>{ if (typeof openPlan==='function') openPlan(); else { state.tab='note'; showPlan=true; } render(); }")
            pg.wait_for_timeout(400)
            pg.evaluate("()=>{ offerUndo({kind:'test'}, '1097　已設為現在進度'); }")
            pg.wait_for_timeout(400)
            g=pg.evaluate(GEO)
            print(f'   {TAG} {ver} {tag} {screen}: {g}')
            pg.screenshot(path=f'{SH}/{TAG}-{screen}-{w}-font{int(fs*100)}.png')
            if CHECK:
                if screen=='note':
                    ok(f'{tag} 抄號: 復原 toast slim (<=52px, was ~80+)', g['h']<=52, g)
                ok(f'{tag} {screen}: text large (>=17px) and fully shown', g['font']>=17 and g['spanFull'], g)
                ok(f'{tag} {screen}: 復原 big enough (>=40px tall, >=64 wide) and tappable', g['btnH']>=40 and g['btnW']>=64 and g['btnHit'], g)
                ok(f'{tag} {screen}: taps on the rest of the toast reach the buttons underneath', g['passAll'], g)
            # tap 復原 works
            if CHECK:
                pg.click('#toast button'); pg.wait_for_timeout(300)
                ok(f'{tag} {screen}: 復原 tap runs undo (復原 toast gone)', pg.evaluate("()=>!toastAction"))
            pg.context.close()
        # a plain toast (teammate 備註 / 全體進度 style) stays the slim top bar
        pg=open_page(b,w,fs,base_state('morning'),url=URL)
        pg.evaluate("()=>{ toast('老婆 新增備註：高麗菜 3'); }"); pg.wait_for_timeout(300)
        g=pg.evaluate(GEO); print(f'   {TAG} {tag} plain: {g}')
        pg.screenshot(path=f'{SH}/{TAG}-plain-{w}-font{int(fs*100)}.png')
        if CHECK: ok(f'{tag} plain toast still the slim top bar (<=36px)', g['h']<=36, g)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
