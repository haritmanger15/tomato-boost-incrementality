# Tomato Ads: is Boost incremental?

## Run
    pip install -r requirements.txt reportlab numpy pandas
    python build.py path/to/csvs    # models, tests, answers, results
    python report.py                # 2-page readout
    uvicorn app:app    # put GEMINI_API_KEY in .env first
    python tests/eval.py http://localhost:8000

## Model
Star schema. Facts: fct_orders, fct_clicks, fct_impressions, fct_sessions, fct_attributed. Dimensions: dim_restaurant, dim_campaign, dim_city_day.
Unique, not-null and relationship tests run inside build.py and stop the build on failure. Column dictionary and metric definitions: semantic.yaml.

## Decisions on the open spec questions
- Revenue: item value of delivered orders.
- Attribution: last click, 24 hours, same customer and restaurant.
- Impressions: all served. Active campaign: date between start_date and end_date.
- Week: Monday start, week 1 = 6 April 2026.
- Cleaning: repeated order_id rows removed (row with customer_id kept); city aliases merged.

## Safety
Database opened read-only with external access off; only a single SELECT is executed.
