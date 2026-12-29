"""Monthly chase card update. Looks up card prices and rebuilds the dividers whose top cards changed.

python tools/chase/update.py            look up prices, rebuild what changed
python tools/chase/update.py --all DIR  rebuild every divider into DIR (for comparing), change nothing else
Needs Chrome, Node, and: pip install pillow pypdfium2
Prices come from tcgcsv.com, a daily copy of TCGplayer's public prices. If any check fails, nothing is written.
"""
import datetime,html,json,os,re,shutil,subprocess,sys,tempfile,time,urllib.request
import pypdfium2 as pdfium
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(os.path.dirname(HERE)); STATE=os.path.join(HERE,'state.json')
E=html.escape
def get(u):
    for k in range(4):
        try:
            time.sleep(.15); r=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'tcg-tools-chase-update/1.0'}),timeout=60))
            assert r['success']; return r['results']
        except Exception as e:
            if k==3: raise
            print('retrying',u,e); time.sleep(5*(k+1))

# ---- names, as printed on the dividers
def nm(s):
    s=s.replace('Eustass"Captain"Kid','Kid'); s=re.sub(r'^.*\((\w[\w. ]*)\)$',r'\1',s); s=re.sub(r'^.*\.D\.','',s); return re.sub(r'\.(?=\S)',' ',s)
def short(s,n=17): return s if len(s)<=n or '&' in s or 'Gum-Gum' in s else 'All Sunday' if s=='Ms. All Sunday' else s.split()[-1]
TAGS=(('SPR','special leader'),('Manga','manga art'),('Signature','gold signature'),('Red Super','red super alt'),('Super Leader','super leader'),('Super Alt','super alt art'),('Super-Alt','super alt art'),('Wanted','wanted poster'),('(SP) (Gold)','gold SP'),('(SP) (Silver)','silver SP'),('SP)','SP'),('(TR','treasure'),('Gold Stamped','gold stamped'),('Alternate Art) (Gold','gold alt art'),('Heroine Leader','heroine leader'),('Pandaman','Pandaman art'),('Alternate','alt art'),('Parallel','alt art'),('Jolly','Jolly Roger foil'),('Pirate Foil','pirate foil'),('Full Art','full art'),('Textured','textured foil'),('Reprint','reprint'))
tag=lambda n:next((v for k,v in TAGS if k in n),'')
ALIAS={('prb02','OP09-078','alt art'):'manga',**{('eb02',c,'SP'):'special leader' for c in('OP05-001','OP06-001','OP06-021','OP06-022','OP07-001','OP07-038','OP08-001')}}
SKIP=('Dash Pack','Jumbo','Prerelease','Pre-Release','Staff','Winner','Judge','Box Topper','Regional','Championship','Finalist','Tournament','Top 64','Top 32','Top 16','Top 8','Participa')

def pokemon(card,s,set_):
    a=card['num'].split('/')[0]; k=str(int(a)) if a.isdigit() else a
    if 'RGB' in card['num']: return 'Mew (RGB rare)','R, G, B'
    if s=='cel25' and a=='025': return 'Mew (gold)','025/025'
    if card['group'] in(2931,24837): return re.sub(r' - \S+/\S+$','',re.sub(r' \(.*?\)','',card['name'])).replace(' Star',' ★'),card['num']
    return tuple(set_['cards'][k]) if k in set_['cards'] else None
def onepiece(card,s,set_):
    code=card['num']; own=s.upper()
    if code not in set_['cards']: return None
    t=tag(card['name']); t=ALIAS.get((s,code,t),t); n=code[-3:] if code.startswith(own) else code; a=short(nm(set_['cards'][code]))
    if len(a+t+n)>22: a=short(a,10)
    if len(a+t+n)>28: t=t.replace(' art','')
    return a+(f' ({t})' if t else ''),n

def lookup(game,d,old,cur):
    """Top 3 cards per set by market price (what people really paid).
    - A card with only an asking price, or none, can keep the spot it has but can't take a new one.
    - A price that more than triples in a month has to still be there next month before it counts.
    - A new card has to beat one already on the divider by 10%, so near ties don't keep swapping."""
    label=pokemon if game=='pokemon' else onepiece; rows={};seen={}
    for s,set_ in d['sets'].items():
        cards=[]
        for g in set_['groups']:
            P={}
            for x in get(f"https://tcgcsv.com/tcgplayer/{d['category']}/{g}/prices"): P[x['productId']]=max(x['marketPrice'] or 0,P.get(x['productId'],0))
            for x in get(f"https://tcgcsv.com/tcgplayer/{d['category']}/{g}/products"):
                n=next((e['value'] for e in x['extendedData'] if e['name']=='Number'),None)
                if n and not any(k in x['name'] for k in SKIP): cards.append(dict(id=str(x['productId']),name=x['name'],num=n.strip(),group=g,price=P.get(x['productId'],0)))
        sold=sum(c['price']>0 for c in cards); assert sold>=20,f'{game} {s}: only {sold} priced cards'
        was=old.get(s,{}); now=[tuple(x) for x in cur[s]]; best={}
        for c in cards:
            v=c['price']; o=was.get(c['id'])
            if was and v>3*(o or min(was.values())): print('waiting a month:',game,s,c['name'],v,'was',o); v=o or 0
            q=label(c,s,set_)
            if q and v>best.get(q,0): best[q]=v
        listed={label(c,s,set_) for c in cards}
        keep={q:i for i,q in enumerate(now) if q in listed and not best.get(q)}   # on the divider, no recent sale: stays put
        if keep: print('no recent sale, kept:',game,s,list(keep))
        top=sorted((q for q in best if q not in keep),key=lambda q:-best[q]*(1.1 if q in now else 1))[:3]
        for q,i in sorted(keep.items(),key=lambda x:x[1]): top.insert(i,q)
        top=top[:3]
        if set(top)==set(now[:3]) and not any(best.get(y,0)>1.1*best.get(x,0)>0 for i,x in enumerate(now) for y in now[i+1:]): top=now[:3]   # same cards, near tie: same order
        assert len(top)==3,f'{game} {s}: {top}'
        rows[s]=[list(q) for q in top]; seen[s]={c['id']:c['price'] for c in sorted(cards,key=lambda c:-c['price'])[:15]}
    return rows,seen

FIT='''<script>addEventListener("load",()=>document.fonts.ready.then(()=>{const o=[];document.querySelectorAll(".pg").forEach(p=>{const t=[...p.querySelectorAll("h3")].find(h=>h.textContent==="Chase cards").nextElementSibling,b=t.parentNode;let z=7.5;
const over=()=>{const c=b.getBoundingClientRect(),q=getComputedStyle(b);return t.getBoundingClientRect().right>c.right-parseFloat(q.paddingRight)+.6};while(over()&&z>5.6){z-=.2;t.style.fontSize=z+"pt";t.querySelectorAll("small").forEach(s=>s.style.fontSize=(z-.5)+"pt")}
const room=(p.getBoundingClientRect().bottom-t.getBoundingClientRect().bottom)/96;o.push((over()||room<.05?"BAD":"ok")+" "+p.dataset.s+" "+z.toFixed(1)+"pt room "+room.toFixed(2))});const e=document.createElement("pre");e.id="chk";e.style.display="none";e.textContent=o.join("\\n");document.body.append(e)}))</script>'''
SPLIT='''const fs=require('fs'),{PDFDocument}=require(process.argv[2]);(async()=>{const[,,,src,out,...ids]=process.argv,s=await PDFDocument.load(fs.readFileSync(src));if(s.getPageCount()!==2*ids.length)throw Error('pages '+s.getPageCount());for(let i=0;i<ids.length;i++){const d=await PDFDocument.create();for(const p of await d.copyPages(s,[2*i,2*i+1]))d.addPage(p);fs.writeFileSync(`${out}/pdf/${ids[i]}.pdf`,await d.save())}})().catch(e=>{console.error(e);process.exit(1)})'''
def chrome():
    for c in(os.environ.get('CHROME'),r'C:\Program Files\Google\Chrome\Application\chrome.exe',shutil.which('google-chrome'),shutil.which('chrome')):
        if c and os.path.exists(c): return c
    raise SystemExit('Chrome not found')
def render(d,rows,ids,out):
    """Builds pdf/ and img/ for these sets into out, and checks each one."""
    os.makedirs(out+'/pdf',exist_ok=True); os.makedirs(out+'/img',exist_ok=True); tmp=tempfile.mkdtemp(); body=''
    for s in ids:
        for w in('up','side'):
            r=''.join(f'<tr><td>{re.sub(r" [(](.*)[)]$",r" <small>(\1)</small>",E(a)) if d["category"]==68 else E(a)}<td>{E(b)}' for a,b in rows[s][:d['sets'][s][w+'_n']])
            body+=d['sets'][s][w].replace('{{CHASE}}',r).replace('<div class="pg ',f'<div data-s="{s}-{w}" class="pg ',1)
    shutil.copytree(HERE+'/img',tmp+'/img'); open(tmp+'/p.html','w',encoding='utf8').write(f'<!doctype html><meta charset=utf-8><title>d</title><style>{d["css"]}</style><body>{body}{FIT}</body>')
    u='file:///'+tmp.replace('\\','/')+'/p.html'; run=lambda k,*a:subprocess.run([chrome(),'--headless','--disable-gpu','--user-data-dir='+tmp+'/'+k,'--virtual-time-budget=15000',*a,u],capture_output=True,timeout=240)
    dom=run('a','--dump-dom').stdout.decode('utf8'); chk=re.search(r'<pre id="chk"[^>]*>(.*?)</pre>',dom,re.S)[1].split('\n'); assert len(chk)==2*len(ids); bad=[c for c in chk if c.startswith('BAD')]; assert not bad,bad
    small=[c for c in chk if not ' 7.5pt' in c]; print('shrunk to fit:',small) if small else None
    run('b','--no-pdf-header-footer','--print-to-pdf='+tmp+'/d.pdf')
    raw=open(tmp+'/d.pdf','rb').read(); assert b'SegoeUI' in raw and ('class="nm"' not in body or d['category']!=68 or b'Oswald' in raw),'a font is missing'   # finished art tops have no lettering of their own
    open(tmp+'/split.js','w').write(SPLIT); subprocess.run(['node',tmp+'/split.js',ROOT+'/dividers/lib/pdf-lib.min.js',tmp+'/d.pdf',out,*ids],check=True)
    for s in ids:
        p=pdfium.PdfDocument(f'{out}/pdf/{s}.pdf'); assert len(p)==2
        for i,(w,size) in enumerate((('up',(180,306)),('side',(252,234)))):
            assert all(abs(a-b)<1 for a,b in zip(p[i].get_size(),size)),(s,w,p[i].get_size()); t=p[i].get_textpage().get_text_range()
            for a,b in rows[s][:d['sets'][s][w+'_n']]: assert b in t,(s,w,b,'missing from PDF')
            assert 'Chase cards' in t; p[i].render(scale=150/72).to_pil().convert('RGB').save(f'{out}/img/{s}-{w}.webp',quality=80,method=4)
        p.close()
    shutil.rmtree(tmp,ignore_errors=True)

def current(g,d,st):
    """What each divider says now: the last update, or the original design for a set that was just added."""
    r=st.get(g,{}).get('rows',{}); return {s:r.get(s) or [[html.unescape(x) for x in q] for q in v['rows']] for s,v in d['sets'].items()}

def main():
    st=json.load(open(STATE,encoding='utf8')) if os.path.exists(STATE) else {}
    D={g:json.load(open(f'{HERE}/{g}.json',encoding='utf8')) for g in('pokemon','onepiece')}
    if '--all' in sys.argv:
        out=sys.argv[sys.argv.index('--all')+1]
        for g,d in D.items(): render(d,current(g,d,st),list(d['sets']),f'{out}/{g}')
        return
    new={};todo=[];log=[]
    for g,d in D.items():
        o=st.get(g,{}); cur=current(g,d,st); rows,seen=lookup(g,d,o.get('prices',{}),cur); new[g]=dict(rows=rows,prices=seen)
        ch=[s for s in rows if any(rows[s][:v]!=cur[s][:v] for v in(d['sets'][s]['up_n'],d['sets'][s]['side_n']))]
        for s in ch: log.append(f'{g} {s}: '+', '.join(f'{a} {b}' for a,b in cur[s])+'  ->  '+', '.join(f'{a} {b}' for a,b in rows[s]))
        if ch: t=tempfile.mkdtemp(); render(d,rows,ch,t); todo.append((t,g))
    # everything passed: write it all
    for t,g in todo:
        shutil.copytree(t,f'{ROOT}/dividers/games/{g}',dirs_exist_ok=True); shutil.rmtree(t,ignore_errors=True)
    json.dump(dict(updated=datetime.date.today().isoformat(),**new),open(STATE,'w',encoding='utf8',newline='\n'),ensure_ascii=False,indent=1)
    print(f'{len(log)} dividers changed'); print('\n'.join(log))
if __name__=='__main__': main()
