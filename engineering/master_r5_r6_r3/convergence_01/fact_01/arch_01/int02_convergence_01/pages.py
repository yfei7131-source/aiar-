from stage import *
import importlib.metadata
import pypdfium2 as pdf
print(sys.version,importlib.metadata.version('pypdfium2'))
for k,ps in dict(s3=[78],bq25170=[3,7,14],csd85301q2=[1,10]).items():
 p=D/'delivery'/(k+'.pdf')
 assert sha(p.read_bytes())==obj('PUBLIC_READS.json')[k]['sha256']
 with pdf.PdfDocument(p) as docu:
  for i in ps:
   page=docu[i-1]
   img=page.render(scale=(1480 if k=='s3' else 1060)/page.get_width()).to_pil()
   out=p.with_name(k+str(i)+'.png')
   with out.open('xb') as f:img.save(f,format='PNG')
   print(k,i,sha(out.read_bytes()),flush=True)
