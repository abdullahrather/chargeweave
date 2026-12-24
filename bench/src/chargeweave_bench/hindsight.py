"""What could have been done at best, once everything is known.

It shares no code with the planner.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

import highspy


@dataclass(frozen=True)
class Night:
    """A van at its charging point."""

    begins: datetime
    leaves: datetime
    kwh: float


def least_missing(nights: Sequence[Night], step: timedelta, most: float, grid: float) -> float:
    """The kWh that vans have to lack together, if each takes at most so many kW, and all together
    what the site gets from the grid.

    It is less than what was really possible: here vans charge as fast until they are full, and as
    slowly as they like.
    """
    if not nights:
        return 0
    solver = highspy.Highs()  # type: ignore[no-untyped-call]
    solver.setOptionValue("output_flag", False)
    hours = step.total_seconds() / 3600
    at: defaultdict[datetime, list[int]] = defaultdict(list)
    count = 0
    for night in nights:
        columns = []
        now = night.begins
        while now < night.leaves:
            solver.addCol(0, 0, most * hours, 0, [], [])
            at[now].append(count)
            columns.append(count)
            count += 1
            now += step
        solver.addCol(1, 0, highspy.kHighsInf, 0, [], [])
        columns.append(count)
        count += 1
        solver.addRow(night.kwh, highspy.kHighsInf, len(columns), columns, [1.0] * len(columns))
    for together in at.values():
        ones = [1.0] * len(together)
        solver.addRow(-highspy.kHighsInf, grid * hours, len(together), together, ones)
    solver.run()
    if solver.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        raise ArithmeticError("the least that has to be missing wasn't found")
    return float(solver.getInfo().objective_function_value)
