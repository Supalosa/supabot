# Supabot code review

19 December 2026 · Java implementation in `supabot-core` and `supabot-bio`,
including the working tree's local decision logging.

## Assessment

Supabot makes it easy to describe an opening and surprisingly hard to explain
why the bot sent a particular group of Marines across the map. A build author
can express a three-Barracks push in one class. To explain the push, a
maintainer has to reconstruct production targets, unit assignments, attack
permission and reinforcement timing across several systems.

**Keep the task scheduler, build order language and regional map model.
Start by giving production planning and strategic decisions explicit owners.**
These two changes would make the biggest difference to the cost of adding
a new army composition or a response to an enemy opening.

## How the bot fits together

[SupaBot](../supabot-bio/src/main/java/com/supalosa/bot/SupaBot.java) assembles the managers and sets the order of
work. At game start it analyses terrain, initialises placement and schedules
tasks at supply thresholds. Each step updates map awareness, enemy awareness,
placement and game data, then runs tasks and the fight manager. It dispatches
newly eligible opening tasks afterwards.

Three design choices are particularly valuable.

- **Long-running activities have a natural home.** A scout, a construction
  job and a defence mission can each track progress across many steps.
  [TaskManagerImpl](../supabot-core/src/main/java/com/supalosa/bot/task/TaskManagerImpl.java) coordinates reservations,
  priority, transfers and limits on similar tasks.
- **Openings read like build orders.** The [three-Barracks opening](../supabot-bio/src/main/java/com/supalosa/bot/builds/terran/ThreeRaxStimCombatConcussivePush.java)
  places supply triggers, wall locations and reactions to early aggression
  next to the actions they govern. Preserve that authoring experience.
- **Expensive calculations can serve many decisions.** [Terrain analysis](../supabot-core/src/main/java/com/supalosa/bot/analysis/Analysis.java)
  establishes regions and ramps. [Map awareness](../supabot-core/src/main/java/com/supalosa/bot/awareness/MapAwarenessImpl.java)
  overlays changing threat and control. [Army handlers](../supabot-core/src/main/java/com/supalosa/bot/task/army/DefaultArmyTaskBehaviourStateHandler.java)
  compute shared context once per army update before processing individual units.

## 1. Production requests need one meaning

**Highest priority.** Follow a Marine request from an army to a Barracks.

| Component | What the amount represents |
| --- | --- |
| [TerranBioCompositionChooser](../supabot-bio/src/main/java/com/supalosa/bot/TerranBioCompositionChooser.java) | A target composition adjusted for the estimated enemy army. |
| [DefenceTask](../supabot-core/src/main/java/com/supalosa/bot/task/mission/DefenceTask.java) | A shortfall after counting units staged in the mission and its responding armies. |
| [DefaultTaskWithUnits](../supabot-core/src/main/java/com/supalosa/bot/task/DefaultTaskWithUnits.java) | A local threshold used by `wantsUnit` to accept a unit. |
| [TerranFightManagerImpl](../supabot-bio/src/main/java/com/supalosa/bot/TerranFightManagerImpl.java) | A sum grouped by unit type across armies, missions and the composition chooser. |
| [TerranBioBuild](../supabot-bio/src/main/java/com/supalosa/bot/builds/terran/TerranBioBuild.java) | A global target compared with the bot's observed inventory. |

For example, a mission requiring four Marines with two on site reports two.
An army targeting two Marines also reports two. The planner needs to know
which units each requester has already counted. Aggregation by unit type
discards that context. It also makes two bunkers requested at different
locations difficult to represent.

The recent `UnitRequester` delegation makes composition policy replaceable.
The remaining design question is who owns each request. The reserve army
delegates to the composition chooser, and the fight manager also reads that
chooser directly. Register each independent objective once and let unit
allocation and production consume the same plan.

**Recommended contract**

1. Each objective declares its owner, desired total, priority and any location
   constraint. A defence mission can ask for four Marines at the natural.
2. One planner accounts for assigned units, available reserves and queued
   production. If two Marines are on site, one is available and one is already
   queued for this mission, the planner can satisfy the objective without
   issuing another train command.
3. Terran production recipes supply the ability, producer, add-on and alternate
   forms currently repeated in [UnitTypeRequest](../supabot-core/src/main/java/com/supalosa/bot/production/UnitTypeRequest.java)
   builders. The planner can then prioritise supply, workers, army, upgrades
   and expansion against a common budget.

## 2. Resolve strategic intent before moving armies

Consider a scheduled push while defending a two-base gateway rush.

- [SimpleBuildOrderTask](../supabot-core/src/main/java/com/supalosa/bot/task/SimpleBuildOrderTask.java) sets attack
  permission and can explicitly request reinforcements.
- [TerranStrategyTask](../supabot-bio/src/main/java/com/supalosa/bot/task/terran/TerranStrategyTask.java) tries to hold
  the natural until six minutes. The follow-up bio build enables attacks on
  each step.
- The fight manager checks permission when deciding whether to reinforce
  automatically. It also processes pending reinforcements and clears permission
  when it sends them.

These operations express three different things through two mutable flags.
An opening requests a push, a defensive reaction imposes a temporary constraint,
and a reinforcement order moves units. A new reaction must understand the
other writers and their update schedules.

Give the strategy task responsibility for reconciling requests and constraints.
Have it publish the current objective, its reason, and when to reconsider it.
For the gateway rush, make the choice to defer or abandon the push explicit.
The fight manager can then select targets and allocate armies. An army should
retain tactical discretion to disengage from a losing fight.

The fight manager also tracks damage to schedule repairs and scans enemy units
for cloaking and burrowing. Move those responsibilities to a repair task and
enemy awareness respectively. That leaves a smaller set of reasons to change
army coordination when adding a new response.

## 3. Keep unit ownership and task lifecycle explicit

The scheduler already owns the mapping from unit tags to tasks. It also
maintains a reverse index. Each task with units caches its composition,
refreshes it on step and receives callbacks during transfers. Adding a new
transfer path means knowing which views to update and when.

Route reservation, release and reassignment through one scheduler operation.
Document when a task sees a transfer and expose a read-only assignment view.
Keep composition derived from that view, including the existing treatment of
passengers. A defence mission should be able to transfer its staged units to an
army without maintaining either side's bookkeeping.

The [Task interface](../supabot-core/src/main/java/com/supalosa/bot/task/Task.java) also requires knowledge of messages,
debugging, visitors, reservations and lifecycle callbacks. Some callback
defaults throw, while [BaseTask](../supabot-core/src/main/java/com/supalosa/bot/task/BaseTask.java) implements listeners.
Keep identity, stepping and completion in the common contract. Express
optional capabilities as narrower interfaces where callers need them.

Preserve the distinction between scheduler acceptance and in-game progress.
[BuildStructureTask](../supabot-core/src/main/java/com/supalosa/bot/task/BuildStructureTask.java) signals a start when a
structure appears and can signal it again after a retry. The scheduler can own
admission and removal while construction owns those domain events.

## 4. Keep build orders readable as the command set grows

[SimpleBuildOrderStage](../supabot-core/src/main/java/com/supalosa/bot/builds/SimpleBuildOrderStage.java) and
[BuildOrderOutput](../supabot-core/src/main/java/com/supalosa/bot/builds/BuildOrderOutput.java) both represent operations
with groups of optional fields. Adding a command touches stage construction,
validation, conversion, execution and debug formatting. The runner also
handles gas workers, rebalancing, ramp control and Terran add-on selection.

Keep the fluent builder. Internally, use a Java 17 sealed `BuildCommand`
interface with records for operations such as `TrainUnit`, `Construct`,
`SetGasWorkers`, `Attack` and `DispatchTask`. Give each command its required
parameters and keep triggers, repetition and identity on the stage. An
attack command would then carry no producer or placement fields.

Extract Terran economy and ramp management from the runner. Both the runner
and the follow-up build currently call `BuildUtils.defaultTerranRamp`. One
owner should continue managing the wall across the opening handoff.

## 5. Localise army state and micro behaviour

[DefaultArmyTask](../supabot-core/src/main/java/com/supalosa/bot/task/army/DefaultArmyTask.java) carries four generic
context types through the inheritance hierarchy. It selects handlers once
for state entry and again for step execution. The [bio implementation](../supabot-bio/src/main/java/com/supalosa/bot/task/army/TerranBioArmyTaskBehaviour.java)
accepts raw handler types and reuses the attack handler for regrouping and
idle. Adding a state requires changing several declarations even when the
state's data is private to one behaviour.

Let each handler own its typed context and expose a common step operation.
Use one mapping from `AggressionState` to handler for both entry and execution.
Retain the existing prepare, per-unit control and transition sequence. A
shared stim budget is a good example of data that belongs inside a handler.

For unit micro, extract the type-based dispatch chain into a lookup by unit
type with optional role overrides. A drop Medivac and a support Medivac could
then share movement helpers while choosing different targets. Keep a default
controller for units without specialised behaviour.

## 6. Make dependencies and diagnostics easier to follow

- **Decision inputs.** [AgentWithData](../supabot-core/src/main/java/com/supalosa/bot/AgentWithData.java) combines the
  SC2 client with all services in [AgentData](../supabot-core/src/main/java/com/supalosa/bot/AgentData.java). Start
  narrowing dependencies at the composition chooser. Its current calculation
  needs main army size, enemy composition and creep coverage. A small input
  record would make those dependencies visible and allow a recorded decision
  to be reproduced in isolation.
- **Module boundaries.** Core contains the Terran defence matrix, SCV and
  add-on logic, and wall placement. Keep the shared occupancy grids and
  footprint checks in [StructurePlacementCalculator](../supabot-core/src/main/java/com/supalosa/bot/placement/StructurePlacementCalculator.java).
  Extract the depot and Barracks wall layout into a Terran policy. Apply the
  same separation to defensive compositions. Start with packages and use a
  second playstyle to identify which Terran code merits a shared module.
- **Diagnostics.** [AIDebug](../supabot-core/src/main/java/com/supalosa/bot/debug/AIDebug.java) makes it possible to
  align strategic observations, targets and army states with replay game
  loops. It stores the latest value for each string key. A sampled value can
  therefore predate the snapshot containing it. Record evaluation time at the
  decision source and keep the snapshot time separate. Give the bot a
  per-game recorder so gameplay classes can publish typed decisions without
  constructing JSON maps or managing a global writer.
- **Timing and tuning.** Centralise game-loop conversions and interval checks.
  Keep strategic thresholds such as target army sizes and expansion reserves
  in typed policy settings. A balance adjustment should be easy to distinguish
  from a change to scheduling or SC2 mechanics.
- **Source layout.** The root `src/` tree contains 126 Java files with
  corresponding paths in the active modules. Gradle ignores that tree. Compare
  contents for unique changes before retiring it in a dedicated cleanup.

## Suggested order of work

| Order | Change | A practical sign of improvement |
| --- | --- | --- |
| 1 | Clarify demand and centralise production accounting. | A new defence composition can specify desired units and placement without duplicating production recipes or counting global inventory. |
| 2 | Resolve strategic objectives in one place. | A replay explains which request won, why the army stayed home and when that decision expires. |
| 3 | Consolidate assignment updates and lifecycle events. | A new mission can acquire, transfer and release units through the scheduler alone. |
| 4 | Simplify build commands and army handlers. | A new command or behaviour state changes its own implementation and registration, with minimal edits to existing strategies. |
| 5 | Extract shared policies as new playstyles need them. | A second Terran composition can reuse scouting, placement and scheduling while supplying its own production and combat decisions. |
