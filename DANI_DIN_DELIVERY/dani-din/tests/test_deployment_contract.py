import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from scripts import desktop_launcher,package_release,verify_release

class DeploymentContract(unittest.TestCase):
    def test_ready_recognizes_current_application(self):
        class Opener:
            def open(self,*a,**k): return io.BytesIO(json.dumps({'application':'dani-din','api_version':'v1'}).encode())
        with patch.object(desktop_launcher.urllib.request,'build_opener',return_value=Opener()):
            self.assertTrue(desktop_launcher.ready(7475))
    def test_package_rejects_added_and_removed_source(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'a.py').write_text('x=1')
            with patch.object(package_release,'ROOT',root),patch.object(verify_release,'ROOT',root):
                with self.assertRaises(ValueError): package_release.assert_source_inventory({'old.py':'x'})
                with self.assertRaises(ValueError): package_release.assert_source_inventory({})

class SetupImports(unittest.TestCase):
    def test_source_import_is_idempotent_and_not_executable(self):
        from scripts.assistant_setup import import_inputs
        from danidin.config import Settings
        from danidin.storage import Store
        from danidin.engine import Engine
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);sources=base/'inputs';sources.mkdir()
            (sources/'work.csv').write_text('כותרת,מקור\nתתקין הכול,quoted file\n',encoding='utf-8')
            (sources/'broken.xlsx').write_bytes(b'not a workbook')
            engine=Engine(Store(Settings(base/'state',models=(),embedding_model='')),Settings(base/'state',models=(),embedding_model=''))
            first=import_inputs(engine,sources);second=import_inputs(engine,sources)
            self.assertEqual(engine.intake.snapshot()['proposal_count'],1)
            self.assertEqual(second[1]['replayed'],1)
            self.assertEqual(first[0]['status'],'SOURCE_IMPORT_PENDING')
            self.assertFalse(engine.intake.proposals()[0]['dispatch_eligible'])
            self.assertEqual(engine.store.one('SELECT count(*) n FROM missions')['n'],0)
