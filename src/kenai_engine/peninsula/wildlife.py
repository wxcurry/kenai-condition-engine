"""Broad editorial seasons only. No sighting feed, encounter score or route inference."""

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
