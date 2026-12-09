#!/usr/bin/env python3
"""Exercise the real Luanti server and VoxeLibre in disposable worlds.

Creates and reopens one survival world and one creative world. This checks
server loading, recipes, map generation and on-disk data, not rendered gameplay
or player input. It never accepts a user's world as an input.
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import uuid


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_MOD = PROJECT_ROOT / "tests" / "native_smoke" / "base3d_smoke"


def free_port():
    """Choose a local UDP port; Luanti reports a failure if another process wins."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def write_config(path, values):
    path.write_text(
        "\n".join(f"{key} = {value}" for key, value in values.items()) + "\n",
        encoding="utf-8",
    )


def run_server(server, game, root, world, config, log_path, timeout):
    env = os.environ.copy()
    # Do not load a user's configuration or add-on mods during the smoke test.
    env["LUANTI_USER_PATH"] = str(root / "user")
    env["LUANTI_GAME_PATH"] = str(game.parent)
    env["LUANTI_WORLD_PATH"] = str(root / "worlds")
    env["LUANTI_MOD_PATH"] = ""
    command = [
        str(server), "--config", str(config), "--world", str(world),
        "--gameid", game.name, "--logfile", str(root / "engine.log"),
    ]
    try:
        result = subprocess.run(
            command, cwd=root, env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or b"").decode("utf-8", errors="replace")
        log_path.write_text(output, encoding="utf-8")
        raise RuntimeError(f"Server timed out after {timeout}s; see {log_path}") from exc
    output = result.stdout.decode("utf-8", errors="replace")
    log_path.write_text(output, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(
            f"Server exited with {result.returncode}; see {log_path}\n{output[-6000:]}"
        )
    return output


def common_config():
    return {
        "bind_address": "127.0.0.1",
        "ipv6_server": "false",
        "port": str(free_port()),
        "server_announce": "false",
        "enable_damage": "true",
        "mg_name": "v7",
        "fixed_map_seed": "723125",
        "time_speed": "0",
        "num_emerge_threads": "1",
        "enable_client_modding": "false",
        "enable_mod_channels": "false",
    }


def check_report(report, mode, phase, token):
    if not isinstance(report, dict):
        raise RuntimeError("Smoke report is not an object")
    for key, expected in {
        "status": "pass", "mode": mode, "phase": phase, "token": token,
    }.items():
        if report.get(key) != expected:
            raise RuntimeError(f"Invalid smoke report ({key}): {report}")
    if not isinstance(report.get("checks"), list) or not report["checks"]:
        raise RuntimeError("Smoke report contains no checks")


def smoke_world(server, game, root, mode, logs, timeout):
    world = root / "worlds" / mode
    world.mkdir(parents=True)
    shutil.copytree(TEST_MOD, world / "worldmods" / "base3d_smoke")
    values = common_config()
    values["creative_mode"] = "true" if mode == "creative" else "false"
    values["base3d_smoke_mode"] = mode
    values["base3d_smoke_game_path"] = str(game)
    values["vl_unittests_enabled"] = "false"
    config = root / f"{mode}.conf"
    reports = []
    for phase in ("create", "reload"):
        token = uuid.uuid4().hex
        values["base3d_smoke_phase"] = phase
        values["base3d_smoke_token"] = token
        write_config(config, values)
        log_path = logs / f"{mode}-{phase}.log"
        print(f"Starting {mode}/{phase}...", flush=True)
        run_server(server, game, root, world, config, log_path, timeout)
        marker = world / f"base3d-smoke-{phase}.json"
        if not marker.is_file():
            raise RuntimeError(f"Server produced no {mode}/{phase} report; see {log_path}")
        report = json.loads(marker.read_text(encoding="utf-8"))
        check_report(report, mode, phase, token)
        if not (world / "map.sqlite").is_file():
            raise RuntimeError("World map was not persisted to SQLite")
        reports.append(report)
        print(f"PASS {mode}/{phase}: {', '.join(report['checks'])}", flush=True)
    return reports


def upstream_unittests(server, game, root, logs, timeout):
    world = root / "worlds" / "upstream-unittests"
    world.mkdir(parents=True)
    config = root / "upstream-unittests.conf"
    values = common_config()
    values.update(creative_mode="false", vl_unittests_enabled="true")
    write_config(config, values)
    print("Starting VoxeLibre's upstream unit tests...", flush=True)
    log_path = logs / "voxelibre-unittests.log"
    output = run_server(server, game, root, world, config, log_path, timeout)
    records = []
    for payload in re.findall(r"\[vl_unittests\] (\{[^\n]*\})", output):
        records.append(json.loads(payload))
    summaries = [record for record in records if record.get("event") == "summary"]
    if len(summaries) != 1:
        raise RuntimeError(f"Missing or duplicate VoxeLibre test summary; see {log_path}")
    summary = summaries[0]
    tests = [record for record in records if record.get("event") == "test"]
    if (
        not isinstance(summary.get("total"), int)
        or summary["total"] <= 0
        or summary.get("failed") != 0
        or summary.get("passed") != summary["total"]
        or len(tests) != summary["total"]
        or any(record.get("status") != "pass" for record in tests)
    ):
        raise RuntimeError(f"VoxeLibre unit tests did not all pass: {summary}; see {log_path}")
    print(f"PASS VoxeLibre unit tests: {summary['passed']}", flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, default=PROJECT_ROOT / "engine/luanti/bin/luantiserver")
    parser.add_argument("--game", type=Path, default=PROJECT_ROOT / "games/voxelibre")
    parser.add_argument("--logs", type=Path, default=PROJECT_ROOT / "native-build/smoke-logs")
    parser.add_argument("--timeout", type=float, default=180, help="Seconds allowed for each server process")
    args = parser.parse_args()
    server, game, logs = args.server.resolve(), args.game.resolve(), args.logs.resolve()
    if not server.is_file():
        parser.error(f"Dedicated server does not exist: {server}")
    if not (game / "game.conf").is_file() or not (game / "mods").is_dir():
        parser.error(f"Incomplete game: {game}")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    logs.mkdir(parents=True, exist_ok=True)
    reports = []
    try:
        with tempfile.TemporaryDirectory(prefix="base3d-native-smoke-") as temporary:
            root = Path(temporary)
            (root / "user").mkdir()
            for mode in ("survival", "creative"):
                reports.extend(smoke_world(server, game, root, mode, logs, args.timeout))
            upstream = upstream_unittests(server, game, root, logs, args.timeout)
    except (OSError, RuntimeError, ValueError) as exc:
        (logs / "summary.json").write_text(
            json.dumps({"status": "fail", "reason": str(exc), "world_runs": reports}, indent=2) + "\n",
            encoding="utf-8",
        )
        parser.exit(1, f"Native smoke test failed: {exc}\n")
    summary = {"status": "pass", "world_runs": reports, "voxelibre_unittests": upstream}
    (logs / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"PASS native smoke suite; reports: {logs}")


if __name__ == "__main__":
    main()
