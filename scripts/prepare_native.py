#!/usr/bin/env python3
"""Prepare the pinned Luanti C++ source for Base3D."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ENGINE_REV = "e8f12bf1b93245cfc479ea21787beb1ec472cce9"
GAME_REV = "4492ce6ff8d856daa4567abe2ea689f4e7a39842"
BASE3D_VERSION = "0.1.0-alpha.2"
# Above the 5.18.0 versionCode used by our first Android build. CI adds its
# monotonically increasing workflow run number; a rerun keeps the same code.
ANDROID_VERSION_BASE = 5180100
PROJECT_URL = "https://github.com/SrTristeSad/base-3d-em-lua"

# Keep gamepad bindings while matching familiar desktop controls. Scancodes
# come from the pinned Luanti/SDL input implementation, not legacy KEY_* names.
CONTROLS = (
    ("inventory", "12|GAMEPAD_BUTTON_3", "8|GAMEPAD_BUTTON_3", "KEY_KEY_I|Gamepad North", "E|Gamepad North"),
    ("aux1", "8|GAMEPAD_BUTTON_2", "224|GAMEPAD_BUTTON_2", "KEY_KEY_E|Gamepad West", "Left Ctrl|Gamepad West"),
    ("camera_mode", "6", "62", "KEY_KEY_C", "F5"),
    ("toggle_debug", "62", "60", "KEY_F5", "F3"),
    ("toggle_chat", "59", "65", "KEY_F2", "F8"),
    ("screenshot", "69|GAMEPAD_BUTTON_14", "59|GAMEPAD_BUTTON_14", "KEY_F12|D-Pad Right", "F2|D-Pad Right"),
)

def revision(path):
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()

def replace_once(text, old, new):
    if text.count(new) == 1 and old not in text.replace(new, "", 1):
        return text
    if text.count(old) != 1 or new in text:
        raise ValueError(f"Unexpected source anchor: {old!r}")
    return text.replace(old, new, 1)

def prepare(engine, game, android=False, build_number=1, check=False):
    if not 1 <= build_number <= 2100000000 - ANDROID_VERSION_BASE:
        raise ValueError("Android build number outside the supported range")
    if revision(engine) != ENGINE_REV or revision(game) != GAME_REV:
        raise ValueError("Unexpected upstream revision")
    for filename in ("game.conf", "LICENSE.txt", "LEGAL.md", "CREDITS.md"):
        if not (game / filename).is_file():
            raise ValueError(f"VoxeLibre incomplete: {filename}")
    if not any((game / "mods").rglob("mod.conf")):
        raise ValueError("VoxeLibre mods missing")
    edits = {
        "src/defaultsettings.cpp": [
            ('settings->setDefault("language", "");',
             'settings->setDefault("language", "pt_BR"); // Base3D initial language'),
            ('settings->setDefault("address", "");',
             'settings->setDefault("address", "");\n\tsettings->setDefault("menu_last_game", "voxelibre"); // Base3D initial game'),
            ('settings->setDefault("viewing_range", "200");',
             'settings->setDefault("viewing_range", "128"); // Base3D desktop default'),
            ('settings->setDefault("viewing_range", "80");',
             'settings->setDefault("viewing_range", "64"); // Base3D mobile default'),
            ('settings->setDefault("keymap_toggle_fog", "SYSTEM_SCANCODE_60"); // KEY_F3',
             'settings->setDefault("keymap_toggle_fog", ""); // Base3D: F3 is debug'),
        ],
    }
    for key, old, new, old_comment, new_comment in CONTROLS:
        edits["src/defaultsettings.cpp"].append((
            f'settings->setDefault("keymap_{key}", "SYSTEM_SCANCODE_{old}"); // {old_comment}',
            f'settings->setDefault("keymap_{key}", "SYSTEM_SCANCODE_{new}"); // Base3D: {new_comment}',
        ))
    if android:
        version_anchor = 'versionCode versionMajor * 1000000 + versionMinor * 10000 + versionPatch * 100 + versionBuild'
        gradle = (engine / "android/app/build.gradle").read_text(encoding="utf-8")
        previous_codes = re.findall(r"versionCode (\d+) // Base3D build (\d+)", gradle)
        if previous_codes:
            if len(previous_codes) != 1:
                raise ValueError("Duplicate Base3D Android versionCode")
            previous_code, previous_build = map(int, previous_codes[0])
            if previous_code != ANDROID_VERSION_BASE + previous_build:
                raise ValueError("Unexpected Base3D Android versionCode")
            version_anchor = f"versionCode {previous_code} // Base3D build {previous_build}"
        edits["android/app/build.gradle"] = [
            ("applicationId 'net.minetest.minetest'", "applicationId 'com.srtristesad.base3d'"),
            ('versionName "${versionMajor}.${versionMinor}.${versionPatch}"',
             f'versionName "{BASE3D_VERSION}"'),
            (version_anchor,
             f'versionCode {ANDROID_VERSION_BASE + build_number} // Base3D build {build_number}'),
            ('file("${assetsFolder}/.nomedia").text = ""',
             '''copy {
            from "${projRoot}/games/voxelibre"
            exclude ".git", "**/.git/**", ".github/**", "**/.github/**", "**/__pycache__/**"
            into "${assetsFolder}/games/voxelibre"
        }
        copy {
            from "${projRoot}/BASE3D_BUILD.json", "${projRoot}/BASE3D_SOURCE.txt"
            into assetsFolder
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
        edits["android/app/src/main/AndroidManifest.xml"] = [
            ('android:authorities="net.minetest.minetest.fileprovider"',
             'android:authorities="${applicationId}.fileprovider"'),
            ('android:authorities="net.minetest.minetest.documents"',
             'android:authorities="${applicationId}.documents"'),
        ]
        edits["android/app/src/main/java/net/minetest/minetest/GameActivity.java"] = [
            ('FileProvider.getUriForFile(this, "net.minetest.minetest.fileprovider", file)',
             'FileProvider.getUriForFile(this, getPackageName() + ".fileprovider", file)'),
        ]
        # A translated app label must not make this installation look like Luanti.
        for translated in (engine / "android/app/src/main/res").glob("values-*/strings.xml"):
            old = '<string name="label">Luanti</string>'
            new = '<string name="label">Base3D</string>'
            if old in translated.read_text(encoding="utf-8") or new in translated.read_text(encoding="utf-8"):
                edits[str(translated.relative_to(engine))] = [(old, new)]
    changed = {}
    for relative, replacements in edits.items():
        path = engine / relative
        updated = path.read_text(encoding="utf-8")
        for old, new in replacements:
            updated = replace_once(updated, old, new)
        changed[path] = updated
    # Check every pinned anchor before writing anything. --check is useful when
    # reviewing an upstream update and leaves the source tree untouched.
    if not check:
        project_revision = revision(Path(__file__).resolve().parents[1])
        metadata = {
            "project": "Base3D", "version": BASE3D_VERSION,
            "project_revision": project_revision, "project_source": PROJECT_URL,
            "engine_revision": ENGINE_REV, "game_revision": GAME_REV,
            "android_version_code": ANDROID_VERSION_BASE + build_number if android else None,
        }
        changed[engine / "BASE3D_BUILD.json"] = json.dumps(metadata, indent=2) + "\n"
        changed[engine / "BASE3D_SOURCE.txt"] = (
            f"Base3D {BASE3D_VERSION}\nFontes correspondentes: {PROJECT_URL}/tree/{project_revision}\n"
            f"Motor: https://github.com/luanti-org/luanti/tree/{ENGINE_REV}\n"
            f"Jogo: https://github.com/VoxeLibre/VoxeLibre/tree/{GAME_REV}\n"
            "Clone com --recurse-submodules e consulte docs/BASE3D_NATIVE_ALPHA.md.\n"
            "Motor LGPL-2.1+; gameplay GPL-3.0+; midias: games/voxelibre/LEGAL.md.\n"
            "APK debug: compilacao de teste, sem assinatura estavel de distribuicao.\n"
        )
        for path, updated in changed.items():
            path.write_text(updated, encoding="utf-8")
    print("Checked" if check else "Prepared", "Base3D C++ source", ENGINE_REV)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=Path("engine/luanti"))
    parser.add_argument("--game", type=Path, default=Path("games/voxelibre"))
    parser.add_argument("--android", action="store_true")
    parser.add_argument("--build-number", type=int, default=1,
                        help="Increasing Android build number (CI: GITHUB_RUN_NUMBER)")
    parser.add_argument("--check", action="store_true", help="Validate source anchors without writing")
    args = parser.parse_args()
    prepare(args.engine, args.game, args.android, args.build_number, args.check)
