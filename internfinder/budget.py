from dataclasses import dataclass


@dataclass
class CreditGuard:
    """Hard cap on TinyFish agent spend. See report §6."""

    max_usd: float = 0.50
    cost_per_step_usd: float = 0.016
    steps_per_run: int = 8
    margin: int = 2

    def __post_init__(self):
        self.spent_steps: int = 0
        self.reserved_steps: int = 0
        self.runs_started: int = 0
        self.runs_skipped: int = 0

    @property
    def max_steps(self) -> int:
        return int(self.max_usd / self.cost_per_step_usd)

    @property
    def reservation(self) -> int:
        return self.steps_per_run + self.margin

    def can_start(self) -> bool:
        return self.spent_steps + self.reserved_steps + self.reservation <= self.max_steps

    def reserve(self) -> bool:
        if not self.can_start():
            self.runs_skipped += 1
            return False
        self.reserved_steps += self.reservation
        self.runs_started += 1
        return True

    def settle(self, actual_steps: int | None) -> None:
        """Actual steps billed; None = conservative (charge full reservation)."""
        self.reserved_steps -= self.reservation
        if actual_steps is None:
            self.spent_steps += self.reservation
        else:
            self.spent_steps += min(max(0, actual_steps), self.reservation)

    def release(self) -> None:
        """Run never started — nothing charged."""
        self.reserved_steps -= self.reservation

    @property
    def estimated_spend_usd(self) -> float:
        return round(self.spent_steps * self.cost_per_step_usd, 4)

    @property
    def remaining_usd(self) -> float:
        return round(max(0.0, self.max_usd - self.estimated_spend_usd), 4)

    def snapshot(self) -> dict:
        return {
            "spent_steps": self.spent_steps,
            "reserved_steps": self.reserved_steps,
            "runs_started": self.runs_started,
            "runs_skipped": self.runs_skipped,
            "estimated_spend_usd": self.estimated_spend_usd,
            "max_usd": self.max_usd,
        }