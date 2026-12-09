#!/usr/bin/env python3
"""Prepare pinned Luanti for the Base3D private Android alpha."""
import argparse
from pathlib import Path
import shutil
import zipfile
import hashlib

APP_ID = "br.com.srtristesad.base3d.alpha"

def replace_once(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError(f"Upstream layout changed: {path}: {old!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")

def prepare(engine, game):
    for filename in ("game.conf", "LICENSE.txt", "LEGAL.md", "CREDITS.md"):
        if not (game / filename).is_file():
            raise RuntimeError(f"Missing game file: {filename}")
    if not (game / "mods").is_dir():
        raise RuntimeError("Missing game mods")
    target = engine / "games" / "voxelibre"
    if target.exists():
        raise RuntimeError(f"Expected clean engine checkout: {target}")
    shutil.copytree(game, target, ignore=shutil.ignore_patterns(".git"))
    app = engine / "android/app"
    gradle = app / "build.gradle"
    replace_once(gradle, "applicationId 'net.minetest.minetest'", f"applicationId '{APP_ID}'")
    replace_once(gradle, '\t\tfile("${assetsFolder}/.nomedia").text = ""',
        '\t\tcopy {\n\t\t\tfrom "${projRoot}/games/voxelibre" into "${assetsFolder}/games/voxelibre"\n\t\t}\n\t\tfile("${assetsFolder}/.nomedia").text = ""')
    manifest = app / "src/main/AndroidManifest.xml"
    for suffix in ("fileprovider", "documents"):
        replace_once(manifest, f'android:authorities="net.minetest.minetest.{suffix}"',
                     f'android:authorities="{APP_ID}.{suffix}"')
    java = app / "src/main/java/net/minetest/minetest"
    replace_once(java / "GameActivity.java",
                 '"net.minetest.minetest.fileprovider"',
                 'getPackageName() + ".fileprovider"')
    replace_once(java / "Utils.java",
                 'new File(userDataDirectory, "textures").isDirectory();',
                 'new File(userDataDirectory, "textures").isDirectory() &&\n'
                 '\t\t\tnew File(userDataDirectory, "games/voxelibre/game.conf").isFile();')
    replace_once(app / "src/main/res/values/strings.xml",
                 '<string name="label">Luanti</string>',
                 '<string name="label">Base3D Alpha</string>')

def verify_assets(archive, game):
    """Check every original game file, including media and licenses."""
    prefix = "games/voxelibre/"
    count = 0
    with zipfile.ZipFile(archive) as bundle:
        entries = {i.filename for i in bundle.infolist() if not i.is_dir()}
        for path in game.rglob("*"):
            if not path.is_file() or ".git" in path.relative_to(game).parts:
                continue
            name = prefix + path.relative_to(game).as_posix()
            if name not in entries:
                raise RuntimeError(f"Missing from game assets: {name}")
            with bundle.open(name) as item, path.open("rb") as source:
                if hashlib.file_digest(item, "sha256").digest() != hashlib.file_digest(source, "sha256").digest():
                    raise RuntimeError(f"Modified game asset: {name}")
            count += 1
        if count < 100:
            raise RuntimeError("Game unexpectedly small")
    print(f"Verified {count} original game files")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--verify-assets", type=Path)
    args = parser.parse_args()
    if args.verify_assets:
        verify_assets(args.verify_assets, args.game)
    elif args.engine:
        prepare(args.engine, args.game)
    else:
        parser.error("Specify --engine or --verify-assets")

if __name__ == "__main__":
    main()
