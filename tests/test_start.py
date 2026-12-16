import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import start


def touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'')


class StartTest(unittest.TestCase):
    def test_find_nested_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            game = base / 'UT4' / 'UnrealTournament'
            touch(game / start.FOLDERS['ut4Root'][1][0])
            touch(base / 'Editor-but-not-named' / start.FOLDERS['editorRoot'][1][0])
            touch(base / 'UnrealTournamentEditor' / 'readme.txt')
            self.assertEqual(start.find('ut4Root', [base]), [game.resolve()])
            self.assertEqual(start.find('editorRoot', [base]), [])

    def test_write_config_keeps_other_keys_and_backs_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / 'game'
            touch(game / start.FOLDERS['ut4Root'][1][1])
            config = root / 'config.json'
            config.write_text(json.dumps({'player': 'Someone', 'privateTerms': ['x']}))
            with mock.patch.object(start, 'CONFIG', config), mock.patch.object(start, 'find', return_value=[]), \
                    redirect_stdout(StringIO()):
                start.main(['--game', str(game)])
            cfg = json.loads(config.read_text())
            self.assertEqual(cfg['ut4Root'], game.resolve().as_posix())
            self.assertEqual(cfg['privateTerms'], ['x'])
            self.assertTrue((root / 'config.json.bak').exists())

    def test_refuses_wrong_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(start, 'CONFIG', Path(tmp) / 'config.json'), self.assertRaises(SystemExit):
                start.main(['--game', tmp])
            self.assertFalse((Path(tmp) / 'config.json').exists())


if __name__ == '__main__':
    unittest.main()
