import pandas as pd

from src.champions import composition, composition_features


def test_composition_counts_and_flags():
    profiles = pd.DataFrame({
        "champion": ["tank", "mage", "adc", "fighter", "sup"],
        "frontline": [True, False, False, False, False], "engage": [True, False, False, False, True],
        "ranged": [False, True, True, False, True], "damage": ["AP", "AP", "AD", "AD", "AP"],
    }).set_index("champion")
    roles = ["top", "jng", "mid", "bot", "sup"]
    game = {f"blue_{r}": c for r, c in zip(roles, ["tank", "fighter", "mage", "adc", "sup"])}
    game |= {f"red_{r}": c for r, c in zip(roles, ["fighter", "fighter", "adc", "adc", "sup"])}
    comp = composition(pd.DataFrame([game]), profiles)
    assert comp.loc[0, ["blue_frontline", "blue_engage", "blue_ap", "blue_ad"]].tolist() == [1, 2, 2, 2]
    assert comp.loc[0, ["red_frontline", "red_ap"]].tolist() == [0, 0]
    f = composition_features(comp)
    assert f.loc[0, "no_frontline"] == -1      # only Red has no frontline
    assert f.loc[0, "one_damage_type"] == -1   # only Red has AD only
