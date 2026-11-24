"""Tests pretrained runtime routing without loading CNN weights."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch,Mock
import numpy as np

class EngineTests(unittest.TestCase):
    def module(self):
        model=Mock()
        cv=types.SimpleNamespace(data=types.SimpleNamespace(haarcascades='mock/'),CascadeClassifier=lambda p:types.SimpleNamespace(empty=lambda:False))
        spec=importlib.util.spec_from_file_location('pretrained_engine_test',Path(__file__).resolve().parents[1]/'face_engine.py')
        module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'cv2':cv,'deepface':types.SimpleNamespace(DeepFace=model)}):spec.loader.exec_module(module)
        return module,model
    def test_uses_pretrained_vgg_gallery_not_saved_classifiers(self):
        module,model=self.module()
        engine=module.FaceEngine(dataset_dir='dataset')
        frame=types.SimpleNamespace(empty=False,iloc=[{'identity':'dataset/Hiras/photo.jpg'}])
        model.find.return_value=[frame]
        self.assertEqual(engine.identify(np.ones((4,4,3))),'Hiras')
        model.build_model.assert_called_once_with('VGG-Face')
        self.assertEqual(model.find.call_args.kwargs['db_path'],'dataset')
        self.assertEqual(model.find.call_args.kwargs['model_name'],'VGG-Face')
        self.assertFalse(hasattr(engine,'classifier'))
    def test_refresh_uses_same_gallery_backend_and_reports_failure(self):
        module,model=self.module()
        with tempfile.TemporaryDirectory() as d:
            image=Path(d)/'Hiras';image.mkdir();(image/'photo.jpg').write_bytes(b'dummy')
            engine=module.FaceEngine(dataset_dir=d)
            self.assertTrue(engine.rebuild_embeddings())
            self.assertEqual(model.find.call_args.kwargs['detector_backend'],'skip')
            model.find.side_effect=RuntimeError('simulated')
            with self.assertLogs(level='ERROR'):self.assertFalse(engine.rebuild_embeddings())
            self.assertIn('RuntimeError',engine.last_error)

if __name__=='__main__':unittest.main()
