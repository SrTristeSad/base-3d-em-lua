#!/usr/bin/env python3
"""Prepare the pinned Luanti C++ source for Base3D."""
import argparse
import subprocess
from pathlib import Path

ENGINE_REV = "e8f12bf1b93245cfc479ea21787beb1ec472cce9"
GAME_REV = "4492ce6ff8d856daa4567abe2ea689f4e7a39842"

def revision(path):
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()

def replace_once(text, old, new):
    if text.count(new) == 1 and old not in text.replace(new, "", 1):
        return text
    if text.count(old) != 1 or new in text:
        raise ValueError(f"Unexpected source anchor: {old!r}")
    return text.replace(old, new, 1)

def prepare(engine, game, android=False):
    if revision(engine) != ENGINE_REV or revision(game) != GAME_REV:
        raise ValueError("Unexpected upstream revision")
    for filename in ("game.conf", "LICENSE.txt", "LEGAL.md", "CREDITS.md"):
        if not (game / filename).is_file():
            raise ValueError(f"VoxeLibre incomplete: {filename}")
    if not any((game / "mods").rglob("mod.conf")):
        raise ValueError("VoxeLibre mods missing")
    edits = {
        "src/defaultsettings.cpp": [
            ('settings->setDefault("viewing_range", "200");',
             'settings->setDefault("viewing_range", "128"); // Base3D desktop default'),
            ('settings->setDefault("viewing_range", "80");',
             'settings->setDefault("viewing_range", "64"); // Base3D mobile default'),
        ],
    }
    if android:
        edits["android/app/build.gradle"] = [
            ("applicationId 'net.minetest.minetest'", "applicationId 'com.srtristesad.base3d'"),
            ('file("${assetsFolder}/.nomedia").text = ""',
             '''copy {
            from "${projRoot}/games/voxelibre"
            exclude ".git", ".github/**"
            into "${assetsFolder}/games/voxelibre"
        }
        file("${assetsFolder}/.nomedia").text = ""'''),
        ]
        edits["android/app/src/main/res/values/strings.xml"] = [
            ('<string name="label">Luanti</string>', '<string name="label">Base3D</string>'),
        ]
        edits["android/app/src/main/java/net/minetest/minetest/Utils.java"] = [
            ('new File(userDataDirectory, "textures").isDirectory();',
             'new File(userDataDirectory, "textures").isDirectory() &&\n\t\t\tnew File(userDataDirectory, "games/voxelibre/game.conf").isFile();'),
        ]
    changed = {}
    for relative, replacements in edits.items():
        path = engine / relative
        updated = path.read_text(encoding="utf-8")
        for old, new in replacements:
            updated = replace_once(updated, old, new)
        changed[path] = updated
    for path, updated in changed.items():
        path.write_text(updated, encoding="utf-8")
    print("Prepared Base3D C++ source", ENGINE_REV)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=Path("engine/luanti"))
    parser.add_argument("--game", type=Path, default=Path("games/voxelibre"))
    parser.add_argument("--android", action="store_true")
    args = parser.parse_args()
    prepare(args.engine, args.game, args.android)
