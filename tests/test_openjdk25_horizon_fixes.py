import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class HorizonRuntimeFixesTests(unittest.TestCase):
    def test_wait_for_keypress_at_exit_checks_pause_flag(self):
        source = (ROOT / 'ports/openjdk25/src/hotspot/os/horizon/os_horizon_optional.cpp').read_text()
        match = re.search(
            r'void os::wait_for_keypress_at_exit\(\)\s*\{([^}]*)\}',
            source,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        body = match.group(1)
        pause_idx = body.find('if (!PauseAtExit) return;')
        getchar_idx = body.find('getchar()')
        self.assertNotEqual(pause_idx, -1)
        self.assertNotEqual(getchar_idx, -1)
        self.assertLess(pause_idx, getchar_idx)

    def test_instrument_and_rename_host_regressions(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = pathlib.Path(directory)
            instrument = temp / 'test_filesystem_encoding'
            inst_dir = ROOT / 'ports/openjdk25/src/java.instrument/horizon/native/libinstrument'
            subprocess.run(
                [
                    'gcc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-I' + str(inst_dir),
                    '-I' + str(ROOT / 'ports/openjdk25/src/hotspot/os/horizon/include'),
                    str(inst_dir / 'FileSystemSupport_md.c'),
                    str(inst_dir / 'EncodingSupport_md.c'),
                    str(ROOT / 'ports/openjdk25/tests/java_instrument/test_filesystem_encoding.c'),
                    '-o', str(instrument),
                ],
                cwd=ROOT,
                check=True,
            )
            subprocess.run([str(instrument)], cwd=ROOT, check=True, timeout=10)

            rename_bin = temp / 'test_rename_replace'
            rename_work = temp / 'work'
            rename_work.mkdir()
            subprocess.run(
                [
                    'gcc', '-std=c11', '-D_POSIX_C_SOURCE=200809L', '-D_XOPEN_SOURCE=700',
                    '-Wall', '-Wextra', '-Werror',
                    '-I' + str(ROOT / 'ports/openjdk25/src/java.base/horizon/native/libjava'),
                    str(ROOT / 'ports/openjdk25/tests/java_io/test_rename_replace.c'),
                    '-o', str(rename_bin),
                ],
                cwd=ROOT,
                check=True,
            )
            subprocess.run([str(rename_bin), str(rename_work)], cwd=ROOT, check=True, timeout=10)
