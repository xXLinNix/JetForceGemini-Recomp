"""The ROM build must stop before generation without Visual Studio 2022 C++ tools.

See docs/development/issues/rom-build-missing-vs2022.md.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.build_from_rom import check_visual_studio_2022


def result(code=0, stdout=""):
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr="")


class VisualStudio2022PreflightTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        patcher = patch.dict(os.environ, {"ProgramFiles(x86)": str(self.root)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def install_vswhere(self):
        path = self.root / "Microsoft Visual Studio/Installer/vswhere.exe"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"")

    def test_missing_installer_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Visual Studio 2022 is not installed.*Desktop development with C\\+\\+"):
            check_visual_studio_2022(runner=lambda *a, **k: self.fail("vswhere must not run"))

    def test_only_newer_visual_studio_is_rejected(self):
        # vswhere returns nothing for the [17,18) range when only VS 2026 is present.
        self.install_vswhere()
        with self.assertRaisesRegex(ValueError, "Visual Studio 2022 with C\\+\\+ desktop tools was not found"):
            check_visual_studio_2022(runner=lambda *a, **k: result(0, ""))

    def test_query_failure_is_rejected(self):
        self.install_vswhere()
        def broken(*args, **kwargs):
            raise subprocess.TimeoutExpired("vswhere", 60)
        with self.assertRaisesRegex(ValueError, "Could not query"):
            check_visual_studio_2022(runner=broken)

    def test_installed_2022_with_cpp_tools_is_accepted(self):
        self.install_vswhere()
        calls = []
        def runner(command, **options):
            calls.append((command, options))
            return result(0, "C:\\Program Files\\Microsoft Visual Studio\\2022\\BuildTools\r\n")
        path = check_visual_studio_2022(runner=runner)
        self.assertEqual(path, "C:\\Program Files\\Microsoft Visual Studio\\2022\\BuildTools")
        command, options = calls[0]
        self.assertIn("[17.0,18.0)", command)
        self.assertIn("Microsoft.VisualStudio.Component.VC.Tools.x86.x64", command)
        self.assertIs(options["stdin"], subprocess.DEVNULL)


if __name__ == "__main__":
    unittest.main()
