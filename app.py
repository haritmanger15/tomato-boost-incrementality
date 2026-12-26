import os,time,json,re,html,duckdb,yaml,httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
if os.path.exists('.env'):
    for l in open('.env',encoding='utf-8-sig'):
        k,s,v=l.strip().partition('=')
        if s and v: os.environ.setdefault(k,v.strip().strip('"'))
app=FastAPI(); R=json.load(open('results.json')); SEM=open('semantic.yaml').read()
db=duckdb.connect('tomato.duckdb',read_only=True,config={'enable_external_access':False}); db.execute("set lock_configuration=true")
def run(sql,p=None):
    c=db.cursor(); c.execute(sql,p); return [d[0] for d in c.description],c.fetchmany(200)
def safe(sql):
    st=duckdb.extract_statements(sql)
    if len(st)!=1 or st[0].type!=duckdb.StatementType.SELECT: raise ValueError('only one SELECT is allowed')
    return run(sql)
WRITE=re.compile(r'\b(delete|drop|update|insert|alter|truncate|create|remove|modify|change|set|overwrite)\b.*\b(table|row|record|order|data|campaign|budget|restaurant|price)',re.I)
class Ask(BaseModel): question:str
def gemini(body):
    # free-tier models are sometimes busy: retry once, then try backup models
    main=os.getenv('MODEL','gemini-3.5-flash-lite'); key=os.environ['GEMINI_API_KEY']; last=None
    for i,model in enumerate([main,main,'gemini-flash-lite-latest','gemini-3.8-flash']):
        if i: time.sleep(1.5)
        try:
            r=httpx.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',timeout=20,headers={'x-goog-api-key':key},json=body)
            r.raise_for_status(); return r
        except httpx.TimeoutException as e: last=e
        except httpx.HTTPStatusError as e:
            print('Gemini',model,e.response.status_code,flush=True)
            if e.response.status_code in (400,401,403): raise
            if not (last and e.response.status_code==404): last=e
    raise last
@app.post('/api/ask')
def ask(a:Ask):
    def out(ans,v=None,sql='',**k): return dict(answer=ans,value=v,sql=sql,**k)
    if WRITE.search(a.question): return out('I can only read data, so I will not change anything.')
    prompt=f"""You are a text-to-SQL analyst (DuckDB). Semantic layer:
{SEM}
Reply with JSON only: {{"type":"sql","sql":"SELECT ...","answer":"sentence with one {{column_name}} placeholder per selected column used"}} or {{"type":"clarify","answer":"one question"}} or {{"type":"refuse","answer":"why"}}.
The first column of the first row must be the headline number or label. Refuse anything that changes data. Clarify if ambiguous."""
    try:
        r=gemini({'system_instruction':{'parts':[{'text':prompt}]},'contents':[{'parts':[{'text':a.question}]}],'generationConfig':{'responseMimeType':'application/json'}})
        t=''.join(p.get('text','') for p in r.json()['candidates'][0]['content']['parts']); j=json.loads(t[t.find('{'):t.rfind('}')+1])
        if j['type']!='sql': return out(j['answer'])
        cols,rows=safe(j['sql']); v=rows[0][0] if rows else None
        if not isinstance(v,(int,float,str,type(None))): v=str(v)
        shown=f'{v:,.2f}'.removesuffix('.00') if isinstance(v,(int,float)) and (abs(v)>=1 or v==0) else (f'{v:.4f}' if isinstance(v,float) else str(v))
        def fmt(x):
            if isinstance(x,float) and 0<abs(x)<1: return f'{x:.4f}'
            return f'{x:,.2f}'.removesuffix('.00') if isinstance(x,(int,float)) else str(x)
        row=rows[0] if rows else [None]; used=[]
        def fill(m):
            key=m.group(0)[1:-1]
            i=cols.index(key) if key in cols else min(len(used),len(row)-1); used.append(i); return fmt(row[i])
        return out(re.sub(r'\{[^{}]*\}',fill,j.get('answer','Result: {value}')),v,j['sql'],columns=cols,rows=json.loads(json.dumps(rows[:30],default=str)))
    except httpx.HTTPStatusError as e: return out(f'Gemini rejected the request (status {e.response.status_code}).')
    except Exception as e: return out(f'I could not answer that ({type(e).__name__}). Try rephrasing.')
def bars(pairs):
    m=max(v for _,v in pairs) or 1
    return ''.join(f'<div class=r><span>{html.escape(str(k))}</span><i style="width:{60*v/m:.1f}%"></i><b>{v:,.0f}</b></div>' for k,v in pairs)
def cols(pairs,hi,label):
    m=max(abs(v) for _,v in pairs) or 1
    return f'<div class=cols role=img aria-label="{label}">'+''.join(f'<div class="{"hi" if k in hi else ""}" style="height:{100*abs(v)/m:.1f}%" title="{k}: {v:,.2f}"></div>' for k,v in pairs)+f'</div><div class=axis><span>{pairs[0][0]}</span><span>{label}</span><span>{pairs[-1][0]}</span></div>'
CSS=""":root{--b:#f5f7fb;--c:#fff;--t:#172033;--m:#64708a;--a:#3454d1;--l:#e3e8f2;color-scheme:light}
body{margin:0;background:var(--b);color:var(--t);font:15px/1.5 Inter,system-ui,sans-serif}
header{background:linear-gradient(120deg,#3454d1,#2541a8);color:#fff;padding:18px}header div,main{max-width:1140px;margin:auto}
header b{font-size:20px}nav a{color:#fff;margin-right:8px;text-decoration:none;border:1px solid #fff6;padding:5px 14px;border-radius:20px;display:inline-block;margin-top:10px}
main{padding:16px}header{position:sticky;top:0;z-index:5;box-shadow:0 4px 20px #0003}
header div{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}nav a{margin-top:0!important}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:16px;margin:16px 0}.two section{margin:0}
.kpis section{border-top:4px solid var(--a);transition:transform .2s}.kpis section:hover{transform:translateY(-3px)}
.cols{display:flex;align-items:flex-end;gap:3px;height:190px}.cols div{flex:1;background:#3454d155;border-radius:5px 5px 0 0;min-width:0}.cols div.hi{background:var(--a)}
.axis{display:flex;justify-content:space-between;color:var(--m);font-size:12px;margin-top:6px}.note{color:var(--m);font-size:13px}h1{margin:12px 0}h2{font-size:17px;margin:0 0 12px}
section{background:var(--c);border:1px solid var(--l);border-radius:16px;padding:20px;margin:16px 0;box-shadow:0 4px 18px #0000000d;overflow-x:auto}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}.kpis section{margin:0}.kpis small{color:var(--m)}.kpis strong{display:block;font-size:28px;color:var(--a)}
.r{display:flex;align-items:center;gap:10px;margin:6px 0}#o .r span{width:170px;overflow-wrap:anywhere}.r span{width:100px;color:var(--m);flex:none}.r i{height:12px;border-radius:8px;background:linear-gradient(90deg,#7d96f0,#3454d1)}.r b{font-size:13px}
.ask{display:flex;gap:8px}input,select{flex:1;min-width:0;padding:13px 16px;border-radius:12px;border:1px solid var(--l);background:var(--b);color:var(--t);font:inherit}
button{background:var(--a);color:#fff;border:0;border-radius:12px;padding:0 24px;font:inherit;font-weight:600;cursor:pointer}
.chip{background:transparent;color:var(--t);border:1px solid var(--l);padding:5px 12px;margin:10px 6px 0 0;font-weight:400;border-radius:20px}
pre{background:var(--b);padding:12px;border-radius:10px;white-space:pre-wrap}td,th{text-align:left;padding:6px 16px 6px 0}
@media(prefers-reduced-motion:no-preference){
@keyframes up{from{opacity:0;translate:0 16px}}@keyframes grow{from{width:0}}@keyframes rise{from{height:0}}
section{animation:up .6s ease both}.kpis section:nth-child(2){animation-delay:.1s}.kpis section:nth-child(3){animation-delay:.2s}.kpis section:nth-child(4){animation-delay:.3s}
.r i{animation:grow .9s ease both}.cols div{animation:rise .9s ease both}#o>*{animation:up .4s ease both}
button{transition:transform .15s,filter .15s}button:hover{filter:brightness(1.08);transform:translateY(-2px)}}
"""
def page(body): return HTMLResponse('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Tomato Boost</title><style>'+CSS+'</style><header><div><b>Tomato Boost analytics</b><nav><a href="/">Ads team</a><a href="/restaurant">Restaurant view</a></nav></div></header><main>'+body+'</main>')
ASK='''<section><h2>Ask the analyst</h2><div class=ask><input id=q placeholder="Ask about spend, GMV, CTR or cities" onkeydown="if(event.key===\'Enter\')go()"><button onclick=go()>Ask</button></div><div><button class=chip onclick=pick(this)>What was total ad spend?</button><button class=chip onclick=pick(this)>Which city has the highest CTR?</button><button class=chip onclick=pick(this)>What was total GMV?</button></div><div id=o></div></section><script>
function pick(e){q.value=e.textContent;go()}
async function go(){o.textContent='Working...';const d=await(await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q.value})})).json();o.textContent='';
const add=(t,x)=>{const e=document.createElement(t);e.textContent=x;o.appendChild(e);return e};add('p',d.answer);
const rs=d.rows||[];const m=Math.max(...rs.map(r=>+r[r.length-1]||0));rs.forEach(r=>{const e=add('div','');e.className='r';const s=document.createElement('span');s.textContent=r.length>1?r[0]:d.columns[0];const b=document.createElement('i');b.style.width=(m?60*(+r[r.length-1]||0)/m:0)+'%';const n=document.createElement('b');const x=r[r.length-1];n.textContent=typeof x==='number'?x.toLocaleString('en-IN',{maximumFractionDigits:4}):x;e.append(s,b,n)});if(d.sql)add('pre',d.sql)}</script>'''
@app.get('/')
def home():
    g=R['gmv']; rc=R['rootcause']
    city=run("select city,sum(cost_inr) from fct_clicks join dim_restaurant using(restaurant_id) group by 1 order by 2 desc")[1]
    kol=run("select 'week '||week,sum(items_value_inr) from fct_orders where city='Kolkata' and status='delivered' group by week order by week")[1]
    gap=[(f'week {k}',v*100) for k,v in g['gap'].items()]
    ratio=''.join(f'<div class=r><span>{k}</span><i style="width:{60*v/R["naive_roas"]:.1f}%"></i><b>{v:.2f}x</b></div>' for k,v in [('Claimed',R['naive_roas']),('Incremental',R['iroas'])])
    return page(f"""<h1>Is Boost adding sales?</h1><div class=kpis><section><small>Attributed ROAS</small><strong>{R['naive_roas']:.2f}x</strong><small>24-hour click attribution</small></section>
<section><small>Incremental ROAS</small><strong>{R['iroas']:.2f}x</strong><small>95% interval {R['iroas_ci'][0]:.2f} to {R['iroas_ci'][1]:.2f}</small></section>
<section><small>City GMV lift</small><strong>{g['effect']:.1%}</strong><small>p = {g['p']:.2f}</small></section>
<section><small>Kolkata week 21 loss</small><strong>&#8377;{rc['gmv_lost']/1e5:.2f}L</strong><small>UPI failures, Android 7.4.0</small></section></div>{ASK}
<div class=two><section><h2>Ad spend by city (INR)</h2>{bars(city)}</section>
<section><h2>Claimed vs real return</h2>{ratio}<p class=note>Every rupee of ad spend is credited with INR {R['naive_roas']:.2f} of orders, but only about INR {R['iroas']:.2f} looks like new sales.</p></section>
<section><h2>Kolkata weekly GMV</h2>{cols(kol,{'week 21'},'week 21 highlighted')}<p class=note>Week 21 fell because UPI payments failed on Android 7.4.0. Hover a bar for its value.</p></section>
<section><h2>Parallel trends check</h2>{cols(gap,{f'week {i}' for i in range(9,17)},'size of early vs late gap')}<p class=note>Weekly gap in log GMV between early and late launch cities, shown without its sign. Dark bars are after the first launch.</p></section></div>""")
@app.get('/restaurant')
def rest(id:str=''):
    ids=run('select restaurant_id,name from dim_restaurant join dim_campaign using(restaurant_id) order by 1')[1]
    id=id if id in {i for i,_ in ids} else ids[0][0]
    sel=''.join(f'<option value="{i}"{" selected" if i==id else ""}>{i} {html.escape(n)}</option>' for i,n in ids)
    spend,clicks=run('select sum(cost_inr),count(*) from fct_clicks where restaurant_id=?',[id])[1][0]
    n,gmv=run("select count(*),coalesce(sum(items_value_inr),0) from fct_attributed where restaurant_id=? and status='delivered'",[id])[1][0]
    spend=spend or 0; inc=spend*R['iroas']
    wk=run("select 'week '||week,sum(items_value_inr) from fct_orders where restaurant_id=? and status='delivered' group by week order by week",[id])[1]
    name,city,cuisine,rating=run('select name,city,cuisine,rating from dim_restaurant where restaurant_id=?',[id])[1][0]
    card=lambda t,v,note:f'<section><small>{t}</small><strong>{v}</strong><small>{note}</small></section>'
    cards=(card('You paid',f'&#8377;{spend:,.0f}',f'{clicks:,} clicks')+card('Orders after a click',f'{n:,}','within 24 hours')
      +card('Sales after a click',f'&#8377;{gmv:,.0f}','includes people who would have ordered anyway')+card('Likely extra sales',f'&#8377;{inc:,.0f}','platform average, not measured for your outlet'))
    chart=cols(wk,set(),'your weekly sales') if wk else '<p>No orders yet.</p>'
    return page(f"""<h1>Your Boost report</h1><section><form><label for=id class=note>Choose your restaurant</label><div class=ask><select id=id name=id onchange=this.form.submit()>{sel}</select></div></form></section>
<h2>{html.escape(name)}</h2><p class=note>{html.escape(city)} &middot; {html.escape(cuisine)} &middot; rated {rating}</p><div class=kpis>{cards}</div>
<section><h2>Your weekly sales (INR)</h2>{chart}<p class=note>All delivered orders, with or without ads.</p></section>
<section><h2>What this means for you</h2><p>You paid &#8377;{spend:,.0f}. Our estimate is that ads brought about &#8377;{inc:,.0f} in sales you would not otherwise have had. Before raising your budget, try pausing ads for two weeks and compare your sales.</p></section>""")