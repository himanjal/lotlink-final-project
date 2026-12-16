from pathlib import Path
import os
ROOT = Path(__file__).resolve().parents[1]
STATE = Path(os.environ.get('LOTLINK_STATE', ROOT/'runtime')).resolve()
STATE.mkdir(parents=True,exist_ok=True)
DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///'+str(STATE/'lotlink.db'))
BLOB_BACKEND = os.environ.get('BLOB_BACKEND','local')
DEMO_REPLAY = os.environ.get('LOTLINK_REPLAY','0') == '1'
