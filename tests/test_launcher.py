import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

LAUNCHER = runpy.run_path(str(Path(__file__).absolute().parents[1] / "betclic-poker-linux"))
LauncherError = LAUNCHER["LauncherError"]


class ClientTest(unittest.TestCase):
    def make_package(self, tmp, **files):
        package = tmp / "client.msix"
        with ZipFile(package, "w") as z:
            z.writestr("AppxManifest.xml", """<Package xmlns="urn:sample">
              <Identity Name="fr.betclic.poker" ProcessorArchitecture="x64" Version="1.0.0.0"/>
              <Applications><Application Executable="betclic_poker.exe"/></Applications>
              </Package>""")
            z.writestr("betclic_poker.exe", b"MZtest")
            for name, content in files.items():
                z.writestr(name, content)
        return package

    def test_extracts_only_into_destination(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            package = self.make_package(root, **{"data/asset": b"data"})
            self.assertEqual(LAUNCHER["extract_client"](package, root / "out"), "1.0.0.0")
            self.assertEqual((root / "out/betclic_poker.exe").read_bytes(), b"MZtest")

    def test_rejects_non_local_paths_before_writing_them(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            package = self.make_package(root, **{"../escaped": b"no"})
            with self.assertRaises(LauncherError):
                LAUNCHER["extract_client"](package, root / "out")
            self.assertFalse((root / "escaped").exists())

    def test_runtime_uses_xdg_path(self):
        with patch.dict("os.environ", {"XDG_DATA_HOME": "/tmp/profile-example"}):
            self.assertEqual(LAUNCHER["data_root"](), Path("/tmp/profile-example/betclic-poker-linux"))
