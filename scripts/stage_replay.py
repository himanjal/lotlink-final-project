"""Replays a genuine prior snapshot as two arrivals. Never call it newly collected NHTSA data."""
import argparse,io,json
import pandas as pd,joblib
from lotlink.config import ROOT,DEMO_REPLAY
from lotlink.storage import storage
from lotlink.ml import REPLAY_MASK
from lotlink.pipeline import PREFIX

def stage(which):
    if not DEMO_REPLAY:raise RuntimeError('Set LOTLINK_REPLAY=1 and use a separate demo database')
    st=storage();raw=st.get('raw/external/nhtsa_recalls_sample.csv')
    from lotlink.storage import digest
    assert digest(raw)==digest((ROOT/'data/raw/external/nhtsa_recalls_sample.csv').read_bytes()), 'Replay source differs from preserved Part III extract'
    f=pd.read_csv(io.BytesIO(raw),dtype=str,keep_default_na=False)
    m=joblib.load(ROOT/'models/recall_component_classifier_extended.joblib');train=set(m['train_CAMPNO'])
    initial=f[f.CAMPNO.isin(train)].copy();new=f[~f.CAMPNO.isin(train)].copy()
    assert len(initial.CAMPNO.unique())==76 and len(new.CAMPNO.unique())==26
    # Omit one existing label from the arrival to simulate a text-only feed; the unmodified source is retained.
    new.loc[new.CAMPNO==REPLAY_MASK,'COMPNAME']=''
    if which in ('initial','both'):st.put(f'{PREFIX}/01_initial_76.csv',initial.to_csv(index=False).encode())
    if which in ('update','both'):st.put(f'{PREFIX}/02_replay_26.csv',new.to_csv(index=False).encode())
    return {'initial_rows':len(initial),'update_rows':len(new),'masked_campaign':REPLAY_MASK,'kind':'historical replay; not new collection or independent test'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('which',choices=['initial','update','both']);print(json.dumps(stage(p.parse_args().which),indent=2))
