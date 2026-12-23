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


class WindowActivationTest(unittest.TestCase):
    def test_selects_only_visible_window_owned_by_the_new_client(self):
        import subprocess
        tree = ('0x123 "Betclic Poker": ("betclic_poker.exe" "betclic_poker.exe")\n'
                '0x456 "Betclic Poker": ("betclic_poker.exe" "betclic_poker.exe")\n'
                '0x789 "Betclic Poker": ("betclic_poker.exe" "betclic_poker.exe")\n')
        with patch("subprocess.run", side_effect=[
            subprocess.CompletedProcess([], 0, tree),
            subprocess.CompletedProcess([], 0, "_NET_WM_PID(CARDINAL) = 2"),
            subprocess.CompletedProcess([], 0, "_NET_WM_PID(CARDINAL) = 42"),
            subprocess.CompletedProcess([], 0, "Map State: IsUnMapped"),
            subprocess.CompletedProcess([], 0, "_NET_WM_PID(CARDINAL) = 42"),
            subprocess.CompletedProcess([], 0, "Map State: IsViewable"),
        ]):
            self.assertEqual(LAUNCHER["client_window_id"](42, {"DISPLAY": ":0"}), "0x789")
        self.assertIsNone(LAUNCHER["client_window_id"](42, {}))

    def test_one_activation_for_matching_window_only_and_original_timestamp(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from Xlib import X, Xatom
        root, window, connection = Mock(), Mock(), Mock()
        connection.screen.return_value.root = root
        connection.create_resource_object.return_value = window
        connection.intern_atom.side_effect = lambda name: name
        window.id = 0x456
        window.get_wm_class.return_value = ("betclic_poker.exe", "betclic_poker.exe")
        window.get_full_property.return_value = SimpleNamespace(value=[42])
        window.get_attributes.return_value.map_state = X.IsViewable
        root.get_full_property.return_value = SimpleNamespace(value=[0x123])
        with patch("Xlib.display.Display", return_value=connection), patch("Xlib.protocol.event.ClientMessage") as event:
            request = LAUNCHER["request_client_activation"]
            request("0x456", 42, {"DISPLAY": ":0", "DESKTOP_STARTUP_ID": "launcher_TIME12345"})
            event.assert_called_once_with(window=window, client_type="_NET_ACTIVE_WINDOW", data=(32, [1, 12345, 0, 0, 0]))
            root.send_event.assert_called_once_with(event.return_value, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            window.get_full_property.assert_called_once_with("_NET_WM_PID", Xatom.CARDINAL)
            # Do not activate an already focused window or a reused ID.
            root.send_event.reset_mock()
            root.get_full_property.return_value = SimpleNamespace(value=[window.id])
            request("0x456", 42, {"DISPLAY": ":0"})
            root.get_full_property.return_value = SimpleNamespace(value=[0x123])
            window.get_full_property.return_value = SimpleNamespace(value=[99])
            request("0x456", 42, {"DISPLAY": ":0"})
            root.send_event.assert_not_called()

    def test_unavailable_x_server_does_not_break_launch(self):
        from Xlib import error
        with patch("Xlib.display.Display", side_effect=error.DisplayConnectionError(":0", "unavailable")):
            LAUNCHER["request_client_activation"]("0x456", 42, {"DISPLAY": ":0"})

    def test_launch_requests_focus_once_and_does_not_steal_it_after_deadline(self):
        from unittest.mock import Mock
        launch = LAUNCHER["launch_client"]
        process = Mock(pid=42)
        process.poll.return_value = None
        process.wait.return_value = 0
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for now, expected_calls in [(12, 1), (45, 0)]:
                with patch.dict(launch.__globals__, {"client_window_id": Mock(return_value="0x456"), "request_client_activation": Mock()}), patch("subprocess.Popen", return_value=process), patch("time.monotonic", side_effect=[10, now]):
                    self.assertEqual(launch(root / "wine", root, {"DISPLAY": ":0"}, root / "log"), (0, True))
                    self.assertEqual(launch.__globals__["request_client_activation"].call_count, expected_calls)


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
        self.assertEqual(self.trace.read_text().splitlines(), ["-k", "-w"])
        self.assertTrue((self.other / "server-running").exists())

    def test_already_closed_server_is_safe_even_if_stop_fails(self):
        self.marker.touch()
        result = self.invoke(TEST_FAIL_STOP="1")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(self.trace.read_text().splitlines(),
                         ["-k", "-w", "launch", "-k", "-w"])
        self.assertTrue((self.other / "server-running").exists())

    def test_stop_timeout_but_wait_confirms_exit(self):
        import subprocess
        env = {"WINEPREFIX": str(self.prefix), "WINESERVER": str(self.bin / "wineserver")}
        with patch("subprocess.run", side_effect=[
            subprocess.TimeoutExpired("wineserver -k", 5),
            subprocess.CompletedProcess([], 0),
        ]) as run:
            LAUNCHER["stop_private_wine"](env)
        self.assertEqual([c.args[0][-1] for c in run.call_args_list], ["-k", "-w"])

    def test_slow_wait_is_retried_but_persistent_timeout_fails(self):
        import subprocess
        env = {"WINEPREFIX": str(self.prefix), "WINESERVER": str(self.bin / "wineserver")}
        timeout = subprocess.TimeoutExpired("wineserver -w", 5)
        for last in (subprocess.CompletedProcess([], 0), timeout):
            with self.subTest(last=last), patch("subprocess.run", side_effect=[
                subprocess.CompletedProcess([], 0), timeout, last,
            ]) as run:
                if last is timeout:
                    with self.assertRaises(LauncherError):
                        LAUNCHER["stop_private_wine"](env)
                else:
                    LAUNCHER["stop_private_wine"](env)
                self.assertEqual([c.args[0][-1] for c in run.call_args_list], ["-k", "-w", "-w"])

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


def version_manifest(version, name="fr.betclic.poker"):
    return f"""<Package xmlns="urn:sample">
      <Identity Name="{name}" ProcessorArchitecture="x64" Version="{version}"/>
      <Applications><Application Executable="betclic_poker.exe"/></Applications>
      </Package>""".encode()


class UpdateCheckTest(unittest.TestCase):
    def setUp(self):
        import io
        self.globals = LAUNCHER["main"].__globals__
        self.package = io.BytesIO()
        with ZipFile(self.package, "w") as archive:
            archive.writestr("AppxManifest.xml", version_manifest("10.10.0.0"))
            # Force an additional range read rather than a full download.
            archive.writestr("data/asset", b"x" * (3 * LAUNCHER["MIB"]))
        self.payload = self.package.getvalue()
        self.requests = []

    def opener(self, req, timeout):
        import io
        import re
        spec = req.get_header("Range")
        self.requests.append(spec)
        if spec.startswith("bytes=-"):
            first, last = len(self.payload) - int(spec[7:]), len(self.payload) - 1
        else:
            first, last = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", spec).groups())
            self.assertEqual(req.get_header("If-match"), '"test"')
        response = io.BytesIO(self.payload[first:last + 1])
        response.status = 206
        response.headers = {"Content-Range": f"bytes {first}-{last}/{len(self.payload)}", "ETag": '"test"'}
        return response

    def test_reads_version_using_only_bounded_ranges(self):
        from unittest.mock import Mock
        with patch("urllib.request.build_opener", return_value=Mock(open=self.opener)):
            self.assertEqual(LAUNCHER["remote_client_version"](), (10, 10, 0, 0))
        self.assertGreater(len(self.requests), 1)
        self.assertLessEqual(len(self.requests), 8)

    def test_never_reads_body_when_range_is_ignored(self):
        from unittest.mock import MagicMock, Mock
        response = MagicMock(status=200, headers={"Content-Length": "85727887"})
        response.__enter__.return_value = response
        with patch("urllib.request.build_opener", return_value=Mock(open=Mock(return_value=response))):
            with self.assertRaises(LauncherError):
                LAUNCHER["remote_client_version"]()
        response.read.assert_not_called()

    def test_changed_etag_is_rejected_before_body_read(self):
        from unittest.mock import Mock
        def changing(req, timeout):
            response = self.opener(req, timeout)
            if len(self.requests) > 1:
                response.headers["ETag"] = '"changed"'
                response.read = Mock(side_effect=AssertionError("must not read changed range"))
            return response
        with patch("urllib.request.build_opener", return_value=Mock(open=changing)):
            with self.assertRaises(LauncherError):
                LAUNCHER["remote_client_version"]()

    def test_newer_equal_older_numeric_comparison_and_failure(self):
        with tempfile.TemporaryDirectory() as d:
            client = Path(d)
            (client / "AppxManifest.xml").write_bytes(version_manifest("10.9.0.0"))
            for remote, expected in [
                ((10, 10, 0, 0), ("10.9.0.0", "10.10.0.0")),
                ((10, 9, 0, 0), None),
                ((10, 8, 0, 0), None),
            ]:
                with self.subTest(remote=remote), patch.dict(self.globals, {"remote_client_version": lambda: remote}):
                    self.assertEqual(LAUNCHER["available_update"](client), expected)
            from unittest.mock import Mock
            with patch.dict(self.globals, {"remote_client_version": Mock(side_effect=OSError("offline"))}):
                self.assertIsNone(LAUNCHER["available_update"](client))

    def test_invalid_identity_is_not_an_update(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            client = Path(d)
            (client / "AppxManifest.xml").write_bytes(version_manifest("10.9.0.0", "wrong"))
            remote = Mock()
            with patch.dict(self.globals, {"remote_client_version": remote}):
                self.assertIsNone(LAUNCHER["available_update"](client))
            remote.assert_not_called()


class UpdatePromptTest(unittest.TestCase):
    def test_normal_menu_launch_choices(self):
        import contextlib
        from unittest.mock import Mock
        import os
        for versions, decision in [
                (("10.9.0.0", "10.10.0.0"), 0),
                (("10.9.0.0", "10.10.0.0"), 1),
                (None, 0)]:
            with self.subTest(versions=versions, decision=decision), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                client = root / "client-fixture"
                client.mkdir()
                (client / LAUNCHER["EXE"]).touch()
                (root / "client-current").write_text(client.name)
                wine = root / LAUNCHER["WINE_NAME"] / "bin/wine"
                wine.parent.mkdir(parents=True)
                wine.touch()
                ensure = Mock(return_value=client)
                dialog = Mock(return_value=decision)
                launch = Mock(return_value=(0, True))
                remote = Mock(return_value=versions)
                funcs = {"data_root": lambda: root, "available_update": remote,
                         "dialog": dialog, "ensure_wine": lambda root: wine,
                         "ensure_client": ensure, "copy_client_icon": Mock(),
                         "progress": lambda enabled: contextlib.nullcontext(),
                         "private_wine_session": lambda *args: contextlib.nullcontext(),
                         "launch_client": launch}
                with patch.dict(LAUNCHER["main"].__globals__, funcs), patch("sys.argv", ["launcher"]), \
                     patch.dict(os.environ, {"DISPLAY": ":test"}), patch("shutil.which", return_value="/fake/zenity"):
                    self.assertEqual(LAUNCHER["main"](), 0)
                remote.assert_called_once_with(client)
                if versions:
                    dialog.assert_called_once()
                    self.assertIn("10.10.0.0", dialog.call_args.args[1])
                    if decision:
                        ensure.assert_not_called()
                        launch.assert_not_called()
                    else:
                        ensure.assert_called_once_with(root, True, True)
                        launch.assert_called_once()
                else:
                    dialog.assert_not_called()
                    ensure.assert_called_once_with(root, False, True)
                    launch.assert_called_once()
