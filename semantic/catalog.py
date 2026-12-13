"""Load and validate the metric catalog."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import pandas as pd
import yaml
from pydantic import BaseModel, ConfigDict, model_validator

from etl.config import rules

CATALOG_FILE = Path(__file__).parent / "metrics" / "metrics.yaml"
Unit = Literal["eur", "eur2", "count", "percent", "number"]


class Metric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    group: str
    status: Literal["supported", "proxy", "unsupported"]
    unit: Unit
    definition: str
    formula: str
    view: Literal["v_donations", "v_campaigns"] | None = None
    base: Literal["plain", "ranked_gifts"] = "plain"
    expression: str | None = None
    dax: str | None = None
    denominator: str | None = None
    filters: str = "none"
    exclusions: str = "none"
    currency: str
    time_grain: str
    null_handling: str
    zero_handling: str
    null_sql_as_zero: bool = False
    ignores_date_filter: bool = False
    limitations: str = ""
    reason: str | None = None
    alternatives: list[str] = []
    synonyms: list[str] = []

    @model_validator(mode="after")
    def check_consistency(self) -> Metric:
        if self.status == "unsupported":
            if self.expression or not self.reason:
                raise ValueError(f"{self.id}: unsupported metrics need a reason and no expression")
        elif not (self.view and self.expression and self.dax and self.limitations):
            raise ValueError(f"{self.id}: view, expression, dax and limitations are required")
        return self


def comparison_windows() -> dict[str, str]:
    """Longest pair of equal, year-apart windows inside the stable window."""
    window = rules()["stable_window"]
    start, end = pd.Timestamp(window["start"]), pd.Timestamp(window["end"])
    year = pd.DateOffset(years=1)
    return {
        "prior_start": str(start.date()),
        "prior_end": str((end - year).date()),
        "current_start": str((start + year).date()),
        "current_end": str(end.date()),
    }


@lru_cache
def load_catalog() -> dict[str, Metric]:
    source = yaml.safe_load(CATALOG_FILE.read_text("utf-8"))
    windows = comparison_windows()

    def fill(text: str) -> str:
        return re.sub(r"\{\{comparison\.(\w+)\}\}", lambda m: windows[m[1]], text)

    metrics: dict[str, Metric] = {}
    for entry in source["metrics"]:
        metric = Metric(**{**source["defaults"], **entry})
        if metric.expression:
            metric.expression = fill(metric.expression)
        if metric.id in metrics:
            raise ValueError(f"duplicate metric id {metric.id}")
        metrics[metric.id] = metric
    for metric in metrics.values():
        unknown = [a for a in metric.alternatives if a not in metrics]
        if unknown:
            raise ValueError(f"{metric.id}: unknown alternatives {unknown}")
    return metrics
