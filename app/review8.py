from project_cut import *
from PIL import Image,ImageDraw
import io
p,s=load(sys.argv[1])
assets=[x for x in s['assets'] if x['type']=='video'][:24]
out=Image.new('RGB',(720,len(assets)*112))
for i,a in enumerate(assets):
 v=next((v for v in s['shots'] if v['assetId']==a['id']),{})
 for j,t in enumerate([.25,1.5,2.75]):
  img=Image.open(io.BytesIO(still(s['slateProject'],a['id'],round((v.get('start',0)+t)*30))))
  img.thumbnail((240,100));out.paste(img,(j*240+55,i*112))
 ImageDraw.Draw(out).text((0,i*112+40),a['name'][:5],fill='white')
out.save(root/'wip/review8.jpg')

