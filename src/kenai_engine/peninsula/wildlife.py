"""Reviewed guide and regional history. No individual sightings or encounter scores."""

from datetime import date

CHECKED = date(2026, 12, 15)
REVIEW_BY = date(2027, 1, 14)
ADFG = "https://www.adfg.alaska.gov/index.cfm?adfg="
FJORDS = "https://www.nps.gov/kefj/learn/nature/"
REFUGE = "https://www.fws.gov/locations/kenai-national-wildlife-refuge/facilities/"
BAY = {"homer", "kachemak_bay", "halibut_cove", "seldovia"}
SEASONS = ("Spring", "Summer", "Fall", "Winter")


def seasonal_guide(day: date, suppressed: set[str]) -> list[dict]:
    if not CHECKED <= day < REVIEW_BY:
        return []
    cards = []

    def add(hubs, area, topic, seasons, title, description, publisher, source):
        if not suppressed.isdisjoint(hubs):
            return
        cards.append(
            dict(
                area=area,
                topic=topic,
                seasons=list(seasons),
                title=title,
                description=description,
                publisher=publisher,
                source=source,
                checked=CHECKED.isoformat(),
                review_by=REVIEW_BY.isoformat(),
            )
        )

    add(
        BAY,
        "Kachemak Bay",
        "Birds",
        ("Spring", "Fall"),
        "Migration across the bay",
        "Ducks, geese and shorebirds pass through the bay and its wetlands during migration.",
        "Alaska Fish & Game",
        ADFG + "kachemakbay.species",
    )
    add(
        BAY,
        "Homer",
        "Birds",
        ("Winter",),
        "Winter birds along the coast",
        "Look for the silhouettes of ducks on the water. Watch from established public viewpoints.",
        "Alaska Fish & Game",
        ADFG + "viewinglocations.mudbay",
    )
    add(
        {"seward", "lowell_point"},
        "Kenai Fjords",
        "Marine life",
        ("Summer",),
        "Humpbacks in summer",
        "Humpbacks migrate to these waters to feed. "
        "Ask operators how they avoid disturbing animals.",
        "National Park Service",
        FJORDS + "humpback-whale.htm",
    )
    add(
        {"cooper_landing"},
        "Upper Kenai",
        "Salmon",
        ("Summer",),
        "Sockeye moving upstream",
        "Late June is part of the sockeye migration at Russian River Falls. "
        "Use established viewing decks only when open.",
        "Alaska Fish & Game",
        ADFG + "viewinglocations.russianriverfalls",
    )
    add(
        {"soldotna"},
        "Soldotna",
        "Exhibits",
        SEASONS,
        "Inside the Kenai Refuge Visitor Center",
        "Explore exhibits about Peninsula wildlife and habitats. "
        "Check seasonal hours and closures before traveling.",
        "US Fish & Wildlife Service",
        REFUGE + "kenai-refuge-visitor-center",
    )
    return cards


# One provider per species. Spring, summer, fall, winter record totals from
# aggregate queries only. See website/README.md for filters and attribution.
HISTORY_CHECKED = date(2026, 12, 22)
HISTORY = (
    (
        "Kachemak Bay coast",
        BAY | {"anchor_point"},
        ("anchor_beach_wildlife", "gull_island_wildlife"),
        (
            ("Mallard", "GBIF", (2957, 656, 549, 317)),
            ("Western sandpiper", "GBIF", (1724, 258, 39, 0)),
        ),
    ),
    (
        "Lower Kenai and Kasilof",
        {"kenai", "soldotna", "kasilof"},
        ("kasilof_estuary_wildlife", "classic_birding"),
        (("Mallard", "GBIF", (1185, 574, 558, 245)),),
    ),
    (
        "Ninilchik coast",
        {"ninilchik"},
        ("deep_creek_sra_wildlife",),
        (("Western sandpiper", "GBIF", (34, 10, 1, 0)),),
    ),
    (
        "Seward and outer coast",
        {"seward", "lowell_point"},
        ("resurrection_bay_wildlife",),
        (
            ("Horned puffin", "iNaturalist", (0, 24, 0, 0)),
            ("Glaucous-winged gull", "iNaturalist", (0, 12, 0, 0)),
            ("Humpback whale", "OBIS", (107, 1067, 19, 4)),
        ),
    ),
)


def wildlife_history(day: date, suppressed: set[str], items: list[dict]) -> list[dict]:
    """Attach broad history only to current directory choices. Never rank outings."""
    if not HISTORY_CHECKED <= day < REVIEW_BY:
        return []
    visible = {i["id"] for i in items if i["category"] == "Wildlife" and i["level"] == "Verified"}
    groups = []
    for area, hubs, activities, records in HISTORY:
        choices = [key for key in activities if key in visible]
        if not choices or not suppressed.isdisjoint(hubs):
            continue
        species = []
        for name, provider, counts in records:
            seasons = [s for s, n in zip(SEASONS, counts, strict=True) if n >= 10]
            if seasons:
                species.append(dict(name=name, provider=provider, seasons=seasons))
        if species:
            groups.append(
                dict(
                    area=area, activities=choices, species=species, review_by=REVIEW_BY.isoformat()
                )
            )
    return groups
