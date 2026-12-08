import sys
sys.path.insert(0,'/workspace/auction-bid-app-notes')
from h import base_state, open_page, browser
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8816/'
R=[]
def ok(c,m):
    R.append(c); print(('PASS ' if c else 'FAIL ')+m)
def info(pg):
    return pg.evaluate("""()=>{
      const back=document.querySelector('.note-screen .key[data-act="back"]');
      const zero=document.querySelector('.note-screen .key[data-v="0"]');
      const okb=document.querySelector('.note-screen .key.key-ok, .note-screen .key[data-act="save"]');
      if(!back||!zero) return {ok:false};
      const ico=back.querySelector('svg, .ico-svg');
      const br=back.getBoundingClientRect(), zr=zero.getBoundingClientRect(), ir=ico?ico.getBoundingClientRect():null;
      const cs=getComputedStyle(back);
      const img=cs.backgroundImage||'';
      const rgb=(cs.backgroundColor||'').match(/\\d+/g)||[];
      const [R,G,B]=(rgb.concat([0,0,0])).slice(0,3).map(Number);
      const yellowSolid=R>200 && G>180 && B<80;
      const yellowGrad=/255,\s*229,\s*0|#ffe500|#fff36a|#e6c200|linear-gradient/i.test(img);
      const mutedMax=18; // old muted cap
      return {
        ok:true,
        label:back.getAttribute('aria-label')||back.textContent.trim(),
        hasSvg:!!ico,
        yellow: yellowSolid || yellowGrad,
        bg:cs.backgroundColor, img,
        color:cs.color,
        darkIcon: (()=>{const ic=ico&&getComputedStyle(ico).color; const m=(ic||cs.color).match(/\\d+/g)||[]; const [r,g,b]=(m.concat([0,0,0])).slice(0,3).map(Number); return r+g+b<180;})(),
        icoW: ir?ir.width:0, icoH: ir?ir.height:0,
        big: ir && ir.width>=mutedMax*1.55 && ir.height>=mutedMax*1.55 && ir.width<=mutedMax*2.5+8,
        sameSize: Math.abs(br.width-zr.width)<=2 && Math.abs(br.height-zr.height)<=2,
        overflow: ir && (ir.right>br.right+1 || ir.left<br.left-1 || ir.top<br.top-1 || ir.bottom>br.bottom+1),
        pageOverflow: document.documentElement.scrollWidth>document.documentElement.clientWidth+1
      };
    }""")

with sync_playwright() as p:
    b=browser(p)
    for w,fs,tag in ((360,1.0,'360'),(412,412/390,'390'),(412,1.0,'412')):
        for half in ('fruit','morning','afternoon'):
            st=base_state(half)
            if half!='fruit':
                st['lotRegionByHalf']={half:'1' if half=='morning' else '2'}
            pg=open_page(b,w,fs,st,url=URL)
            i=info(pg)
            ok(i.get('ok') and i.get('hasSvg'), f'{tag}/{half} 退格是圖示鍵 {i}')
            ok(i.get('yellow') and i.get('darkIcon'), f'{tag}/{half} 黃底深色圖示（bg={i.get("bg")} color={i.get("color")}）')
            ok(i.get('big'), f'{tag}/{half} 圖示約 1.6–2 倍（{i.get("icoW"):.1f}×{i.get("icoH"):.1f}）' if i.get('icoW') else f'{tag}/{half} 圖示尺寸 {i}')
            ok(i.get('sameSize'), f'{tag}/{half} 按鍵尺寸與 0 鍵相同')
            ok(not i.get('overflow') and not i.get('pageOverflow'), f'{tag}/{half} 圖示與頁面不溢出 {i}')
            if half=='fruit' and tag in ('360','412'):
                pg.evaluate('state.autoSave4=false; render()'); pg.wait_for_timeout(80)
                pg.locator('.keypad .key[data-v="7"]').click()
                pg.locator('.keypad .key[data-v="3"]').click(); pg.wait_for_timeout(100)
                ok(pg.evaluate('draftNum')=='0073', f'{tag} 先打 73')
                pg.locator('.note-screen .key[data-act="back"]').click(); pg.wait_for_timeout(120)
                ok(pg.evaluate('draftNum')=='0007', f'{tag} 退格仍可用（{pg.evaluate("draftNum")}）')
            pg.context.close()
    b.close()
print(f'{sum(R)}/{len(R)} passed'); sys.exit(0 if all(R) else 1)
