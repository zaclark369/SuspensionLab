"""Token-aware volume-spacer recommendations.

Spacers only come in whole tokens, and token size varies hugely by product
(Fox Float X2 0.75cc vs RockShox Vivid 5cc). The heuristic targets a fraction
of chamber volume and snaps to a fittable stack.
"""
import pytest

from suspensionlab.models.bike import Bike, LeverageCurve
from suspensionlab.models.rider import Rider
from suspensionlab.models.springs import AirSpring
from suspensionlab.models.springs_presets import SHOCK_TOKENS
from suspensionlab.recommend.engine import recommend

RIDER = Rider(name="Caz", mass_kg=80)


def _bike(progression_pct: float) -> Bike:
    return Bike(name="test", wheelbase_mm=1250, chainstay_mm=440,
                bb_height_mm=345, head_angle_deg=64, front_travel_mm=160,
                rear_travel_mm=160, shock_stroke_mm=65, bike_mass_kg=16,
                leverage=LeverageCurve.linear(160, 2.5, progression_pct))


def _fork() -> AirSpring:
    return AirSpring(piston_area_mm2=900, chamber_volume_cc=290,
                     stroke_mm=160, pressure_psi=70)


def _shock(token_id: str) -> AirSpring:
    """Explicit spring params + the product's real token size, which is the
    only component data still shipped."""
    t = SHOCK_TOKENS[token_id]
    return AirSpring(piston_area_mm2=965, chamber_volume_cc=300,
                     stroke_mm=65, pressure_psi=200,
                     token_cc=t.token_cc, max_tokens=t.max_tokens)


@pytest.mark.parametrize("preset_id", list(SHOCK_TOKENS))
def test_recommended_spacers_are_always_a_fittable_stack(preset_id):
    """Whatever the frame, the answer must be a whole number of that part's
    tokens, within what it accepts."""
    shock = _shock(preset_id)
    for prog in (5, 10, 15, 20, 25, 30):
        rec = recommend(_bike(prog), RIDER, _fork(), shock)
        n = rec.volume_spacer_tokens
        assert n is not None
        assert 0 <= n <= shock.max_tokens
        assert rec.volume_spacers_cc == pytest.approx(n * shock.token_cc)


def test_token_count_respects_token_size_not_a_fixed_cc():
    """The old heuristic emitted a flat 4cc regardless of product — nonsense
    for a 0.75cc-token X2 and unfittable on a 3cc-token Super Deluxe."""
    linear = _bike(5)
    x2 = recommend(linear, RIDER, _fork(), _shock("fox-float-x2"))
    sd = recommend(linear, RIDER, _fork(), _shock("rockshox-superdeluxe"))
    # Same frame, very different token sizes -> different counts.
    assert x2.volume_spacer_tokens > sd.volume_spacer_tokens
    assert x2.volume_spacer_tokens == 6   # 0.75cc tokens
    assert sd.volume_spacer_tokens == 2   # 3.0cc tokens


def test_progressive_frame_gets_no_spacers():
    rec = recommend(_bike(25), RIDER, _fork(), _shock("rockshox-superdeluxe"))
    assert rec.volume_spacer_tokens == 0
    assert rec.volume_spacers_cc == 0
    assert any("zero volume spacers" in r for r in rec.rationale)


def test_linear_frame_gets_more_than_moderate():
    shock = _shock("rockshox-superdeluxe")
    moderate = recommend(_bike(15), RIDER, _fork(), shock)
    linear = recommend(_bike(5), RIDER, _fork(), shock)
    assert linear.volume_spacer_tokens > moderate.volume_spacer_tokens


def test_rationale_names_tokens_when_known():
    rec = recommend(_bike(5), RIDER, _fork(), _shock("rockshox-superdeluxe"))
    assert any("2 tokens (6cc)" in r for r in rec.rationale)


def test_falls_back_to_raw_cc_without_token_data():
    """An explicit config with no token_cc still works — just in cc."""
    plain = AirSpring(piston_area_mm2=1000, chamber_volume_cc=300,
                      stroke_mm=65, pressure_psi=200)
    rec = recommend(_bike(5), RIDER, _fork(), plain)
    assert rec.volume_spacer_tokens is None
    assert rec.volume_spacers_cc > 0


def test_spring_presets_endpoint_lists_token_options():
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app

    body = TestClient(app).get("/api/spring-presets").json()
    assert {"fork", "shock"} == set(body)

    zeb = next(s for s in body["fork"] if s["id"] == "rockshox-zeb")
    assert zeb["token_cc"] == 7.5
    # Every fittable stack, 0..max inclusive.
    assert len(zeb["token_options"]) == zeb["max_tokens"] + 1
    assert zeb["token_options"][0] == {"tokens": 0, "cc": 0.0}
    assert zeb["token_options"][2] == {"tokens": 2, "cc": 15.0}


def test_inline_damper_spec_drives_clicks():
    """Click counts vary by model year, so they're entered, not looked up."""
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app

    base = {
        "bike": {"name": "t", "wheelbase_mm": 1250, "chainstay_mm": 440,
                 "bb_height_mm": 345, "head_angle_deg": 64,
                 "front_travel_mm": 160, "rear_travel_mm": 160,
                 "shock_stroke_mm": 65, "bike_mass_kg": 16,
                 "leverage": {"avg": 2.5, "progression_pct": 25}},
        "rider": {"name": "r", "mass_kg": 80},
        "fork_spring": {"piston_area_mm2": 900, "chamber_volume_cc": 290,
                        "stroke_mm": 160, "pressure_psi": 70},
        "shock_spring": {"piston_area_mm2": 965, "chamber_volume_cc": 300,
                         "stroke_mm": 65, "pressure_psi": 200},
    }
    client = TestClient(app)

    inline = client.post("/api/recommend", json={**base,
        "fork_damper": {"name": "mine", "hsc": 16, "lsc": 12,
                        "hsr": 8, "lsr": 12},
        "shock_damper": {"name": "shock", "hsc": None, "lsc": 10,
                         "hsr": None, "lsr": 12}}).json()["damper_clicks"]
    assert inline["fork_hsc"].endswith("/16 from closed")
    assert inline["fork_hsr"].endswith("/8 from closed")
    # No HSC adjuster on the shock -> blended into LSC, and no shock_hsc key.
    assert "shock_hsc" not in inline
    assert "blended" in inline["shock_lsc"]

    # A legacy preset id no longer resolves to anything — the tables are gone,
    # so the request still succeeds but yields no clicks to act on.
    legacy = client.post("/api/recommend", json={**base,
        "fork_damper": "fox-grip2",
        "shock_damper": "fox-dpx2"}).json()
    assert legacy["damper_clicks"] is None


def test_spring_presets_omit_estimated_values():
    """Token volumes are published and measurable; piston areas are guesses and
    must not ship under a product name."""
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app

    zeb = next(s for s in TestClient(app).get("/api/spring-presets").json()["fork"]
               if s["id"] == "rockshox-zeb")
    assert zeb["token_cc"] == 7.5
    assert "piston_area_mm2" not in zeb
    assert "chamber_volume_cc" not in zeb
