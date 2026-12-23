"""Project rivers, basin, stations, dams and gauges into base-map pixels. Usage: build_vectors.py GEODIR OUT.json"""
import sys,json,warnings,networkx as nx;warnings.filterwarnings('ignore')
import geopandas as gpd,numpy as np
from shapely.geometry import shape,LineString,Point
from shapely.ops import linemerge,unary_union,substring,nearest_points
from pyproj import Transformer
geo,out=sys.argv[1:3];F=json.load(open(geo+'/frame.json'));fw=Transformer.from_crs(4326,32610,always_xy=True).transform
g=gpd.read_file(geo+'/rivers.gpkg');U={n:unary_union(list(d.geometry)) for n,d in g.groupby('gnis_name')}
P=lambda lo,la:Point(fw(lo,la))
px=lambda p:[round((p.x-F['x0'])/F['res'],1),round((F['y1']-p.y)/F['res'],1)]
def main(names,a,b):
    """shortest path along river lines between points a and b (drops side channels)"""
    G=nx.Graph()
    for n in names:
        u=U[n]
        for l in (u.geoms if hasattr(u,'geoms') else [u]):
            c=[(round(x),round(y)) for x,y in l.coords]
            for p,q in zip(c,c[1:]):
                if p!=q: G.add_edge(p,q,w=((p[0]-q[0])**2+(p[1]-q[1])**2)**.5)
    # bridge small gaps between components
    comps=[list(c) for c in nx.connected_components(G)]
    from scipy.spatial import cKDTree
    comps.sort(key=len,reverse=True)
    for i,c in enumerate(comps[1:],1):
        t=cKDTree(comps[i]);best=None
        for j,o in enumerate(comps):
            if j==i: continue
            d,k=t.query(o);m=int(d.argmin())
            if best is None or d[m]<best[0]: best=(d[m],o[m],comps[i][k[m]])
        G.add_edge(best[1],best[2],w=best[0]*3)
    N=np.array(G.nodes);near=lambda p:tuple(int(v) for v in N[((N-[p.x,p.y])**2).sum(1).argmin()])
    return LineString(nx.shortest_path(G,near(a),near(b),weight='w'))
ends=lambda n:[Point(c) for l in (U[n].geoms if hasattr(U[n],'geoms') else [U[n]]) for c in (l.coords[0],l.coords[-1])]
mouth=lambda n,t:min(ends(n),key=lambda p:p.distance(U[t]))
def head(n,m): return max(ends(n),key=lambda p:p.distance(m))
K=main(['Klamath River','Link River'],P(-124.083,41.546),P(-121.80,42.236))
L={'Klamath River':K}
par={'Trinity River':'Klamath River','South Fork Trinity River':'Trinity River','Salmon River':'Klamath River','North Fork Salmon River':'Salmon River','South Fork Salmon River':'Salmon River','Scott River':'Klamath River','Shasta River':'Klamath River','Bogus Creek':'Klamath River','Jenny Creek':'Klamath River','Shovel Creek':'Klamath River','Spencer Creek':'Klamath River','New River':'Trinity River','North Fork Trinity River':'Trinity River','East Fork Scott River':'Scott River','South Fork Scott River':'Scott River','Hayfork Creek':'South Fork Trinity River','Sprague River':'Williamson River','Sycan River':'Sprague River','North Fork Sprague River':'Sprague River','South Fork Sprague River':'Sprague River'}
for n,t in par.items():
    m=mouth(n,t);L[n]=main([n],m,head(n,m))
wm=min(ends('Williamson River'),key=lambda p:p.distance(P(-121.96,42.47)));L['Williamson River']=main(['Williamson River'],wm,head('Williamson River',wm))
wd=min(ends('Wood River'),key=lambda p:p.distance(P(-121.98,42.59)));L['Wood River']=main(['Wood River'],wd,head('Wood River',wd))
# end the lake's inflows at the shore (180 m back, to clear the line's width), not out in the lake
_lk=[shape(f['geometry']) for f in json.load(open(geo+'/lakes.json'))['features'] if f['properties'].get('GNIS_NAME',f['properties'].get('gnis_name')) in('Upper Klamath Lake','Agency Lake')]
_lk=gpd.GeoSeries(_lk,crs=4326).to_crs(32610).buffer(0).union_all().buffer(180)
for n in('Williamson River','Wood River'):
    d=L[n].difference(_lk);L[n]=max(getattr(d,'geoms',[d]),key=lambda a:a.length);print(n,'trimmed to',round(L[n].length/1000,1),'km')
lr=ends('Lost River');L['Lost River']=main(['Lost River'],min(lr,key=lambda p:p.distance(P(-121.50,41.93))),max(lr,key=lambda p:p.distance(P(-121.50,41.93))))
sn=lambda lo,la,n:nearest_points(L[n],P(lo,la))[0]
st=lambda n,m:L[n].interpolate(m)
ig=sn(-122.4353,41.9336,'Klamath River')
pts=dict(shasta=st('Shasta River',183),scott=st('Scott River',18*1609.34),bogus=st('Bogus Creek',400),jenny=st('Jenny Creek',60),shovel=st('Shovel Creek',30),
 sonar=K.interpolate(K.project(ig)-700),trinity=sn(-123.64,41.03,'Trinity River'))
# middle of each area, for nest surveys and last year's whole run
KT=nearest_points(K,Point(L['Trinity River'].coords[0]))[0];T=L['Trinity River'];lw=sn(-122.7929,40.7279,'Trinity River');k=lambda p:K.project(p)
sh=nearest_points(K,Point(L['Shasta River'].coords[0]))[0];hc=sn(-123.3806,41.7929,'Klamath River');cp=sn(-122.3336,41.9797,'Klamath River')
areas=dict(lower=K.interpolate(k(KT)*.55),trinity=T.interpolate(T.project(lw)*.72),trincreeks=st('North Fork Trinity River',14000),trinhatch=lw,salmon=st('Salmon River',14000),midcreeks=K.interpolate((k(KT)+k(hc))/2),
 middle=K.interpolate((k(sh)+k(hc))/2),scott=pts['scott'],shasta=pts['shasta'],bogus=pts['bogus'],hatch=K.interpolate(k(cp)-3500),upcreeks=pts['jenny'],upper=K.interpolate(k(pts['shovel'])+9000),spencer=st('Spencer Creek',1500),keno=K.interpolate(k(sn(-121.9489,42.1342,'Klamath River'))+7000))
dams={'Iron Gate':ig,'Copco 1':sn(-122.3336,41.9797,'Klamath River'),'Copco 2':sn(-122.3560,41.9735,'Klamath River'),'J.C. Boyle':sn(-122.0497,42.1226,'Klamath River'),
 'Keno':sn(-121.9489,42.1342,'Klamath River'),'Link River':sn(-121.8013,42.2343,'Klamath River'),'Lewiston':sn(-122.7929,40.7279,'Trinity River')}
far=sn(-121.27,42.44,'Sprague River')
def dirn(p,l):
    s=l.project(p);a,b=l.interpolate(max(0,s-500)),l.interpolate(s+500);return round(float(np.degrees(np.arctan2(-(b.y-a.y),b.x-a.x))),1)
cut=lambda l,a,b:substring(l,l.project(a),l.project(b))
spm=Point(L['Sprague River'].coords[0]);reop=[cut(K,ig,Point(K.coords[-1])),cut(L['Williamson River'],Point(L['Williamson River'].coords[0]),spm),cut(L['Sprague River'],spm,far)]
pl=lambda l,t=130:[px(Point(c)) for c in l.simplify(t).coords]
b=gpd.GeoSeries([shape(json.load(open(geo+'/basin.json'))['features'][0]['geometry'])],crs=4326).to_crs(32610)[0]
bp=max(b.geoms,key=lambda a:a.area) if hasattr(b,'geoms') else b
sl=LineString([fw(x,42.0) for x in np.linspace(-124.21,-118.4,60)])
ga={'11530500':('Klamath River'),'11530000':('Trinity River'),'11523000':('Klamath River'),'11519500':('Scott River'),'11517500':('Shasta River'),'11516530':('Klamath River'),'11509500':('Klamath River')}
gl={'11530500':(-123.97948,41.51093),'11530000':(-123.67363,41.04982),'11523000':(-123.53446,41.30343),'11519500':(-123.01501,41.64066),'11517500':(-122.59556,41.82288),'11516530':(-122.44417,41.92788),'11509500':(-121.96223,42.13320)}
place={'Mount Shasta':(-122.1949,41.4092,'14,179 ft'),'Mount McLoughlin':(-122.3155,42.4445,'9,495 ft'),'Thompson Peak':(-123.0467,41.0004,''),'Mount Eddy':(-122.4790,41.3196,''),'Preston Peak':(-123.6110,41.8348,'')}
lake={'Upper Klamath Lake':(-121.90,42.39,60),'Trinity Lake':(-122.72,40.87,40),'Clear Lake':(-121.13,41.86,45),'Tule Lake':(-121.53,41.90,35),'Crater Lake':(-122.106,42.944,40)}
town={'Yreka':(-122.6345,41.7354),'Klamath Falls':(-121.7817,42.2249),'Happy Camp':(-123.3806,41.7929),'Orleans':(-123.5409,41.3018),'Hoopa':(-123.6745,41.0504),'Weaverville':(-122.9420,40.7310),'Fort Jones':(-122.8400,41.6079),'Klamath':(-124.0384,41.5265),'Chiloquin':(-121.8656,42.5776),'Somes Bar':(-123.4756,41.3760)}
json.dump(dict(rivers={n:pl(l,12) for n,l in L.items()},reopened=[pl(l,12) for l in reop],basin=[px(Point(c)) for c in bp.exterior.simplify(40).coords]),open(out.replace('map.json','map-fine.json'),'w'),separators=(',',':'))
json.dump(dict(box=F['basin'],tile=F['tile'],tiles=F['tiles'],lakes={k:px(P(*v[:2]))+[v[2]] for k,v in lake.items()},state=px(P(-123.72,42.0)),w=F['w'],h=F['h'],mpp=F['res'],rivers={n:pl(l) for n,l in L.items()},reopened=[pl(l) for l in reop],basin=[px(Point(c)) for c in bp.exterior.simplify(300).coords],border=[px(Point(c)) for c in sl.coords],
 stations={k:px(p) for k,p in pts.items()},areas={k:px(p) for k,p in areas.items()},dams={k:px(p)+[dirn(p,L['Trinity River'] if k=='Lewiston' else K)] for k,p in dams.items()},far=px(far),
 gauges={k:px(nearest_points(L[ga[k]],P(*v))[0]) for k,v in gl.items()},peaks={k:px(P(*v[:2]))+[v[2]] for k,v in place.items()},towns={k:px(P(*v)) for k,v in town.items()}),open(out,'w'),separators=(',',':'))
print({n:round(l.length/1609.34) for n,l in L.items()});print({k:round(K.project(p)/1609.34) for k,p in dams.items() if k!='Lewiston'})
