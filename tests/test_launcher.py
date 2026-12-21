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


class WineRecoveryTest(unittest.TestCase):
    def setUp(self):
        import os
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / "xdg"
        self.profile = self.data / "betclic-poker-linux"
        self.prefix = self.profile / "wine-prefix"
        self.prefix.mkdir(parents=True)
        self.other = self.root / "unibet-prefix"
        self.other.mkdir()
        (self.other / "server-running").touch()
        self.bin = self.profile / LAUNCHER["WINE_NAME"] / "bin"
        self.bin.mkdir(parents=True)
        client = self.profile / "client-fixture"
        client.mkdir()
        (client / LAUNCHER["EXE"]).touch()
        (self.profile / "client-current").write_text(client.name)
        self.exe = Path(__file__).absolute().parents[1] / "betclic-poker-linux"
        self.environment = dict(os.environ, XDG_DATA_HOME=str(self.data),
                                DISPLAY="", WAYLAND_DISPLAY="",
                                WINEPREFIX=str(self.other))
        self.marker = self.profile / "wine-active"
        self.trace = self.profile / "trace"
        self.fake_tool("wine", """
test ! -e "$WINEPREFIX/server-running" || exit 99
: > "$WINEPREFIX/server-running"
printf 'launch\\n' >> "$WINEPREFIX/../trace"
exit "${TEST_EXIT:-0}"
""")
        self.fake_tool("wineserver", """
printf '%s\\n' "$1" >> "$WINEPREFIX/../trace"
case "$1" in
  -k)
    test "${TEST_FAIL_STOP:-0}" = 0 || exit 2
    test -e "$WINEPREFIX/server-running" || exit 1
    rm "$WINEPREFIX/server-running"
    ;;
  -w)
    test ! -e "$WINEPREFIX/server-running"
    ;;
  *) exit 99 ;;
esac
""")

    def fake_tool(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def invoke(self, **overrides):
        import subprocess
        return subprocess.run([str(self.exe)], env=dict(self.environment, **overrides),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, timeout=10, check=False)

    def test_crash_releases_private_server_and_allows_next_launch(self):
        failed = self.invoke(TEST_EXIT="139")
        self.assertEqual(failed.returncode, 1)
        self.assertIn("code 139", failed.stderr)
        self.assertFalse(self.marker.exists())
        self.assertFalse((self.prefix / "server-running").exists())
        self.assertTrue((self.other / "server-running").exists())
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(self.trace.read_text().splitlines(),
                         ["launch", "-k", "-w", "launch", "-k", "-w"])

    def test_recovers_abandoned_session_before_launch(self):
        self.marker.touch()
        (self.prefix / "server-running").touch()
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(self.trace.read_text().splitlines(),
                         ["-k", "-w", "launch", "-k", "-w"])
        self.assertFalse(self.marker.exists())

    def test_normal_exit_defers_failed_cleanup_without_showing_an_error(self):
        closed = self.invoke(TEST_FAIL_STOP="1")
        self.assertEqual(closed.returncode, 0)
        self.assertEqual(closed.stderr, "")
        self.assertTrue(self.marker.exists())
        self.assertIn("Nettoyage Wine reporté", (self.profile / "launch.log").read_text())
        self.assertTrue((self.other / "server-running").exists())
        self.assertEqual(self.invoke().returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_cleanup_failure_does_not_mask_a_client_crash(self):
        crashed = self.invoke(TEST_EXIT="139", TEST_FAIL_STOP="1")
        self.assertEqual(crashed.returncode, 1)
        self.assertIn("code 139", crashed.stderr)
        self.assertTrue(self.marker.exists())

    def test_failed_startup_recovery_does_not_launch_the_client(self):
        self.marker.touch()
        (self.prefix / "server-running").touch()
        blocked = self.invoke(TEST_FAIL_STOP="1")
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("Arrêt de Wine impossible", blocked.stderr)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.trace.read_text().splitlines(), ["-k"])
        self.assertTrue((self.other / "server-running").exists())

    def test_second_launch_does_not_stop_a_locked_session(self):
        import fcntl
        self.marker.touch()
        (self.prefix / "server-running").touch()
        with (self.profile / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            res = self.invoke()
        self.assertEqual(res.returncode, 1)
        self.assertIn("déjà en cours", res.stderr)
        self.assertTrue(self.marker.exists())
        self.assertTrue((self.prefix / "server-running").exists())
        self.assertFalse(self.trace.exists())
