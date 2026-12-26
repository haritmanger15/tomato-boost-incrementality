import json
from reportlab.platypus import SimpleDocTemplate as S,Paragraph as P,Table,PageBreak
from reportlab.lib.styles import getSampleStyleSheet
R=json.load(open('results.json')); s=getSampleStyleSheet(); r=R['rootcause']; b=r['baseline']; w=r['week21']; g=R['gmv']; o=R['orders']
H=lambda t:P(t,s['Heading2']); T=lambda t:P(t,s['BodyText']); B=lambda t:P(t,s['BodyText'],bulletText='•')
story=[P('Is Boost really adding sales?',s['Title']),H('Memo to the CFO'),
T(f"Please don't plan around the 3x figure. It counts every order placed within 24 hours of a click ({R['naive_roas']:.2f}x), including orders we would have received anyway. Comparing early and late launch cities, my best estimate is <b>{R['iroas']:.2f} rupees of extra sales per rupee of ad spend</b>, with a 95% interval of {R['iroas_ci'][0]:.2f} to {R['iroas_ci'][1]:.2f}. The data cannot rule out zero, and even the top of the range is far below 3x."),
H('How I estimated it'),T("Boost went live on 1 June in four cities and on 27 July in the other five. I compared weeks 1 to 8 with weeks 9 to 16, using the five later cities as the control (difference in differences on log weekly delivered GMV). Intervals come from reassigning the 'early' label to every possible set of four cities."),
Table([['','Orders','GMV'],['Lift in early cities',f"{o['effect']:.1%}",f"{g['effect']:.1%}"],['p-value',f"{o['p']:.2f}",f"{g['p']:.2f}"],['Extra amount',f"{o['incremental']:,.0f}",f"INR {g['incremental']:,.0f}"],['Fake launch in week 5',f"{o['placebo']:.1%}",f"{g['placebo']:.1%}"]],style=[('GRID',(0,0),(-1,-1),.5,'grey')]),
T("Before launch the gap between the two groups stayed within about 1.5%, so parallel trends looks reasonable. The fake-launch test is not exactly zero, which is another reason to read the lift with caution. With only nine cities the interval is wide."),
PageBreak(),H('What happened in week 21 (24 to 30 August)'),
T(f"Kolkata GMV was about INR {r['gmv_lost']:,.0f} below the average of the surrounding weeks (19, 20, 22, 23). Traffic was flat ({w['traffic']:,.0f} sessions against {b['traffic']:,.0f}) and order value barely moved ({w['aov']:.0f} against {b['aov']:.0f}). Delivered orders per session fell from {b['conversion']:.1%} to {w['conversion']:.1%}."),
T(f"The cause sits in payments: UPI orders on Android 7.4.0 failed {R['failures'][0]['rate']:.0%} of the time. 7.4.1, iOS and web stayed normal. This is strong evidence but still observational, and 7.4.0 only appears in Kolkata, so release logs should confirm it."),
H('What to change'),
B("Stop quoting 3x. Report attributed and incremental return side by side."),
B("Keep a permanent holdout (some areas or customers without ads) so lift is measured, not assumed."),
B("Pricing: at the current estimate a restaurant pays more for clicks than the extra sales are worth. Test lower click prices or billing on new-to-restaurant customers."),
B("Targeting: test excluding customers who already ordered from that restaurant recently. I have not measured this segment yet."),
B("Releases: alert when payment failures by app version and method jump, and roll out in stages."),
H('Choices and limits'),T("GMV is the item value of delivered orders, without fees or discounts. Attribution is last click, 24 hours, same customer and restaurant. CTR uses all served impressions. Weeks start Monday, week 1 is 6 April. City aliases were merged and repeated order rows removed. Restaurants chose whether to buy Boost, so advertiser comparisons alone would be biased. Sales moving between restaurants in one city does not add to city GMV.")]
S('docs/executive_readout.pdf').build(story)
