"""The ROM build must stop before any download when WSL cannot run Linux.

See docs/development/issues/rom-build-missing-wsl.md.
"""
import subprocess
import unittest

from scripts.build_from_rom import check_wsl, decode_wsl_output


def result(code=0, stdout=b""):
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr=b"")


class FakeWsl:
    def __init__(self, status, listed):
        self.answers = {"--status": status, "--list": listed}
        self.calls = []

    def __call__(self, command, **options):
        self.calls.append((command, options))
        answer = self.answers[command[1]]
        if isinstance(answer, BaseException):
            raise answer
        return answer


class WslPreflightTests(unittest.TestCase):
    def test_missing_wsl_stub_is_rejected_with_install_hint(self):
        runner = FakeWsl(result(50), result(1))
        with self.assertRaisesRegex(ValueError, "not installed or not enabled.*wsl --install -d Ubuntu-24.04"):
            check_wsl(runner=runner)

    def test_no_distribution_is_rejected(self):
        runner = FakeWsl(result(0), result(0, b""))
        with self.assertRaisesRegex(ValueError, "no Linux distribution"):
            check_wsl(runner=runner)

    def test_timeout_or_missing_executable_is_rejected(self):
        runner = FakeWsl(OSError("missing"), subprocess.TimeoutExpired("wsl.exe", 60))
        with self.assertRaisesRegex(ValueError, "not installed or not enabled"):
            check_wsl(runner=runner)

    def test_utf16_distribution_list_is_accepted(self):
        listed = "﻿Ubuntu-24.04\r\ndocker-desktop\r\n".encode("utf-16-le")
        names = check_wsl("ubuntu-24.04", runner=FakeWsl(result(0), result(0, listed)))
        self.assertEqual(names, ["Ubuntu-24.04", "docker-desktop"])

    def test_list_succeeds_when_status_is_unsupported(self):
        # Older WSL releases have no --status; a working distribution list is enough.
        names = check_wsl(runner=FakeWsl(result(1), result(0, b"Ubuntu-24.04\n")))
        self.assertEqual(names, ["Ubuntu-24.04"])

    def test_unknown_requested_distribution_is_rejected(self):
        runner = FakeWsl(result(0), result(0, b"Ubuntu-22.04\n"))
        with self.assertRaisesRegex(ValueError, "distribution not found: Ubuntu-24.04.*Ubuntu-22.04"):
            check_wsl("Ubuntu-24.04", runner=runner)

    def test_queries_never_wait_for_input(self):
        runner = FakeWsl(result(0), result(0, b"Ubuntu-24.04\n"))
        check_wsl(runner=runner)
        for _, options in runner.calls:
            self.assertIs(options["stdin"], subprocess.DEVNULL)
            self.assertEqual(options["env"]["WSL_UTF8"], "1")
            self.assertGreater(options["timeout"], 0)

    def test_decode_handles_utf8_and_utf16(self):
        self.assertEqual(decode_wsl_output("Ubuntu".encode("utf-16-le")), "Ubuntu")
        self.assertEqual(decode_wsl_output(b"Ubuntu"), "Ubuntu")


if __name__ == "__main__":
    unittest.main()
