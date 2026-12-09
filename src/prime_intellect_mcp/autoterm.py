"""Server-side auto-termination: a watchdog that runs on the pod itself.

A pod must not depend on the machine that created it to be shut down: laptops
sleep, sessions end, API access lapses. ``install_watchdog`` copies a small
bash script onto the pod over SSH and starts it detached. The script deletes
every path listed in ``~/.autoterm/wipe`` and then terminates the pod through
the Prime Intellect API, at the hard deadline or as soon as
``~/.autoterm/done`` exists (a job ends with ``touch ~/.autoterm/done``),
whichever comes first. It retries until the API accepts the termination.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path

API_BASE = os.getenv("PRIME_BASE_URL", "https://api.primeintellect.ai")

WATCHDOG = r"""#!/usr/bin/env bash
# Terminates this pod through the Prime API at DEADLINE or once ~/.autoterm/done
# exists, after deleting every path listed in ~/.autoterm/wipe. Runs on the pod,
# so it works whether or not the machine that created the pod is still online.
set -u
set -a; . "$HOME/.autoterm/env"; set +a
terminate() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsS -X DELETE -H "Authorization: Bearer $PRIME_API_KEY" "$API_BASE/api/v1/pods/$POD_ID"
  else
    python3 -c 'import os, urllib.request
r = urllib.request.Request(os.environ["API_BASE"] + "/api/v1/pods/" + os.environ["POD_ID"], method="DELETE",
                           headers={"Authorization": "Bearer " + os.environ["PRIME_API_KEY"]})
urllib.request.urlopen(r, timeout=30)'
  fi
}
while :; do
  if [ -e "$HOME/.autoterm/done" ] || [ "$(date +%s)" -ge "$DEADLINE" ]; then
    if [ -e "$HOME/.autoterm/done" ]; then reason=done; else reason=deadline; fi
    echo "$(date -u) terminating ($reason)"
    while IFS= read -r p || [ -n "$p" ]; do
      p="${p/#\~/$HOME}"
      case "$p" in ""|"/"|"$HOME"|"$HOME/") continue ;; esac
      rm -rf -- "$p" && echo "wiped $p"
    done < "$HOME/.autoterm/wipe"
    until terminate; do echo "terminate failed, retrying in 30 s"; sleep 30; done
    echo "$(date -u) terminated"
    exit 0
  fi
  sleep 20
done
"""


class AutotermError(Exception):
    """The watchdog could not be installed or did not start."""


def ssh_key_path() -> str:
    """PRIME_SSH_KEY_PATH, else the key the prime CLI is configured with, else ~/.ssh/id_ed25519."""
    if os.getenv("PRIME_SSH_KEY_PATH"):
        return os.path.expanduser(os.environ["PRIME_SSH_KEY_PATH"])
    cfg = Path.home() / ".prime" / "config.json"
    if cfg.exists():
        path = json.loads(cfg.read_text()).get("ssh_key_path")
        if isinstance(path, str) and path:
            return os.path.expanduser(path)
    return os.path.expanduser("~/.ssh/id_ed25519")


def bootstrap(*, pod_id: str, deadline_unix: int, api_key: str, wipe_paths: list[str]) -> str:
    """Remote shell program that writes the watchdog files and starts the watchdog."""
    env = (f"PRIME_API_KEY={shlex.quote(api_key)}\nPOD_ID={shlex.quote(pod_id)}\n"
           f"DEADLINE={int(deadline_unix)}\nAPI_BASE={shlex.quote(API_BASE)}\n")
    wipe = "".join(f"{p}\n" for p in wipe_paths)
    return f"""set -e
mkdir -p "$HOME/.autoterm" && chmod 700 "$HOME/.autoterm"
umask 077
cat > "$HOME/.autoterm/env" <<'AUTOTERM_ENV'
{env}AUTOTERM_ENV
cat > "$HOME/.autoterm/wipe" <<'AUTOTERM_WIPE'
{wipe}AUTOTERM_WIPE
cat > "$HOME/.autoterm/watchdog.sh" <<'AUTOTERM_WD'
{WATCHDOG}AUTOTERM_WD
chmod 700 "$HOME/.autoterm/watchdog.sh"
pkill -f '.autoterm/watchdog.sh' || true
setsid nohup bash "$HOME/.autoterm/watchdog.sh" >> "$HOME/.autoterm/log" 2>&1 < /dev/null &
(crontab -l 2>/dev/null | grep -v autoterm; echo "@reboot bash $HOME/.autoterm/watchdog.sh >> $HOME/.autoterm/log 2>&1") | crontab - 2>/dev/null || true
sleep 1
pgrep -f '.autoterm/watchdog.sh' > /dev/null && echo AUTOTERM_OK
"""


def install_watchdog(ssh_connection: str, *, pod_id: str, deadline_unix: int, api_key: str,
                     wipe_paths: list[str]) -> None:
    """Install and start the watchdog on the pod; raise AutotermError if it is not running."""
    cmd = ["ssh", "-i", ssh_key_path(), "-o", "StrictHostKeyChecking=no", "-o", "BatchMode=yes",
           "-o", "ConnectTimeout=30", *ssh_connection.split(), "bash -s"]
    program = bootstrap(pod_id=pod_id, deadline_unix=deadline_unix, api_key=api_key, wipe_paths=wipe_paths)
    try:
        out = subprocess.run(cmd, input=program, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired as exc:
        raise AutotermError("SSH timed out while installing the watchdog") from exc
    if "AUTOTERM_OK" not in out.stdout:
        raise AutotermError(f"watchdog did not start (ssh exit {out.returncode}): {out.stderr.strip()[-300:]}")
