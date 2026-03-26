"""
timeline/schema.py
~~~~~~~~~~~~~~~~~~
Output schema for the Timeline Extractor Agent.

Extracts a chronological list of dated events from both parties' submissions
and the undisputed background. Runs as a non-fatal sub-step of the Registrar stage.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class TimelineEvent(BaseModel):
    """A single dated event extracted from the case record."""
    date: str = Field(description="Date as stated in the document (e.g. '15 March 2021', 'March 2021', '2019').")
    date_sort: Optional[str] = Field(
        default=None,
        description="ISO 8601 best-guess date for sorting (YYYY-MM-DD). Use '01' for unknown day/month. Null if year is also unknown.",
    )
    description: str = Field(description="Clear, neutral one-sentence description of what happened.")
    party: Literal["Petitioner", "Respondent", "Both", "Neutral"] = Field(
        description="Who performed or initiated this event. 'Neutral' for court orders, third-party acts, or background facts."
    )
    event_type: Literal["filing", "notice", "payment", "agreement", "breach", "court_action", "other"] = Field(
        description="Category of the event."
    )
    significance: Literal["high", "medium", "low"] = Field(
        description="high = central to the dispute; medium = relevant context; low = background only."
    )


class CaseTimeline(BaseModel):
    """
    Output of the Timeline Extractor Agent.

    Produced by:  Timeline Extractor (runs non-fatally within Registrar stage)
    Consumed by:  Frontend Timeline tab

    Events are sorted chronologically by date_sort.
    """
    events: list[TimelineEvent] = Field(
        description="All dated events extracted from both submissions and undisputed background, sorted chronologically."
    )
