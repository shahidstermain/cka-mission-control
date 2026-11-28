# Sections and gating

Each curriculum chapter is a **section**. You finish a whole section, and prove you understood it, before the next one opens. Chapter 1 is open from the start.

![A chapter opens with a spaced review, then its labs in order with a micro-check after each, the chapter quiz at 80%, and the checkpoint at 66% without hints. cka testout jumps to the checkpoint.](images/section-gate-flow.svg)

## What clears a section

| Requirement | Pass mark | Retries |
|---|---|---|
| Spaced review (Chapters 2-11, before the first mission) | 2 of 3 questions from earlier chapters | unlimited, new questions each time |
| Every practice mission completed (`cka check` passes) | the mission's own pass mark | unlimited |
| Each mission's micro-check, right after it passes | both of 2 questions | unlimited |
| Chapter quiz (`cka quiz <chapter>`) | 80% (4 of 5 drawn from a pool of 8+) | unlimited, best score kept |
| Checkpoint exam (Chapters 1-9, the chapter's last mission) | 66%, inside par, in exam mode, with no hints, no Mentor and no revealed solution | unlimited (`cka reset`) |

Chapters 10 (Lightning Labs) and 11 (Mock Exams) have no checkpoint: their missions and micro-checks plus the chapter quiz clear them.

Inside an open section, missions open in order: mission 2 opens when mission 1 is completed and its micro-check passed, and so on. The checkpoint opens once every practice mission and the chapter quiz are done.

A checkpoint pass where you used a hint, the forced Mentor or `cka solution --reveal` still earns XP (with the usual hint penalty), but it does **not** clear the section. Reset and retake it unassisted.

Run `cka sections` (or open the dashboard's campaign map) to see each chapter's checklist and the next command to run. A blocked `cka start` names exactly what is missing, for example:

```text
Locked: Chapter 3 is locked. Finish Chapter 2: 2 missions left, quiz 80% needed (best 60%), checkpoint pending
```

The REST API returns the same message with HTTP 403.

## Test-out

Already confident in a chapter? `cka testout <chapter>` (or **Test out** on the dashboard) starts its checkpoint exam cold, without doing the practice missions.

- Pass it unassisted and the missions requirement is met. The section shows as *Cleared · tested out* once the chapter quiz is also passed.
- Skipped missions show as `SKIP` ("skipped via test-out"). They stay playable, but they are **not** completed: no XP, no domain mastery, until you actually do them.
- The chapter quiz is still required.

## Quizzes are graded

Chapter quizzes, spaced reviews and micro-checks are graded and stored in your progress database (attempts, best score, pass time). Every attempt is drawn from a random seed that picks the questions and shuffles the options, so retakes are not memory drills. A wrong answer names the primer section to re-read.

`cka quiz <chapter> --show-answers` is a study mode: it prints the whole pool with answers and records nothing.

Quiz results are shown next to readiness, never inside it: `cka readiness` keeps its formula (exam-weighted mission mastery plus best mock). Checkpoint exams are exam-mode missions, so they count toward their domain's mastery like any other mission.

## Existing progress

Upgrading never takes progress away:

- Missions you completed before gating existed have their micro-check credited automatically (marked `legacy`).
- A chapter in which you already completed a mission stays open.
- The mission that was active when you upgraded stays playable (`cka check`, `cka reset`), even if its chapter would now be locked.
- Completed missions are always replayable.
- Once a section is cleared it stays cleared, even if new missions are added to it later.
- New missions added to a chapter you have **not** cleared yet join its checklist (they open in order, and the checkpoint waits for them). Missions you already completed in that chapter stay completed.

The database change is additive: two new tables (`section_progress`, `mission_microchecks`) and one new column (`state.active_assisted`). Nothing existing is altered or dropped.

## Turning gating off

```bash
export CKA_GATING=off   # also accepts 0, false, no, disabled
```

Every mission, quiz and checkpoint can then be started in any order; quiz and checkpoint results are still recorded. `cka selftest` and the test-suite always run with gating off. Remove the variable to turn gating back on; anything you completed in the meantime still counts.
