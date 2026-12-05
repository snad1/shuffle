"""A bearer token Shuffle refuses (GraphQL UNAUTHENTICATED) exits 78 and stays down, since the
units list 78 in RestartPreventExitStatus; any other start-up failure exits 1 and systemd
retries it."""

import json
from pathlib import Path

import pytest
import requests

import shuffle as sh
from tests.test_shufflectl_lanes import _checkout
from tests.test_wolfbet_sync_e7 import _config, _ctl, _log, env  # noqa: F401  # env is a fixture

_ROOT = Path(__file__).resolve().parents[1]
SECRET = "sh-test-token-0123456789abcdef0123456789abcdef"  # a fake token for tests
_REFUSED = {"errors": [{"message": "UNAUTHENTICATED", "extensions": {
    "code": "UNAUTHENTICATED",
    "response": {"statusCode": 401, "message": "UNAUTHENTICATED", "error": "Unauthorized"}}}],
    "data": None}


class _Http:
    def __init__(self, status: int, body: object):
        self.response = requests.Response()
        self.response.status_code = status
        self.response._content = json.dumps(body).encode() if not isinstance(body, str) else body.encode()

    def post(self, *_args, **_kwargs):
        return self.response


def _answer(monkeypatch, status: int, body: object) -> None:
    monkeypatch.setattr(sh, "_http", _Http(status, body))
    monkeypatch.setattr(sh.state, "bearer_token", SECRET)


def _start(monkeypatch) -> int:
    monkeypatch.setattr(sh, "load_config", lambda: True)
    monkeypatch.setattr(sh, "_sync_vault_token", lambda: None)
    sh.state.account_problem = None
    with pytest.raises(SystemExit) as stop:
        sh._load_and_connect()
    return stop.value.code


def test_a_refused_token_exits_78_and_says_what_to_do(monkeypatch, capsys):
    _answer(monkeypatch, 200, _REFUSED)
    code = _start(monkeypatch)
    assert code == sh.EXIT_LOGIN_REFUSED == 78
    out = " ".join(capsys.readouterr().out.split())
    assert "Login refused" in out and "shufflectl key rotate default" in out
    assert SECRET not in out


@pytest.mark.parametrize(("status", "body"), [
    (200, {"errors": [{"message": "rate limited", "extensions": {"code": "TOO_MANY_REQUESTS"}}]}),
    (200, {"data": {"me": None}}),
    (500, "<html>down</html>"),
    (401, "<html>not json</html>"),
])
def test_another_failure_exits_1_so_systemd_retries(monkeypatch, capsys, status, body):
    _answer(monkeypatch, status, body)
    assert _start(monkeypatch) == 1
    out = capsys.readouterr().out
    assert "Connection failed" in out and SECRET not in out


def test_the_connection_check_no_longer_swallows_a_refusal(monkeypatch):
    _answer(monkeypatch, 200, _REFUSED)
    with pytest.raises(sh.TokenRefused):
        sh.api_test_connection()


def test_a_profile_passes_the_connection_check(monkeypatch):
    _answer(monkeypatch, 200, {"data": {"me": {"id": "1", "account": {"balances": []}}}})
    assert sh.api_test_connection() is True


def test_the_preset_path_uses_the_same_exit():
    with pytest.raises(SystemExit) as stop:
        sh._connect_failed(sh.TokenRefused("GraphQL errors: UNAUTHENTICATED"))
    assert stop.value.code == 78


def test_every_bot_unit_keeps_a_refused_login_down():
    install = (_ROOT / "install.sh").read_text()
    ctl = (_ROOT / "shufflectl").read_text()
    for unit in (install.split("SERVICEEOF")[1], install.split("LANESERVICEEOF")[1]):
        assert "RestartSec=10\n# A refused login (exit 78) stays down until started again.\n" \
               "RestartPreventExitStatus=78\n" in unit
    assert "RestartPreventExitStatus" not in install.split("TGSERVICEEOF")[1]
    lane_unit = ctl.split("shuffle.py --resume --daemon --lane %i")[1].split("UNITEOF")[0]
    assert "RestartPreventExitStatus=78" in lane_unit


def test_an_update_adds_the_line_to_an_older_unit_once(env, tmp_path):
    _config(env, lanes=1)
    units = env["home"] / ".config/systemd/user"
    units.mkdir(parents=True, exist_ok=True)
    old = "[Service]\nNice=-5\nExecStart=/x\nRestart=on-failure\nRestartSec=10\n"
    (units / "shuffle.service").write_text(old)
    (units / "shuffle-lane@.service").write_text(old)
    (units / "shuffle-tg.service").write_text(old)
    for run in ("0", "1"):
        (tmp_path / run).mkdir()
        res = _ctl(env, "update", cwd=_checkout(env, tmp_path / run))
        assert res.returncode == 0, res.stderr
    for name in ("shuffle.service", "shuffle-lane@.service"):
        text = (units / name).read_text()
        assert text.count("RestartPreventExitStatus=78") == 1, name
        assert "RestartSec=10\nRestartPreventExitStatus=78\n" in text, name
    assert "RestartPreventExitStatus" not in (units / "shuffle-tg.service").read_text()


@pytest.mark.parametrize("flag", ["--yes", "-y"])
def test_benchmark_takes_yes_without_passing_it_to_the_bot(env, flag):
    res = _ctl(env, "benchmark", "10", flag, "--lanes", "2")
    assert res.returncode == 0, res.stderr
    call = [line for line in _log(env, "py.log").splitlines() if "--benchmark" in line][-1]
    assert "--benchmark 10 --lanes 2" in call and "--yes" not in call
