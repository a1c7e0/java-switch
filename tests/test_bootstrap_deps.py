import hashlib
import http.server
import importlib.util
import pathlib
import tempfile
import threading
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'bootstrap_deps', ROOT / 'scripts/bootstrap-deps.py')
BOOTSTRAP_DEPS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BOOTSTRAP_DEPS)


class BootstrapDependencyTests(unittest.TestCase):
    def test_fetch_verifies_sha256_atomically_and_rejects_corruption(self):
        payload = b'deterministic archive payload for javaswitch tests\n'
        digest = hashlib.sha256(payload).hexdigest()

        with tempfile.TemporaryDirectory(prefix='bootstrap-deps-test-') as directory:
            root = pathlib.Path(directory)
            served = root / 'served'
            served.mkdir()
            (served / 'good.bin').write_bytes(payload)
            (served / 'corrupt.bin').write_bytes(b'tampered bytes')

            class QuietHandler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=str(served), **kwargs)

                def log_message(self, format, *args):
                    pass

            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f'http://127.0.0.1:{server.server_address[1]}'
                dest = root / 'cache/good.archive'
                returned = BOOTSTRAP_DEPS.fetch_url(base + '/good.bin', digest, dest)
                self.assertEqual(returned, dest)
                self.assertEqual(dest.read_bytes(), payload)
                self.assertEqual(list(dest.parent.glob('.good.archive.tmp.*')), [])

                bad_dest = root / 'cache/bad.archive'
                with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
                    BOOTSTRAP_DEPS.fetch_url(base + '/corrupt.bin', digest, bad_dest)
                self.assertFalse(bad_dest.exists())
                self.assertEqual(list(bad_dest.parent.glob('.bad.archive.tmp.*')), [])

                # Symlinked destination must not overwrite the symlink target.
                shared_target = root / 'shared.bin'
                shared_target.write_bytes(b'shared immutable content')
                linked = root / 'cache/linked.archive'
                linked.symlink_to(shared_target)
                BOOTSTRAP_DEPS.fetch_url(base + '/good.bin', digest, linked)
                self.assertFalse(linked.is_symlink())
                self.assertEqual(linked.read_bytes(), payload)
                self.assertEqual(shared_target.read_bytes(), b'shared immutable content')
            finally:
                server.shutdown()
                server.server_close()


if __name__ == '__main__':
    unittest.main()
