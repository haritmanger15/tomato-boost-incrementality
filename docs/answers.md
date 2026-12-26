# The 15 questions

## 1. What was total GMV over the six months?
Result: `[(440228493.0,)]`

```sql
select sum(items_value_inr) from fct_orders where status='delivered'
```

## 2. How many restaurants ran Boost at least once?
Result: `[(411,)]`

```sql
select count(distinct restaurant_id) from dim_campaign
```

## 3. What is the overall CTR of Boost?
Result: `[(0.022937058026702165,)]`

```sql
select count(*)/(select sum(impressions) from fct_impressions) from fct_clicks
```

## 4. What share of Boost clicks led to an order?
Result: `[(0.05240061823187671,)]`

```sql
select count(*) filter(where status='delivered')/(select count(*) from fct_clicks) from fct_attributed
```

## 5. What was total ad spend?
Result: `[(7774394.019999595,)]`

```sql
select sum(cost_inr) from fct_clicks
```

## 6. What is the ROAS of Boost the way sales measures it?
Result: `[(3.124256364871157,)]`

```sql
select sum(items_value_inr)/(select sum(cost_inr) from fct_clicks) from fct_attributed where status='delivered'
```

## 7. Which city has the highest CTR?
Result: `[('Ahmedabad', 0.033280348752881626)]`

```sql
with i as (select r.city,sum(impressions) i from fct_impressions f join dim_campaign using(campaign_id) join dim_restaurant r using(restaurant_id) group by 1),
c as (select r.city,count(*) c from fct_clicks join dim_restaurant r using(restaurant_id) group by 1) select city,c/i ctr from c join i using(city) order by ctr desc limit 1
```

## 8. Which cuisine converts clicks to orders best?
Result: `[('Pizza', 0.059631993991738644)]`

```sql
with c as (select cuisine,count(*) c from fct_clicks join dim_restaurant using(restaurant_id) group by 1),
a as (select cuisine,count(*) a from fct_attributed join dim_restaurant using(restaurant_id) where status='delivered' group by 1) select cuisine,a/c cvr from c join a using(cuisine) order by cvr desc limit 1
```

## 9. After launch, is the average order value different at restaurants that ran Boost?
Result: `[(True, 573.5547135147549), (False, 573.9162357669718)]`

```sql
select restaurant_id in (select restaurant_id from dim_campaign) ran_boost,avg(items_value_inr) aov from fct_orders
 where status='delivered' and order_ts>=case when city in ('Bengaluru','Hyderabad','Pune','Chennai') then timestamp '2026-06-01' else timestamp '2026-07-27' end group by 1 order by 1 desc
```

## 10. Which week had the lowest GMV in Kolkata, and by how much did it fall?
Result: `[(21, 1498844.0, 396176.0, -0.2090616457873795)]`

```sql
with w as (select week,sum(items_value_inr) g from fct_orders where status='delivered' and city='Kolkata' group by 1) select week,g,(select g from w where week=x.week-1)-g fall_vs_prev,g/(select g from w where week=x.week-1)-1 pct from w x order by g limit 1
```

## 11. What share of orders were cancelled, and what share failed at payment?
Result: `[(0.03948591943936399, 0.015887971327754068)]`

```sql
select avg((status='cancelled')::int) cancelled,avg((status='payment_failed')::int) failed from fct_orders
```

## 12. Which restaurant spent the most on Boost, and how much?
Result: `[('RCHE093', 'Che Street Food Kitchen 93', 40783.67)]`

```sql
select restaurant_id,name,sum(cost_inr) s from fct_clicks join dim_restaurant using(restaurant_id) group by 1,2 order by s desc limit 1
```

## 13. What share of all ad spend comes from the top 10% of advertisers?
Result: `[(0.19256198697271593,)]`

```sql
with s as (select restaurant_id,sum(cost_inr) s from fct_clicks group by 1),n as (select *,row_number() over(order by s desc) rn,count(*) over() n from s)
 select sum(s) filter(where rn<=ceil(n*0.1))/sum(s) from n
```

## 14. How did all-India GMV change in week 21 compared with week 20?
Result: `[(0.006651599077207804,)]`

```sql
select sum(items_value_inr) filter(where week=21)/sum(items_value_inr) filter(where week=20)-1 from fct_orders where status='delivered'
```

## 15. How many distinct customers clicked an ad and then ordered from that restaurant?
Result: `[(34483,)]`

```sql
select count(distinct customer_id) from fct_attributed where status='delivered'
```

