"""Rebuild hashes and verify all archived files after any report or repository edits."""
import hashlib, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
target=root.parent/'lin_wang_sharma_final-project_fa26.zip'
manifest=root/'PACKAGE_SHA256_MANIFEST.txt'
ignore={'.git','.venv','.pytest_cache','__pycache__','runtime','.DS_Store','node_modules'}
def include(p):
    return (p.is_file() and not p.is_symlink() and not ignore.intersection(p.relative_to(root).parts)
            and not p.name.startswith(('~$','.~lock.')) and p.suffix not in {'.pyc','.key','.pem','.db'}
            and (not p.name.startswith('.env') or p.name=='.env.example'))
files=[p for p in sorted(root.rglob('*')) if include(p) and p!=manifest]
entries={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
manifest.write_text(''.join(f'{h}  {k}\n' for k,h in entries.items()))
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
    for p in files+[manifest]:z.write(p,root.name+'/'+p.relative_to(root).as_posix())
with zipfile.ZipFile(target) as z:
    assert z.testzip() is None
    for k,h in entries.items():assert hashlib.sha256(z.read(root.name+'/'+k)).hexdigest()==h
print(len(entries),'verified files plus manifest',target)
