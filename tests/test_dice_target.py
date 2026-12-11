"""A Dice lane bets the chance its payout says, however its game and payout were saved.

The dashboard saves one key at a time. A lane set to Dice and to payout 1.2346 in two saves kept
the base dice target (above 50.5, x2.0) and bet 49.5% instead of 80.19%; the target is now
derived again from the payout and direction whenever the config is loaded.

Run: APP_ENV=testing .venv-test/bin/python -m pytest shuffle/tests/test_dice_target.py -q
"""

import json

import pytest

import shuffle as sh

BASE = {"currency": "usdt", "game": "limbo", "multiplier_target": 2.0, "dice_target": 50.5,
        "dice_condition": "above", "base_bet": 0.0, "strategy": "Flat Bet", "strategy_key": "1",
        "lanes": {"split": "none", "next_id": 2,
                  "items": {"1": {"name": "Lane 1", "enabled": True, "overrides": {}}}},
        "bearer_token": "x"}


def _saves(*pairs):
    with open(sh.CONFIG_PATH, "w") as f:
        json.dump(BASE, f)
    for pair in pairs:
        assert sh.cmd_config_set([pair]) == 0, pair


def _lane_dice_bet(lane=1):
    sh.state.lane = lane
    assert sh.load_config()
    _, variables = sh.GAMES['dice']['build_query'](sh.state)
    data = variables['data']
    return data['direction'].lower(), float(data['bet'])


@pytest.mark.parametrize(("order", "target"), [
    (("lane1.game=dice", "lane1.multiplier=1.2346"), 19.81),
    # A Limbo lane takes 2 decimals only, so the payout set first is 1.23.
    (("lane1.multiplier=1.23", "lane1.game=dice"), 19.51),
])
def test_a_lane_saved_one_key_at_a_time_bets_its_payout(order, target):
    _saves(*order)
    assert _lane_dice_bet() == ("above", target)


def test_the_direction_saved_alone_keeps_the_chance():
    _saves("lane1.game=dice", "lane1.multiplier=1.2346", "lane1.dice_condition=below")
    assert _lane_dice_bet() == ("below", 80.19)


def test_base_level_saves_still_bet_the_payout():
    _saves("game=dice", "multiplier=1.2346")
    assert _lane_dice_bet() == ("above", 19.81)


def test_a_stale_target_is_logged_when_corrected(caplog):
    _saves("lane1.game=dice", "lane1.multiplier=1.2346")
    _lane_dice_bet()
    assert "dice target 50.50 did not match payout 1.2346x above (19.81): corrected" in caplog.text


def test_a_limbo_lane_is_left_alone():
    _saves("lane1.multiplier=1.23")
    sh.state.lane = 1
    assert sh.load_config()
    assert sh.state.game == "limbo"
    assert sh.state.multiplier_target == 1.23
    assert sh.state.dice_target == 50.5


def test_a_dice_lane_takes_a_four_decimal_payout_a_limbo_lane_does_not():
    _saves("lane1.game=dice")
    assert sh.cmd_config_set(["lane1.multiplier=1.2346"]) == 0
    with open(sh.CONFIG_PATH, "w") as f:
        json.dump(BASE, f)
    assert sh.cmd_config_set(["lane1.multiplier=1.2346"]) == 2
