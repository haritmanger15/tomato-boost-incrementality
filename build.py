"""Builds tomato.duckdb (star schema) from the raw CSVs, runs tests, writes answers and results. Usage: python build.py <csv_dir>"""
import sys,json,itertools,duckdb,numpy as np
R=sys.argv[1]; con=duckdb.connect('tomato.duckdb'); q=con.execute
for t in ['orders','ad_clicks','ad_impressions','campaigns','restaurants','sessions','calendar']:
    q(f"create or replace temp table raw_{t} as select * from read_csv_auto('{R}/{t}.csv')")
city="case city when 'New Delhi' then 'Delhi' when 'Calcutta' then 'Kolkata' when 'Bangalore' then 'Bengaluru' when 'Bombay' then 'Mumbai' else city end"
wk="(date_diff('day',date '2026-04-06',cast({} as date))//7+1)"
q("create or replace table dim_restaurant as select * from raw_restaurants")
q("create or replace table dim_campaign as select * from raw_campaigns")
q(f"create or replace table dim_city_day as select *,{wk.format('date')} as week, city in ('Bengaluru','Hyderabad','Pune','Chennai') early_launch from raw_calendar")
q(f"""create or replace table fct_orders as select * replace({city} as city),{wk.format('order_ts')} as week from raw_orders
 qualify row_number() over(partition by order_id order by customer_id nulls last)=1""")
q(f"create or replace table fct_clicks as select *,{wk.format('click_ts')} as week from raw_ad_clicks")
q("create or replace table fct_impressions as select * from raw_ad_impressions")
q(f"create or replace table fct_sessions as select *,{wk.format('date')} as week from raw_sessions")
# last-click attribution: 24h, same customer and restaurant
q("""create or replace table fct_attributed as select o.order_id,o.restaurant_id,o.customer_id,c.click_id,o.items_value_inr,o.status,o.order_ts
 from fct_orders o join fct_clicks c on o.customer_id=c.customer_id and o.restaurant_id=c.restaurant_id
 and o.order_ts between c.click_ts and c.click_ts+interval 24 hour
 qualify row_number() over(partition by o.order_id order by c.click_ts desc)=1""")
tests={}
for t,k in [('dim_restaurant','restaurant_id'),('dim_campaign','campaign_id'),('fct_orders','order_id'),('fct_clicks','click_id'),('fct_attributed','order_id')]:
    tests[f'{t}.{k} unique_not_null']=q(f"select count(*)=count(distinct {k}) and count(*)=count({k}) from {t}").fetchone()[0]
for t,k,d in [('fct_orders','restaurant_id','dim_restaurant'),('fct_clicks','restaurant_id','dim_restaurant'),('fct_clicks','campaign_id','dim_campaign'),('fct_impressions','campaign_id','dim_campaign'),('dim_campaign','restaurant_id','dim_restaurant')]:
    tests[f'{t}.{k} -> {d}']=q(f"select count(*)=0 from {t} where {k} not in (select {k} from {d})").fetchone()[0]
print(tests); assert all(tests.values())
D="from fct_orders where status='delivered'"
spend="(select sum(cost_inr) from fct_clicks)"
Q=[
f"select sum(items_value_inr) {D}",
"select count(distinct restaurant_id) from dim_campaign",
"select count(*)/(select sum(impressions) from fct_impressions) from fct_clicks",
"select count(*) filter(where status='delivered')/(select count(*) from fct_clicks) from fct_attributed",
"select sum(cost_inr) from fct_clicks",
f"select sum(items_value_inr)/{spend} from fct_attributed where status='delivered'",
"""with i as (select r.city,sum(impressions) i from fct_impressions f join dim_campaign using(campaign_id) join dim_restaurant r using(restaurant_id) group by 1),
c as (select r.city,count(*) c from fct_clicks join dim_restaurant r using(restaurant_id) group by 1) select city,c/i ctr from c join i using(city) order by ctr desc limit 1""",
"""with c as (select cuisine,count(*) c from fct_clicks join dim_restaurant using(restaurant_id) group by 1),
a as (select cuisine,count(*) a from fct_attributed join dim_restaurant using(restaurant_id) where status='delivered' group by 1) select cuisine,a/c cvr from c join a using(cuisine) order by cvr desc limit 1""",
"""select restaurant_id in (select restaurant_id from dim_campaign) ran_boost,avg(items_value_inr) aov from fct_orders
 where status='delivered' and order_ts>=case when city in ('Bengaluru','Hyderabad','Pune','Chennai') then timestamp '2026-06-01' else timestamp '2026-07-27' end group by 1 order by 1 desc""",
f"""with w as (select week,sum(items_value_inr) g {D} and city='Kolkata' group by 1) select week,g,(select g from w where week=x.week-1)-g fall_vs_prev,g/(select g from w where week=x.week-1)-1 pct from w x order by g limit 1""",
"select avg((status='cancelled')::int) cancelled,avg((status='payment_failed')::int) failed from fct_orders",
"select restaurant_id,name,sum(cost_inr) s from fct_clicks join dim_restaurant using(restaurant_id) group by 1,2 order by s desc limit 1",
"""with s as (select restaurant_id,sum(cost_inr) s from fct_clicks group by 1),n as (select *,row_number() over(order by s desc) rn,count(*) over() n from s)
 select sum(s) filter(where rn<=ceil(n*0.1))/sum(s) from n""",
f"select sum(items_value_inr) filter(where week=21)/sum(items_value_inr) filter(where week=20)-1 {D}",
"select count(distinct customer_id) from fct_attributed where status='delivered'"]
text=[l.split('. ',1)[1] for l in open(f'{R}/questions.md').read().splitlines() if l[:1].isdigit()]
ans=[]
for n,(t,s) in enumerate(zip(text,Q),1):
    rows=q(s).fetchall(); ans.append(dict(n=n,question=t,answer=str(rows),sql=s)); print(n,rows)
open('docs/answers.md','w').write('# The 15 questions\n\n'+''.join(f"## {a['n']}. {a['question']}\nResult: `{a['answer']}`\n\n```sql\n{a['sql']}\n```\n\n" for a in ans))
# difference-in-differences on city x week logs, permutation over all 4-of-9 assignments
E4=['Bengaluru','Hyderabad','Pune','Chennai']; res={}
def did(L,T,pre,post):
    x=L.loc[post[0]:post[1]].mean()-L.loc[pre[0]:pre[1]].mean(); return x[T].mean()-x.drop(T).mean()
for m,e in [('orders','count(*)'),('gmv','sum(items_value_inr)')]:
    P=q(f"select week,city,{e} v {D} group by all").df().pivot(index='week',columns='city',values='v'); L=np.log(P)
    est=did(L,E4,(1,8),(9,16)); perm=np.array([did(L,list(t),(1,8),(9,16)) for t in itertools.combinations(P.columns,4)])
    lo,hi=est-np.quantile(perm,.975),est-np.quantile(perm,.025); base=P.loc[9:16,E4].sum().sum()
    inc=lambda b: base*(1-np.exp(-b))
    gap=L[E4].mean(axis=1)-L.drop(columns=E4).mean(axis=1)
    res[m]=dict(effect=est,ci=[lo,hi],p=float((abs(perm)>=abs(est)).mean()),incremental=inc(est),incremental_ci=[inc(lo),inc(hi)],
      placebo=did(L,E4,(1,4),(5,8)),gap=(gap-gap.loc[1:8].mean()).loc[1:16].round(4).to_dict())
sp=q("select sum(cost_inr) from fct_clicks join dim_restaurant using(restaurant_id) where city in ('Bengaluru','Hyderabad','Pune','Chennai') and week between 9 and 16").fetchone()[0]
res['spend_window']=sp; res['iroas']=res['gmv']['incremental']/sp; res['iroas_ci']=[v/sp for v in res['gmv']['incremental_ci']]
res['naive_roas']=q(Q[5]).fetchone()[0]
k=q("""with s as (select week,sum(sessions) s from fct_sessions where city='Kolkata' group by 1),
 o as (select week,count(*) a,count(*) filter(where status='delivered') n,sum(items_value_inr) filter(where status='delivered') g from fct_orders where city='Kolkata' group by 1)
 select week,s traffic,n/s conversion,g/n aov,g gmv from s join o using(week) where week between 19 and 23 order by 1""").df().set_index('week')
base=k.drop(21).mean(); res['rootcause']={'week21':k.loc[21].to_dict(),'baseline':base.to_dict(),'gmv_lost':base.gmv-k.loc[21].gmv}
res['failures']=q("select app_version,payment_method,count(*) n,avg((status='payment_failed')::int) rate from fct_orders where city='Kolkata' and week=21 group by all order by rate desc limit 6").df().to_dict('records')
res['tests']=tests
json.dump(res,open('results.json','w'),indent=1,default=float)
print(json.dumps({k:v for k,v in res.items() if k not in('tests',)},default=float))
q("create or replace table results_incremental as select * from (values ('incremental_roas',?,?,?),('incremental_orders',?,?,?)) t(metric,value,ci_low,ci_high)",
  [res['iroas'],*res['iroas_ci'],res['orders']['incremental'],*res['orders']['incremental_ci']])
con.close()
