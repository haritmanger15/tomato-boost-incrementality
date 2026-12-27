import os,time,json,re,html,duckdb,yaml,httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
if os.path.exists('.env'):
    for l in open('.env',encoding='utf-8-sig'):
        k,s,v=l.strip().partition('=')
        if s and v: os.environ.setdefault(k,v.strip().strip('"'))
app=FastAPI(); R=json.load(open('results.json',encoding='utf-8')); SEM=open('semantic.yaml',encoding='utf-8').read()
db=duckdb.connect('tomato.duckdb',read_only=True,config={'enable_external_access':False}); db.execute("set lock_configuration=true")
def run(sql,p=None,limit=10000):
    c=db.cursor(); c.execute(sql,p); return [d[0] for d in c.description],c.fetchmany(limit)
def safe(sql):
    st=duckdb.extract_statements(sql)
    if len(st)!=1 or st[0].type!=duckdb.StatementType.SELECT: raise ValueError('only one SELECT is allowed')
    return run(sql,limit=200)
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
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}.kpis section{margin:0}.kpis small{color:var(--m)}.kpis strong{display:block;font-size:28px;color:var(--a)}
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

.cities{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr));gap:14px;margin:14px 0}.city{margin:0}.city h2{margin:0 0 6px}[hidden]{display:none!important}
em{font-style:normal;font-size:13px;font-weight:600;padding:3px 10px;border-radius:20px}.ok{background:#e3f6e8;color:#17663a}.warn{background:#fdeaea;color:#a61b1b}
.spark{display:flex;align-items:flex-end;gap:2px;height:60px}.spark div{flex:1;background:#9aacf0;border-radius:2px 2px 0 0}.spark div.bad{background:#d92d20}
.guide b{color:var(--a)}@media(max-width:560px){.ask{flex-wrap:wrap}button{min-height:44px}.r span{width:80px!important}section{padding:14px}}
aside{position:fixed;inset:0 auto 0 0;width:230px;overflow:auto;box-sizing:border-box;padding:24px 16px;background:linear-gradient(#0c3b37,#061c1a);color:#fff}
.logo{font-size:20px;font-weight:700;margin:0 8px 18px}aside small{display:block;color:#7fa39e;margin:18px 10px 6px}
aside a{display:block;color:#d5e8e5;text-decoration:none;padding:11px 14px;border-radius:12px;font-weight:600}aside a:hover,aside a.on{background:#22c5b3;color:#062723}
main{max-width:1180px;margin:0 auto 0 230px;padding:28px}html{scroll-behavior:smooth}
:root{--b:#f3f8f7;--t:#12302c;--m:#5f736f;--a:#0f8f82;--l:#e4eeec}
.kpis section{border-top:1px solid var(--l);display:grid;grid-template-columns:auto 1fr;column-gap:14px;align-content:start}.kpis section:before{grid-row:span 3;width:46px;height:46px;border-radius:14px;background:#e6f8f5;color:var(--a);display:grid;place-items:center;font-size:20px;content:"currency_rupee"}
.kpis section:nth-child(2):before{content:"trending_up"}.kpis section:nth-child(3):before{content:"percent"}.kpis section:nth-child(4):before{content:"warning"}.kpis strong{color:var(--t)}
.r i{background:linear-gradient(90deg,#22c5b3,#0f8f82)}.cols div,.spark div{background:#22c5b377}.cols div.hi{background:var(--a)}.spark div.bad{background:#d92d20}
.donut{width:190px;height:190px;border-radius:50%;margin:8px auto 18px;display:grid;place-items:center}.donut span{width:146px;height:146px;border-radius:50%;background:var(--c);display:grid;place-items:center;font-size:22px;font-weight:700}
.key{display:flex;justify-content:space-between;margin:6px 0}.key i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}
@media(max-width:820px){aside{position:static;width:auto;display:flex;flex-wrap:wrap;gap:4px;padding:12px}.logo{width:100%;margin:0 8px}aside small{display:none}main{margin:0;padding:14px}}
.ms,.kpis section:before{font-family:"Material Symbols Rounded";font-weight:400;font-style:normal;letter-spacing:normal;text-transform:none;white-space:nowrap;font-feature-settings:"liga";-webkit-font-smoothing:antialiased}
i.ms{font-size:20px;line-height:1;vertical-align:-4px;margin-right:6px;background:none;height:auto}.kpis section:before{font-size:24px;overflow:hidden}
@media(max-width:820px){aside{flex-wrap:nowrap;overflow-x:auto;position:sticky;top:0;z-index:9}.logo,aside i.ms{display:none}aside a{white-space:nowrap;flex:none;padding:10px 14px}
input[type=range]{width:100%;flex:none;padding:0}td,th{padding:6px 8px 6px 0;font-size:13px}main{min-width:0}}
main{max-width:1180px;box-sizing:content-box}main>h2,main>p.note{margin-left:2px}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--l);font-variant-numeric:tabular-nums}
#budget th:not(:first-child),#budget td:not(:first-child),#forecast th:not(:first-child),#forecast td:not(:first-child){text-align:right}
.slide{display:flex;align-items:center;gap:14px;margin:14px 0;flex-wrap:wrap}.slide input{flex:1;max-width:360px;min-width:160px;margin:0;padding:0;border:0;background:none;accent-color:var(--a)}.slide b{min-width:44px}
.cities+*{clear:both}.ask select{max-width:380px;cursor:pointer}.cities{grid-template-columns:repeat(3,minmax(0,1fr))}.city{display:flex;flex-direction:column}.city h2+em{align-self:flex-start}.city .spark{margin-top:auto}
.kpis{grid-template-columns:repeat(4,minmax(0,1fr))}.two{align-items:stretch}
@media(max-width:1150px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.cities{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:560px){.kpis,.cities{grid-template-columns:minmax(0,1fr)}.ask select{max-width:none}th,td{padding:8px 4px;font-size:13px}}
select{accent-color:var(--a)}option:checked{background:#e6f8f5;color:var(--t)}
@supports (appearance:base-select){select,select::picker(select){appearance:base-select}
select{background:var(--c);border:1px solid var(--l);border-radius:12px;padding:12px 16px;min-height:48px;align-items:center}
select:focus-visible,select:open{border-color:var(--a);outline:2px solid #22c5b355}
select::picker(select){background:var(--c);color:var(--t);border:1px solid var(--l);border-radius:14px;padding:6px;margin-top:6px;box-shadow:0 12px 32px #0c3b3726;max-height:320px;overflow-y:auto}
select::picker-icon{color:var(--a);margin-left:auto}option{padding:10px 14px;border-radius:9px;gap:8px}
option:hover,option:focus{background:#e6f8f5}option:checked{background:var(--a);color:#fff}}
.burger{display:none}
@media(max-width:820px){aside{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;overflow:visible;padding:10px 14px;padding-top:calc(10px + env(safe-area-inset-top,0px))}
.logo{display:block;width:auto;margin:0}aside i.ms{display:inline-block}
.burger{display:grid;place-items:center;width:44px;height:44px;padding:0;background:#ffffff1a;border-radius:12px}.burger i.ms{margin:0;font-size:26px}
aside nav{display:none;width:100%;max-height:70vh;overflow-y:auto;padding-top:8px}aside.open nav{display:block}
aside nav a{border:0;margin:0!important;border-radius:12px;display:flex;align-items:center;gap:6px;padding:12px 14px}aside nav small{display:block;margin:12px 10px 4px}
html{scroll-padding-top:70px}}
aside nav a{border:0;margin:0;border-radius:12px}
"""
def page(body): return HTMLResponse('<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Tomato Boost</title><link rel=stylesheet href="https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded&display=block"><style>'+CSS+'</style><aside><div class=logo><i class=ms aria-hidden=true>monitoring</i> Tomato Boost</div><button class=burger aria-label="Menu" aria-expanded=false onclick="this.setAttribute(\'aria-expanded\',this.parentNode.classList.toggle(\'open\'))"><i class=ms aria-hidden=true>menu</i></button><nav onclick="this.parentNode.classList.remove(\'open\')"><small>Overview</small><a href="/"><i class=ms aria-hidden=true>dashboard</i> Dashboard</a><a href="/#ask"><i class=ms aria-hidden=true>chat</i> Ask the analyst</a><a href="/#cities"><i class=ms aria-hidden=true>location_city</i> Cities</a><a href="/#charts"><i class=ms aria-hidden=true>bar_chart</i> Charts</a><a href="/#forecast"><i class=ms aria-hidden=true>trending_up</i> Forecast</a><a href="/#budget"><i class=ms aria-hidden=true>tune</i> Budget optimiser</a><small>Restaurants</small><a href="/restaurant"><i class=ms aria-hidden=true>restaurant</i> Restaurant view</a></nav></aside><main>'+body+'</main>')
ASK='''<section id=ask><h2>Ask the analyst</h2><div class=ask><input id=q placeholder="Ask about spend, GMV, CTR or cities" onkeydown="if(event.key===\'Enter\')go()"><button onclick=go()>Ask</button></div><div><button class=chip onclick=pick(this)>What was total ad spend?</button><button class=chip onclick=pick(this)>Which city has the highest CTR?</button><button class=chip onclick=pick(this)>What was total GMV?</button></div><div id=o></div></section><script>
function pick(e){q.value=e.textContent;go()}
async function go(){o.textContent='Working...';const d=await(await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q.value})})).json();o.textContent='';
const add=(t,x)=>{const e=document.createElement(t);e.textContent=x;o.appendChild(e);return e};add('p',d.answer);
const rs=d.rows||[];const m=Math.max(...rs.map(r=>+r[r.length-1]||0));rs.forEach(r=>{const e=add('div','');e.className='r';const s=document.createElement('span');s.textContent=r.length>1?r[0]:d.columns[0];const b=document.createElement('i');b.style.width=(m?60*(+r[r.length-1]||0)/m:0)+'%';const n=document.createElement('b');const x=r[r.length-1];n.textContent=typeof x==='number'?x.toLocaleString('en-IN',{maximumFractionDigits:4}):x;e.append(s,b,n)});if(d.sql)add('pre',d.sql)}</script>'''
def alerts():
    # compare each city-week with the median of its previous 4 weeks
    rows=run("""with w as (select city,week,sum(items_value_inr) filter(where status='delivered') g,avg((status='payment_failed')::int) f from fct_orders group by 1,2),
      b as (select *,median(g) over p bg,median(f) over p bf,count(*) over p n from w window p as (partition by city order by week rows between 4 preceding and 1 preceding))
      select week,city,g/bg-1,f,bf from b where n=4 and (g/bg-1 < -0.10 or f-bf > 0.02) order by week,city""")[1]
    if not rows: return '<p>No unusual weeks found.</p>'
    body=''.join(f'<tr><td>week {w}</td><td>{c}</td><td>{g:+.1%}</td><td>{f:.1%} (usual {bf:.1%})</td></tr>' for w,c,g,f,bf in rows)
    return '<table><tr><th>Week</th><th>City</th><th>GMV vs previous 4 weeks</th><th>Payment failures</th></tr>'+body+'</table>'
def city_cards():
    d=run("""with w as (select city,week,sum(items_value_inr) filter(where status='delivered') g,avg((status='payment_failed')::int) f from fct_orders group by 1,2),
      b as (select *,median(g) over p bg,median(f) over p bf,count(*) over p n from w window p as (partition by city order by week rows between 4 preceding and 1 preceding))
      select city,week,g,coalesce(n=4 and (g/bg-1 < -0.10 or f-bf > 0.02),false) from b order by city,week""")[1]
    spend=dict(run("select city,sum(cost_inr) from fct_clicks join dim_restaurant using(restaurant_id) group by 1")[1])
    cities={}
    for c,w,g,bad in d: cities.setdefault(c,[]).append((w,g,bad))
    out=''
    for c,rows in sorted(cities.items(),key=lambda x:(not any(r[2] for r in x[1]),x[0])):
        bad=[w for w,_,b in rows if b]; top=max(g for _,g,_ in rows)
        spark=''.join(f'<div class="{"bad" if b else ""}" style="height:{100*g/top:.0f}%" title="Week {w}: INR {g:,.0f}"></div>' for w,g,b in rows)
        tag=f'<em class=warn><i class=ms aria-hidden=true>warning</i> Check week {", ".join(map(str,bad))}</em>' if bad else '<em class=ok><i class=ms aria-hidden=true>check_circle</i> No alerts</em>'
        out+=f'<section class=city data-city="{c}"><h2>{c}</h2>{tag}<p>Food sales <b>&#8377;{sum(g for _,g,_ in rows)/1e7:.2f} crore</b><br>Ad spend <b>&#8377;{spend.get(c,0)/1e5:.2f} lakh</b></p><div class=spark>{spark}</div><div class=axis><span>week 1</span><span>week {rows[-1][0]}</span></div></section>'
    opts=''.join(f'<option>{c}</option>' for c in sorted(cities))
    return f"""<h2 id=cities>How is each city doing?</h2><p class=note>Each bar is one week of food sales. A red bar means something unusual happened that week.</p>
<div class=ask><select aria-label="Choose a city" onchange="document.querySelectorAll('.city').forEach(e=>e.hidden=this.value&&e.dataset.city!==this.value)"><option value="">All cities</option>{opts}</select></div><div class=cities>{out}</div>"""
def donut():
    d=dict(run("select status,count(*) from fct_orders group by 1")[1]); n=sum(d.values())
    parts=[('Delivered','delivered','#22c5b3'),('Cancelled','cancelled','#f0b41c'),('Payment failed','payment_failed','#e46b6b')]
    stops=[];at=0
    for _,k,col in parts:
        end=at+100*d.get(k,0)/n; stops.append(f'{col} {at:.2f}% {end:.2f}%'); at=end
    keys=''.join(f'<div class=key><span><i style="background:{col}"></i>{name}</span><b>{d.get(k,0):,}</b></div>' for name,k,col in parts)
    return f'<section><h2>Orders by status</h2><div class=donut style="background:conic-gradient({",".join(stops)})"><span>{n/1e5:.2f}L</span></div>{keys}</section>'
def forecast():
    y=[r[1] for r in run("select week,sum(items_value_inr) from fct_orders where status='delivered' group by week having count(distinct cast(order_ts as date))=7 order by week")[1]]
    mean=lambda v:sum(v)/len(v)
    # backtest: forecast each of the next 4 weeks with the average of the previous 8
    err=[y[t+h]/mean(y[t-8:t])-1 for t in range(8,len(y)-3) for h in range(4)]
    band=sorted(abs(e) for e in err)[int(0.9*len(err))]; f=mean(y[-8:]); mape=mean([abs(e) for e in err])
    rows=''.join(f'<tr><td>Week {len(y)+h}</td><td><b>&#8377;{f/1e7:.2f} cr</b></td><td>&#8377;{f*(1-band)/1e7:.2f} to {f*(1+band)/1e7:.2f} cr</td></tr>' for h in range(1,5))
    return f'<section id=forecast><h2>Sales forecast: next 4 weeks</h2><table><tr><th>Week</th><th>Expected food sales</th><th>Likely range</th></tr>{rows}</table><p class=note>Average of the last 8 full weeks. In past tests it was off by {mape:.1%} on average, and the range covers about 9 in 10 of those errors. It does not model festivals, rain or growth.</p></section>'
def optimiser():
    rows=run("""with s as (select city,sum(cost_inr) spend from fct_clicks join dim_restaurant using(restaurant_id) group by 1),
      a as (select city,sum(items_value_inr) rev from fct_attributed join dim_restaurant using(restaurant_id) where status='delivered' group by 1)
      select city,spend,rev/spend from s join a using(city) order by 3 desc""")[1]
    data=json.dumps([[c,p/26,r] for c,p,r in rows])
    return """<section id=budget><h2>Budget optimiser</h2><p>Shift budget from weaker cities to stronger ones. Total weekly spend stays the same.</p>
<div class=slide><label for=mv>Change per city</label><input id=mv type=range min=0 max=30 step=5 value=10 oninput=plan()><b id=mvt></b></div><table id=pl></table><p id=gain></p>
<p class=note>Based on attributed return, which includes orders that would have happened anyway. It assumes the return stays the same as spend changes. Test it in one or two cities before acting.</p></section>
<script>function plan(){const D="""+data+""",m=mv.value/100;mvt.textContent=mv.value+'%';const tot=D.reduce((a,d)=>a+d[1],0),avg=D.reduce((a,d)=>a+d[1]*d[2],0)/tot;
const up=D.filter(d=>d[2]>=avg),down=D.filter(d=>d[2]<avg),freed=down.reduce((a,d)=>a+d[1]*m,0),base=up.reduce((a,d)=>a+d[1],0);
let gain=0,h='<tr><th>City</th><th>Return</th><th>Now per week</th><th>Suggested</th></tr>';
D.forEach(d=>{const n=d[2]>=avg?d[1]+freed*d[1]/base:d[1]*(1-m);gain+=(n-d[1])*d[2];h+='<tr><td>'+d[0]+'</td><td>'+d[2].toFixed(2)+'x</td><td>\u20B9'+Math.round(d[1]).toLocaleString('en-IN')+'</td><td><b>\u20B9'+Math.round(n).toLocaleString('en-IN')+'</b></td></tr>'});
pl.innerHTML=h;document.getElementById('gain').textContent='Extra attributed sales if returns hold: about \u20B9'+Math.round(gain).toLocaleString('en-IN')+' per week.'}plan()</script>"""
@app.get('/')
def home():
    g=R['gmv']; rc=R['rootcause']
    city=run("select city,sum(cost_inr) from fct_clicks join dim_restaurant using(restaurant_id) group by 1 order by 2 desc")[1]
    kol=run("select 'week '||week,sum(items_value_inr) from fct_orders where city='Kolkata' and status='delivered' group by week order by week")[1]
    gap=[(f'week {k}',v*100) for k,v in g['gap'].items()]
    ratio=''.join(f'<div class=r><span>{k}</span><i style="width:{60*v/R["naive_roas"]:.1f}%"></i><b>{v:.2f}x</b></div>' for k,v in [('Claimed',R['naive_roas']),('Incremental',R['iroas'])])
    return page(f"""<h1>Is Boost adding sales?</h1><section class=guide><b>Short answer:</b> much less than claimed. For every &#8377;1 spent on ads, we estimate about &#8377;{R["iroas"]:.2f} of extra sales, and it could be zero.</section><div class=kpis><section><small>Claimed return (attributed ROAS)</small><strong>{R['naive_roas']:.2f}x</strong><small>24-hour click attribution</small></section>
<section><small>Real extra return (incremental ROAS)</small><strong>{R['iroas']:.2f}x</strong><small>95% interval {R['iroas_ci'][0]:.2f} to {R['iroas_ci'][1]:.2f}</small></section>
<section><small>Rise in city sales after ads</small><strong>{g['effect']:.1%}</strong><small>Not a clear result: p = {g['p']:.2f}</small></section>
<section><small>Kolkata week 21 loss</small><strong>&#8377;{rc['gmv_lost']/1e5:.2f}L</strong><small>UPI failures, Android 7.4.0</small></section></div>{ASK}
{city_cards()}{forecast()}{optimiser()}<div class=two id=charts>{donut()}<section><h2>Ad spend by city (INR)</h2>{bars(city)}</section>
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