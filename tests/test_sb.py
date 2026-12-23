"""StatsBomb event parsing on a hand-built possession."""

from fha.sb import attack_groups, cutoff, metres


def ev(i, typ, team, player, poss=1, **kw):
    e = {"index": i, "type": {"name": typ}, "team": {"id": team}, "possession": poss,
         "possession_team": {"id": 10}, "player": {"id": player}, "location": [60.0, 40.0]}
    e.update(kw)
    return e


def P(i, player, to):
    return ev(i, "Pass", 10, player, **{"pass": {"recipient": {"id": to}}})


SHOT = {"shot": {"statsbomb_xg": 0.3, "type": {"name": "Open Play"}}}

# 1 -> 2, 2 carries, 2 -> 3, opponent pressure, 3 -> 1, 1 shoots, rebound by 4.
SEQ = [P(0, 1, 2), ev(1, "Carry", 10, 2), P(2, 2, 3), ev(3, "Pressure", 20, 9), P(4, 3, 1),
       ev(5, "Shot", 10, 1, **SHOT), ev(6, "Shot", 10, 4, **SHOT)]


def test_metres():
    assert metres([120.0, 80.0]) == (105.0, 68.0)


# Attack group last three distinct up to first shot.
def test_attack():
    (g,) = attack_groups(SEQ)
    assert g["team"] == 10
    assert g["A"] == frozenset({1, 3, 2})
    assert abs(g["xg"] - 0.6) < 1e-12


# No group without open play shot.
def test_penalty():
    pen = ev(5, "Shot", 10, 1, shot={"statsbomb_xg": 0.76, "type": {"name": "Penalty"}})
    assert attack_groups([P(0, 1, 2), pen]) == []


# Cutoff after third non shot action.
def test_cutoff():
    c = cutoff(SEQ)
    assert c["alive"] and c["y"] == 1 and c["P"] == frozenset({1, 2, 3})
    early = [P(0, 1, 2), ev(1, "Shot", 10, 2, **SHOT), P(2, 2, 3), P(3, 3, 1)]
    assert not cutoff(early)["alive"]
    short = [P(0, 1, 2), ev(1, "Carry", 10, 2)]
    assert not cutoff(short)["alive"]
    quiet = [P(0, 1, 2), ev(1, "Carry", 10, 2), P(2, 2, 3), ev(3, "Carry", 10, 3)]
    assert cutoff(quiet)["alive"] and cutoff(quiet)["y"] == 0


# Stints split at substitutions.
def test_stints():
    from fha.sb import stints

    def pl(i, a, b):
        return {"player_id": i, "positions": [{"from": a, "to": b}]}

    lu = [{"team_id": 10, "lineup": [pl(1, "00:00", None), pl(2, "00:00", "60:00"), pl(3, "60:00", None)]},
          {"team_id": 20, "lineup": [pl(4, "00:00", None), pl(5, "00:00", None), {"player_id": 6, "positions": []}]}]
    shots = [(30.0, 10, 0.5), (75.0, 20, 0.2), (80.0, 10, 0.1)]
    S = stints(lu, 10, 20, shots, [(0.0, 90.0)])
    assert [(s["t0"], s["t1"]) for s in S] == [(0.0, 60.0), (60.0, 90.0)]
    assert S[0]["home"] == {1, 2} and S[0]["away"] == {4, 5}
    assert S[1]["home"] == {1, 3}
    assert abs(S[0]["xg_home"] - 0.5) < 1e-12 and S[0]["xg_away"] == 0
    assert abs(S[1]["xg_home"] - 0.1) < 1e-12 and abs(S[1]["xg_away"] - 0.2) < 1e-12
    assert S[0]["manpower"] == 0


# Stints respect periods.
def test_stint_periods():
    from fha.sb import stints, u
    lu = [{"team_id": 10, "lineup": [{"player_id": 1, "positions": [{"from": "00:00", "to": None, "from_period": 1, "to_period": None}]}]},
          {"team_id": 20, "lineup": [{"player_id": 4, "positions": [{"from": "00:00", "to": None, "from_period": 1, "to_period": None}]}]}]
    # First half ran to 47:00 (stoppage); second half 45:00-93:00. A shot at 46:30 of period 1 stays in period 1.
    spans = [(u(0, 1), u(47, 1)), (u(45, 2), u(93, 2))]
    S = stints(lu, 10, 20, [(u(46.5, 1), 10, 0.3), (u(46.5, 2), 10, 0.2)], spans)
    assert [round(s["t1"] - s["t0"], 6) for s in S] == [47.0, 48.0]
    assert [round(s["xg_home"], 6) for s in S] == [0.3, 0.2]
