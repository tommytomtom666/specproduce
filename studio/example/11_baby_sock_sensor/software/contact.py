"""Recognises abrupt, unstable or lost contact from temperature changes. Runs on pod and station.

It never looks at the absolute temperature: a cold foot in steady contact stays a foot.
"""
RISE = "rise"
UNSTABLE = "unstable"
FALL = "fall"

# A pod taken off cools with a time constant of several minutes, far too slowly for the abrupt limit.
FALL_WINDOWS = 10         # x window (10 min): a fall above the limit
CONVERGE_WINDOWS = 30     # x window (30 min): a smaller fall while inner and outer sensor converge
CONVERGE_FALL_C = 1.0
CONVERGED_C = 1.0         # difference inner/outer that counts as the same temperature
CONVERGED_SHARE = 0.5     # or this share of the largest difference in the 30 min


class StepWatch:
    """Fast: adds up all changes within the window, so one jump and a flickering contact both exceed the limit.

    Slow: compares with the highest values of the last minutes. These are kept per window (30 entries), because
    the pod has little memory.
    """

    def __init__(self, limit_c, window):
        self.limit_c = limit_c
        self.window = window
        self.clear()

    def clear(self):
        self.points = []
        self.slow = []         # [start, highest temperature, largest difference]

    def add(self, time, temperature, gap=None):
        """None, RISE (steady rise, as after fitting), UNSTABLE or FALL. gap: inner minus outer sensor."""
        points = self.points
        points.append((time, temperature))
        # The previous sample always counts, so a jump across a radio gap is seen as well.
        while len(points) > 2 and points[0][0] < time - self.window:
            points.pop(0)
        path = 0
        for i in range(1, len(points)):
            path += abs(points[i][1] - points[i - 1][1])
        removed = self._removed(time, temperature, gap)
        if round(path, 2) > self.limit_c:
            return RISE if points[-1][1] - points[0][1] >= 0.8 * path else UNSTABLE
        if removed:
            self.clear()       # otherwise the old temperature would disturb a new fitting
            return FALL
        return None

    def _removed(self, time, temperature, gap):
        slow = self.slow
        size = 0 if gap is None else abs(gap)
        if not slow or time - slow[-1][0] >= self.window:
            slow.append([time, temperature, size])
        else:
            slow[-1][1] = max(slow[-1][1], temperature)
            slow[-1][2] = max(slow[-1][2], size)
        while len(slow) > 2 and slow[0][0] < time - CONVERGE_WINDOWS * self.window:
            slow.pop(0)
        recent = max(s[1] for i, s in enumerate(slow)
                     if i >= len(slow) - 2 or s[0] >= time - FALL_WINDOWS * self.window)
        if round(recent - temperature, 2) > self.limit_c:
            return True
        if gap is None or round(max(s[1] for s in slow) - temperature, 2) <= CONVERGE_FALL_C:
            return False
        return size < CONVERGED_C or size <= CONVERGED_SHARE * max(s[2] for s in slow)
