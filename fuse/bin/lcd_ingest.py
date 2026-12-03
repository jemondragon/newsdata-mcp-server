"""Parse an LCD LoanStats Weekly Trend Lines .pptx into long-format rows for fuse/history/lcd_credit_weekly.csv.
Usage: python3 -I lcd_ingest.py deck.pptx DECK_DATE(YYYY-MM-DD) existing.csv > new_rows.csv  (prints only rows not already present)"""
import sys,csv,datetime,calendar,re
from pptx import Presentation
deck,deck_date,existing=sys.argv[1],sys.argv[2],sys.argv[3]
def norm(c):
    s=str(c).strip()
    try: return (datetime.date(1899,12,30)+datetime.timedelta(days=int(float(s)))).isoformat()
    except: pass
    m=re.fullmatch(r'([A-Z][a-z]{2})-(\d{2})',s)
    if m:
        dt=datetime.datetime.strptime(s,'%b-%y'); return dt.replace(day=calendar.monthrange(dt.year,dt.month)[1]).date().isoformat()
    m=re.fullmatch(r'(\d{1,2})/(\d{1,2})/(\d{4})',s)
    if m: return datetime.date(int(m[3]),int(m[1]),int(m[2])).isoformat()
    if s.startswith('ME ') or s.startswith('3ME '):
        mm,dd,yy=s.split()[-1].split('/'); return datetime.date(2000+int(yy),int(mm),int(dd)).isoformat()
    return None  # partial periods like '12/1 - 12/3/26' are skipped
# (title substring, series-name substring, metric, multiplier, unit)
MAP=[("Distressed Ratio","Amount","distress_ratio_amt",100,"pct"),
     ("Distressed Ratio","Issuers","distress_ratio_issuers",100,"pct"),
     ("Secondary Spreads of 1000","Percent by Amount","spread1000_amt",100,"pct"),
     ("Secondary Spreads of 1000","By Number","spread1000_count",100,"pct"),
     ("Default Rate By Principal","","ltm_default_amt",100,"pct"),
     ("Default Rate by Number","LTM #","ltm_default_issuers",100,"pct"),
     ("First-Lien Yield to Maturity","=All-B","newissue_ytm_b",100,"pct"),
     ("First-Lien Yield to Maturity","=All-BB","newissue_ytm_bb",100,"pct"),
     ("Upfront Fee by Rating","B+/B","upfront_fee_b",1,"bp"),
     ("Monthly New-Issue First-Lien Covenant-Lite","Percent","covlite_share_month",100,"pct"),
     ("Monthly US Leveraged Finance","Institutional","inst_loan_volume_month",1,"usd_bn")]
rows=[]
p=Presentation(deck)
for s in p.slides:
    title=' '.join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame)
    for sh in s.shapes:
        if sh.has_chart:
            for pl in sh.chart.plots:
                cats=list(pl.categories)
                for se in pl.series:
                    for t,n,metric,mult,unit in MAP:
                        nm=(se.name or '').strip(); ok=(nm==n[1:]) if n.startswith('=') else (n in nm)
                        if t.lower() in title.lower() and ok and not (metric=='ltm_default_amt' and max(v or 0 for v in se.values)>1):
                            for c,v in zip(cats,se.values):
                                d=norm(c)
                                if d and v is not None: rows.append((deck_date,d,metric,round(v*mult,4),unit,'LCD LoanStats Weekly'))
        if sh.has_table and 'Pro Forma Credit Statistics' in title:
            tb=[[c.text.strip() for c in r.cells] for r in sh.table.rows]
            hdr=next(r for r in tb if r and r[0]=='' and any('/' in x for x in r))
            for r in tb:
                lab={'EBITDA-Capex/Cash Interest':'cov_ebitda_capex_int','EBITDA/Cash Interest':'cov_ebitda_int','Total Debt/EBITDA':'total_debt_ebitda','Lev Thru First-Lien Debt':'flien_debt_ebitda'}.get(r[0])
                if lab:
                    for h,v in zip(hdr[1:],r[1:]):
                        if not v: continue
                        if h.startswith('3ME'): d=norm(h)
                        else: mm,yy=h.split('/'); d=datetime.date(2000+int(yy),int(mm),calendar.monthrange(2000+int(yy),int(mm))[1]).isoformat()
                        rows.append((deck_date,d,lab,float(v),'x','LCD LoanStats Weekly (large corporate, rolling 3M)'))
seen=set()
try:
    for r in csv.DictReader(open(existing)): seen.add((r['obs_date'],r['metric']))
except FileNotFoundError: pass
w=csv.writer(sys.stdout)
for r in dict.fromkeys(rows):
    if (r[1],r[2]) not in seen: w.writerow(r); seen.add((r[1],r[2]))
