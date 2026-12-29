"""Fine terrain (~28 m) and land cover (30 m) for the zoomed-in map, plus wide low-detail surroundings. Usage: fetch_detail.py GEODIR dem|cover|wide"""
import sys,io,os,math,json,numpy as np,urllib.request
from concurrent.futures import ThreadPoolExecutor as T
from PIL import Image
from shapely.geometry import shape,box
from shapely.prepared import prep
geo,what=sys.argv[1:3]
B=shape(json.load(open(geo+'/basin.json'))['features'][0]['geometry']);W,S,E,N=B.bounds
def tile(z,x,y):
    for k in range(4):
        try: d=urllib.request.urlopen(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png',timeout=20).read();break
        except Exception as e:
            if k==3: raise
    i=np.asarray(Image.open(io.BytesIO(d)).convert('RGB')).astype('f4');return i[...,0]*256+i[...,1]+i[...,2]/256-32768
def xy(z,lon,lat): return (lon+180)/360*2**z,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*2**z
def lonlat(z,x,y): return x/2**z*360-180,math.degrees(math.atan(math.sinh(math.pi*(1-2*y/2**z))))
def dem(z,w,s,e,n,name,clip=None):
    x0,y0=map(int,xy(z,w,n));x1,y1=map(int,xy(z,e,s))
    a=np.lib.format.open_memmap(f'{geo}/{name}.npy','w+','f4',((y1-y0+1)*256,(x1-x0+1)*256))
    L=[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1) if clip is None or clip.intersects(box(*lonlat(z,x,y+1),*lonlat(z,x+1,y)))]
    def one(t): a[(t[1]-y0)*256:(t[1]-y0+1)*256,(t[0]-x0)*256:(t[0]-x0+1)*256]=tile(z,*t)
    with T(48) as p: list(p.map(one,L))
    a.flush();json.dump(dict(x0=x0,y0=y0,z=z),open(f'{geo}/{name}.json','w'));print(name,a.shape,len(L),'tiles',flush=True)
def cover(w,s,e,n,ppd,name):
    import rasterio
    from rasterio.windows import from_bounds
    out=np.zeros((round((n-s)*ppd),round((e-w)*ppd)),'u1')
    def one(t):
        lo,la=t;a,b,c,d=max(w,lo),max(s,la),min(e,lo+3),min(n,la+3)
        if a>=c or b>=d: return
        u=f'/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N{la:02d}W{-lo:03d}_Map.tif'
        try:
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='3',GDAL_HTTP_RETRY_DELAY='1'),rasterio.open(u) as r:
                q=r.read(1,window=from_bounds(a,b,c,d,r.transform),out_shape=(round((d-b)*ppd),round((c-a)*ppd)))
        except rasterio.errors.RasterioIOError as x: print('no tile',lo,la,str(x)[:60]);return
        i,j=round((n-d)*ppd),round((a-w)*ppd);out[i:i+q.shape[0],j:j+q.shape[1]]=q
    q=[(lo,la) for lo in range(-129,-116,3) for la in(39,42)]
    with T(8) as p: list(p.map(one,q))
    np.savez_compressed(f'{geo}/{name}.npz',a=out,w=w,n=n,ppd=ppd);print(name,out.shape,np.unique(out),flush=True)
if what=='dem': dem(12,W-.05,S-.05,E+.05,N+.05,'dem12',prep(B.buffer(.09)))
if what=='cover': cover(round(W-.15,1),round(S-.15,1),round(E+.15,1),round(N+.15,1),3600,'cover30')
if what=='wide': dem(10,-127.4,39.7,-117.6,43.7,'demw');cover(-127.4,39.7,-117.6,43.7,1000,'coverw')
