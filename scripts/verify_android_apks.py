#!/usr/bin/env python3
"""Inspect Base3D APK contents; this does not run Android or verify signing."""

import argparse
import hashlib
import json
import shutil
import stat
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


GAME_PREFIX = "games/voxelibre/"
REQUIRED_GAME_FILES = ("game.conf", "LICENSE.txt", "LEGAL.md", "CREDITS.md")
# ELF class and e_machine from the Android ABI specification.
ANDROID_ABIS = {
    "armeabi-v7a": (1, 40),
    "arm64-v8a": (2, 183),
    "x86": (1, 3),
    "x86_64": (2, 62),
}
FORBIDDEN_PARTS = {".git", ".github", "__pycache__", ".pytest_cache",
                   "base3d_smoke", "base3d_client_smoke", "helper_mod", "worldmods"}
MEDIA_TYPES = {
    "textures": {".png", ".jpg", ".jpeg", ".tga"},
    "sounds": {".ogg", ".wav"},
    "models": {".b3d", ".obj", ".gltf", ".glb", ".x"},
}


def archive_files(archive, label):
    """Check packaged paths and return regular files indexed by exact ZIP name."""
    files = {}
    for entry in archive.infolist():
        path = PurePosixPath(entry.filename)
        if (path.is_absolute() or ".." in path.parts or "\\" in entry.filename
                or not path.parts or ":" in path.parts[0]):
            raise ValueError(f"{label}: unsafe archive path {entry.filename!r}")
        if FORBIDDEN_PARTS.intersection(path.parts) or path.parts[:2] == ("games", "devtest"):
            raise ValueError(f"{label}: development/test files included: {entry.filename}")
        if stat.S_ISLNK(entry.external_attr >> 16):
            raise ValueError(f"{label}: symbolic link included: {entry.filename}")
        if entry.is_dir():
            continue
        if entry.filename in files:
            raise ValueError(f"{label}: duplicate archive entry: {entry.filename}")
        files[entry.filename] = entry
    bad_file = archive.testzip()
    if bad_file is not None:
        raise ValueError(f"{label}: corrupt ZIP entry: {bad_file}")
    return files


def require_file(files, name, label):
    if name not in files or files[name].file_size == 0:
        raise ValueError(f"{label}: required file missing or empty: {name}")


def inspect_libraries(archive, files, label):
    libraries = {}
    for name, entry in files.items():
        parts = PurePosixPath(name).parts
        if len(parts) != 3 or parts[0] != "lib" or not name.endswith(".so"):
            continue
        abi = parts[1]
        if abi not in ANDROID_ABIS:
            raise ValueError(f"{label}: unsupported Android ABI: {abi}")
        with archive.open(entry) as stream:
            header = stream.read(20)
        elf_class, machine = ANDROID_ABIS[abi]
        if (len(header) < 20 or header[:4] != b"\x7fELF" or header[4] != elf_class
                or header[5] != 1 or int.from_bytes(header[18:20], "little") != machine):
            raise ValueError(f"{label}: ELF library does not match ABI {abi}: {name}")
        libraries.setdefault(abi, []).append(parts[2])
    if not libraries:
        raise ValueError(f"{label}: no Android native libraries found")
    for abi, names in libraries.items():
        if "libluanti.so" not in names:
            raise ValueError(f"{label}: required native engine missing: lib/{abi}/libluanti.so")
    return {abi: sorted(names) for abi, names in sorted(libraries.items())}


def inspect_assets(archive, label):
    files = archive_files(archive, label)
    for name in ("builtin/init.lua", "lgpl-2.1.txt"):
        require_file(files, name, label)
    for name in REQUIRED_GAME_FILES:
        require_file(files, GAME_PREFIX + name, label)
    game_files = {name: entry for name, entry in files.items() if name.startswith(GAME_PREFIX)}
    mods = [name for name in game_files
            if name.startswith(GAME_PREFIX + "mods/") and name.endswith("/mod.conf")]
    if not mods:
        raise ValueError(f"{label}: VoxeLibre mods missing")
    for name in mods:
        require_file(files, name, label)
        require_file(files, str(PurePosixPath(name).with_name("init.lua")), label)
    media_counts = {}
    for kind, suffixes in MEDIA_TYPES.items():
        media_counts[kind] = sum(
            1 for name, entry in game_files.items()
            if kind in PurePosixPath(name).parts
            and PurePosixPath(name).suffix.lower() in suffixes and entry.file_size > 0
        )
        if media_counts[kind] == 0:
            raise ValueError(f"{label}: VoxeLibre {kind} missing")
    return {
        "asset_file_count": len(files),
        "game_file_count": len(game_files),
        "game_mod_count": len(mods),
        "game_media_counts": media_counts,
    }


def verify_apk(path):
    """Validate one split or universal APK without trusting its filename for ABI."""
    path = Path(path)
    with zipfile.ZipFile(path) as apk:
        files = archive_files(apk, path.name)
        for name in ("AndroidManifest.xml", "classes.dex", "assets/assets.zip"):
            require_file(files, name, path.name)
        libraries = inspect_libraries(apk, files, path.name)
        # Assets can be hundreds of MB; keep the nested ZIP out of Python RAM.
        with tempfile.TemporaryFile() as assets_file:
            with apk.open("assets/assets.zip") as source:
                shutil.copyfileobj(source, assets_file, length=1024 * 1024)
            assets_file.seek(0)
            with zipfile.ZipFile(assets_file) as assets:
                details = inspect_assets(assets, f"{path.name}/assets/assets.zip")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "sha256": digest.hexdigest(),
        "abis": list(libraries),
        "native_libraries": libraries,
        **details,
    }


def verify_directory(directory):
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError(f"APK directory does not exist: {directory}")
    apks = sorted(directory.glob("*.apk"))
    if not apks:
        raise ValueError(f"No APK files found in {directory}")
    return {
        "schema_version": 1,
        "verification": "archive-contents-and-native-abi",
        "runtime_tested": False,
        "signature_verified": False,
        "apks": [verify_apk(apk) for apk in apks],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path,
                        default=Path("engine/luanti/android/app/build/outputs/apk/debug"))
    parser.add_argument("--report", type=Path, help="Write the JSON report after all APKs pass")
    args = parser.parse_args(argv)
    try:
        report = verify_directory(args.directory)
        serialized = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(serialized, encoding="utf-8")
        print(serialized, end="")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as error:
        print(f"APK verification failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
