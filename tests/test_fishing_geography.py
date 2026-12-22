from kenai_engine.peninsula.fishing_geography import counter, salmon


def test_salmon_codes_keep_life_stages_and_exclude_other_species():
    assert salmon("COrs,Kp,Ss,SHp,DVr,CHp,Pm") == {
        "Coho": "rearing, spawning",
        "Chinook": "present",
        "Sockeye": "spawning",
        "Chum": "present",
        "Pink": "migration",
    }


def test_counter_conflict_withholds_marker_only():
    attributes = {"TYPE": "Sonar", "SPECIES": "Chinook", "LONGITUDE": -144, "LATITUDE": 60}
    feature = {"geometry": {"coordinates": [-151, 60]}, "properties": attributes}
    assert counter(feature) == {"species": "Chinook", "method": "Sonar"}
    attributes["LONGITUDE"] = -151
    assert counter(feature)["point"] == [300, 600]
