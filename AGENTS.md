# Supabot

Supabot is a Java StarCraft II bot that plays Terran using the ocraft API.

## Where to edit

Gradle builds two modules. The root `src/` tree contains older copies of sources
and tests that Gradle ignores. Scope searches and edits to the active modules.

- `supabot-core/` owns map analysis, pathfinding, awareness, placement, task
  scheduling, and shared build order and army abstractions.
- `supabot-bio/` depends on core and owns the launchers, `SupaBot`, Terran bio
  builds, army composition, and micro. Keep strategy-specific decisions here.

Both modules use the `com.supalosa.bot` package. Check the module path when
navigating by class name. For Immutables types, edit the annotated declaration
and let Gradle regenerate the implementation.

## Gameplay changes

- Start at `SupaBot.onGameStart()` for initial task dispatch and the transition
  from `ThreeRaxStimCombatConcussivePush` to `TerranBioBuild`.
- Check `SupaBot.onStep()` for update order. Use `observation().getGameLoop()`
  for gameplay timing. The local launcher advances two game loops per step.
  Reuse cached awareness and game data before adding per-step scans.
- Use `TaskManager` for unit reservations and transfers. `addTask` rejects
  duplicate keys and enforces `maxParallel` using `isSimilarTo`. Handle a
  rejected submission before marking a build step as dispatched.
- For army production, trace `UnitRequester` through `TerranFightManagerImpl`.
  A `DefaultArmyTask` starts with an empty requester.

## Build and test

Use JDK 17 and the Gradle 7.3 wrapper from the repository root. Set `JAVA_HOME`
to the JDK if Java is missing from `PATH`. On Unix, substitute `sh ./gradlew`
for `.\gradlew.bat`.

```powershell
# Run core tests and compile the bot against core
.\gradlew.bat :supabot-core:test :supabot-bio:classes

# Run a single test class
.\gradlew.bat :supabot-core:test --tests 'com.supalosa.bot.pathfinding.BreadthFirstSearchTest'

# Build the ladder JAR
.\gradlew.bat :supabot-bio:shadowJar
```

Core tests use JUnit 5, AssertJ, and Mockito. Some read bitmap fixtures via
module-relative paths. When running those tests directly in an IDE, use
`supabot-core/` as the working directory. The suite can generate
`supabot-core/rawDistanceTransform.bmp`. Keep this output out of commits.

## Local play and ladder packaging

- Run `com.supalosa.Main` from `supabot-bio` for a debug match against the
  Blizzard AI. It picks a random map from `Main.LADDER_MAPS` on each launch.
  Install all seven files in StarCraft II's `Maps` directory.
- The ladder entry point is `com.supalosa.LadderMain`. Keep it headless with
  `NoOpDebugTarget`.
- For a ladder ZIP, place `supabot-bio/build/libs/supabot.jar` and the repository
  root's `LadderBots.json` at the archive root. Check the contents because
  `buildZip` looks for the JSON inside `supabot-bio/`.
- `deployLocal` and `deployProbots` copy files to machine-specific locations.
  Run them only for an explicitly requested deployment.
