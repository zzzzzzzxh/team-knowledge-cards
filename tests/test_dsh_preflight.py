"""Offline checks for the development launcher. No DSH installation required."""

import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "adapters/dsh/preflight.py"
SPEC = importlib.util.spec_from_file_location("dsh_preflight", SCRIPT)
preflight = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preflight)


class DshPreflightTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.node = self.root / "node.exe"
        self.node.touch()
        self.package = self.root / "a package"
        (self.package / "lib").mkdir(parents=True)
        (self.package / "lib/bin.js").touch()
        self.manifest = self.package / "package.json"
        self.manifest.write_text(json.dumps({
            "name": "@deepseek-ai/dsh", "version": "0.3.0-rc.3", "bin": {"dsh": "lib/bin.js"},
            "engines": {"node": "^24.22.3 || >=26.13.1"},
        }), encoding="utf8")

    def test_version_only_and_no_inherited_payload(self):
        homes = []

        def run(command, **kwargs):
            env = kwargs["env"]
            for key in ("NODE_OPTIONS", "DEEPSEEK_API_KEY", "OTHER_SECRET", "DSH_PROFILE"):
                self.assertNotIn(key, env)
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertFalse(list(Path(kwargs["cwd"]).iterdir()))
            self.assertNotEqual(env["DSH_HOME"], env["DSH_AGENTS_HOME"])
            homes.append(Path(env["HOME"]))
            self.assertNotEqual(homes[-1], self.root)
            self.assertEqual(command[-1], "--version")
            self.assertEqual(len(command), 2 + int(len(homes) == 2))
            stdout = b"v24.22.3" if len(homes) == 1 else b"0.3.0-rc.3"
            return subprocess.CompletedProcess(command, 0, stdout, b"private diagnostic")

        with patch.dict(os.environ, dict.fromkeys(
                ["NODE_OPTIONS", "DEEPSEEK_API_KEY", "OTHER_SECRET", "DSH_PROFILE"], "private")):
            with patch.object(subprocess, "run", side_effect=run):
                report = preflight.probe(self.node, self.package)
        self.assertEqual(len(homes), 2)
        self.assertTrue(all(not home.exists() for home in homes))
        self.assertEqual(report["dsh"], "0.3.0-rc.3")
        self.assertEqual(report["model"], "unverified")
        self.assertNotIn("private", json.dumps(report))

    def test_reject_wrong_package_before_execution(self):
        self.manifest.write_text('{"name":"another-package"}', encoding="utf8")
        with patch.object(subprocess, "run") as run:
            with self.assertRaises(ValueError):
                preflight.probe(self.node, self.package)
            run.assert_not_called()

    def test_no_default_source_and_empty_dotenv_both_leave_model_untested(self):
        for marker, expected in ((False, "blocked-no-default-source"), (True, "unverified")):
            if marker:
                (self.root / ".env").touch()
            replies = [subprocess.CompletedProcess([], 0, out) for out in (b"v26.13.1", b"0.3.0-rc.3")]
            with patch.dict(os.environ, {"DSH_HOME": str(self.root)}, clear=True), \
                    patch.object(Path, "cwd", return_value=self.root), \
                    patch.object(subprocess, "run", side_effect=replies):
                self.assertEqual(preflight.probe(self.node, self.package)["model"], expected)

    def test_cli_hides_child_errors_and_unsupported_version_output(self):
        command = [str(SCRIPT), "--node", str(self.node), "--dsh", str(self.package)]
        for failure in (subprocess.CalledProcessError(1, "private command", stderr=b"private stderr"),
                        subprocess.CompletedProcess([], 0, b"0.3.0-rc.3\nprivate version")):
            replies = [subprocess.CompletedProcess([], 0, b"v24.22.3"), failure]
            with patch.object(subprocess, "run", side_effect=replies), patch.object(sys, "argv", command), \
                    patch.object(sys, "stderr", io.StringIO()) as err, patch.object(sys, "stdout", io.StringIO()) as out:
                with self.assertRaisesRegex(SystemExit, "2"):
                    preflight.main()
                self.assertEqual(out.getvalue(), "")
                self.assertNotIn("private", err.getvalue())
                self.assertNotIn(str(self.root), err.getvalue())

    def test_unsupported_node_stops_before_launch(self):
        for version in (b"v24.14.1", b"v25.0.0", b"v26.13.0", b"v26.13.1\nprivate"):
            with self.subTest(version=version), patch.object(
                subprocess, "run", return_value=subprocess.CompletedProcess([], 0, version)
            ) as run:
                with self.assertRaises(ValueError):
                    preflight.probe(self.node, self.package)
                run.assert_called_once()

    def test_marker_checks_never_open_settings_or_credentials(self):
        with patch.object(Path, "open", side_effect=AssertionError("opened a file")):
            self.assertFalse(preflight.has_source(self.root, self.root, []))
            self.assertTrue(preflight.has_source(self.root, self.root, ["DEEPSEEK_API_KEY"]))
        for folder, name in ((self.root, ".credentials.yaml"), (self.package, ".env"), (self.root, ".env")):
            with self.subTest(name=name):
                marker = folder / name
                marker.touch()
                with patch.object(Path, "open", side_effect=AssertionError("opened a file")):
                    self.assertTrue(preflight.has_source(self.root, self.package, []))
                marker.unlink()


if __name__ == "__main__":
    unittest.main()
