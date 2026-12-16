import os,tempfile
os.environ['LOTLINK_STATE']=tempfile.mkdtemp(prefix='lotlink-test-')
os.environ['DATABASE_URL']='sqlite:///'+os.environ['LOTLINK_STATE']+'/test.sqlite'
os.environ['LOTLINK_REPLAY']='1';os.environ['BLOB_BACKEND']='local';os.environ['LOTLINK_RUN_NAMESPACE']='test'
