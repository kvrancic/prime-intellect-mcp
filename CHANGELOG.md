# Changelog

All notable changes to this project will be documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org/).

## [0.3.0] - Unreleased

### Changed
- Built on Prime Intellect's current SDK (`prime` 0.33) and FastMCP 4.
  Python 3.11 or newer is required, because the current SDK requires it.

### Fixed
- Availability errors are reported. `list_availability`, `list_gpu_types` and
  `pod_quote` page through Prime Intellect's availability endpoints directly
  and raise on a failed request. The SDK's own availability client prints a
  failed page to the console and returns what it has, so an API error looked
  like "no GPUs available" and every quote failed with "No available pod
  matches".

## [0.2.0] - Unreleased

### Added
- Server-side auto-termination. `pod_create` waits for SSH and installs a
  watchdog on the pod (`autoterm.py`) that deletes the paths in `wipe_paths`
  and terminates the pod through the API at the hard deadline
  (`max_lifetime_hours`) or once `~/.autoterm/done` exists. It runs on the pod,
  so a pod no longer depends on the creating machine staying online. If SSH
  does not come up within `ssh_timeout_s` or the watchdog fails to start, the
  pod is terminated and `pod_create` fails.

## [0.1.0] - Unreleased

### Added
- Initial release. 9 MCP tools wrapping Prime Intellect's `prime` SDK:
  `list_gpu_types`, `list_availability`, `get_wallet_balance`, `pod_quote`,
  `pod_create`, `pod_list`, `pod_status`, `pod_terminate`, `pod_check_runaway`.
- Two-step `pod_quote` → `pod_create(confirm=True)` spend gate.
- Hard caps via `PRIME_MAX_HOURLY_USD` and `PRIME_MAX_TOTAL_USD` env vars.
- Wallet-balance check before provisioning.
- Local audit log + state tracker for runaway-pod detection.
- 32 unit/integration tests + opt-in live smoke test (`PRIME_LIVE_TEST=1`).
