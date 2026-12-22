"""Render an isolated two-page sample. Never serve a PDF from this process."""
import sys
from pathlib import Path
from PIL import Image, ImageOps
import os, shutil, subprocess

def render(source,dest):
    try:
        import pypdfium2 as pdfium
    except ImportError:
        import pymupdf
        with pymupdf.open(source) as doc:
            for i in range(min(len(doc),2)):
                page=doc[i]
                scale=1200/max(page.rect.width,page.rect.height)
                pix=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),colorspace=pymupdf.csRGB,alpha=False)
                Image.frombytes('RGB',(pix.width,pix.height),pix.samples).save(dest/f'{i+1}.jpg',quality=84)
        return
    with pdfium.PdfDocument(source) as doc:
        for i in range(min(len(doc),2)):
            page=doc[i]
            scale=1200/max(page.get_size())
            bitmap=page.render(scale=scale)
            bitmap.to_pil().convert('RGB').save(dest/f'{i+1}.jpg',quality=84)
            bitmap.close()
            page.close()


def isolate():
    import ctypes as c
    import errno,resource,socket
    resource.setrlimit(resource.RLIMIT_AS,(1536*1024**2,1536*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(35,40))
    resource.setrlimit(resource.RLIMIT_FSIZE,(150*1024**2,150*1024**2))
    # Local IPC is needed by Writer. Document conversion never needs network access.
    lib=c.CDLL('libseccomp.so.2')
    lib.seccomp_init.restype=c.c_void_p
    policy=c.c_void_p(lib.seccomp_init(0x7fff0000))
    syscall=lib.seccomp_syscall_resolve_name(b'socket')
    class Arg(c.Structure):
        _fields_=[('arg',c.c_uint),('op',c.c_int),('a',c.c_uint64),('b',c.c_uint64)]
    if not policy or syscall<0:raise RuntimeError()
    if lib.seccomp_rule_add_array(policy,0x50000|errno.EPERM,syscall,1,c.byref(Arg(0,1,socket.AF_UNIX,0)))!=0:raise RuntimeError()
    if lib.seccomp_load(policy)!=0:raise RuntimeError()
    lib.seccomp_release(policy)

def word(source,dest):
    exe=shutil.which('soffice') or shutil.which('libreoffice') or ('/usr/lib/libreoffice/program/soffice' if sys.platform.startswith('linux') else '/Applications/LibreOffice.app/Contents/MacOS/soffice')
    profile=dest/'profile'
    user=profile/'user'
    user.mkdir(parents=True)
    (user/'registrymodifications.xcu').write_text('''<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
 <item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item>
</oor:items>''')
    subprocess.run([exe,'-env:UserInstallation='+profile.as_uri(),'--headless','--norestore','--nodefault','--nolockcheck',
        '--convert-to','pdf:writer_pdf_Export:{"PageRange":{"type":"string","value":"1-2"}}','--outdir',str(dest),str(source)],
        cwd=dest,timeout=40,check=True)
    render(str(source.with_suffix('.pdf')),dest)

def pictures(source,dest):
    with Image.open(source) as image:
        for i in range(2):
            try:image.seek(i)
            except EOFError:break
            if image.width*image.height>60000000:raise ValueError()
            frame=ImageOps.exif_transpose(image)
            frame.thumbnail((1200,1200))
            if 'A' in frame.getbands() or 'transparency' in frame.info:
                layer=frame.convert('RGBA')
                frame=Image.new('RGB',layer.size,'white')
                frame.paste(layer,mask=layer.getchannel('A'))
            frame.convert('RGB').save(dest/f'{i+1}.jpg',quality=85)

if __name__=='__main__':
    source,dest=map(Path,sys.argv[1:])
    if sys.platform.startswith('linux'):isolate()
    if source.suffix=='.pdf':render(str(source),dest)
    elif source.suffix in ('.doc','.docx'):word(source,dest)
    else:pictures(source,dest)
