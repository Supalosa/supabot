# Supabot architecture and ladder review

**19 December 2026 · Reviewed revision `7b2cd92` · Proposed direction**

Keep Java Supabot playable as the first ladder candidate and benchmark. Prototype
a successor in **strict TypeScript on Node.js**, with **Python for offline
training**. Decide whether to proceed with a full rebuild after the prototype completes
matches in AI Arena's local environment and demonstrates a repeatable opening.

The goal is to compete again and make strategic experiments cheap. The review
focuses on design, implementation, maintainability and extensibility.

## What is worth carrying forward

The active Gradle modules contain 125 production Java files and 16,564 lines.
Of those files, 91 import ocraft directly. Changing languages would touch most
of the bot. The best return comes from preserving the gameplay knowledge and
rebuilding one playable strategy at a time.

| Keep | Why it matters |
| --- | --- |
| [Task scheduling and unit reservations](../supabot-core/src/main/java/com/supalosa/bot/task/TaskManager.java) | Scouting, construction, repairs and combat can progress concurrently with explicit ownership of scarce units. |
| [Fluent build orders](../supabot-bio/src/main/java/com/supalosa/bot/builds/terran/ThreeRaxStimCombatConcussivePush.java) | A readable opening captures supply triggers, scouting reactions, placement choices and the transition to sustained production. Use this opening as the first benchmark. |
| [Terrain analysis](../supabot-core/src/main/java/com/supalosa/bot/analysis/Analysis.java) and [map awareness](../supabot-core/src/main/java/com/supalosa/bot/awareness/MapAwareness.java) | Static regions and ramps can be reused across many updates to threat, control and path costs. |
| [Army behaviour](../supabot-core/src/main/java/com/supalosa/bot/task/army/DefaultArmyTaskBehaviourStateHandler.java) | Compute shared context once per army update, then give each unit access to the same threat assessment and tactical budget. |

## Design findings

### 1. Make production demand unambiguous

This is the first subsystem to redesign. The [bio chooser](../supabot-bio/src/main/java/com/supalosa/bot/TerranBioCompositionChooser.java)
expresses desired totals. A [defence mission](../supabot-core/src/main/java/com/supalosa/bot/task/mission/DefenceTask.java)
subtracts units already assigned to it. The [fight manager](../supabot-bio/src/main/java/com/supalosa/bot/TerranFightManagerImpl.java)
aggregates both as `UnitTypeRequest`, and [TerranBioBuild](../supabot-bio/src/main/java/com/supalosa/bot/builds/terran/TerranBioBuild.java)
compares the result with global inventory. A new requester must understand
each of these counting conventions.

Give each objective a desired composition, priority and owner. Let one planner
account for assigned units, available reserves and queued production exactly
once. Keep producer, ability, alternate form and add-on requirements in Terran
recipes. Preserve location-specific requests such as a bunker at the natural.
Worker production, supply, expansion and upgrades can then compete for the
same resource budget through small, independent policies.

### 2. Give strategic decisions one owner

The opening triggers attacks, the macro build enables them, and
[TerranStrategyTask](../supabot-bio/src/main/java/com/supalosa/bot/task/terran/TerranStrategyTask.java)
can order the army to stay home against a gateway rush. The fight manager also
changes attack permission when sending reinforcements. Understanding a single
push requires tracing writes across the game loop.

Have a strategic controller resolve these inputs into a plan with a posture,
objectives, expiry conditions and a reason. For example, a timed defence of
the natural can defer an opening's attack request. The fight manager chooses
armies and targets. Local behaviour retains authority to disengage. Record
the reason so a replay can explain why a push was delayed.

### 3. Narrow dependencies and clarify module boundaries

[AgentWithData](../supabot-core/src/main/java/com/supalosa/bot/AgentWithData.java)
exposes the SC2 client and every service on [AgentData](../supabot-core/src/main/java/com/supalosa/bot/AgentData.java).
A composition policy only needs a small read-only view of armies, economy and
scouting. Passing that view explicitly makes the same decision runnable
against a recorded observation.

Keep scheduling, spatial analysis and mission coordination in core. Extract
SCV distribution, ramp control, add-ons and defensive compositions into shared
Terran code. Keep bio openings, composition and micro together. Start with
package boundaries. A second playstyle such as mech would justify a separate
shared Terran module.

### 4. Simplify the extension points

| Current implementation | Recommended change |
| --- | --- |
| [BuildOrderOutput](../supabot-core/src/main/java/com/supalosa/bot/builds/BuildOrderOutput.java) combines unrelated operations through optional fields. | Model train, construct, research, attack, gas allocation and task dispatch as distinct commands. Keep identity, triggers and repetition on the stage. |
| [Task](../supabot-core/src/main/java/com/supalosa/bot/task/Task.java) includes messages, visitors, resource reservations and callbacks that some implementations reject. | Keep identity, execution and completion mandatory. Move optional capabilities to smaller interfaces and give the scheduler responsibility for lifecycle notifications. |
| [DefaultArmyTask](../supabot-core/src/main/java/com/supalosa/bot/task/army/DefaultArmyTask.java) carries four context types through the hierarchy and selects state handlers in two places. | Let each handler own its context type. Use a single state-to-handler mapping for entry and execution. |
| [Bio micro](../supabot-bio/src/main/java/com/supalosa/bot/task/army/TerranBioArmyTaskBehaviour.java) dispatches through a growing chain of unit-type checks. | Register controllers by unit type and role so a drop Medivac can behave differently from one supporting the main army. |
| The fight manager handles targeting, defence, repairs, detection and production aggregation. | Give repairs their own task, place detection in enemy awareness and move demand aggregation into production planning. |

### 5. Reduce maintenance overhead

- All 126 Java files under the root `src/` have corresponding paths in the
  active modules. Compare contents for unique changes before retiring that
  tree in a dedicated commit. Gradle builds `supabot-core` and `supabot-bio`.
- Centralise game-loop conversions and update intervals. Keep strategic
  evaluation slower than unit control. Use typed configuration for production
  thresholds, reinforcement sizes and other values tuned between matches.
- Keep a single view of the world per step, reference units by stable tags
  and resolve conflicting commands before sending actions to SC2.

## Language and ladder trade-offs

AI Arena documents Python, C++, Java, .NET, Go, Rust and Node.js. TypeScript
uses the JavaScript entry point and Kotlin can use the JVM entry point. The
wiki lists Java 17 and Node 12, while the published base image specifies
Java 21 and Node 18. Check the runtime versions in the ladder environment
before relying on version-specific features.
[Getting started](https://aiarena.net/wiki/bot-development/getting-started/) ·
[Launcher source](https://github.com/aiarena/sc2-ai-match-controller/blob/master/bot_controller/src/main.rs#L116) ·
[Bot image](https://github.com/aiarena/aiarena-docker-base/blob/master/docker/Dockerfile.bot)

| Option | When to choose it | Main cost |
| --- | --- | --- |
| Java and [ocraft](https://github.com/ocraft/ocraft-s2client) | Fastest route to playing again. The existing ladder JAR builds locally. | Existing coupling and a language the author uses less today. |
| [Kotlin/JVM](https://kotlinlang.org/docs/java-interop.html) | Incrementally replace policy code while retaining map analysis, ocraft and the scheduler. | Mixed-language build and Java nullability boundaries. |
| [TypeScript](https://github.com/Zamiell/s2client-api-typescript) | Preferred rebuild language. Typed protocol bindings and discriminated unions suit commands and army states. | More game infrastructure to build and validate. |
| Python and [Ares](https://github.com/AresSC2/ares-sc2) | Fastest route to strategic experiments using existing influence grids, pathfinding, placement and worker roles. | Adopting framework conventions and packaging Linux extensions. |
| C# and [Sharky](https://github.com/sharknice/Sharky) | Managed memory, static typing and an established bot framework. | Porting gameplay logic and learning the framework. |
| [Rust](https://github.com/UltraMachine/rust-sc2) | Compiled ownership guarantees and fine control over spatial workloads, especially if learning Rust is a goal. | Learning ownership while redesigning mutable task and army relationships. |
| C++ or Go | Native executable deployment with existing SC2 clients. | Both require a substantial port. C++ also adds manual memory-safety concerns. |

TypeScript is the author's preferred language. Node provides garbage collection.
TypeScript's static checks have [soundness limits](https://www.typescriptlang.org/docs/handbook/type-compatibility).
Use strict checking, validate external data and distinguish unit tags, region
IDs and game loops. Keep 64-bit tags as `bigint` in memory and decimal strings
in JSON. Measure allocation pressure and step latency in large fights before
moving spatial work into a native component.

## Selective reinforcement learning

Keep unit control and order execution scripted. Give each candidate decision
a typed input, legal actions and a scripted baseline. A learned policy can
then replace one decision while the rest of the bot stays fixed.

**First experiment — opening selection.** Once multiple viable openings exist,
choose among three Barracks bio, Reaper expand and a two-base timing push.
Use opponent race when known, map features, rush distance and prior results
available at selection time. A contextual bandit makes one choice per game
and learns from the final result. Log the context, candidate actions, selected
action, selection probability, policy version and outcome. Explore alternatives
in local matches and compare against a fixed opening on held-out opponents and
maps. [Contextual bandit example](https://vowpalwabbit.org/tutorials/cb_simulation.html)

**Later experiments.** Evaluate attack timing, expansion timing, army composition
and target selection separately. For attack timing, expose estimated relative
strength, age of enemy information, reinforcement travel time and nearby threats.
Choose among holding, reinforcing, attacking and retreating. Repeated choices
require attributing outcomes across several decisions, which makes them harder
to evaluate than a single opening choice.

**Data and deployment.** The working tree already includes local decision logs
and replay export under development. Align them by game loop using the last
decision at or before each sample. Use the acting player's visible state as
input. Reserve observer information and final results for evaluation and labels.
Periodic snapshots need an explicit record of each choice and its probability
before they can support bandit evaluation.

Train offline in Python. Start with exported weights that TypeScript can score
directly. For larger models, evaluate [ONNX Runtime for Node](https://onnxruntime.ai/docs/get-started/with-javascript/node.html)
against the Linux runtime, latency and ZIP budget. AI Arena documents a 50 MB
ZIP limit, a persistent `./data` directory and restricted network access. Bundle
the policy with the bot and keep ladder logs compact.
[Upload and data rules](https://aiarena.net/wiki/bot-development/getting-started/) ·
[Competition rules](https://aiarena.net/wiki/rules/)

## Implementation order and decision points

1. **Establish the Java benchmark.** The reviewed revision passed 14 core
   tests and built a 26.4 MB ladder JAR. Verify a complete game on current
   maps through [local-play-bootstrap](https://github.com/aiarena/local-play-bootstrap).
   Save replays, opponents, build timings and results for comparison.
2. **Prove the TypeScript path.** Package the Node entry point, join through
   the ladder arguments, execute one bio opening and finish matches. Compare
   startup reliability, step latency, memory and opening timings with Java.
   If integration dominates development, switch to incremental JVM work.
3. **Restore competitive depth.** Add production planning, regional awareness,
   defence and army coordination in response to observed losses. Run repeatable
   matches against Java Supabot and a varied pool of opponents.
4. **Introduce learning.** Collect decision records, compare the opening
   bandit with the scripted baseline, then trial one sequential policy at a time.

The Java build is verified locally. Live ladder compatibility, TypeScript
performance and any advantage from learned policies remain open questions.
