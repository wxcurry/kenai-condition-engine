"""Recheck only aggregate wildlife facets. Never fetch encounters or update approvals."""

from collections import Counter

import httpx

from kenai_engine.peninsula.wildlife import HISTORY

BOXES = {
    "Kachemak Bay coast": (-151.95, 59.57, -150.9, 59.85),
    "Lower Kenai and Kasilof": (-151.6, 60.25, -150.6, 60.75),
    "Ninilchik coast": (-151.95, 59.85, -151.3, 60.25),
    "Seward and outer coast": (-149.85, 59.57, -149.30, 60.25),
}
EBIRD = "4fa7b334-ce0d-4e88-aaae-2e0c138d049e"
HAPPYWHALE = "fcbb56da-7237-43a3-831e-d45571496c68"
GBIF = {"Mallard": 9761484, "Western sandpiper": 2481742}
INAT = {"Horned puffin": 4508, "Glaucous-winged gull": 4399}


def totals(pairs):
    months = Counter()
    for key, count in pairs:
        month = int(key)
        if month in months or not 1 <= month <= 12 or type(count) is not int or count < 0:
            raise ValueError("Invalid or duplicate monthly facet")
        months[month] = count
    seasons = ((3, 4, 5), (6, 7, 8), (9, 10, 11), (12, 1, 2))
    return tuple(sum(months[m] for m in season) for season in seasons)


def check(client, area, name, provider):
    west, south, east, north = BOXES[area]

    def query(url, **params):
        response = client.get(url, params=params)
        response.raise_for_status()
        return response.json()

    if provider == "GBIF":
        data = query(
            "https://api.gbif.org/v1/occurrence/search",
            decimalLatitude=f"{south},{north}",
            decimalLongitude=f"{west},{east}",
            speciesKey=GBIF[name],
            year="2015,2024",
            occurrenceStatus="PRESENT",
            basisOfRecord="HUMAN_OBSERVATION",
            license="CC_BY_4_0",
            hasGeospatialIssue="false",
            limit=0,
            facetLimit=100,
            facet=["month", "datasetKey", "license"],
            datasetKey=EBIRD,
        )
        facets = {row["field"]: row["counts"] for row in data["facets"]}
        for field, key in (("LICENSE", "CC_BY_4_0"), ("DATASET_KEY", EBIRD)):
            if facets[field] != [{"name": key, "count": data["count"]}]:
                raise ValueError("Review GBIF dataset and license")
        return totals((r["name"], r["count"]) for r in facets["MONTH"])
    if provider == "iNaturalist":
        data = query(
            "https://api.inaturalist.org/v1/observations/histogram",
            nelat=north,
            nelng=east,
            swlat=south,
            swlng=west,
            quality_grade="research",
            taxon_id=INAT[name],
            interval="month_of_year",
            d1="2015-01-01",
            d2="2024-12-31",
            license="cc0",
            geo="true",
            geoprivacy="open",
            taxon_geoprivacy="open",
        )
        return totals(data["results"]["month_of_year"].items())
    if provider != "OBIS" or name != "Humpback whale":
        raise ValueError("Unknown species or source")
    data = query(
        "https://api.obis.org/v3/facet",
        geometry=f"POLYGON(({west} {south},{east} {south},{east} {north},"
        f"{west} {north},{west} {south}))",
        startdate="2015-01-01",
        enddate="2024-12-31",
        facets="month,dataset_id,license",
        scientificname="Megaptera novaeangliae",
        datasetid=HAPPYWHALE,
        composite="true",
    )
    return totals(
        (r["key"]["month"], r["records"])
        for r in data["results"]
        if r["key"]["dataset_id"] == HAPPYWHALE
        and r["key"]["license"].rstrip("/") == "https://creativecommons.org/publicdomain/zero/1.0"
    )


if __name__ == "__main__":
    changed = False
    with httpx.Client(timeout=30) as client:
        for area, _, _, rows in HISTORY:
            for name, provider, expected in rows:
                observed = check(client, area, name, provider)
                print(area, name, provider, observed)
                changed |= observed != expected
    if changed:
        raise SystemExit("Source totals changed. Review before updating Scout.")
