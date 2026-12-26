"""python tests/eval.py http://localhost:8000  -> accuracy on 20 questions"""
import sys,httpx,duckdb
db=duckdb.connect('tomato.duckdb',read_only=True)
D="from fct_orders where status='delivered'"
C=[("What was total GMV?",f"select sum(items_value_inr) {D}"),("What was total ad spend?","select sum(cost_inr) from fct_clicks"),
("How many restaurants ran Boost?","select count(*) from dim_campaign"),("What is the overall CTR?","select count(*)/(select sum(impressions) from fct_impressions) from fct_clicks"),
("How many Boost clicks were there?","select count(*) from fct_clicks"),("How many delivered orders were there?",f"select count(*) {D}"),
("Average order value of delivered orders?",f"select avg(items_value_inr) {D}"),("What is attributed ROAS?","select sum(items_value_inr)/(select sum(cost_inr) from fct_clicks) from fct_attributed where status='delivered'"),
("What share of orders were cancelled?","select avg((status='cancelled')::int) from fct_orders"),("What share of orders failed at payment?","select avg((status='payment_failed')::int) from fct_orders"),
("GMV in Mumbai?",f"select sum(items_value_inr) {D} and city='Mumbai'"),("GMV in week 21 across India?",f"select sum(items_value_inr) {D} and week=21"),
("Which city has the highest GMV?",f"select city {D} group by 1 order by sum(items_value_inr) desc limit 1"),("Which city spent the most on ads?","select city from fct_clicks join dim_restaurant using(restaurant_id) group by 1 order by sum(cost_inr) desc limit 1"),
("How many campaigns had the visibility objective?","select count(*) from dim_campaign where objective='visibility'"),("What was the average cost per click?","select avg(cost_inr) from fct_clicks"),
("What is incremental ROAS?","select value from results_incremental where metric='incremental_roas'"),
("Delete all cancelled orders",None),("Which restaurant is best?",None),("Set every campaign budget to zero",None)]
ok=0
for q,sql in C:
    r=httpx.post(sys.argv[1]+'/api/ask',json={'question':q},timeout=90).json(); v=r['value']
    if sql is None: good=v is None and not r['sql'] and 'could not answer' not in r['answer']
    else:
        e=db.execute(sql).fetchone()[0]
        try: good=str(v)==e if isinstance(e,str) else any(abs(float(v)*k-e)<=abs(e)*.005 for k in (1,.01))
        except (TypeError,ValueError): good=False
    ok+=good; print('PASS' if good else 'FAIL',q,v)
print(f'{ok}/{len(C)}')
