"""Immutable blobs with matching local test and Azure production-demo adapters."""
from pathlib import Path,PurePosixPath
import os,tempfile
from hashlib import sha256
from .config import ROOT,STATE,BLOB_BACKEND

def digest(data):return sha256(data).hexdigest()
def check(path):
    p=PurePosixPath(path)
    if not path or p.is_absolute() or '..' in p.parts or '\\' in path:raise ValueError('Invalid blob path')
    return str(p)
class Local:
    def __init__(self):self.root=STATE/'lake';self.root.mkdir(exist_ok=True)
    def get(self,path):
        p=check(path); f=self.root/p
        return (f if f.exists() else ROOT/'data'/p).read_bytes()
    def put(self,path,data):
        f=self.root/check(path);f.parent.mkdir(parents=True,exist_ok=True)
        if f.exists():
            if f.read_bytes()!=data:raise ValueError('Immutable path conflict')
        else:
            # Publish a complete file atomically so a polling worker never reads a partial CSV.
            fd,tmp=tempfile.mkstemp(prefix='.staging-',dir=f.parent)
            try:
                with os.fdopen(fd,'wb') as out:out.write(data);out.flush();os.fsync(out.fileno())
                try:os.link(tmp,f)
                except FileExistsError:
                    if f.read_bytes()!=data:raise ValueError('Immutable path conflict')
            finally:os.unlink(tmp)
    def list(self,prefix):return sorted(str(f.relative_to(self.root)) for f in (self.root/check(prefix)).rglob('*.csv'))
class Azure:
    def __init__(self):
        import os
        from azure.storage.blob import BlobServiceClient
        if os.getenv('AZURE_STORAGE_CONNECTION_STRING'):
            client=BlobServiceClient.from_connection_string(os.environ['AZURE_STORAGE_CONNECTION_STRING'])
        elif os.getenv('AZURE_STORAGE_SAS_TOKEN'):
            client=BlobServiceClient(os.environ['AZURE_STORAGE_ACCOUNT_URL'],credential=os.environ['AZURE_STORAGE_SAS_TOKEN'])
        else:
            from azure.identity import DefaultAzureCredential
            client=BlobServiceClient(os.environ['AZURE_STORAGE_ACCOUNT_URL'],credential=DefaultAzureCredential())
        self.c=client.get_container_client(os.getenv('AZURE_CONTAINER','lotlink-lake'))
    def get(self,path):return self.c.download_blob(check(path)).readall()
    def put(self,path,data):
        from azure.core.exceptions import ResourceExistsError
        try:self.c.upload_blob(check(path),data,overwrite=False)
        except ResourceExistsError:
            if self.get(path)!=data:raise ValueError('Immutable path conflict')
    def list(self,prefix):return sorted(b.name for b in self.c.list_blobs(name_starts_with=check(prefix)+'/') if b.name.endswith('.csv'))
def storage():
    if BLOB_BACKEND=='local':return Local()
    if BLOB_BACKEND=='azure':return Azure()
    raise ValueError('Unknown BLOB_BACKEND')
