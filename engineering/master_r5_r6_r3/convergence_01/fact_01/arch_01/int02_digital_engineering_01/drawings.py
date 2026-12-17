from ed import *
import pypdfium2 as pdf
s=prev('SOURCE_INDEX')['public']
for k,ps in dict(bq25170=[3],csd85301q2=[10]).items():
 p=D.parent/'int02_convergence_01/delivery'/(k+'.pdf')
 assert sha(p.read_bytes())==s[k]['sha256']
 with pdf.PdfDocument(p) as docu:
  if k=='bq25170':
   for i in range(len(docu)-8,len(docu)):
    txt=docu[i].get_textpage().get_text_range()
    print(i+1,txt[:56].replace('\n',' '))
    if 'BOARD LAYOUT' in txt:ps.extend([i+1,i+2])
  for i in ps:
   page=docu[i-1];img=page.render(scale=800/page.get_width()).to_pil()
   t=D/'delivery'/(k+str(i)+'.png')
   with t.open('xb') as f:img.save(f,format='PNG')
   print(k,i,sha(t.read_bytes()))
