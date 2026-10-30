"""The on-pod watchdog program."""

from __future__ import annotations

from prime_intellect_mcp.autoterm import bootstrap


def test_bootstrap_writes_deadline_key_and_wipe_list():
    program = bootstrap(pod_id="pod-abc", deadline_unix=1234, api_key="k'ey", wipe_paths=["~/data", "/tmp/x"])
    assert "DEADLINE=1234" in program
    assert "POD_ID=pod-abc" in program
    assert "PRIME_API_KEY='k'\"'\"'ey'" in program  # shell-quoted
    assert "~/data\n/tmp/x\n" in program
    assert "AUTOTERM_OK" in program


def test_watchdog_terminates_via_api_and_never_wipes_home():
    program = bootstrap(pod_id="p", deadline_unix=1, api_key="k", wipe_paths=[])
    assert "-X DELETE" in program and "/api/v1/pods/$POD_ID" in program
    assert ".autoterm/done" in program
    assert '""|"/"|"$HOME"|"$HOME/") continue' in program
