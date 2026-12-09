"""Testes de empacotamento sem GPU e sem download de arquivos externos."""
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from package_voxelibre import inspect_game, package, unpack_engine


def package_inputs(root, *, existing_config=None, game_in_engine=False):
    game = root / "game"
    (game / "mods" / "foo").mkdir(parents=True)
    (game / "game.conf").write_text("title = VoxeLibre\n", encoding="utf-8")
    for name in ("LICENSE.txt", "LEGAL.md", "CREDITS.md"):
        (game / name).write_text(name, encoding="utf-8")
    (game / "mods" / "foo" / "mod.conf").write_text("name = foo", encoding="utf-8")
    (game / "mods" / "foo" / "init.lua").write_text("-- example", encoding="utf-8")
    (game / ".git").write_text("gitdir: private path", encoding="utf-8")
    archive = root / "engine.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("luanti/bin/luanti.exe", b"dummy exe")
        zf.writestr("luanti/builtin/mainmenu/init.lua", "-- demo")
        zf.writestr("luanti/LICENSE.txt", "engine license")
        if existing_config is not None:
            zf.writestr("luanti/minetest.conf", existing_config)
        if game_in_engine:
            zf.writestr("luanti/games/voxelibre/game.conf", "title = Other\n")
    return archive, game


class PortablePackageTests(unittest.TestCase):
    def test_copy_complete_game_and_engine(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive, game = package_inputs(root)
            out = root / "dist" / "portable"
            package(archive, game, out, "5.18.0", "abc123")
            self.assertTrue((out / "bin" / "luanti.exe").is_file())
            self.assertTrue((out / "builtin" / "mainmenu" / "init.lua").is_file())
            self.assertTrue((out / "games" / "voxelibre" / "mods" / "foo" / "init.lua").is_file())
            self.assertTrue((out / "games" / "voxelibre" / "LEGAL.md").is_file())
            self.assertTrue((out / "JOGAR-VOXELIBRE.bat").is_file())
            self.assertTrue((out / "JOGAR-BASE3D.bat").is_file())
            self.assertFalse((out / "games" / "voxelibre" / ".git").exists())
            self.assertEqual((out / "LICENSE.txt").read_text(), "engine license")
            metadata = json.loads((out / "BUILD_MANIFEST.json").read_text())
            self.assertEqual(metadata["game_revision"], "abc123")
            self.assertEqual(metadata["engine_distribution"], "official")
            self.assertNotIn("project_revision", metadata)
            # --config requires an existing file; the fallback has no profile.
            self.assertNotIn("--config", (out / "JOGAR-BASE3D.bat").read_text())
            with self.assertRaises(FileExistsError):
                package(archive, game, out, "5.18.0", "abc123")

    def test_native_manifest_and_first_run_profile_preserve_config(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive, game = package_inputs(root, existing_config="keymap_inventory = KEY_KEY_I\n")
            profile = root / "profile.conf"
            profile.write_bytes(b"menu_last_game = voxelibre\nkeymap_inventory = KEY_KEY_E\n")
            out = root / "native"
            package(archive, game, out, "5.18.0-base3d-alpha", "game-revision",
                    engine_revision="engine-revision", project_revision="project-revision",
                    profile=profile)
            self.assertEqual((out / "base3d-defaults.conf").read_bytes(), profile.read_bytes())
            self.assertEqual((out / "minetest.conf").read_text(), "keymap_inventory = KEY_KEY_I\n")
            launcher = (out / "JOGAR-BASE3D.bat").read_text()
            self.assertIn('if not exist "minetest.conf" (', launcher)
            self.assertIn('--config "minetest.conf"', launcher)
            self.assertIn("--gameid voxelibre", launcher)
            self.assertEqual((out / "JOGAR-BASE3D.bat").read_bytes(),
                             (out / "JOGAR-VOXELIBRE.bat").read_bytes())
            metadata = json.loads((out / "BUILD_MANIFEST.json").read_text())
            self.assertEqual(metadata["engine_distribution"], "source-build")
            self.assertEqual(metadata["engine_revision"], "engine-revision")
            self.assertEqual(metadata["project_revision"], "project-revision")
            self.assertEqual(metadata["engine_source"], metadata["project_source"])
            self.assertEqual(metadata["initial_profile_sha256"],
                             hashlib.sha256(profile.read_bytes()).hexdigest())
            self.assertEqual(metadata["engine_archive_sha256"],
                             hashlib.sha256(archive.read_bytes()).hexdigest())
            readme = (out / "LEIA-ME-PRIMEIRO.txt").read_text(encoding="utf-8")
            self.assertIn("/tree/project-revision", readme)
            self.assertIn("alterações Base3D", readme)

    def test_incomplete_build_identity_and_invalid_archive_leave_no_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive, game = package_inputs(root, game_in_engine=True)
            out = root / "native"
            with self.assertRaisesRegex(ValueError, "revisão do motor"):
                package(archive, game, out, "5.18.0", "game", project_revision="project")
            self.assertFalse(out.exists())
            with self.assertRaisesRegex(ValueError, "já possui"):
                package(archive, game, out, "5.18.0", "game")
            self.assertFalse(out.exists())

    def test_game_requires_licenses_and_mods(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                inspect_game(Path(td))

    def test_unsafe_zip_paths_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("../unsafe.txt", "bad")
            with self.assertRaises(ValueError):
                unpack_engine(archive, root / "dst")


if __name__ == "__main__":
    unittest.main()
