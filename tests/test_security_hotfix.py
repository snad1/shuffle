"""Security hotfixes: owner gate, finite limits.

Run: APP_ENV=testing .venv-test/bin/python -m pytest shuffle/tests/test_security_hotfix.py -q
"""

import asyncio
import os
import sys
import types

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import shuffle as cli  # noqa: E402
from tg import handlers as tg_handlers  # noqa: E402

OWNER_ID = 4242


class TestOwnerGate:
    def test_unset_env_owns_nobody(self, monkeypatch):
        monkeypatch.delenv("TG_OWNER_ID", raising=False)
        assert tg_handlers._is_owner(680974641) is False

    def test_only_the_configured_id(self, monkeypatch):
        monkeypatch.setenv("TG_OWNER_ID", str(OWNER_ID))
        assert tg_handlers._is_owner(OWNER_ID) is True
        assert tg_handlers._is_owner(OWNER_ID + 1) is False

    def test_update_refused_without_env(self, monkeypatch):
        monkeypatch.delenv("TG_OWNER_ID", raising=False)
        launched = []
        monkeypatch.setattr(tg_handlers.subprocess, "run",
                            lambda cmd, **kw: launched.append(cmd) or types.SimpleNamespace(
                                returncode=0, stdout="", stderr=""))
        sent = []

        async def reply_text(text, **kw):
            sent.append(text)

        upd = types.SimpleNamespace(
            effective_user=types.SimpleNamespace(id=680974641),
            message=types.SimpleNamespace(reply_text=reply_text))
        asyncio.run(tg_handlers.cmd_update(upd, types.SimpleNamespace(args=[])))
        assert sent == ["Owner only."]
        assert launched == []

    def test_argv_has_no_shell(self):
        argv = tg_handlers._update_argv("/usr/local/bin/shufflectl", "/root/shuffle", "/d/update.log")
        assert argv[0] == "systemd-run"
        assert "bash" not in argv and "-c" not in argv
        assert argv[-2:] == ["/usr/local/bin/shufflectl", "update"]

    def test_hostile_path_stays_one_argument(self):
        hostile = "/root/shuffle; touch /tmp/pwned"
        argv = tg_handlers._update_argv("/usr/local/bin/shufflectl", hostile, "/d/update.log")
        assert f"--working-directory={hostile}" in argv
        assert "touch" not in argv


class TestFiniteLimits:
    @pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
    def test_config_set_rejects_non_finite(self, value):
        with pytest.raises(ValueError):
            cli._apply_mutation({"max_loss": value})

    @pytest.mark.parametrize("value", ["nan", "inf"])
    def test_set_parser_rejects_non_finite(self, value):
        with pytest.raises(ValueError):
            tg_handlers._finite(value)

    def test_set_parser_accepts_numbers(self):
        assert tg_handlers._finite("2.5") == 2.5
        assert tg_handlers._finite("7", int) == 7


class TestCtlUpdate:
    def test_pinned_requirements_and_loud_failure(self):
        ctl = open(os.path.join(_ROOT, "shufflectl"), encoding="utf-8").read()
        assert "--force-reinstall" not in ctl
        assert "stopping before the restart" in ctl


class TestMutationRetry:
    def test_query_retries_but_mutation_does_not(self, monkeypatch):
        calls = []

        class Resetting:
            status_code = 200
            text = ""

            def post(self, *a, **kw):
                calls.append(1)
                raise __import__("requests").exceptions.ConnectionError("reset")

        monkeypatch.setattr(cli, "_http", Resetting())
        monkeypatch.setattr(cli, "_create_http", lambda: Resetting())
        with pytest.raises(ConnectionError):
            cli._gql_post(cli._PROFILE_QUERY, {}, "GetMyProfile")
        assert len(calls) == 2

        calls.clear()
        with pytest.raises(ConnectionError):
            cli._gql_post(cli._PROFILE_QUERY, {}, "GetMyProfile", idempotent=False)
        assert len(calls) == 1


class TestRedaction:
    def test_log_formatter_masks_a_registered_key(self):
        from shared.tg.redact import RedactingFormatter, register_secret
        import logging
        register_secret("supersecretkey123456")
        record = logging.LogRecord("x", logging.WARNING, __file__, 1,
                                   "failed for supersecretkey123456", None, None)
        assert "supersecretkey123456" not in RedactingFormatter("%(message)s").format(record)
