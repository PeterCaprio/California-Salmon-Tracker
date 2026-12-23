"""Shaded-relief land-cover map of the Klamath basin (UTM 10N): one wide 120 m overview and 30 m tiles over the basin.
Usage: render_base.py GEODIR SITEDIR"""
import sys,os,json,math,numpy as np
from multiprocessing import Pool
from PIL import Image
from scipy.ndimage import gaussian_filter as G,map_coordinates as mc
from pyproj import Transformer
from shapely import transform,prepare,box
from shapely.geometry import shape
geo,site=sys.argv[1:3];RES=120;K=4;T=1024
fw=Transformer.from_crs(4326,32610,always_xy=True).transform;inv=Transformer.from_crs(32610,4326,always_xy=True).transform
B=transform(shape(json.load(open(geo+'/basin.json'))['features'][0]['geometry']),fw,interleaved=False)
bx0,by0,bx1,by1=B.bounds;h=int((by1-by0+28000)/RES);w=5200;x0=(bx0+bx1)/2-w*RES/2;y1=by1+14000
# reservoirs drained in 2024 but still water in the 2021 land cover (lon/lat boxes)
DRAINED=[(-122.46,41.925,-122.22,42.005),(-122.075,42.115,-122.02,42.165)]
hx=lambda s:np.array([int(s[i:i+2],16) for i in(1,3,5)],'f4')/255
ramp=lambda v,xs,cs:np.stack([np.interp(v,xs,[hx(q)[i] for q in cs]) for i in range(3)],-1).astype('f4')
COV={20:'#9A8D5B',40:'#CBC797',50:'#CDBFAE',60:'#C2BAAA',70:'#F4F5F2',80:'#8FB4C1',90:'#A8BF79',100:'#A8BF79'}
_c={}
def src(n):
    if n not in _c:
        if n[0]=='d': _c[n]=(np.load(f'{geo}/{n}.npy',mmap_mode='r'),json.load(open(f'{geo}/{n}.json')))
        else: d=np.load(f'{geo}/{n}.npz');_c[n]=(d['a'],dict(w=float(d['w']),n=float(d['n']),ppd=int(d['ppd'])))
    return _c[n]
def grid(X0,Y1,nw,nh,res,dn,cn):
    X,Y=np.meshgrid(X0+(np.arange(nw)+.5)*res,Y1-(np.arange(nh)+.5)*res);lon,lat=inv(X,Y);a,m=src(dn);z=m['z']
    px=((lon+180)/360*2**z-m['x0'])*256-.5;py=((1-np.arcsinh(np.tan(np.radians(lat)))/math.pi)/2*2**z-m['y0'])*256-.5
    i0,j0=max(0,int(py.min())-2),max(0,int(px.min())-2);sub=np.asarray(a[i0:int(py.max())+3,j0:int(px.max())+3])
    Z=mc(sub,[py-i0,px-j0],order=1,mode='nearest').astype('f4');c,m=src(cn)
    lc=c[np.clip(((m['n']-lat)*m['ppd']).astype(int),0,c.shape[0]-1),np.clip(((lon-m['w'])*m['ppd']).astype(int),0,c.shape[1]-1)].copy()
    for q in DRAINED: lc[(lc==80)&(lon>q[0])&(lat>q[1])&(lon<q[2])&(lat<q[3])]=30
    return lon,lat,Z,lc
def light(Z,res,ve):
    gy,gx=np.gradient(Z,res);gx,gy=gx*ve,-gy*ve;s=np.arctan(np.hypot(gx,gy));a=np.arctan2(-gx,-gy);al=math.radians(38);o=0
    for d,wt in((315,.40),(270,.20),(360,.20),(225,.12),(45,.08)): o=o+wt*np.clip(math.sin(al)*np.cos(s)+math.cos(al)*np.sin(s)*np.cos(math.radians(d)-a),0,1)
    return o.astype('f4'),np.degrees(np.arctan(np.tan(s)/ve))
def shade(Z,res):
    Z=np.maximum(Z,0);f=RES/res;broad,_=light(G(Z,.8*f),res,2.4)
    if f==1: return broad,_
    fine,sl=light(G(Z,1.0),res,1.7);return .5*broad+.5*fine,sl
def mask(X0,Y1,nw,nh,res):
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    return rasterize([B],(nh,nw),transform=from_origin(X0,Y1,res,res),dtype='uint8').astype('f4')
def paint(X0,Y1,nw,nh,res,dn,cn,lohi):
    f=RES/res;lon,lat,Z,lc=grid(X0,Y1,nw,nh,res,dn,cn)
    tree=ramp(Z,[0,350,900,1500,1900,2400],['#4C6E3A','#557A3C','#628A47','#527A44','#3D6340','#2F4E2A'])
    dry=np.clip((lon+122.3)/1.0,0,1)[...,None]*.32;tree=tree*(1-dry)+hx('#8C9A5C')*dry
    col=np.ones((nh,nw,3),'f4')*hx('#C9B98C')
    for k,v in COV.items(): col[lc==k]=hx(v)
    col[lc==10]=tree[lc==10];col=np.stack([G(col[...,i],.6 if f==1 else 1.0) for i in range(3)],-1)
    hs,sl=shade(Z,res);lo,hi=lohi if lohi else np.percentile(hs,[1,99.5]);hs=np.clip((hs-lo)/(hi-lo),0,1.08)
    zs=np.maximum(Z,0);ao=np.clip((zs-G(zs,18*f))/260,-1,1)
    rock=(np.clip((Z-1900)/500,0,1)*np.clip((sl-22)/14,0,1)*.4)[...,None];col=col*(1-rock)+np.array([.62,.60,.56],'f4')*rock
    img=col*((.60+.62*hs)*(1+.10*ao))[...,None]
    sea=G(((Z<=1)&(lon<-123.85)&((lc==0)|(lc==80))).astype('f4'),.7)
    wet=G((lc==80).astype('f4'),.5 if f==1 else .8)[...,None]*.8;img=img*(1-wet)+hx('#8FB4C1')*wet
    shore=np.clip(G(sea,9*f),0,1)[...,None];sc=hx('#B9D0D2')*(1-shore)+hx('#94B7C1')*shore;S=sea[...,None];img=img*(1-S)+sc*S
    m=mask(X0,Y1,nw,nh,res);edge=G(m,7*f)[...,None];mm=G(m,1.0*f)[...,None]
    gray=img.mean(-1,keepdims=True)*np.array([1.04,1.0,.90],'f4');faded=((img*.35+gray*.65)*.42+hx('#F3ECD9')*.58)*(1-.16*edge*(1-mm))
    img=img*S+(img*mm+faded*(1-mm))*(1-S);lum=img.mean(-1,keepdims=True);img=img*S+(lum+(img-lum)*.80)*(1-S)
    return img,(lo,hi)
def save(img,p,q): Image.fromarray((np.clip(img,0,1)*255).astype('u1')).save(p,quality=q,method=4)
PAD=170
def raw(t): # hillshade sample used to fix one contrast stretch for all tiles
    i,j=t;r=RES/K;_,_,Z,_=grid(x0+i*T*r,y1-j*T*r,T,T,r,'dem12','cover30');return shade(Z,r)[0][::9,::9].ravel()
def tile(a):
    (i,j),lh=a;r=RES/K;n=T+2*PAD;img,_=paint(x0+(i*T-PAD)*r,y1-(j*T-PAD)*r,n,n,r,'dem12','cover30',lh)
    save(img[PAD:-PAD,PAD:-PAD],f'{site}/tiles/{i}-{j}.webp',76)
def overview(_):
    img,_=paint(x0,y1,w,h,RES,'demw','coverw',None);save(img,site+'/base.webp',82)
if __name__=='__main__':
    os.makedirs(site+'/tiles',exist_ok=True);s=T*RES/K;prepare(B)
    L=[(i,j) for i in range(int(w*RES/s)+1) for j in range(int(h*RES/s)+1) if B.intersects(box(x0+i*s-1500,y1-(j+1)*s-1500,x0+(i+1)*s+1500,y1-j*s+1500))]
    json.dump(dict(x0=x0,y1=y1,res=RES,w=w,h=h,tile=T//K,tiles=[f'{i}-{j}' for i,j in L],basin=[(bx0-x0)/RES,(y1-by1)/RES,(bx1-x0)/RES,(y1-by0)/RES]),open(geo+'/frame.json','w'))
    with Pool(4) as p:
        o=p.map_async(overview,[0],chunksize=1);v=np.concatenate(p.map(raw,L[::6],chunksize=1));lh=tuple(np.percentile(v,[1,99.5]));p.map(tile,[(t,lh) for t in L],chunksize=1);o.get()
    print(w,h,len(L),lh)
