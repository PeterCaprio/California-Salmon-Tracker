"""Fetch terrain, land cover, rivers and basin boundary for the Klamath map. Usage: fetch_geo.py OUTDIR"""
import sys,os,math,json,io,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor as T
import numpy as np
from PIL import Image
out=sys.argv[1];os.makedirs(out,exist_ok=True)
W,S,E,N=-124.75,39.95,-120.45,43.40;Z=10
def get(u,data=None,tries=3):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u,data=data),timeout=45).read()
        except Exception as e: err=e
    raise err
def dem():
    f=lambda lon,lat:((lon+180)/360*2**Z,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*2**Z)
    x0,y0=map(int,f(W,N));x1,y1=map(int,f(E,S))
    a=np.zeros(((y1-y0+1)*256,(x1-x0+1)*256),'f4')
    def one(t):
        x,y=t;im=np.asarray(Image.open(io.BytesIO(get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png'))).convert('RGB')).astype('f4')
        a[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]=im[...,0]*256+im[...,1]+im[...,2]/256-32768
    with T(24) as p: list(p.map(one,[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]))
    np.savez_compressed(f'{out}/dem.npz',a=a,x0=x0,y0=y0,z=Z);print('dem',a.shape,a.min(),a.max(),flush=True)
def cover():
    import rasterio
    from rasterio.enums import Resampling
    def one(t):
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT='45'):
            with rasterio.open(f'/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif') as d:
                return t,d.read(1,out_shape=(3000,3000),resampling=Resampling.nearest),tuple(d.bounds)
    with T(4) as p: r=list(p.map(one,['N39W126','N39W123','N42W126','N42W123']))
    np.savez_compressed(f'{out}/cover.npz',**{t:a for t,a,b in r});print('cover',[(t,b,np.unique(a)) for t,a,b in r],flush=True)
API='https://hydro.nationalmap.gov/arcgis/rest/services/'
def q(layer,where,offset=0.0004,extra={}):
    feats=[];o=0
    while True:
        d=urllib.parse.urlencode(dict(where=where,outFields='*',outSR=4326,f='geojson',geometry=f'{W},{S},{E},{N}',geometryType='esriGeometryEnvelope',inSR=4326,maxAllowableOffset=offset,geometryPrecision=5,resultOffset=o,resultRecordCount=1000,**extra)).encode()
        j=json.loads(get(API+layer+'/query',d))
        if 'features' not in j: raise RuntimeError(str(j)[:300])
        feats+=j['features'];n=len(j['features']);o+=n
        if n<1000 : return {'type':'FeatureCollection','features':feats}
def save(n,layer,where,**k):
    try: j=q(layer,where,**k);json.dump(j,open(f'{out}/{n}.json','w'));print(n,len(j['features']),flush=True)
    except Exception as e: print('FAIL',n,repr(e)[:300],flush=True)
if __name__=='__main__':
    R=['Klamath River','Trinity River','South Fork Trinity River','Salmon River','North Fork Salmon River','South Fork Salmon River','Scott River','Shasta River','Bogus Creek','Jenny Creek','Shovel Creek','Fall Creek','Spencer Creek','Williamson River','Sprague River','Sycan River','Wood River','Lost River','Link River','Indian Creek','Clear Creek','Blue Creek','New River','North Fork Trinity River','East Fork Scott River','South Fork Scott River','North Fork Sprague River','South Fork Sprague River']
    with T(5) as p:
        fs=[p.submit(dem),p.submit(cover),p.submit(save,'basin','wbd/MapServer/3',"huc6='180102'",offset=0.002),
            p.submit(save,'rivers','nhd/MapServer/6',"gnis_name IN (%s)"%','.join("'%s'"%r for r in R)),
            p.submit(save,'lakes','nhd/MapServer/12',"gnis_name IN ('Upper Klamath Lake','Trinity Lake','Clair Engle Lake','Clear Lake Reservoir','Tule Lake','Lower Klamath Lake','Lewiston Lake','Agency Lake','Gerber Reservoir')")]
        for f in fs:
            try: f.result()
            except Exception as e: print('FAIL',repr(e)[:400])
