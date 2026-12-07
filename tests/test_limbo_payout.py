"""A Limbo payout finer than 2 decimals, which Shuffle's LimboPlay can't send, is refused."""

import json

import pytest

import shuffle as sh

from .test_config_schema_dry_run import env  # noqa: F401  # env is a fixture


def _set(*pairs):
    try:
        return sh.cmd_config_set(list(pairs))
    except SystemExit as e:
        return e.code


def _limbo(env):
    with open(sh.CONFIG_PATH) as f:
        raw = json.load(f)
    raw["game"] = "limbo"
    with open(sh.CONFIG_PATH, "w") as f:
        json.dump(raw, f)
    return raw


def _raw():
    with open(sh.CONFIG_PATH) as f:
        return json.load(f)


@pytest.mark.parametrize("mult, want", [(2.0, []), (1.23, []), (1.2346, ["1.23", "1.24"]),
                                        (1.005, ["1.01", "1.02"])])
def test_the_payout_rule(mult, want):
    errors = sh._payout_errors("limbo", mult)
    assert all(v in errors[0] for v in want) if want else errors == []


def test_dice_keeps_four_decimals():
    assert sh._payout_errors("dice", 1.2346) == []


def test_saving_a_fine_base_payout_is_refused(env):
    before = _limbo(env)
    assert _set("multiplier_target=1.2346") == 2
    assert "Base: Limbo takes a payout with at most 2 decimals: use 1.23 or 1.24." in \
        " ".join(env["buf"].getvalue().split())
    assert _raw() == before


def test_saving_a_fine_lane_or_preset_payout_is_refused(env):
    before = _limbo(env)
    assert _set("lane3.multiplier_target=1.2346") == 2
    assert _set("preset.fine.multiplier_target=1.2346") == 2
    assert _raw() == before


def test_a_two_decimal_payout_saves(env):
    _limbo(env)
    assert _set("multiplier_target=1.23") == 0
    assert _raw()["multiplier_target"] == 1.23


def test_a_place_the_change_leaves_alone_does_not_block_it(env):
    raw = _limbo(env)
    raw["lanes"]["overrides"]["2"]["multiplier_target"] = 1.2346
    with open(sh.CONFIG_PATH, "w") as f:
        json.dump(raw, f)
    assert _set("lane3.multiplier_target=1.5") == 0


def test_a_saved_fine_payout_refuses_the_start(env, monkeypatch):
    raw = _limbo(env)
    raw["multiplier_target"] = 1.2346
    with open(sh.CONFIG_PATH, "w") as f:
        json.dump(raw, f)
    monkeypatch.setattr(sh, "_sync_vault_token", lambda: None)
    monkeypatch.setattr(sh, "api_test_connection", lambda: pytest.fail("no connection"))
    with pytest.raises(SystemExit) as exc:
        sh._load_and_connect()
    assert exc.value.code == sh.EXIT_LOGIN_REFUSED == 78
