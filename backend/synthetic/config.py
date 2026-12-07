from calendar import monthrange
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PROFILES = {
    "small": (18, 12, 96, 420, 5, 5_000_000),
    "demo": (1500, 800, 10000, 185000, 10, 2_000_000_000),
    "evaluation": (1500, 800, 10000, 185000, 10, 2_000_000_000),
}


def add_months(value: date, months: int) -> date:
    year, month = divmod(value.year * 12 + value.month - 1 + months, 12)
    return date(year, month + 1, min(value.day, monthrange(year, month + 1)[1]))


class Config(BaseModel):
    model_config = ConfigDict(frozen=True)
    profile: Literal["small", "demo", "evaluation"] = "demo"
    seed: int = Field(default=482391, ge=0, le=2**63 - 1)
    start: date = date(2023, 1, 1)
    months: int = Field(default=24, ge=2, le=60)
    expense_cases: int | None = Field(default=None, ge=1, le=20)
    procurement_cases: int | None = Field(default=None, ge=1, le=20)
    margin_cases: int | None = Field(default=None, ge=1, le=20)

    @field_validator("start")
    @classmethod
    def require_month_start(cls, value: date) -> date:
        if value.day != 1 or not 1900 <= value.year <= 9900:
            raise ValueError("Start must be the first day of a month between 1900 and 9900")
        return value

    def operational_config(self) -> dict:
        return self.model_dump(mode="json", exclude={"expense_cases", "procurement_cases", "margin_cases"})

    @property
    def end(self) -> date:
        return add_months(self.start, self.months)

    @property
    def case_counts(self) -> dict[str, int]:
        default = PROFILES[self.profile][4]
        return {
            "expense": self.expense_cases or default,
            "procurement": self.procurement_cases or default,
            "margin": self.margin_cases or default,
        }
