"""Simulation clock. 1 sim minute = 1 real second at 1x speed (the runner
decides how long to sleep; the clock just counts sim minutes). All durations
in the simulation are expressed in sim minutes."""

# time constants: how long test results take (sim minutes)
TEST_DURATIONS_MIN = {
    "ECG": 10,
    "X-RAY": 30,
    "CT": 45,
    "CBC": 60,
    "BLOOD CULTURE": 120,
}
DEFAULT_TEST_DURATION_MIN = 30


def test_duration(test_type: str) -> int:
    return TEST_DURATIONS_MIN.get(test_type.strip().upper(), DEFAULT_TEST_DURATION_MIN)


class SimClock:
    def __init__(self, start_hour: int = 8):
        self.start_hour = start_hour
        self.minutes = 0.0

    def advance(self, sim_minutes: float) -> None:
        if sim_minutes < 0:
            raise ValueError("clock only moves forward")
        self.minutes += sim_minutes

    @property
    def hour(self) -> int:
        return int(self.start_hour + self.minutes // 60) % 24

    @property
    def shift(self) -> str:
        if 7 <= self.hour < 15:
            return "day"
        if 15 <= self.hour < 23:
            return "evening"
        return "night"
