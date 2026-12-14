from ed import *
import pypdfium2 as pdf, pypdfium2.raw as lib,ctypes
p=D.parent/'int02_convergence_01/delivery/s3.pdf'
assert sha(p.read_bytes())==prev('SOURCE_INDEX')['public']['s3']['sha256']
with pdf.PdfDocument(p) as docu:
 page=docu[76];i=ctypes.c_int();link=lib.FPDF_LINK()
 while lib.FPDFLink_Enumerate(page.raw,ctypes.byref(i),ctypes.byref(link)):
  a=lib.FPDFLink_GetAction(link)
  if a and lib.FPDFAction_GetType(a)==3:
   u=ctypes.create_string_buffer(1400)
   lib.FPDFAction_GetURIPath(docu.raw,a,u,1400);print(u.value)
