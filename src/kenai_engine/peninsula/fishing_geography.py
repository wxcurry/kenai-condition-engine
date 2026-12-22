"""Prepare the generalized fishing map from reviewed WGS84 GeoJSON exports.

Geometry preparation uses Shapely in the offline map workspace only. No network
or prediction inputs. A spatial overlap is a reference, never a rule decision.
"""

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# AWC water identifiers, not display names, distinguish tributaries and namesakes.
KENAI = "244-30-10010"
KASILOF = "244-30-10050"
# (water name, counter location IDs, reviewed stream station IDs)
REFERENCES = {
    KENAI: ("Kenai River", ("40", "72", "12"), ("15266300", "15258000")),
    KASILOF: ("Kasilof River", ("41",), ("15242000",)),
    KENAI + "-2158": ("Russian River", ("13",), ("15264000",)),
    KENAI + "-2050": ("Funny River", (), ("15266210",)),
    KASILOF + "-2024": ("Crooked Creek", ("15",), ("15242100",)),
    "244-10-10010": ("Anchor River", ("9",), ("15240000",)),
    "244-20-10090": ("Ninilchik River", ("10", "75"), ("15241600",)),
    "244-20-10100": ("Deep Creek", ("11",), ("15241500",)),
}
SALMON = {"K": "Chinook", "CO": "Coho", "S": "Sockeye", "CH": "Chum", "P": "Pink"}
STAGES = {"p": "present", "r": "rearing", "s": "spawning", "m": "migration"}


def salmon(raw: str) -> dict[str, str]:
    result = {}
    for tag in raw.split(","):
        match = re.fullmatch(r"([A-Z]+)([a-z]*)", tag.strip())
        if match and match[1] in SALMON:
            result[SALMON[match[1]]] = ", ".join(STAGES[c] for c in match[2])
    return result


def project(lon, lat):
    return [round((lon + 152) * 300, 3), round((61 - lat) * 600, 3)]


def counter(feature):
    p = feature["properties"]
    lon, lat = feature["geometry"]["coordinates"]
    record = {"species": p["SPECIES"], "method": p["TYPE"]}
    # Several records have plausible map geometry but unrelated coordinate attributes.
    if abs(lon - p["LONGITUDE"]) < 0.001 and abs(lat - p["LATITUDE"]) < 0.001:
        record["point"] = project(lon, lat)
    return record


def build(folder: Path) -> str:
    import shapely as geo

    def records(name):
        data = json.loads((folder / name).read_text())
        if (
            data.get("exceededTransferLimit")
            or data.get("links")
            and any(link.get("rel") == "next" for link in data["links"])
        ):
            raise ValueError(f"Incomplete export: {name}")
        return data["features"]

    def paths(shape, tolerance=0.00012):
        shape = shape.simplify(tolerance)
        if shape.geom_type.startswith("Multi"):
            return [line for part in shape.geoms for line in paths(part, 0)]
        if shape.geom_type == "Polygon":
            return [paths(ring, 0)[0] for ring in [shape.exterior, *shape.interiors]]
        return [[project(x, y) for x, y in shape.coords]]

    counters = {
        parse_qs(urlsplit(f["properties"]["WEBSITE"]).query)["COUNTLOCATIONID"][0]: f
        for f in records("counts")
    }
    stations = {f["properties"]["monitoring_location_number"]: f for f in records("usgs")}
    areas = {}
    polygons = {}
    for f in records("rules"):
        p = f["properties"]
        key = str(p["OBJECTID"])
        polygon = geo.geometry.shape(f["geometry"])
        polygons[key] = polygon
        geo.prepare(polygon)
        areas[key] = {"name": p["REG_UNIT"], "area": p["REG_AREA"], "lines": paths(polygon, 0.0007)}

    contours = records("depth")
    waters = []
    for layer in ("habitat", "lakes", "survey"):
        for f in records(layer):
            p = f["properties"]
            shape = geo.geometry.shape(f["geometry"])
            code = p.get("AWC_CODE") or "survey-" + str(p["OBJECTID"])
            name = p.get("NAME") or p.get("Name")
            row = {
                "code": code,
                "name": name,
                "category": "Stream" if layer == "habitat" else "Lake",
                "salmon": salmon(p.get("SPECIES") or p.get("Species") or ""),
                "lines": paths(shape),
                "units": [key for key, polygon in polygons.items() if polygon.intersects(shape)],
            }
            if layer == "survey":
                row["area"] = p["Surface__Area"]
                row["contours"] = [
                    line
                    for contour in contours
                    if contour["properties"]["Lake"] == name
                    for line in paths(geo.geometry.shape(contour["geometry"]), 0.000025)
                ]
            if code in REFERENCES:
                expected, ids, gauges = REFERENCES[code]
                if expected != name or any(counters[i]["properties"]["SITE"] != name for i in ids):
                    raise ValueError(f"Review water association: {code}")
                row["counters"] = [{"id": i, **counter(counters[i])} for i in ids]
                row["gauges"] = []
                for i in gauges:
                    station = stations[i]
                    meta = station["properties"]
                    if meta["site_type_code"] != "ST" or not meta[
                        "monitoring_location_name"
                    ].startswith(
                        name.upper().replace(" RIVER", " R").replace(" CREEK", " C") + " "
                    ):
                        raise ValueError(f"Review stream station: {i}")
                    row["gauges"].append(
                        {
                            "id": i,
                            "name": meta["monitoring_location_name"],
                            "point": project(*station["geometry"]["coordinates"]),
                        }
                    )
            waters.append(row)
    codes = {r["code"] for r in waters}
    if len(codes) != len(waters) or not REFERENCES.keys() <= codes:
        raise ValueError("Missing or duplicate water identifiers")

    def dump(item):
        return json.dumps(item, ensure_ascii=False, separators=(",", ":"))

    return (
        "// ADF&G AWC 2026, sport fish areas, fish counters, lake surveys and USGS sites.\n"
        "// Generalized display geometry. See website/README.md.\n"
        "export const areas = "
        + dump(areas)
        + "\nexport const waters = [\n"
        + "".join("  " + dump(r) + ",\n" for r in sorted(waters, key=lambda r: r["code"]))
        + "]\n"
    )
