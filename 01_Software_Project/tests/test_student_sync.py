"""Names/photo-count metadata sync only; image bytes never leave the station."""
from pathlib import Path
import tempfile,types,unittest
from unittest.mock import patch
import firebase_sync

class SyncMetadataTests(unittest.TestCase):
 def test_gallery_count_change_syncs_metadata_without_images(self):
  docs={};writes=[]
  class Doc:
   def __init__(self,key):self.key=key
   def set(self,data,timeout=None,merge=False):docs[self.key]=data;writes.append(data.copy())
  class Collection:
   def stream(self,timeout=None):return [types.SimpleNamespace(to_dict=lambda data=data:data) for data in list(docs.values())]
   def document(self,key):return Doc(key)
  cloud=types.SimpleNamespace(collection=lambda name:Collection())
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);person=root/'Alex';person.mkdir();(person/'1.jpg').write_bytes(b'private-photo-not-sent')
   with patch.dict('os.environ',{'ATTENDANCE_DATASET_DIR':str(root)}),patch.object(firebase_sync,'_db',cloud),patch.object(firebase_sync,'_roster_signature',None):
    firebase_sync._sync_roster();self.assertEqual(writes[-1]['photo_count'],1);first_count=len(writes)
    firebase_sync._sync_roster();self.assertEqual(len(writes),first_count)
    (person/'2.jpg').write_bytes(b'other-private-photo');firebase_sync._sync_roster();self.assertEqual(writes[-1]['photo_count'],2)
    self.assertTrue(all(set(item)<= {'name','active','station_id','photo_count'} for item in writes));self.assertNotIn(b'private-photo',repr(writes).encode())
if __name__=='__main__':unittest.main()
