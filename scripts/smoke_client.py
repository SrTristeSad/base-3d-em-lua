#!/usr/bin/env python3
"""Start the graphical Luanti client and join VoxeLibre in a disposable world.

Run under xvfb-run on headless Linux. This checks client startup and the initial
player inventory; it does not simulate controls, inspect the UI or benchmark FPS.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import uuid


TEST_MOD = Path(__file__).resolve().parents[1] / "tests/native_client/base3d_client_smoke"
PLAYER_NAME = "Base3DClientSmoke"


def temporary_runtime(client, root):
    """RUN_IN_PLACE ignores LUANTI_USER_PATH, so isolate the executable too."""
    source = client.parent.parent
    if not (source / "builtin/init.lua").is_file():
        raise ValueError("Expected a run-in-place Luanti build with builtin/ beside bin/")
    runtime = root / "runtime"
    (runtime / "bin").mkdir(parents=True)
    executable = runtime / "bin" / client.name
    shutil.copy2(client, executable)
    for name in ("builtin", "client", "fonts", "textures", "locale"):
        if (source / name).is_dir():
            (runtime / name).symlink_to(source / name, target_is_directory=True)
    return executable


def smoke_client(client, game, logs, timeout=180):
    client, game, logs = (Path(path).resolve() for path in (client, game, logs))
    if not client.is_file() or not (game / "game.conf").is_file():
        raise ValueError("Provide the compiled client and the complete VoxeLibre game directory")
    if not 1 <= timeout <= 180:
        raise ValueError("Client timeout must be between 1 and 180 seconds")
    logs.mkdir(parents=True, exist_ok=True)
    for previous in ("client-engine.log", "client-report.json"):
        (logs / previous).unlink(missing_ok=True)
    token = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="base3d-client-") as temporary:
        root = Path(temporary)
        executable = temporary_runtime(client, root)
        world = root / "world"
        shutil.copytree(TEST_MOD, world / "worldmods/base3d_client_smoke")
        (world / "world.mt").write_text(
            f"gameid = {game.name}\nbackend = sqlite3\nplayer_backend = sqlite3\n"
            "auth_backend = sqlite3\nload_mod_base3d_client_smoke = true\n",
            encoding="utf-8",
        )
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        values = {
            "bind_address": "127.0.0.1", "ipv6_server": "false", "port": port,
            "server_announce": "false", "creative_mode": "false", "enable_damage": "true",
            "mg_name": "v7", "fixed_map_seed": "723125", "time_speed": "0",
            "num_emerge_threads": "1", "active_block_range": "1",
            "video_driver": "opengl3", "screen_w": "384", "screen_h": "256",
            "fullscreen": "false", "fps_max": "10", "fps_max_unfocused": "10",
            "viewing_range": "32", "enable_dynamic_shadows": "false",
            "enable_volumetric_lighting": "false", "enable_water_reflections": "false",
            "enable_bloom": "false", "enable_auto_exposure": "false", "sound_volume": "0",
            "enable_client_modding": "false", "enable_mod_channels": "false",
            "base3d_client_smoke_token": token,
            "base3d_client_smoke_player": PLAYER_NAME,
            "base3d_client_smoke_game_path": game,
        }
        config = root / "client.conf"
        config.write_text("".join(f"{key} = {value}\n" for key, value in values.items()), encoding="utf-8")
        env = os.environ.copy()
        env.update({
            "LUANTI_USER_PATH": str(root / "runtime"), "LUANTI_GAME_PATH": str(game.parent),
            "LUANTI_WORLD_PATH": str(root / "worlds"), "LUANTI_MOD_PATH": "",
            "LIBGL_ALWAYS_SOFTWARE": "true", "ALSOFT_DRIVERS": "null",
        })
        command = [str(executable), "--go", "--name", PLAYER_NAME, "--world", str(world),
                   "--gameid", game.name, "--config", str(config),
                   "--logfile", str(logs / "client-engine.log"), "--info"]
        report_path = world / "base3d-client-smoke.json"
        console_path = logs / "client-console.log"
        try:
            with console_path.open("wb") as console:
                result = subprocess.run(command, cwd=root, env=env, stdout=console,
                                        stderr=subprocess.STDOUT, timeout=timeout, check=False)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(f"Client timed out after {timeout}s; see {console_path}") from error
        finally:
            # Preserve the mod's failure report even if the client crashes or times out.
            if report_path.is_file():
                shutil.copy2(report_path, logs / "client-report.json")
        if result.returncode != 0:
            raise RuntimeError(f"Client exited with {result.returncode}; see {console_path}")
        if not report_path.is_file():
            raise RuntimeError(f"Client exited without a gameplay report; see {console_path}")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        expected = {"status": "pass", "token": token, "player": PLAYER_NAME}
        if not isinstance(report, dict) or any(report.get(key) != value for key, value in expected.items()):
            raise RuntimeError(f"Client smoke failed: {report}; see {logs}")
        measurements = report.get("measurements", {})
        if not isinstance(measurements, dict):
            raise RuntimeError(f"Invalid player measurements; see {logs}")
        for key, value in {"main_slots": 36, "craft_slots": 4, "craft_width": 2, "hotbar_slots": 9}.items():
            if measurements.get(key) != value:
                raise RuntimeError(f"Invalid player inventory report ({key}); see {logs}")
        if not isinstance(measurements.get("hp"), (int, float)) or measurements["hp"] <= 0:
            raise RuntimeError(f"Player health check missing or failed; see {logs}")
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, required=True)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--logs", type=Path, default=Path("native-build/client-logs"))
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args(argv)
    try:
        report = smoke_client(args.client, args.game, args.logs, args.timeout)
        print("Graphical client startup and player inventory passed:")
        print(json.dumps(report, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Client smoke failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
