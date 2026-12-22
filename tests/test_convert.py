"""Build-time check of the actual two-page conversion worker, without user content."""
import os, tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as root:
    os.environ['ATLAS_DATA']=root
    assert not os.getenv('RAILWAY_PROJECT_ID')
    import app
    file=Path(root)/'pages.doc'
    file.write_bytes(br'{\rtf1\ansi One\page Two\page Three}')
    sample=app.render_sample('smoke',str(file),'doc')
    assert len(sample)==2 and sample[0]!=sample[1]
    print('PASS Writer and PDF preview conversion')
