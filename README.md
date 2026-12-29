# Tomato Ads: Is Boost Really Adding Sales?

A marketing analytics project that evaluates whether Tomato Boost ads generate genuinely incremental sales or mainly take credit for orders that would have happened anyway. It includes sales attribution, incrementality analysis, city-level insights, forecasting, budget optimisation, and an AI-powered analyst.

## Live demos

- **Vercel (recommended):** https://tomato-boost-incrementality.vercel.app/ — use this link for the most reliable demo experience.
- **Render (alternative):** https://tomato-boost-incrementality.onrender.com — hosted on Render's free tier.

**Render free-tier note:** Render spins down this web service after 15 minutes without incoming traffic. The first visit after it has spun down can take about a minute while the service starts again. This is a free-tier cold-start delay, not a permanent shutdown. If the Render site is slow to load or unavailable, please use the [Vercel deployment](https://tomato-boost-incrementality.vercel.app/) instead.

## What I found
- Counting every order within 24 hours of a click gives a 3.12x return.
- Comparing early and late launch cities, the extra return is about **0.46x** (95% interval -0.21 to 1.20), so it could be zero.
- Kolkata's week 21 dip lines up with UPI payments failing on Android 7.4.0. The evidence is strong, but it is not proof.

## What's inside
- `build.py`: builds the star schema, runs the tests and answers the 15 questions
- `docs/answers.md`: the answers with their SQL
- `docs/executive_readout.pdf`: the 2-page readout and CFO memo
- `semantic.yaml`: tables and metric definitions for the analyst
- `app.py`: the two dashboards and the analyst (`POST /api/ask`)

## AI analyst accuracy
I wrote 20 test questions. The first run scored 15/20. After adding exact metric definitions it scored 20/20 on the same questions. Since I tuned it on them, expect it to do worse on new ones. That run was on my laptop.

It has made mistakes. It once reported Chennai's ROAS as 56x because a join duplicated rows. The correct figure is 2.96x.

It only reads data, and it asks a question back when a request is unclear.

## Run it
    pip install -r requirements.txt
    # put GEMINI_API_KEY=your-key in a .env file
    uvicorn app:app
    python tests/eval.py http://localhost:8000

To rebuild from the raw CSVs:

    pip install numpy pandas reportlab
    python build.py path/to/csvs
    python report.py

## Choices I made
- GMV is the item value of delivered orders.
- Attribution is last click, 24 hours, same customer and restaurant.
- CTR uses all served impressions.
- Week 1 starts on Monday, 6 April 2026.
- I removed repeated order rows and merged different spellings of city names.

## Extras
- Anomaly alerts on the city cards.
- A 4-week sales forecast with a range, backtested on the earlier weeks.
- A budget optimiser that shifts spend between cities. It uses attributed return, not incremental, so treat it as something to test.

## Limits
There are only nine cities, so the estimate is uncertain. The forecast does not model festivals, rain or growth. The optimiser assumes returns stay the same as spend changes.

I used AI assistance to build this project.

## Deployments

| Platform | Status | Link |
|---|---|---|
| Vercel | Alternative / Recommended | [Open Website](https://tomato-boost-incrementality.vercel.app/) |
| Render | Free-tier deployment | [Open Website](https://tomato-boost-incrementality.onrender.com) |

---

**If the Render deployment is not responding, please use the Vercel link to access the application.**