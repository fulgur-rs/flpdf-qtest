"""Execution contract for the zlib-flate helper shim."""

from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path


_ROOT = Path(__file__).parents[2]
_SHIM = _ROOT / "shim" / "zlib-flate"


class ZlibFlateShimTest(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.target = Path(self._temporary.name) / "flpdf"
        self.target.write_text(
            "#!/usr/bin/env bash\n"
            "printf 'args=%s\\n' \"$*\"\n"
            "printf 'stdin=%s\\n' \"$(cat)\"\n"
            "printf 'stderr raw\\n' >&2\n"
            "exit 3\n",
            encoding="utf-8",
        )
        self.target.chmod(self.target.stat().st_mode | stat.S_IXUSR)

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def _run(self, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(_SHIM), "-compress=9"],
            env=env,
            input="payload",
            check=False,
            capture_output=True,
            text=True,
        )

    def test_delegates_to_the_flpdf_zlib_flate_subcommand(self) -> None:
        env = os.environ.copy()
        env["FLPDF_CLI_BIN"] = str(self.target)
        completed = self._run(env)
        self.assertEqual(completed.returncode, 3)
        self.assertEqual(
            completed.stdout, "args=zlib-flate -compress=9\nstdin=payload\n"
        )
        self.assertEqual(completed.stderr, "stderr raw\n")

    def test_rejects_an_unset_binary(self) -> None:
        env = os.environ.copy()
        env.pop("FLPDF_CLI_BIN", None)
        completed = self._run(env)
        self.assertEqual(completed.returncode, 127)
        self.assertEqual(completed.stdout, "")
        self.assertIn("FLPDF_CLI_BIN is not set", completed.stderr)

    def test_rejects_a_non_executable_binary(self) -> None:
        self.target.chmod(stat.S_IRUSR | stat.S_IWUSR)
        env = os.environ.copy()
        env["FLPDF_CLI_BIN"] = str(self.target)
        completed = self._run(env)
        self.assertEqual(completed.returncode, 127)
        self.assertIn("is not executable", completed.stderr)


if __name__ == "__main__":
    unittest.main()
