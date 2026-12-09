"""Tabla de permisos."""
import pytest

from agro.policy.audit import mask_secrets
from agro.policy.modes import Mode, Risk, Verdict, verdict


@pytest.mark.parametrize("mode", list(Mode))
def test_reading_is_always_free(mode: Mode) -> None:
    assert verdict(mode, Risk.READ) is Verdict.ALLOW


@pytest.mark.parametrize("mode", [Mode.ASK, Mode.ACCEPT_EDITS, Mode.AUTO])
def test_explicit_actions_always_ask(mode: Mode) -> None:
    assert verdict(mode, Risk.EXPLICIT) is Verdict.ASK


def test_read_only_blocks_every_change() -> None:
    assert {verdict(Mode.READ_ONLY, risk) for risk in (Risk.WRITE, Risk.EXTERNAL, Risk.EXPLICIT)} == {Verdict.BLOCK}


def test_accept_edits_writes_freely_but_asks_before_commands() -> None:
    assert verdict(Mode.ACCEPT_EDITS, Risk.WRITE) is Verdict.ALLOW
    assert verdict(Mode.ACCEPT_EDITS, Risk.EXTERNAL) is Verdict.ASK


def test_secrets_are_masked_in_the_audit_log() -> None:
    assert mask_secrets("curl -H api_key=sk-123456 https://x") == "curl -H api_key=*** https://x"


def test_memory_writes_follow_the_brain_rules() -> None:
    assert verdict(Mode.READ_ONLY, Risk.MEMORY) is Verdict.BLOCK
    assert {verdict(mode, Risk.MEMORY) for mode in (Mode.ASK, Mode.ACCEPT_EDITS, Mode.AUTO)} == {Verdict.ALLOW}
