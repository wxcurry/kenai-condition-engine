"""P23 operator-side source review. No automatic transfer from a port to a route."""

import argparse
import json
import re
from datetime import UTC, date, datetime, time, timedelta

import httpx

from kenai_engine.config import Settings
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.sources.noaa_tides import NOAA_TIDES_API_URL, parse_tide_predictions
from kenai_engine.utils.http import build_http_client

BULLETIN = "https://tgftp.nws.noaa.gov/data/raw/fz/fzak51.pafc.cwf.aer.txt"
ALERTS = "https://api.weather.gov/alerts/active"
PORTS = {
    "Seward": ("PKZ714", "Resurrection Bay", "9455090"),
    "Homer": ("PKZ741", "Kachemak Bay", "9455558"),
    "Kenai": ("PKZ740", "Cook Inlet North of Kalgin Island", "9455742"),
}


def bulletin(text, zone, name, now):
    """Keep NWS prose intact. The zone expiration has a UTC day but no month."""
    sections = re.findall(
        rf"^{zone}-(\d{{6}})-\s*\n{re.escape(name)}-\s*\n(.*?)^\$\$",
        text.replace("\r", ""),
        re.M | re.S,
    )
    if len(sections) != 1:
        raise ValueError("Missing or ambiguous zone")
    expiry, content = sections[0]
    stamp, _, body = content.strip().partition("\n")
    local = datetime.strptime(
        stamp.replace(" AKST ", " ").replace(" AKDT ", " "), "%I%M %p %a %b %d %Y"
    ).replace(tzinfo=ALASKA)
    if local.tzname() not in stamp or not body.strip() or re.search(r"^PKZ[0-9]", body, re.M):
        raise ValueError("Unknown issuance")
    issued = local.astimezone(UTC)
    deadline = issued.replace(hour=int(expiry[2:4]), minute=int(expiry[4:]))
    if deadline.day != int(expiry[:2]):
        deadline += timedelta(days=1)
    if deadline.day != int(expiry[:2]) or not issued <= now < deadline <= issued + timedelta(
        days=1
    ):
        raise ValueError("Expired or inconsistent bulletin")
    return dict(issued=issued, expires=deadline, text=body.strip())


def tide_day(payload, station, day):
    raw = json.loads(payload)
    events = parse_tide_predictions(payload, station_id=station)
    if (
        not events
        or len(events) != len(raw["predictions"])
        or any(e.station_id != station for e in events)
    ):
        raise ValueError("Incomplete station response")
    times = [e.predicted_at for e in events]
    start = datetime.combine(day, time.min, ALASKA).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time.min, ALASKA).astimezone(UTC)
    if times != sorted(set(times)) or times[0] >= start or times[-1] < end:
        raise ValueError("Missing bracket or duplicate time")
    if not any(start <= stamp < end for stamp in times):
        raise ValueError("Missing day")
    return [
        dict(local=e.predicted_at.astimezone(ALASKA), kind=e.tide_type, feet_mllw=e.height_ft)
        for e in events
        if start <= e.predicted_at < end
    ]


def notices(document, zone, now):
    if document.get("type") != "FeatureCollection" or not isinstance(
        document.get("features"), list
    ):
        raise ValueError("Malformed alert feed")
    if document.get("pagination", {}).get("next"):
        raise ValueError("Partial alert feed")
    updated = datetime.fromisoformat(document["updated"])
    if not -timedelta(minutes=1) <= now - updated <= timedelta(minutes=15):
        raise ValueError("Stale alert feed")
    result = []
    excluded = 0
    for feature in document["features"]:
        p = feature["properties"]
        zones = p["geocode"]["UGC"]
        if not isinstance(zones, list) or zone not in zones or p["status"] != "Actual":
            raise ValueError("Check alert scope")
        issued = datetime.fromisoformat(p["sent"])
        expires = datetime.fromisoformat(p["expires"])
        if expires <= now or p["messageType"] == "Cancel":
            excluded += 1
            continue
        if not issued <= now < expires:
            raise ValueError("Check alert validity")
        result.append(
            dict(
                event=p["event"],
                headline=p["headline"],
                expires=expires,
                effective=p["effective"],
                source_id=p["id"],
            )
        )
    return dict(updated=updated, notices=result, excluded=excluded)


def review(client, day, now):
    def get(url, params=None):
        r = client.get(url, params=params, follow_redirects=False)
        r.raise_for_status()
        return r.text

    def attempt(fetch):
        try:
            return dict(status="received", value=fetch())
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
            return dict(status="unverified", value=None)

    product = attempt(lambda: get(BULLETIN))

    def port(zone, name, station):
        params = dict(
            product="predictions",
            station=station,
            application="kenai-condition-engine",
            time_zone="gmt",
            units="english",
            datum="MLLW",
            interval="hilo",
            format="json",
            begin_date=(day - timedelta(days=1)).strftime("%Y%m%d"),
            end_date=(day + timedelta(days=2)).strftime("%Y%m%d"),
        )
        return dict(
            zone=zone,
            area=name,
            station=station,
            forecast=attempt(lambda: bulletin(product["value"], zone, name, now)),
            alerts=attempt(lambda: notices(json.loads(get(ALERTS, {"zone": zone})), zone, now)),
            predictions=attempt(lambda: tide_day(get(NOAA_TIDES_API_URL, params), station, day)),
        )

    return dict(
        checked_at=now,
        tide_date=day.isoformat(),
        publication="withheld",
        sources=[BULLETIN, ALERTS, NOAA_TIDES_API_URL],
        limits=(
            "Current zone bulletins and alerts only. Station predictions only. "
            "Check official notices and the operator separately."
        ),
        ports={key: port(*spec) for key, spec in PORTS.items()},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    now = datetime.now(UTC)
    parser.add_argument(
        "--tide-date", type=date.fromisoformat, default=now.astimezone(ALASKA).date()
    )
    args = parser.parse_args()
    with build_http_client(Settings.from_env()) as client:
        print(json.dumps(review(client, args.tide_date, now), default=datetime.isoformat, indent=2))


if __name__ == "__main__":
    main()
