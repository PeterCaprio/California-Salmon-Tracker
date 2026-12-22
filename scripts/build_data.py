"""Assemble site/salmon.json from saved USGS responses and transcribed counts. Usage: build_data.py RAWDIR RUNTABLE.json OUT.json"""
import sys,json,re,datetime as D,statistics as S
raw,table,out=sys.argv[1:4]
t=next(r['full_content'] for r in json.load(open(table))['results']).replace('**','')
yrs=None;Y={}
for ln in t.split('\n'):
    m=re.fullmatch(r'\s*((?:19|20)\d\d)\s+((?:19|20)\d\d)(?:\s+((?:19|20)\d\d))?\s*',ln)
    if m: yrs=[y for y in m.groups() if y]
    for k,n in(('Total In-river Run','basin'),('Shasta River basin','shasta'),('Scott River basin','scott'),('Bogus Creek basin','bogus')):
        if ln.strip().startswith(k):
            v=[int(x.replace(',','')) for x in re.findall(r'\d[\d,]*',ln.split(k,1)[1])]
            assert len(v)==9
            for i,y in enumerate(yrs): Y.setdefault(n,{})[int(y)]=v[3*i+1]
assert all(sorted(v)==list(range(1978,2026)) for v in Y.values())
typ={k:round(S.median([v[y] for y in range(2016,2026)])) for k,v in Y.items()}
# CDFW in-season updates, net upstream adults. sp: this year, last year
ST=dict(
 shasta=dict(name='Shasta River',through='Dec 10',chinook=[3568,5859],coho=[2,7],steelhead=[62,208]),
 scott=dict(name='Scott River',through='Dec 10',chinook=[1106,2876],coho=[2106,509],steelhead=[241,557]),
 bogus=dict(name='Bogus Creek',through='Dec 10',chinook=[5,316],coho=[3,12],steelhead=[9,None]),
 shovel=dict(name='Shovel Creek',through='Dec 10',chinook=[83,263],coho=[3,3],steelhead=[1,0]),
 jenny=dict(name='Jenny Creek',through='Dec 10',chinook=[16,208],coho=[0,0],steelhead=[0,1]))
W=dict(chinook={'2026':[['09-10',35],['09-17',629],['09-24',2020],['10-01',3197],['10-08',3528],['10-15',3632],['10-29',4364],['11-12',4738],['11-19',4777],['12-10',4778]],
  '2025':[['09-25',2644],['10-02',4246],['10-09',5809],['10-16',7338],['10-22',8117],['11-06',9522],['11-13',9522],['11-20',9523],['11-24',9524],['12-04',9522]]},
 coho={'2026':[['10-29',0],['11-05',3],['11-12',34],['11-19',789],['11-24',799],['12-03',2069],['12-10',2106]],
  '2025':[['11-04',36],['11-20',38],['11-24',42],['12-04',38]]})
names={'11509500':'Klamath at Keno','11516530':'Klamath below Iron Gate','11517500':'Shasta near Yreka','11519500':'Scott near Fort Jones','11523000':'Klamath at Orleans','11530000':'Trinity at Hoopa','11530500':'Klamath near the mouth'}
d26={s['sourceInfo']['siteCode'][0]['value']:{v['dateTime'][:10]:float(v['value']) for v in s['values'][0]['value'] if float(v['value'])>=0} for s in json.load(open(raw+'/dv26.json'))['value']['timeSeries']}
now={};tmp={}
for s in json.load(open(raw+'/iv.json'))['value']['timeSeries']:
    c=s['sourceInfo']['siteCode'][0]['value'];v=s['values'][0]['value']
    if v and float(v[-1]['value'])>-99 and v[-1]['dateTime']>'2026-12-20': (now if s['variable']['variableCode'][0]['value']=='00060' else tmp)[c]=(float(v[-1]['value']),v[-1]['dateTime'][:16])
days=[(D.date(2026,9,1)+D.timedelta(i)) for i in range(112)];G=[]
for c,n in names.items():
    L=[l.rstrip('\n').split('\t') for l in open(f'{raw}/stat_{c}.rdb') if l[0]!='#'];h=L[0];q={}
    for r in L[2:]:
        d=dict(zip(h,r));q[int(d['month_nu']),int(d['day_nu'])]=[float(d[k]) if d.get(k) else None for k in('p10_va','p25_va','p50_va','p75_va')]
    x=now[c][0];p=q[12,21];w='Very low' if x<p[0] else 'Low' if x<p[1] else 'Normal' if x<=p[3] else 'High'
    G.append(dict(id=c,name=n,now=x,at=now[c][1],temp=tmp.get(c,[None])[0],state=w,flow=[d26[c].get(d.isoformat()) for d in days],lo=[q[d.month,d.day][1] for d in days],mid=[q[d.month,d.day][2] for d in days],hi=[q[d.month,d.day][3] for d in days]))
    print(n,x,p,w)
json.dump(dict(asof='2026-12-21',counted='Dec 10',years=Y,typical=typ,stations=ST,weekly=W,above=[[2023,None,'Blocked'],[2024,7742,''],[2025,13310,''],[2026,None,'Final count pending']],gauges=G,flowStart='2026-09-01'),open(out,'w'),separators=(',',':'))
print(typ,{s:[sum(x[s][i] or 0 for x in ST.values()) for i in(0,1)] for s in('chinook','coho','steelhead')})
