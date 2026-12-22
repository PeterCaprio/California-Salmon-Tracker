"""Shaded-relief land-cover base for the Klamath basin (UTM 10N). Usage: render_base.py GEODIR OUT.webp"""
import sys,json,math,numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter as G,map_coordinates as mc
from pyproj import Transformer
from shapely.geometry import shape
from shapely import transform as _t
transform=lambda f,g:_t(g,f,interleaved=False)
geo,out=sys.argv[1:3];RES=120
fw=Transformer.from_crs(4326,32610,always_xy=True).transform;inv=Transformer.from_crs(32610,4326,always_xy=True).transform
basin=shape(json.load(open(geo+'/basin.json'))['features'][0]['geometry']);bu=transform(fw,basin)
x0,y0,x1,y1=bu.bounds;x0-=24000;x1+=14000;y0-=14000;y1+=14000
w,h=int((x1-x0)/RES),int((y1-y0)/RES)
json.dump(dict(x0=x0,y1=y1,res=RES,w=w,h=h),open(geo+'/frame.json','w'))
X,Y=np.meshgrid(x0+(np.arange(w)+.5)*RES,y1-(np.arange(h)+.5)*RES);lon,lat=inv(X,Y)
d=np.load(geo+'/dem.npz');z=int(d['z'])
px=((lon+180)/360*2**z-d['x0'])*256-.5;py=((1-np.arcsinh(np.tan(np.radians(lat)))/math.pi)/2*2**z-d['y0'])*256-.5
Zm=mc(d['a'],[py,px],order=1,mode='nearest')
c=np.load(geo+'/cover.npz');lc=np.zeros((h,w),'u1')
for k in c.files:
    n0=int(k[1:3]);w0=-int(k[4:]);m=(lon>=w0)&(lon<w0+3)&(lat>=n0)&(lat<n0+3)
    lc[m]=c[k][np.clip(((n0+3-lat[m])*1000).astype(int),0,2999),np.clip(((lon[m]-w0)*1000).astype(int),0,2999)]
hx=lambda s:np.array([int(s[i:i+2],16) for i in(1,3,5)],'f4')/255
ramp=lambda v,xs,cs:np.stack([np.interp(v,xs,[hx(q)[i] for q in cs]) for i in range(3)],-1)
# WorldCover has one tree class: vary its green by elevation so belts separate
tree=ramp(Zm,[0,350,900,1500,1900,2400],['#4C6E3A','#557A3C','#628A47','#527A46','#3A5E4B','#2C4A27'])
dry=np.clip((lon+122.3)/1.0,0,1)[...,None]; tree=tree*(1-.32*dry)+hx('#8C9A5C')*.32*dry
col=np.ones((h,w,3),'f4')*hx('#D8C88F')
for k,v in {20:'#9A8D5B',30:'#CFC08A',40:'#CBC797',50:'#CDBFAE',60:'#C2BAAA',70:'#F4F5F2',80:'#8FB4C1',90:'#A8BF79',100:'#A8BF79'}.items(): col[lc==k]=hx(v)
col[lc==30]=(hx('#D8C88F')*.55+hx('#B6AE88')*.45)
col[lc==10]=tree[lc==10]
wet=lc==80;col=np.stack([G(col[...,i],.6) for i in range(3)],-1)
zs=G(np.maximum(Zm,0),.8);gy,gx=np.gradient(zs,RES);gx,gy=gx*2.4,-gy*2.4
sl=np.arctan(np.hypot(gx,gy));asp=np.arctan2(-gx,-gy);al=math.radians(38);hs=0
for a,wt in((315,.40),(270,.20),(360,.20),(225,.12),(45,.08)):
    hs=hs+wt*np.clip(math.sin(al)*np.cos(sl)+math.cos(al)*np.sin(sl)*np.cos(math.radians(a)-asp),0,1)
lo,hi=np.percentile(hs,[1,99.5]);hs=np.clip((hs-lo)/(hi-lo),0,1);ao=np.clip((zs-G(zs,18))/260,-1,1)
rock=np.clip((Zm-1900)/500,0,1)*np.clip((np.degrees(np.arctan(np.tan(sl)/2.4))-22)/14,0,1);col=col*(1-.4*rock[...,None])+np.array([.62,.60,.56])*.4*rock[...,None]
img=col*((.60+.62*hs)*(1+.10*ao))[...,None]
sea=(Zm<=1)&(lon<-123.85)&((lc==0)|(lc==80));sea=G(sea.astype('f4'),.7)
img[wet]=img[wet]*.25+hx('#8FB4C1')*.75
shore=np.clip(G(sea,9)*1.0,0,1)[...,None];seac=hx('#B9D0D2')*(1-shore)+hx('#94B7C1')*shore
img=img*(1-sea[...,None])+seac*sea[...,None]
mk=Image.new('L',(w,h),0);dr=ImageDraw.Draw(mk)
for p in (bu.geoms if bu.geom_type=='MultiPolygon' else [bu]): dr.polygon([((a-x0)/RES,(y1-b)/RES) for a,b in p.exterior.coords],fill=255)
m=np.asarray(mk,'f4')/255;edge=G(m,7);mm=np.maximum(G(m,1.0),0)[...,None]
paper=hx('#F3ECD9');land=(1-sea)[...,None]
grey=img.mean(-1,keepdims=True)*np.array([1.04,1.0,.90]);faded=(img*.35+grey*.65)*.42+paper*.58
faded=faded*(1-.16*(edge[...,None]*(1-mm)))
img=np.where(sea[...,None]>.5,img,img*mm+faded*(1-mm))
lum=img.mean(-1,keepdims=True);img=np.where(sea[...,None]>.5,img,lum+(img-lum)*.80)
rng=np.random.default_rng(4);img=img+G(rng.normal(size=(h,w)),.7)[...,None]*.018
Image.fromarray((np.clip(img,0,1)*255).astype('u1')).save(out,quality=84,method=4);print(w,h)
