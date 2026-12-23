"""Named Klamath rivers from USGS NHD bulk shapefiles (one per HUC-8). Usage: fetch_rivers.py OUTDIR"""
import sys,json,os,zipfile,urllib.request,glob,warnings
from concurrent.futures import ThreadPoolExecutor as T
warnings.filterwarnings('ignore')
import geopandas as gpd,pandas as pd
out=sys.argv[1]
HU=['18010201','18010202','18010203','18010204','18010205','18010206','18010207','18010208','18010209','18010210','18010211','18010212']
R=['Klamath River','Trinity River','South Fork Trinity River','Salmon River','North Fork Salmon River','South Fork Salmon River','Scott River','Shasta River','Bogus Creek','Jenny Creek','Shovel Creek','Fall Creek','Spencer Creek','Williamson River','Sprague River','Sycan River','Wood River','Lost River','Link River','Blue Creek','New River','North Fork Trinity River','East Fork Scott River','South Fork Scott River','North Fork Sprague River','South Fork Sprague River','Hayfork Creek']
def one(h):
    f=f'{out}/nhd/{h}.zip'
    if not os.path.exists(f):
        urllib.request.urlretrieve(f'https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHD/HU8/Shape/NHD_H_{h}_HU8_Shape.zip',f+'.part');os.rename(f+'.part',f)
    r=[]
    for n in sorted(x for x in zipfile.ZipFile(f).namelist() if 'NHDFlowline' in x and x.endswith('.shp') and 'VAA' not in x):
        g=gpd.read_file(f'zip://{f}!{n}');g.columns=[c.lower() if c!='geometry' else c for c in g.columns]
        g=g[g.gnis_name.isin(R)][['gnis_name','geometry']];g['hu']=h;r.append(g)
    print(h,os.path.getsize(f)//10**6,'MB',sum(map(len,r)),flush=True);return pd.concat(r)
if __name__=='__main__':
    os.makedirs(out+'/nhd',exist_ok=True)
    with T(12) as p: g=pd.concat(list(p.map(one,HU)))
    g=gpd.GeoDataFrame(g,crs=4269).to_crs(32610);g.geometry=g.geometry.force_2d();g.to_file(out+'/rivers.gpkg');print(g.groupby('gnis_name').geometry.apply(lambda s:round(s.length.sum()/1000)).to_dict())
