"""Private SQLite snapshots for a single-instance deployment, never served by HTTP."""
import os
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path
from threading import Lock, Thread

DAY=86400
MIB=1024**2

def copy_verified(source,dest):
    """Write a consistent SQLite copy, including committed WAL data, into a new file."""
    if dest.exists():raise FileExistsError(dest)
    with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as src:
        with closing(sqlite3.connect(dest)) as snapshot:
            os.chmod(dest,0o600)
            src.backup(snapshot,pages=256,sleep=.05)
            snapshot.execute('pragma journal_mode=delete')
            snapshot.execute('pragma secure_delete=on')
            names={r[0] for r in snapshot.execute("select name from sqlite_master where type='table'")}
            if not {'users','items','orders'}.issubset(names):raise sqlite3.DatabaseError('Unexpected schema')
            # Restoring old login tokens or unreviewed password changes is unsafe.
            for table in ('push_queue','push_devices','sessions','manual_recovery_requests','code_attempts'):
                if table in names:snapshot.execute('delete from '+table)
            snapshot.commit()
            if snapshot.execute('pragma quick_check').fetchall()!=[('ok',)]:
                raise sqlite3.DatabaseError('Snapshot integrity check failed')

class Backups:
    def __init__(self,root):
        self.root=Path(root)
        self.source=self.root/'atlas.db'
        self.folder=self.root/'db-backups'
        self.lock=Lock()
        self.next_check=0
        self.error=''
        self.last=0

    def copies(self):
        return sorted(self.folder.glob('atlas-????????.sqlite3'))

    def status(self):
        files=self.copies()
        latest=int(files[-1].stat().st_mtime) if files else None
        return dict(latest=latest,count=len(files),error=self.error,running=self.lock.locked(),
                    freeMB=shutil.disk_usage(self.root).free//MIB)

    def refresh(self,manual=False):
        if not self.lock.acquire(blocking=False):return False
        try:
            self.folder.mkdir(mode=0o700,parents=True,exist_ok=True)
            today=time.strftime('%Y%m%d',time.gmtime(time.time()+8*3600))
            target=self.folder/('atlas-'+today+'.sqlite3')
            if not manual and target.exists():return True
            size=sum(p.stat().st_size for p in (self.source,self.root/'atlas.db-wal') if p.is_file())
            if shutil.disk_usage(self.root).free<2*size+64*MIB:
                self.error='空间不足，请检查持久卷容量。'
                return False
            with tempfile.TemporaryDirectory(dir=self.folder) as work:
                temp=Path(work)/'snapshot.db'
                copy_verified(self.source,temp)
                os.replace(temp,target)
            for stale in self.copies()[:-7]:stale.unlink()
            self.error=''
            self.last=time.monotonic()
            return True
        except (sqlite3.Error,OSError):
            self.error='备份未完成，请检查存储卷和数据库。'
            return False
        finally:
            self.lock.release()

    def check_later(self):
        now=time.monotonic()
        if now<self.next_check:return
        self.next_check=now+900
        Thread(target=self.refresh,daemon=True,name='daily-db-copy').start()

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Validate a private snapshot and restore only to an empty directory.')
    parser.add_argument('snapshot',type=Path)
    parser.add_argument('new_directory',type=Path)
    args=parser.parse_args()
    os.umask(0o077)
    args.new_directory.mkdir(mode=0o700,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.new_directory) as temp:
        staged=Path(temp)/'verified.db'
        copy_verified(args.snapshot,staged)
        os.replace(staged,args.new_directory/'atlas.db')
    print('Verified private copy ready. Original data unchanged.')
