"""Refresh site/salmon.json: river levels straight from USGS, fish counts from data/counts.json. Usage: python3 scripts/update.py"""
import json,datetime as D,urllib.request,pathlib,sys
R=pathlib.Path(__file__).resolve().parent.parent;C=json.load(open(R/'data/counts.json'));U='https://waterservices.usgs.gov/nwis/'
NAMES={'11509500':'Klamath at Keno','11516530':'Klamath below Iron Gate','11517500':'Shasta near Yreka','11519500':'Scott near Fort Jones','11523000':'Klamath at Orleans','11530000':'Trinity at Hoopa','11530500':'Klamath near the mouth'}
ids=','.join(NAMES)
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen(U+u,timeout=60).read().decode()
        except Exception as e: err=e
    sys.exit(f'USGS did not answer, nothing written: {err}')
# ---- checks on the counts: stop rather than publish something odd
def need(ok,msg):
    if not ok: sys.exit('Check data/counts.json: '+msg)
need(sum(a[2] for a in C['areas'])==C['areasTotal'],'areas do not add up to areasTotal')
for k,s in C['stations'].items():
    for sp in('chinook','coho','steelhead'): need(all(v is None or isinstance(v,int) and v>=0 for v in s[sp]),f'{k} {sp}')
for sp in('chinook','coho','steelhead'): need(C.get('lastYear',{}).get(sp) in('same week','full season'),f'lastYear.{sp} must say "same week" or "full season"')
for sp,y in C['weekly'].items():
    for yr,w in y.items():
        need([d for d,_ in w]==sorted({d for d,_ in w}),f'weekly {sp} {yr} dates');need(all(a[1]-b[1]<=max(10,a[1]*.05) for a,b in zip(w,w[1:])),f'weekly {sp} {yr} drops by more than 5%')
s=str(C['season'])
for sp,ks in(('chinook',C['stations']),('coho',['scott'])): need(C['weekly'][sp][s][-1][1]==sum(C['stations'][k][sp][0] for k in ks),f'last weekly {sp} does not match the stations')
# ---- river levels
start=D.date(C['season'],9,1);today=D.datetime.now(D.timezone(D.timedelta(hours=-8))).date();end=min(today-D.timedelta(1),D.date(C['season']+1,5,31));days=[start+D.timedelta(i) for i in range((end-start).days+1)]
dv={t['sourceInfo']['siteCode'][0]['value']:{v['dateTime'][:10]:float(v['value']) for v in t['values'][0]['value'] if float(v['value'])>=0} for t in json.loads(get(f'dv/?format=json&sites={ids}&parameterCd=00060&statCd=00003&startDT={start}&endDT={end}'))['value']['timeSeries']}
now,tmp={},{}
for t in json.loads(get(f'iv/?format=json&sites={ids}&parameterCd=00060,00010'))['value']['timeSeries']:
    c=t['sourceInfo']['siteCode'][0]['value'];v=t['values'][0]['value']
    if v and float(v[-1]['value'])>-99 and v[-1]['dateTime'][:10]>=str(today-D.timedelta(2)): (now if t['variable']['variableCode'][0]['value']=='00060' else tmp)[c]=(float(v[-1]['value']),v[-1]['dateTime'][:16])
G=[]
for c,n in NAMES.items():
    if c not in now or c not in dv: print('no current reading, left out:',n);continue
    L=[l.split('\t') for l in get(f'stat/?format=rdb&sites={c}&statReportType=daily&statTypeCd=p10,p25,p50,p75&parameterCd=00060').splitlines() if l and l[0]!='#'];h=L[0];q={}
    for r in L[2:]:
        d=dict(zip(h,r));q[int(d['month_nu']),int(d['day_nu'])]=[float(d[k]) if d.get(k) else None for k in('p10_va','p25_va','p50_va','p75_va')]
    x=now[c][0];p=q[today.month,today.day];w='Very low' if x<p[0] else 'Low' if x<p[1] else 'Normal' if x<=p[3] else 'High'
    G.append(dict(id=c,name=n,now=x,at=now[c][1],temp=tmp.get(c,[None])[0],state=w,flow=[dv[c].get(str(d)) for d in days],lo=[q[d.month,d.day][1] for d in days],hi=[q[d.month,d.day][3] for d in days]));print(f'{n}: {x:.0f} cfs, {w}')
need(len(G)>=5,'fewer than five gauges answered')
out={k:v for k,v in C.items() if k!='areasTotal'};out.update(asof=str(today),gauges=G,flowStart=str(start))
json.dump(out,open(R/'site/salmon.json','w'),separators=(',',':'),ensure_ascii=False);print('wrote site/salmon.json,',today)
