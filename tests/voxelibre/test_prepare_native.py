"""Regression checks against the pinned upstream sources, using temporary copies.

Only Git object reads touch the engine submodule. Source preparation always runs
inside a temporary fixture, so these checks may run alongside a native build.
"""
import contextlib
import importlib.util
import io
import json
import re
import subprocess
import tarfile
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("prepare_native", ROOT / "scripts/prepare_native.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class NativePatchTests(unittest.TestCase):
    def test_replace(self):
        self.assertEqual(module.replace_once("a old b", "old", "new"), "a new b")

    def test_idempotent_with_nested_anchor(self):
        self.assertEqual(module.replace_once("prefix old", "old", "prefix old"), "prefix old")

    def test_reject_missing_duplicate_or_conflicting_anchors(self):
        for text in ("missing", "old old", "new new", "old new"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                module.replace_once(text, "old", "new")


class NativePreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        repo = ROOT / "engine/luanti"
        if not (repo / ".git").exists():
            raise unittest.SkipTest("Initialize engine/luanti to test the pinned source patches")
        paths = [
            "src/defaultsettings.cpp", "android/app/build.gradle",
            "android/app/src/main/AndroidManifest.xml",
            "android/app/src/main/java/net/minetest/minetest/Utils.java",
            "android/app/src/main/java/net/minetest/minetest/GameActivity.java",
        ]
        resource_paths = subprocess.check_output([
            "git", "-C", str(repo), "ls-tree", "-r", "--name-only",
            module.ENGINE_REV, "android/app/src/main/res",
        ], text=True).splitlines()
        paths.extend(p for p in resource_paths if p.endswith("/strings.xml"))
        archive = subprocess.check_output([
            "git", "-C", str(repo), "archive", module.ENGINE_REV, *paths,
        ])
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            cls.originals = {
                member.name: tar.extractfile(member).read()
                for member in tar if member.isfile()
            }

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.engine = self.root / "engine"
        self.game = self.root / "game"
        for path, contents in self.originals.items():
            destination = self.engine / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(contents)
        self.game.mkdir()
        for name in ("game.conf", "LICENSE.txt", "LEGAL.md", "CREDITS.md"):
            (self.game / name).write_text("fixture\n", encoding="utf-8")
        (self.game / "mods/test").mkdir(parents=True)
        (self.game / "mods/test/mod.conf").write_text("name = test\n", encoding="utf-8")
        patcher = mock.patch.object(module, "revision", side_effect=self.revision)
        self.revision_mock = patcher.start()
        self.addCleanup(patcher.stop)

    def revision(self, path):
        if path == self.engine:
            return module.ENGINE_REV
        if path == self.game:
            return module.GAME_REV
        return "test-project-revision"

    def prepare(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            module.prepare(self.engine, self.game, **kwargs)

    def snapshot(self, include_mtime=False):
        return {
            str(path.relative_to(self.engine)):
                (path.read_bytes(), path.stat().st_mtime_ns) if include_mtime else path.read_bytes()
            for path in self.engine.rglob("*") if path.is_file()
        }

    def read(self, path):
        return (self.engine / path).read_text(encoding="utf-8")

    def test_desktop_is_idempotent_and_does_not_modify_android(self):
        self.prepare()
        first = self.snapshot()
        self.prepare()
        self.assertEqual(self.snapshot(), first)
        for name, contents in self.originals.items():
            if name.startswith("android/"):
                self.assertEqual(first[name], contents, name)
        metadata = json.loads(self.read("BASE3D_BUILD.json"))
        self.assertEqual(metadata["engine_revision"], module.ENGINE_REV)
        self.assertEqual(metadata["game_revision"], module.GAME_REV)
        self.assertEqual(metadata["project_revision"], "test-project-revision")
        self.assertIsNone(metadata["android_version_code"])
        self.assertIn("/tree/test-project-revision", self.read("BASE3D_SOURCE.txt"))

    def test_shortcuts_have_no_conflicts_and_keep_gamepad_bindings(self):
        self.prepare()
        pattern = r'settings->setDefault\("([^"]+)", "([^"]*)"\);'
        defaults = dict(re.findall(pattern, self.read("src/defaultsettings.cpp")))
        upstream = dict(re.findall(pattern, self.originals["src/defaultsettings.cpp"].decode()))
        expected = {
            "keymap_inventory": "SYSTEM_SCANCODE_8",      # E
            "keymap_aux1": "SYSTEM_SCANCODE_224",         # Left Ctrl
            "keymap_screenshot": "SYSTEM_SCANCODE_59",    # F2
            "keymap_toggle_debug": "SYSTEM_SCANCODE_60",  # F3
            "keymap_camera_mode": "SYSTEM_SCANCODE_62",   # F5
            "keymap_toggle_chat": "SYSTEM_SCANCODE_65",   # F8
        }
        for setting, binding in expected.items():
            with self.subTest(setting=setting):
                owners = [name for name, value in defaults.items()
                          if name.startswith("keymap_") and binding in value.split("|")]
                self.assertEqual(owners, [setting])
                old_gamepad = [v for v in upstream[setting].split("|") if v.startswith("GAMEPAD_")]
                new_gamepad = [v for v in defaults[setting].split("|") if v.startswith("GAMEPAD_")]
                self.assertEqual(new_gamepad, old_gamepad)
        self.assertEqual(defaults["keymap_toggle_fog"], "")
        self.assertEqual(defaults["menu_last_game"], "voxelibre")
        self.assertEqual(defaults["language"], "pt_BR")
        # The portable launcher's initial profile must agree with the engine.
        for line in (ROOT / "configs/base3d.conf").read_text(encoding="utf-8").splitlines():
            if line.startswith("keymap_"):
                key, value = (part.strip() for part in line.split("=", 1))
                self.assertEqual(value, defaults[key], key)

    def test_android_providers_and_sharing_use_distinct_application_id(self):
        self.prepare(android=True, build_number=10)
        manifest = ET.fromstring(self.read("android/app/src/main/AndroidManifest.xml"))
        attr = "{http://schemas.android.com/apk/res/android}authorities"
        authorities = [node.attrib[attr] for node in manifest.findall("./application/provider")]
        self.assertCountEqual(authorities, ["${applicationId}.fileprovider", "${applicationId}.documents"])
        gradle = self.read("android/app/build.gradle")
        self.assertIn("applicationId 'com.srtristesad.base3d'", gradle)
        self.assertIn("namespace 'net.minetest.minetest'", gradle)
        self.assertTrue(all("net.minetest.minetest" not in a for a in authorities))
        game_activity = self.read("android/app/src/main/java/net/minetest/minetest/GameActivity.java")
        self.assertIn('FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", file)', game_activity)
        self.assertNotIn('"net.minetest.minetest.fileprovider"', game_activity)
        self.assertIn('"games/voxelibre/game.conf"', self.read("android/app/src/main/java/net/minetest/minetest/Utils.java"))
        self.assertIn('into "${assetsFolder}/games/voxelibre"', gradle)
        self.assertIn('"${projRoot}/BASE3D_BUILD.json"', gradle)
        for name, original in self.originals.items():
            if name.endswith("/strings.xml") and b'<string name="label">Luanti</string>' in original:
                with self.subTest(resource=name):
                    strings = ET.fromstring(self.read(name))
                    self.assertEqual(strings.find("./string[@name='label']").text, "Base3D")
        first = self.snapshot()
        self.prepare(android=True, build_number=10)
        self.assertEqual(self.snapshot(), first)

    def test_android_version_code_increases_on_same_prepared_tree(self):
        self.prepare(android=True, build_number=10)
        first = json.loads(self.read("BASE3D_BUILD.json"))["android_version_code"]
        self.prepare(android=True, build_number=11)
        second = json.loads(self.read("BASE3D_BUILD.json"))["android_version_code"]
        self.assertGreater(first, 5180000)
        self.assertEqual(second, first + 1)
        self.assertIn(f"versionCode {second} // Base3D build 11", self.read("android/app/build.gradle"))

    def test_check_does_not_write_pristine_or_prepared_files(self):
        for android in (False, True):
            with self.subTest(android=android):
                before = self.snapshot(include_mtime=True)
                self.prepare(android=android, check=True)
                self.assertEqual(self.snapshot(include_mtime=True), before)
        self.prepare(android=True)
        before = self.snapshot(include_mtime=True)
        self.prepare(android=True, build_number=2, check=True)
        self.assertEqual(self.snapshot(include_mtime=True), before)

    def test_missing_late_android_anchor_does_not_write_earlier_files(self):
        path = self.engine / "android/app/src/main/java/net/minetest/minetest/GameActivity.java"
        path.write_text(path.read_text().replace("FileProvider.getUriForFile", "DifferentProvider.getUriForFile"))
        before = self.snapshot(include_mtime=True)
        with self.assertRaisesRegex(ValueError, "Unexpected source anchor"):
            self.prepare(android=True)
        self.assertEqual(self.snapshot(include_mtime=True), before)

    def test_duplicate_cpp_anchor_does_not_write_any_files(self):
        path = self.engine / "src/defaultsettings.cpp"
        path.write_text(path.read_text() + '\nsettings->setDefault("language", "");\n')
        before = self.snapshot(include_mtime=True)
        with self.assertRaisesRegex(ValueError, "Unexpected source anchor"):
            self.prepare()
        self.assertEqual(self.snapshot(include_mtime=True), before)

    def test_wrong_revision_and_incomplete_game_fail_before_writes(self):
        before = self.snapshot(include_mtime=True)
        self.revision_mock.side_effect = lambda path: "different-game" if path == self.game else self.revision(path)
        with self.assertRaisesRegex(ValueError, "Unexpected upstream revision"):
            self.prepare()
        self.revision_mock.side_effect = self.revision
        (self.game / "LICENSE.txt").unlink()
        with self.assertRaisesRegex(ValueError, "VoxeLibre incomplete"):
            self.prepare()
        self.assertEqual(self.snapshot(include_mtime=True), before)

    def test_project_revision_failure_does_not_leave_source_patched(self):
        before = self.snapshot(include_mtime=True)
        def revision(path):
            if path not in (self.engine, self.game):
                raise subprocess.CalledProcessError(128, "git rev-parse HEAD")
            return self.revision(path)
        self.revision_mock.side_effect = revision
        with self.assertRaises(subprocess.CalledProcessError):
            self.prepare(android=True)
        self.assertEqual(self.snapshot(include_mtime=True), before)

    def test_invalid_version_number_or_tampered_marker_is_rejected(self):
        before = self.snapshot(include_mtime=True)
        for number in (0, -1, 2100000001 - module.ANDROID_VERSION_BASE):
            with self.subTest(build_number=number), self.assertRaisesRegex(ValueError, "build number"):
                self.prepare(android=True, build_number=number)
        self.assertEqual(self.snapshot(include_mtime=True), before)
        self.prepare(android=True, build_number=10)
        gradle = self.engine / "android/app/build.gradle"
        gradle.write_text(gradle.read_text().replace("// Base3D build 10", "// Base3D build 11"))
        before = self.snapshot(include_mtime=True)
        with self.assertRaisesRegex(ValueError, "Unexpected Base3D Android versionCode"):
            self.prepare(android=True, build_number=12)
        self.assertEqual(self.snapshot(include_mtime=True), before)


if __name__ == "__main__":
    unittest.main()
