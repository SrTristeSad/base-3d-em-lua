"""Inspect tiny APK fixtures with the real upstream assets/lib directory layout."""

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from verify_android_apks import ANDROID_ABIS, main, verify_apk, verify_directory


def elf_header(abi):
    header = bytearray(64)
    header[:4] = b"\x7fELF"
    header[4], machine = ANDROID_ABIS[abi]
    header[5] = 1
    header[18:20] = machine.to_bytes(2, "little")
    return bytes(header)


def asset_files():
    game = "games/voxelibre/"
    return {
        "builtin/init.lua": b"-- engine runtime",
        "lgpl-2.1.txt": b"engine license fixture",
        game + "game.conf": b"title = VoxeLibre\n",
        game + "LICENSE.txt": b"game license fixture",
        game + "LEGAL.md": b"media licenses fixture",
        game + "CREDITS.md": b"credits fixture",
        game + "mods/ITEMS/mcl_core/mod.conf": b"name = mcl_core\n",
        game + "mods/ITEMS/mcl_core/init.lua": b"-- game fixture",
        game + "mods/ITEMS/mcl_core/textures/stone.png": b"texture fixture",
        game + "mods/CORE/mcl_sounds/sounds/dig.ogg": b"sound fixture",
        game + "mods/ENTITIES/mobs_mc/models/sheep.b3d": b"model fixture",
    }


def make_apk(path, *, assets=None, abis=("arm64-v8a",), extra=(), drop=(), asset_zip=None):
    if assets is None:
        assets = asset_files()
    if asset_zip is None:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, contents in assets.items():
                archive.writestr(name, contents)
        asset_zip = buffer.getvalue()
    contents = {
        "AndroidManifest.xml": b"binary manifest fixture",
        "classes.dex": b"dex fixture",
        "assets/assets.zip": asset_zip,
        **{f"lib/{abi}/libluanti.so": elf_header(abi) for abi in abis},
    }
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in contents.items():
            if name not in drop:
                archive.writestr(name, data)
        for name, data in extra:
            archive.writestr(name, data)
    return path


class AndroidApkTests(unittest.TestCase):
    def test_split_and_universal_apk_report_real_hash_and_abi(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            # Filenames intentionally do not identify the architecture.
            one = make_apk(directory / "one.apk")
            make_apk(directory / "two.apk", abis=("x86", "x86_64"))
            report = verify_directory(directory)
            self.assertFalse(report["runtime_tested"])
            self.assertFalse(report["signature_verified"])
            self.assertEqual(len(report["apks"]), 2)
            self.assertEqual(report["apks"][0]["abis"], ["arm64-v8a"])
            self.assertEqual(report["apks"][1]["abis"], ["x86", "x86_64"])
            self.assertEqual(report["apks"][0]["sha256"], hashlib.sha256(one.read_bytes()).hexdigest())
            self.assertEqual(report["apks"][0]["game_mod_count"], 1)
            self.assertEqual(report["apks"][0]["game_media_counts"],
                             {"textures": 1, "sounds": 1, "models": 1})

    def test_missing_or_empty_required_assets_fail(self):
        for name in ("game.conf", "LICENSE.txt", "LEGAL.md", "CREDITS.md",
                     "mods/ITEMS/mcl_core/init.lua"):
            for empty in (True, False):
                with self.subTest(name=name, empty=empty), tempfile.TemporaryDirectory() as td:
                    assets = asset_files()
                    key = "games/voxelibre/" + name
                    if empty:
                        assets[key] = b""
                    else:
                        del assets[key]
                    with self.assertRaisesRegex(ValueError, "required file missing or empty"):
                        verify_apk(make_apk(Path(td) / "broken.apk", assets=assets))

    def test_missing_mods_or_media_fail(self):
        for suffix, message in (("mod.conf", "mods missing"), (".png", "textures missing"),
                                (".ogg", "sounds missing"), (".b3d", "models missing")):
            with self.subTest(suffix=suffix), tempfile.TemporaryDirectory() as td:
                assets = {name: data for name, data in asset_files().items() if not name.endswith(suffix)}
                with self.assertRaisesRegex(ValueError, message):
                    verify_apk(make_apk(Path(td) / "broken.apk", assets=assets))

    def test_forbidden_sources_and_test_mods_fail_but_upstream_unit_mod_is_allowed(self):
        forbidden = ("games/voxelibre/.git", "games/voxelibre/.github/workflows/test.yml",
                     "games/voxelibre/mods/base3d_smoke/init.lua", "games/devtest/game.conf",
                     "worlds/test/worldmods/helper_mod/init.lua")
        for name in forbidden:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                assets = asset_files()
                assets[name] = b"development artifact"
                with self.assertRaisesRegex(ValueError, "development/test files included"):
                    verify_apk(make_apk(Path(td) / "broken.apk", assets=assets))
        with tempfile.TemporaryDirectory() as td:
            assets = asset_files()
            assets["games/voxelibre/mods/CORE/vl_unittests/mod.conf"] = b"name = vl_unittests"
            assets["games/voxelibre/mods/CORE/vl_unittests/init.lua"] = b"-- legitimate upstream mod"
            self.assertEqual(verify_apk(make_apk(Path(td) / "ok.apk", assets=assets))["game_mod_count"], 2)

    def test_unsafe_and_duplicate_archive_entries_fail(self):
        for name in ("../outside", "/absolute", "assets\\outside", "C:/outside"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                with self.assertRaisesRegex(ValueError, "unsafe archive path"):
                    verify_apk(make_apk(Path(td) / "bad.apk", extra=[(name, b"bad")]))
        with tempfile.TemporaryDirectory() as td, warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with self.assertRaisesRegex(ValueError, "duplicate archive entry"):
                verify_apk(make_apk(Path(td) / "bad.apk", extra=[("classes.dex", b"duplicate")]))

    def test_wrong_or_missing_native_engine_fails(self):
        cases = [
            ((), (), (), "no Android native libraries"),
            (("arm64-v8a",), (("lib/mips/libluanti.so", b"bad"),), (), "unsupported Android ABI"),
            ((), (("lib/arm64-v8a/libluanti.so", elf_header("x86")),), (), "does not match ABI"),
            ((), (("lib/arm64-v8a/libc++_shared.so", elf_header("arm64-v8a")),), (), "engine missing"),
            (("arm64-v8a",), (), ("assets/assets.zip",), "required file missing"),
        ]
        for abis, extra, drop, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as td:
                with self.assertRaisesRegex(ValueError, message):
                    verify_apk(make_apk(Path(td) / "broken.apk", abis=abis, extra=extra, drop=drop))

    def test_cli_report_and_readable_errors(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            apks = root / "apks"
            apks.mkdir()
            report = root / "reports/android.json"
            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(main(["--directory", str(apks), "--report", str(report)]), 1)
            self.assertIn("No APK files found", stderr.getvalue())
            self.assertFalse(report.exists())
            make_apk(apks / "good.apk", abis=("armeabi-v7a",))
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["--directory", str(apks), "--report", str(report)]), 0)
            self.assertEqual(json.loads(report.read_text()), json.loads(stdout.getvalue()))
            make_apk(apks / "bad.apk", asset_zip=b"not a ZIP")
            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(main(["--directory", str(apks)]), 1)
            self.assertIn("APK verification failed", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
