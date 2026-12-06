"""Navigation facilities and distinct fishing waters; pins are not regulatory boundaries."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Facility:
    name: str
    lat: float
    lon: float
    segment: str
    waters: dict[str, str]
    modes: tuple[str, ...] = ("bank",)


FACILITIES = {
    "izaak_walton": Facility(
        "Izaak Walton State Recreation Site",
        60.5358,
        -150.7509,
        "middle",
        {
            "izaak_walton_kenai": (
                "Kenai River mainstem at the Moose River confluence (check marked boundaries)"
            ),
            "izaak_walton_moose": (
                "Moose River tributary at the confluence (check marked boundaries)"
            ),
        },
        (
            "bank",
            "boat",
        ),
    ),
    "morgans_landing": Facility(
        "Morgan's Landing State Recreation Area",
        60.50034,
        -150.86596,
        "middle",
        {"morgans_landing_kenai": "Kenai River mainstem at Morgan's Landing"},
        ("bank",),
    ),
    "funny_river_srs": Facility(
        "Funny River State Recreation Site",
        60.49449,
        -150.86182,
        "middle",
        {
            "funny_river_srs_kenai": (
                "Kenai River mainstem at the mouth of Funny River, not the tributary"
            )
        },
        ("bank",),
    ),
    "gilman_river_center": Facility(
        "Donald E. Gilman River Center",
        60.47972,
        -151.0417,
        "soldotna",
        {"gilman_river_center_kenai": "Kenai River mainstem at the public bank access"},
        ("bank",),
    ),
    "soldotna_creek_park": Facility(
        "Soldotna Creek Park",
        60.4836,
        -151.0586,
        "soldotna",
        {
            "soldotna_creek_park_kenai": (
                "Kenai River mainstem from the boardwalk, not Soldotna Creek"
            )
        },
        ("bank",),
    ),
    "visitor_center_boardwalk": Facility(
        "Soldotna Visitor Center boardwalk",
        60.47624,
        -151.08366,
        "soldotna",
        {"visitor_center_boardwalk_kenai": "Kenai River mainstem by the Sterling Highway bridge"},
        ("bank",),
    ),
    "centennial_park": Facility(
        "Centennial Park Campground",
        60.47887,
        -151.09687,
        "soldotna",
        {"centennial_park_kenai": "Kenai River mainstem at the park; boats may travel elsewhere"},
        (
            "bank",
            "boat",
        ),
    ),
    "big_eddy": Facility(
        "Big Eddy Day Use Area",
        60.507,
        -151.1207,
        "soldotna",
        {"big_eddy_kenai": "Kenai River mainstem at Big Eddy"},
        ("bank",),
    ),
    "pillars_launch": Facility(
        "The Pillars Boat Launch",
        60.5343,
        -151.0961,
        "lower",
        {
            "pillars_launch_kenai": (
                "Lower Kenai mainstem by boat; fishing destination not known from launch"
            )
        },
        ("boat",),
    ),
    "cunningham_park": Facility(
        "Cunningham Park",
        60.54139,
        -151.1834,
        "lower",
        {
            "cunningham_park_kenai": (
                "Lower Kenai River mainstem from the public bank, not Cook Inlet"
            )
        },
        ("bank",),
    ),
}
