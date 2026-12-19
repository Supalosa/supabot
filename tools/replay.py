"""Step a local StarCraft II replay and stream snapshots to gzipped JSON Lines."""

import argparse
import gzip
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, suppress
from pathlib import Path

import mpyq
import websocket
from google.protobuf.json_format import MessageToDict
from s2clientprotocol import sc2api_pb2 as sc


def request(ws, **operation):
    ws.send_binary(sc.Request(**operation).SerializeToString())
    name = next(iter(operation))
    payload = ws.recv()
    if not payload:
        raise RuntimeError(f"SC2 disconnected during {name}")
    response = sc.Response.FromString(payload)
    if response.error or not response.HasField(name):
        raise RuntimeError(f"{name} failed: {list(response.error)} (status {response.status})")
    result = getattr(response, name)
    if hasattr(result, "error_details") and result.HasField("error"):
        error = result.Error.Name(result.error)
        raise RuntimeError(f"{name} failed: {error} {result.error_details}")
    return result


@contextmanager
def client(root, build, data_version):
    executable = root / "Versions" / f"Base{build}" / "SC2_x64.exe"
    if not executable.is_file():
        raise FileNotFoundError(f"Missing {executable}. Check --sc2-path and replay version.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [str(executable), "-listen", "127.0.0.1", "-port", str(port),
               "-displayMode", "0", "-windowwidth", "640", "-windowheight", "480"]
    if data_version:
        command.extend(["-dataVersion", data_version])
    process = subprocess.Popen(command, cwd=root / "Support64", stdout=subprocess.DEVNULL)
    ws = None
    try:
        deadline = time.monotonic() + 90
        while process.poll() is None:
            try:
                ws = websocket.create_connection(f"ws://127.0.0.1:{port}/sc2api", timeout=3)
                break
            except (OSError, websocket.WebSocketTimeoutException):
                if time.monotonic() >= deadline:
                    raise TimeoutError("SC2 did not start within 90 seconds")
                time.sleep(0.5)
        if ws is None:
            raise RuntimeError(f"SC2 exited during startup (code {process.returncode})")
        ws.settimeout(120)
        yield ws
    finally:
        if ws is not None:
            with suppress(OSError, websocket.WebSocketException):
                ws.send_binary(sc.Request(quit=sc.RequestQuit()).SerializeToString())
                ws.close(timeout=2)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def metadata(path):
    with path.open("rb") as stream:
        archive = mpyq.MPQArchive(stream, listfile=False)
        data = archive.read_file("replay.gamemetadata.json")
        if not data:
            raise ValueError("Missing replay.gamemetadata.json in replay")
        return json.loads(data)


def write_line(stream, record):
    stream.write(json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n")


def snapshots(ws, duration, interval, player):
    previous = -1
    while True:
        response = request(ws, observation=sc.RequestObservation(disable_fog=player == 0))
        observation = response.observation
        loop = observation.game_loop
        if loop == 0xffffffff and response.player_result:
            return  # SC2 can send a result-only observation after the last real frame.
        if loop <= previous or not response.HasField("observation"):
            raise RuntimeError(f"Replay stopped advancing after loop {previous}")
        yield observation
        if response.player_result or loop >= duration:
            return
        previous = loop
        # Bound the work per RPC even when sampling a long replay very sparsely.
        remaining = min(interval, duration - loop)
        while remaining:
            step = min(remaining, 1000)
            request(ws, step=sc.RequestStep(count=step))
            remaining -= step


def export(ws, args, output):
    replay_path = str(args.replay)
    info = request(ws, replay_info=sc.RequestReplayInfo(replay_path=replay_path, download_data=False))
    if args.player and not any(p.player_info.player_id == args.player for p in info.player_info):
        raise ValueError(f"Player {args.player} is absent from this replay")
    start = sc.RequestStartReplay(
        replay_path=replay_path, observed_player_id=args.player, disable_fog=args.player == 0,
        options=sc.InterfaceOptions(raw=True, score=True, show_cloaked=True, show_burrowed_shadows=True))
    if args.map:
        start.map_data = args.map.read_bytes()
    request(ws, start_replay=start)
    game = request(ws, game_info=sc.RequestGameInfo())
    data = request(ws, data=sc.RequestData(unit_type_id=True, ability_id=True, upgrade_id=True))
    unit_names = {u.unit_id: u.name for u in data.units if u.name}
    write_line(output, {
        "type": "header", "version": 1, "interval": args.interval, "player": args.player,
        "replay": args.replay.name, "sha256": hashlib.sha256(args.replay.read_bytes()).hexdigest(),
        "info": MessageToDict(info), "map": MessageToDict(game.start_raw),
        "unitTypes": unit_names,
        "abilities": {a.ability_id: a.friendly_name or a.link_name for a in data.abilities},
        "upgrades": {u.upgrade_id: u.name for u in data.upgrades},
    })
    duration = info.game_duration_loops
    print(f"{info.map_name} ({duration} loops), interval {args.interval}", flush=True)
    count = 0
    for obs in snapshots(ws, duration, args.interval, args.player):
        raw = MessageToDict(obs.raw_data)
        for unit in raw.get("units", []):
            unit["name"] = unit_names.get(unit.get("unitType"), "Unknown")
        frame = {"type": "state", "gameLoop": obs.game_loop, **raw}
        if args.player:
            frame["economy"] = MessageToDict(obs.player_common)
            frame["score"] = MessageToDict(obs.score)
        else:
            frame.pop("player", None)
        write_line(output, frame)
        count += 1
        if count % 200 == 0:
            print(f"Loop {obs.game_loop}/{duration}", flush=True)
    if not count:
        raise RuntimeError("No snapshots returned")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="Default: <replay>.state.jsonl.gz")
    parser.add_argument("-n", "--interval", type=int, default=10, help="Game loops per snapshot (default 10)")
    parser.add_argument("--player", type=int, default=0, help="0 for observer, or a player ID for fog and economy")
    parser.add_argument("--sc2-path", type=Path, default=os.getenv("SC2PATH", r"F:\Starcraft II"))
    parser.add_argument("--map", type=Path, help="Local .SC2Map file if SC2 cannot locate the replay map")
    parser.add_argument("--data-version", help="Override the SC2 data hash for the replay build")
    args = parser.parse_args()
    if args.interval < 1 or args.player < 0:
        parser.error("interval must be positive and player must be nonnegative")
    args.replay = args.replay.resolve()
    destination = args.output or args.replay.with_suffix(".state.jsonl.gz")
    if destination.exists():
        parser.error(f"{destination} already exists. Choose another --output.")
    try:
        replay = metadata(args.replay)
        build = int(replay["BaseBuild"].removeprefix("Base"))
        # AIE maps can override the metadata hash. Use the 4.10 engine data for this build.
        data_version = args.data_version or (
            "B89B5D6FA7CBF6452E721311BFBC6CB2" if build == 75689 else replay["DataVersion"])
        with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
            temp = Path(folder) / "state.gz"
            with client(args.sc2_path.resolve(), build, data_version) as ws:
                with gzip.open(temp, "wt", encoding="utf-8", compresslevel=3) as output:
                    count = export(ws, args, output)
            temp.rename(destination)
        print(f"Wrote {count} snapshots to {destination}")
    except (OSError, ValueError, RuntimeError, KeyError, struct.error, websocket.WebSocketException) as error:
        sys.exit(f"Replay export failed: {error}")


if __name__ == "__main__":
    main()
