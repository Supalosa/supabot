# Supabot

Terrible Starcraft 2 bot under development.

## Authors
* Supalosa (https://github.com/supalosa)

## Setup
It's recommended to look at https://github.com/ocraft/ocraft-s2client before attempting to set up this bot.

This project is built with Gradle. To set up development on this bot, import this project as a Gradle project to IntelliJ.
It will pull in all dependencies that are required.

## Local play and decision logs

Run `com.supalosa.Main` from `supabot-bio` against the Blizzard AI. The local
launcher picks a map from `Main.LADDER_MAPS`. Install those maps in the SC2
`Maps` directory. The local debug run writes two files in its working directory.

- `LatestReplay.SC2Replay` holds the replay after the game ends.
- `LatestReplay.decisions.jsonl` holds one JSON snapshot per line, with the
  observed `gameLoop` and a `decisions` object. It includes production goals,
  strategic observations, attack and defence targets, predicted fights and
  army states. A nested `gameLoop` dates the last evaluation of that decision.

Copy both files before the next run to keep the pair. The headless ladder
launcher leaves decision logging off.

Use `AIDebug.INSTANCE.set("key", value)` on the game thread to replace a
JSON-friendly value. It persists until replaced, removed with `remove("key")`,
or the game ends. The bot flushes after each 10-loop boundary and at game end.
Set the JVM option `-Dsupabot.debugInterval=20` to change the interval.
When stepping by two, odd boundaries are sampled on the next observed loop.

## Replay state export

On Windows, install Python 3.12 and the replay's SC2 build and map. Run from
the repository root in PowerShell. The first two commands are one-time setup.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tools/requirements.txt
$replay = 'supabot-bio\build\local-play\LatestReplay.SC2Replay'
.\.venv\Scripts\python.exe tools/replay.py $replay
.\.venv\Scripts\python.exe tools/replay.py $replay --player 1 --interval 20 -o player1.state.jsonl.gz
```

The CLI launches a local SC2 client, steps the replay and closes that client.
It uses `--sc2-path`, then `SC2PATH`, then `F:\Starcraft II`. Use `--map` to
supply a missing map and `--data-version` to override the engine data hash.
Build 75689 defaults to SC2 4.10's data hash for the AIE maps.

The default output is `<replay stem>.state.jsonl.gz` beside the input. Choose
a fresh path with `-o` for another export. The first line of decompressed JSON
Lines holds the replay hash, game info, static map grids and ID lookups.
Each following line is an independent snapshot at loop 0, each interval
(default 10 game loops), and the last available loop. Match snapshots to the
decision log using `gameLoop`, taking the latest decision at or before the sample.

Observer mode shows both armies. Use `units[].owner` for player IDs and
`tag` (a decimal string) to track individual units. Positions, health, orders,
cooldowns, effects and map grids come from SC2 raw observations. Grid bytes
are base64 encoded. Use `--player 1` or `--player 2` for that player's fog of
war, economy, score and upgrades. The header includes the final game result
even in player mode.

## Ladder packaging

To build a version that's suitable for the https://aiarena.net/ ladder, you must build the shadowJar using gradle:

    ./gradlew shadowJar

The output will appear in build/libs/supabot.jar.
Zip that file, along with a LadderBots.json file like the below:

```
{
  "Bots": {
    "supabot": {
      "Race": "Terran",
      "Type": "Java",
      "RootPath": "./",
      "FileName": "supabot.jar",
      "Debug": true,
      "SurrenderPhrase": "pineapple"
    }
  }
}
```
Into a file called `supabot.zip`. This can be uploaded or played using the LadderManager.
