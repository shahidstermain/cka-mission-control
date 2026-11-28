"""Two-question micro-checks keyed by mission id (original content).

After a mission completes, its micro-check must be passed (both answers correct, unlimited retries)
before the next mission in the chapter opens. Checkpoint exams have no micro-check.
`see` names the heading in the mission's chapter primer to re-read after a wrong answer.
"""

from __future__ import annotations

from .models import QuizQuestion

MICROCHECKS: dict[str, list[QuizQuestion]] = {}
