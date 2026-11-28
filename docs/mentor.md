# The Mentor

A hint system that reads **your** cluster instead of reciting the same text to everyone.

```bash
cka mentor            # CLI
# or the "Ask the Mentor" card in the dashboard
```

## What it does

1. **Runs the real verifier** against your live cluster. This does *not* record an attempt, cost XP, or touch the failed-check counter.
2. **Finds the first failing objective** and shows the API server's own message for it ("Your cluster says").
3. **Asks a Socratic question** matched to the failing check type ("Ask yourself"). Example for `rbac_can_i`: *ask the API server directly with `kubectl auth can-i … --as=<user>`; which rule or binding is missing?* Mission authors can override the question per objective with `coach:`.
4. **Measures how stuck you are** (the Stuck-o-meter) and escalates only when warranted.
5. **Shows a debug ladder**: observe, hypothesize, change *one* thing and re-observe.

## Stuck detection

![Four stuck levels: Cruising, Slowing down, Stuck and Really stuck, with the time-versus-par and failed-check thresholds for each](images/mentor-levels.svg)

Two signals, whichever is worse wins:

| Level | Label | Time vs par | Failed `cka check` runs |
|:--:|---|:--:|:--:|
| 0 | Cruising | < 75% | < 2 |
| 1 | Slowing down | ≥ 75% | ≥ 2 |
| 2 | Stuck | ≥ 125% | ≥ 4 |
| 3 | Really stuck | ≥ 200% | ≥ 6 |

Elapsed time excludes paused time. The failed-check counter resets whenever you start or reset a mission.

## Escalation

| Level | What the Mentor adds |
|---|---|
| 0-1 | Focus objective, what the cluster says, a guiding question, the debug ladder |
| 2+ | The **free Tier-1 nudge** is surfaced for you |
| 3 | Reminds you that Tier 2 (-10% XP) is a fair trade for more lost time |

The Mentor **never shows Tier 2 or Tier 3 content**. Those remain explicit, costed choices (`cka hint 2`).

![What hints cost in XP and readiness credit, for a 200 XP example mission](images/hint-costs.svg)

## Exam Mode

In Exam Mode (lightning labs, mock exams) the Mentor returns only a locked pacing report: no focus, no questions, no hints, like the real exam. `cka mentor --force` (or confirming in the dashboard) runs it anyway and forfeits the unassisted run.

## For mission authors

- Add `coach: "..."` to an objective when the generic question for its check type isn't the best nudge.
- Keep `hints[0]` (Tier 1) genuinely free of spoilers: the Mentor will show it to stuck learners automatically.
- A test (`tests/test_mentor.py`) fails if a new check type is registered without a default coach question.

## API

`POST /api/missions/{id}/mentor?force=<bool>` returns a `MentorReport`:

```json
{
  "mission_id": "…", "stuck_level": 2, "stuck_label": "Stuck",
  "reasons": ["118% of par time used", "4 failed checks"],
  "passed": false,
  "focus": {"objective_id": "…", "description": "…", "cluster_says": "…", "ask_yourself": "…"},
  "remaining": 2, "total": 4,
  "ladder": ["Observe: …", "Hypothesize: …", "Change ONE thing…"],
  "free_hint": "…", "next_hint_tier": 2, "next_hint_cost": "-10% XP",
  "locked": false, "notes": ["…"]
}
```
