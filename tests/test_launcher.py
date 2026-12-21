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


class CloseStatusTest(unittest.TestCase):
    def test_only_known_status_after_visible_window_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "launch.log"
            log.write_text("libEGL warning: failed to create dri2 screen\n")
            failed = LAUNCHER["is_failed_exit"]
            self.assertFalse(failed(0, False, log))
            self.assertTrue(failed(255, False, log))
            self.assertFalse(failed(255, True, log))
            self.assertTrue(failed(1, True, log))
            log.write_text("wine: Unhandled page fault\n")
            self.assertTrue(failed(255, True, log))


class FontStyleTest(unittest.TestCase):
    def test_selects_named_medium_width_instead_of_condensed_medium(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        names = Mock()
        names.getDebugName.side_effect = {1: "Condensed Medium", 2: "Medium"}.get
        instances = [
            SimpleNamespace(subfamilyNameID=1, coordinates={"wght": 500, "wdth": 0, "slnt": 0}),
            SimpleNamespace(subfamilyNameID=2, coordinates={"wght": 500, "wdth": 400, "slnt": 0}),
        ]
        select = LAUNCHER["medium_coordinates"]
        self.assertIsNone(select({"fvar": SimpleNamespace(instances=instances[:1]), "name": names}))
        self.assertEqual(select({"fvar": SimpleNamespace(instances=instances), "name": names}),
                         {"wght": 500, "wdth": 400, "slnt": 0})

class IconTest(unittest.TestCase):
    def test_client_icon_is_copied_locally_with_no_client_change(self):
        with tempfile.TemporaryDirectory() as d, patch.dict("os.environ", {"XDG_DATA_HOME": d}):
            root = Path(d)
            client = root / "client-fixture"
            source = client / LAUNCHER["CLIENT_ICON"]
            source.parent.mkdir(parents=True)
            data = bytes.fromhex("89504e470d0a1a0a0000000d494844520000010000000100")
            source.write_bytes(data)
            copy_icon = LAUNCHER["copy_client_icon"]
            self.assertTrue(copy_icon(client))
            target = root / "icons/hicolor/256x256/apps/betclic-poker-linux.png"
            self.assertEqual(target.read_bytes(), data)
            self.assertEqual(source.read_bytes(), data)
            source.write_bytes(b"invalid")
            self.assertFalse(copy_icon(client))
            self.assertEqual(target.read_bytes(), data)
