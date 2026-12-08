import sys, re
sys.path.insert(0,'/workspace/auction-bid-app-notes')
from h import base_state, open_page, browser
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8816/'
R=[]
def ok(c,m):
    R.append(c); print(('PASS ' if c else 'FAIL ')+m)
def badge(pg, name=None):
    return pg.evaluate('''(name)=>{
      const btns=[...document.querySelectorAll('.note-screen .item-btn')];
      const hit=name
        ? btns.find(b=>b.dataset.name===name || (b.textContent||'').includes(name))
        : btns.find(b=>b.querySelector('.need-badge'));
      const b=hit && hit.querySelector('.need-badge');
      if(!hit) return {ok:false, n:btns.length};
      if(!b) return {ok:true, has:false, name:hit.dataset.name||'', txt:(hit.textContent||'').trim().slice(0,20)};
      const r=b.getBoundingClientRect(), br=hit.getBoundingClientRect();
      const cs=getComputedStyle(b);
      const rgb=(cs.backgroundColor||'').match(/\\d+/g)||[];
      const [R,G,B]=(rgb.concat([0,0,0])).slice(0,3).map(Number);
      return {
        ok:true, has:true, text:b.textContent.trim(), copied:b.classList.contains('copied'),
        bg:cs.backgroundColor, green: G>R+20 && G>B+20,
        overflow: r.right>br.right+1.5 || r.top<br.top-1.5 || r.bottom>br.bottom+1.5,
        w:Math.round(r.width), h:Math.round(r.height),
        name:hit.dataset.name||'', cls:b.className
      };
    }''', name)
def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1")

with sync_playwright() as p:
    b=browser(p)
    for w,fs,tag in ((360,1.0,'360'),(412,412/390,'390')):
        pg=open_page(b,w,fs,base_state('fruit'),url=URL)
        # pick a visible fruit item, put it on today's 備註
        name=pg.evaluate("""()=>{
          const btn=document.querySelector('.note-screen .item-btn[data-act="pick-item"], .note-screen .item-btn[data-act="pick-crop"]');
          return btn && (btn.dataset.name||'');
        }""")
        ok(bool(name), f'{tag} 找到可見品項 {name}')
        pg.evaluate('''(name)=>{
          const d=todayStr();
          state.planItems=[];
          addOrBumpPlanItem(name,'today',{qty:1,explicit:true});
          state.lots=[];
          if (typeof planAssignCache!=='undefined') planAssignCache=null;
          render();
        }''', name)
        pg.wait_for_timeout(250)
        b0=badge(pg, name)
        ok(b0.get('has') and b0.get('text','').startswith('差') and not b0.get('copied'),
           f'{tag} 沒抄時是差N（{b0}）')
        ok(not b0.get('overflow'), f'{tag} 差N 不溢出格子 {b0}')
        # 同步進來的抄號（太太抄的）也算
        pg.evaluate('''(name)=>{
          state.lots=[{
            id:'SYNC1', day:state.day, half:state.currentHalf, machineId:'f1',
            number:12, item:name, status:'pending', priority:'watch', qty:1,
            createdAt:1, by:'太太'
          }];
          if (typeof planAssignCache!=='undefined') planAssignCache=null;
          render();
        }''', name)
        pg.wait_for_timeout(250)
        b1=badge(pg, name)
        ok(b1.get('has') and b1.get('text')=='已抄' and b1.get('copied') and b1.get('green'),
           f'{tag} 有同步抄號顯示綠色已抄（{b1}）')
        ok(not b1.get('overflow'), f'{tag} 已抄 不溢出格子 {b1}')
        # 大小跟差N差不多
        ok(abs((b1.get('h') or 0)-(b0.get('h') or 0))<=2, f'{tag} 已抄高度跟差N一致 {b0.get("h")} vs {b1.get("h")}')
        # 別的場次的抄號不算
        pg.evaluate('''(name)=>{
          state.lots=[{
            id:'OTH', day:state.day, half:'morning', machineId:'m1',
            number:1010, item:name, status:'pending', priority:'watch', qty:1, createdAt:1
          }];
          if (typeof planAssignCache!=='undefined') planAssignCache=null;
          render();
        }''', name)
        pg.wait_for_timeout(200)
        b2=badge(pg, name)
        ok(b2.get('has') and b2.get('text','').startswith('差') and not b2.get('copied'),
           f'{tag} 別場次抄號不算、仍是差N（{b2}）')
        # 打到後消失
        pg.evaluate('''(name)=>{
          state.lots=[{
            id:'WON1', day:state.day, half:state.currentHalf, machineId:'f1',
            number:12, item:name, status:'won', priority:'watch', qty:1, createdAt:1, by:'太太'
          }];
          if (typeof planAssignCache!=='undefined') planAssignCache=null;
          render();
        }''', name)
        pg.wait_for_timeout(250)
        b3=badge(pg, name)
        ok(b3.get('ok') and not b3.get('has'), f'{tag} 打到後標記消失（{b3}）')
        # 本機抄號 pending → 已抄
        pg.evaluate('''(name)=>{
          state.lots=[{
            id:'ME1', day:state.day, half:state.currentHalf, machineId:'f1',
            number:8, item:name, status:'pending', priority:'watch', qty:1, createdAt:2
          }];
          if (typeof planAssignCache!=='undefined') planAssignCache=null;
          render();
        }''', name)
        pg.wait_for_timeout(200)
        b4=badge(pg, name)
        ok(b4.get('text')=='已抄' and b4.get('green'), f'{tag} 自己抄的也是已抄（{b4}）')
        ok(not overflow(pg), f'{tag} 頁面不溢出')
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v152/copied-{tag}.png')
        pg.context.close()
    b.close()
print(f'{sum(R)}/{len(R)} passed'); sys.exit(0 if all(R) else 1)
