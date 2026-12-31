"""Offline framework regression tests. No game, keys or hardware required."""

import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "references/bh3-1.9/python-server-host"
sys.path[:0] = [str(HOST), str(ROOT / "tools/packaging"), str(ROOT / "tools/resources")]
import nx_server
import prepare_manifest
from check_inputs import arm_info, inventory, verify_tree, check_payload
import build_standalone_nsp as package


class InputTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.romfs = self.base / "romfs"
        self.payload = self.romfs / "payload"
        self.payload.mkdir(parents=True)
        self.header = self.base / "identity.h"

    def test_empty(self):
        with self.assertRaisesRegex(ValueError, "Empty"):
            prepare_manifest.prepare(self.romfs, self.header, set())

    def test_integrity_is_not_readiness(self):
        (self.payload / "test").write_bytes(b"framework")
        prepare_manifest.prepare(self.romfs, self.header, set())
        self.assertEqual(verify_tree(self.romfs), 1)
        with self.assertRaisesRegex(ValueError, "libil2cpp.so"):
            verify_tree(self.romfs, full=True)
        (self.payload / "test").write_bytes(b"tampered!")
        with self.assertRaisesRegex(ValueError, "mismatched"):
            verify_tree(self.romfs)

    def test_tampered_id(self):
        (self.payload / "fixture").write_bytes(b"test")
        prepare_manifest.prepare(self.romfs, self.header, set())
        (self.romfs / "package.id").write_text("0" * 64)
        with self.assertRaisesRegex(ValueError, "Package ID"):
            verify_tree(self.romfs)

    def test_local_failure_is_early(self):
        (self.payload / "libil2cpp.so").write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "server.txt") as error:
            prepare_manifest.prepare(self.romfs, self.header, set(), True)
        self.assertIn("unsupported", str(error.exception))
        self.assertFalse(self.header.exists())
        self.assertFalse((self.romfs / "manifest.tsv").exists())

    def test_demo_and_seed_protection(self):
        folder = self.payload / "server-stage3"
        folder.mkdir()
        (folder / "nx_backend.py").write_bytes((HOST / "nx_backend.example.py").read_bytes())
        (self.payload / "auto-login.txt").write_text("0")
        (self.payload / "server.txt").write_text("remote")
        with self.assertRaises(ValueError) as error:
            check_payload(self.payload, inventory(self.payload), set())
        for text in ("HTTP demonstration", "initialize-only", "requires local"):
            self.assertIn(text, str(error.exception))

    def test_program_header_limit(self):
        for n in [8, 18, 21, 32, 33, 39]:
            h = bytearray(52)
            h[:6] = b"\x7fELF\x01\x01"
            struct.pack_into("<HH", h, 16, 3, 40)
            struct.pack_into("<I", h, 28, 52)
            struct.pack_into("<HH", h, 42, 32, n)
            p = self.base / "fixture"
            p.write_bytes(h + struct.pack("<I", 1) + bytes(n * 32 - 4))
            if n > 32:
                with self.assertRaisesRegex(ValueError, "limit 32"):
                    arm_info(p)
            else:
                self.assertEqual(arm_info(p), (n, 1))

    def test_bad_container_fails_even_optimized(self):
        f = self.base / "test.nsp"
        f.write_bytes(bytes(16))
        with self.assertRaises(ValueError):
            package.extract_pfs(f, self.base / "out")


class HostTests(unittest.TestCase):
    def run_host(self, backend, native):
        size = threading.stack_size()
        try:
            with patch.dict(sys.modules, {"nx_backend": types.SimpleNamespace(configure=backend)}):
                nx_server.serve(native, "runtime", "data")
        finally:
            threading.stack_size(size)

    def test_error_before_ready(self):
        for answer in [(object(), print, 1), (print, print, -1), (print, print, True)]:
            with self.assertRaises((TypeError, ValueError)):
                self.run_host(lambda *args: answer, object())

    def test_in_memory_transport(self):
        event = threading.Event()
        seen = []

        class Native:
            jobs = iter([("http", 2, b"GET / HTTP/1.0\r\n\r\n"), ("connect", 5, None)])

            def ready(self, n):
                seen.append(("ready", n))

            def next_job(self):
                job = next(self.jobs, None)
                if job:
                    return job
                if not event.wait(5):
                    raise TimeoutError("channel did not close")
                return ("stop", 0, None)

            def http_done(self, channel, data):
                seen.append((channel, data))

            def recv(self, channel, size):
                return b"probe"[:size]

            def sendall(self, channel, data):
                seen.append((channel, data))

            def server_close(self, channel):
                seen.append(("close", channel))
                event.set()

        def http(sock, *_):
            self.assertEqual(sock.makefile("rb").readline(), b"GET / HTTP/1.0\r\n")
            sock.sendall(b"HTTP/1.0 204 No Content\r\n\r\n")

        def game(sock, *_):
            sock.sendall(sock.recv(10))

        self.run_host(lambda *_: (game, http, 3), Native())
        self.assertEqual(
            seen, [("ready", 3), (2, b"HTTP/1.0 204 No Content\r\n\r\n"), (5, b"probe"), ("close", 5)]
        )


class ExportTests(unittest.TestCase):
    def test_export_integrity(self):
        rows = json.loads((ROOT / "manifests/files.json").read_text(encoding="utf8"))
        for row in rows:
            p = ROOT / row["path"]
            with self.subTest(path=row["path"]):
                self.assertEqual(p.stat().st_size, row["bytes"])
                with p.open("rb") as f:
                    self.assertEqual(hashlib.file_digest(f, "sha256").hexdigest(), row["sha256"])
                if p.suffix == ".sh":
                    self.assertNotIn(b"\r", p.read_bytes())


if __name__ == "__main__":
    unittest.main()
