"""Facts that data/ states once and several readers need in another place.

A release event holds the date of its set editions, `completenessEvidence` says that the owner closed a
printing's finish list, and a unit's `finishStatus` says which finishes exist. Nothing here is stored.
"""
DATE_FIELDS = ("releaseDate", "releaseDatePrecision", "releaseApproximate")
UNDATED = {"releaseDate": None, "releaseDatePrecision": None, "releaseApproximate": False}
AVAILABLE = ("confirmed", "owner-attested")


def dated_editions(sets: dict) -> list[dict]:
    """The set editions with the date of their release event; an edition without an event has no date."""
    events = {row["releaseEventId"]: row for row in sets["releaseEvents"]}
    dates = [events.get(row["releaseEventId"], UNDATED) for row in sets["setEditions"]]
    return [{**row, **{field: event[field] for field in DATE_FIELDS}}
            for row, event in zip(sets["setEditions"], dates)]


def completeness(printing: dict) -> str:
    return "owner-adjudicated" if "completenessEvidence" in printing else "positive-evidence-only"


def available_finishes(unit: dict) -> list[str]:
    return sorted(finish for finish, status in unit["finishStatus"].items() if status in AVAILABLE)
