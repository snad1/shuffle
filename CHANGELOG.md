# Changelog

## CLI v1.27.2 - a Dice lane bets the chance its payout says (2026-12-11)

A lane set to Dice and to a payout in two separate saves (the dashboard saves one key at a time) kept the base dice target. With a Limbo base, that target was "above 50.5", so a lane showing payout 1.2346 (80.19% to win) bet x2.0 at 49.5%. The dice target was only worked out from the payout inside the save, against the base settings, never for the lane itself.

- The dice target is worked out again from the payout and direction every time the config loads, for the base and for every lane, as WolfBet already does for its bet value. A stale target is corrected and logged: `dice target 50.50 did not match payout 1.2346x above (19.81): corrected`.
- Limbo is unchanged: it sends the payout itself.
- This runs at load only; nothing is added per bet.
- A Dice lane now takes a 4-decimal payout such as 1.2346. The payout check used to judge every lane by the base game, so a Dice lane on a Limbo base was refused as if it were Limbo. A Limbo lane is still held to 2 decimals.
- **Rollback:** revert this commit.

## CLI v1.27.1 - a bet Shuffle keeps refusing stops the lane with the reason (2026-12-11)

A bet Shuffle answers but refuses used to be retried with a growing pause, forever. The lane looked like it was running but placed nothing, and nothing said why.

- After 5 refusals in a row the lane stops. Its status, and the reason on the dashboard lane card, reads like "Shuffle refused the bet (0.00010000 USDT): <Shuffle's message>". The service exits 0, so its unit does not restart it into the same refusal.
- A refusal is a GraphQL `errors` reply (not a refused login) or an HTTP 400/422, other than insufficient balance. Timeouts, 429s and other errors are retried as before.
- A bet that lands resets the count.
- The log line for a refused bet names the amount and currency.
- **Rollback:** revert this commit.

## CLI v1.27.0 - session box: pre-bet loss cap, phases, loss restart, balance goal (2026-12-10)

WolfBet's session box (WolfBet CLI v2.38.0) now runs on Shuffle too. Everything is off by default, and with it off a session bets exactly as before. None of this changes the odds. It only chooses how a loss arrives.

| Setting | What it does |
|---|---|
| `hard_cap` | Checks the next bet before it is placed. A bet that would take the session loss past `max_loss`, or the balance below `stop_on_balance`, is not placed. The session ends with "Loss cap" or "Balance floor". |
| `restart_after_loss` | Starts a new session after a session ends at its loss cap. Needs `recurring`, `hard_cap`, `max_loss` and `stop_on_balance`, and a balance still above the floor. |
| `balance_goal` | Stops the bot when the balance reaches this amount. It never restarts. |
| `hybrid_recover_at`, `hybrid_recover_strategy`, `hybrid_recover_bet` | At this session loss, bets with another strategy (1-6) from its own first bet (a multiple of `base_bet`) until the session is back to break-even. |
| `hybrid_press_at`, `hybrid_press_floor`, `hybrid_press_strategy`, `hybrid_press_bet` | At this session profit, bets with another strategy until profit falls to the floor or the session cashes out at `max_profit`. |

- Setting a phase threshold switches the pre-bet cap on too. Rule-Based (7) cannot be a phase strategy.
- A phase switch logs `PHASE session N: base (...) -> recover (...)`. The session row reads "Hybrid: <strategy>" when phases are on.
- `config-set` warns, naming the setting, when the rules cannot work. Examples: a cap without `max_loss`, a restart without a floor, a first bet larger than the cap, thresholds out of order. The bot then refuses to start with the same message. The service exits 0, so its unit does not retry and then start betting by itself once the config is fixed.
- The Config page gains a "Strategy switching" section. "Stop at balance goal" and "Never bet past a stop" are under Stops, and "New session after a capped loss" is under Restarts. Every key is per lane and applies on the next start.
- The checks per bet are in-memory arithmetic only.
- Needs casino-shared 0.21.0 (`shared.core.session_box`). An older install says to run `shufflectl update` instead of showing a traceback.
- **Rollback:** revert this commit. Saved session box keys are then ignored.

**Tests**: `tests/test_session_box.py` (new):
- the cap stops before the bet that would pass `max_loss`, allows an exact fit and keeps the floor;
- without the cap the bet is placed;
- a capped loss restarts only with every guard, and the loop opens a new session;
- the balance goal stops for good;
- phases pick the strategy and first bet, and the loop bets the recovery strategy and returns to base;
- config-set saves, switches off, refuses bad values and warns;
- a round trip and a lane override work;
- the start-up refusal uses the right exit code;
- the Config page shows the new section.

`tests/test_lane_registry.py`: an install without `session_box` gets the update message.

## CLI v1.26.0 - strategy, custom rules and game on the Config page (2026-12-10)

- The dashboard Config page now sets **Strategy**, **Losses before multiplying** (Delay Martingale) and **Custom rules** (the rules builder, as on WolfBet). The engine already ran them; only `--config-set` and the page lacked them.
- **Game** (Limbo or Dice) and **Dice direction** (above or below) are on the page. Game is now a lane setting, so a lane or a preset can play Dice while Base plays Limbo. Switching to Dice derives the dice target from the multiplier.
- Rule-Based is strategy 7. Rules are checked when saved: a bad rule, an unknown strategy or a threshold under 1 is refused and nothing is saved. `custom_rules_text=off` clears the rules.
- **Rollback:** revert this commit. Saved values stay in the config file and the old version still reads them.

**Tests**: `tests/test_config_page_keys.py` (new): schema places and labels; Rule-Based with a rule saves and loads; rules off; the threshold; refusals save nothing; game and dice direction saved per lane and per preset, with the derived target.

## shufflectl 1.11 - pause, resume and reload from the dashboard (2026-12-10)

- `shufflectl pause [K|all]`, `shufflectl resume [K|all]` and `shufflectl reload [K|all]` send SIGUSR1, SIGUSR2 or SIGHUP to lane K or to every running lane (default all), as wolfctl does. The bot already handled these signals, so its code does not change.
- A pause survives restarts through the existing pause marker. `resume` also clears the marker of a lane that is not running, so it starts unpaused.
- A pid is signalled only when its `/proc` command line runs `shuffle.py`, so a stale pid file never hits another process. A bad lane number exits 2, and no running lane exits 1.
- The dashboard's Pause, Resume, Pause all, Resume all and Reload buttons use these verbs (casino-dashboard, same release).
- **Rollback:** revert this commit. The dashboard then gets "unknown command" for these buttons until its own change is reverted too.

**Tests**: `tests/test_shufflectl_signals.py` (new): each verb reaches only the named lane; `all` and the default reach every running lane and skip a stale pid; a pid that is not the bot is refused; bad lane numbers exit 2; a garbage pid file is skipped; help lists the verbs.

## CLI v1.25.1 - dashboard reads start faster (2026-12-09)

- requests, rich and curl_cffi now load on first use, not at start. A read the dashboard makes (`--lane-ids`, `--status --json`, `--config-show --json`) never loads them, so it costs about 33 ms of CPU locally instead of 95 ms. Output and exit codes are unchanged.
- The console and the HTTP session are built on first use, once, and then replace their stand-in, so a bet pays nothing extra. The session still takes the saved proxy when it is built.
- Needs casino-shared 0.20.0 (`shared.core.lazy`); an older install says to run `shufflectl update` instead of a traceback.
- **Rollback:** revert this commit.

**Tests**: `tests/test_lazy_imports.py` (new): the dashboard reads and a JSON error load none of requests, rich or curl_cffi; the console and the HTTP session become the real objects on first use.

## install.sh - a stopped TG bot stays stopped (2026-12-09)

- The TG watchdog that `install.sh` installs restarted `shuffle-tg` every 2 minutes whenever its heartbeat was stale, and a stopped or disabled TG bot never writes one, so it kept starting a TG bot the owner had stopped. The watchdog now acts only while `shuffle-tg` is running: a stuck TG bot is still restarted, a stopped one is left alone.
- Applies to new installs. This bot's watchdog is not installed on the live host, so nothing changes there.
- **Rollback:** revert this commit.

**Tests**: a stopped TG bot gets no restart; a running one with no heartbeat is restarted.

## CLI v1.25.0 - lane 1 takes its own values (2026-12-08)

- Lane 1 takes its own values, like every other lane: `--config-set lane1.KEY=VALUE` sets one, `lane1.KEY=default` drops it. Lane 1 runs Base, then its preset, then its own values. Base itself is unchanged.
- `--config-schema` reports `lanes.override_lanes.min` 1, so the dashboard shows a Lane 1 tab.
- Adding a lane as a copy of lane 1 copies lane 1's own values too.
- Needs casino-shared 0.19.0 (it reads lane 1's values). No live lane has lane 1 values today, so nothing changes until one is set.
- **Rollback:** revert this commit and casino-shared 0.19.0. Lane 1 values saved in the meantime are then ignored again.

**Tests**: lane 1's own value beats its preset, shows in config-show, is copied by lane add and drops back to the preset on `default`; `lane0` is refused; schema min 1.

## shufflectl 1.10 / TG v1.13.0 - the old web is removed (2026-12-07)

- `web/` is deleted: the FastAPI app, its `install.sh`, its requirements and its templates. The casino dashboard serves its pages.
- `shufflectl web remove` stops, disables and deletes a leftover `shuffle-web` unit, and keeps `~/shuffle-web` (its database and `.env`) for you to delete by hand. Every other `shufflectl web ...` only prints where the dashboard is.
- `status-all` lists the old web only while its unit file still exists. `start-all` no longer starts it. `stop-all` still stops it. `shufflectl update` no longer copies or restarts any web files.
- TG `/web` sends a one-use dashboard sign-in link that expires in 5 minutes, signed by `shared.tg.dashboard_link`. It needs `SHUFFLE_DASHBOARD_URL` and `SHUFFLE_TG_DASHBOARD_SECRET` (the dashboard's `tg_login_secret`, 32+ bytes); without them, or with a weak secret, it replies "The web dashboard isn't set up yet." and logs what is missing. The old-web JWT link, `SHUFFLE_WEB_URL` and `SHUFFLE_WEB_SECRET_KEY` are gone, and so is `python-jose`.
- Needs casino-shared 0.17.0; the TG bot refuses to start on an older one and says to run `shufflectl update`.
- **Rollback:** revert this commit and run `shufflectl update`.

**Tests**:
- `tests/test_ctl_web_remove.py` (new): `web remove` with and without a leftover unit, the dashboard pointer, `status-all`, `stop-all` and no web step in `update`;
- `tests/test_tg_web_link.py` (new): the link with a good secret, "isn't set up yet" without the URL, without the secret or with a weak one;
- `tests/test_security_hotfix.py` drops the old-web credential, authz and secret-rendering tests; the conftest drops the old-web env;
- the version pins are updated.

`SHUFFLECTL_VERSION` `1.9` -> `1.10`, `tg.VERSION` `1.12.0` -> `1.13.0`.

## CLI v1.24.0, shufflectl 1.9 - presets, readable config, lanes that stay stopped, a lane that never sits idle on a locked database (2026-12-07)

Mirrors WolfBet v2.65.1 to v2.69.0 and wolfctl 3.29. Limbo payout scale mirrors v2.70.0. Needs casino-shared 0.16.0; with an older one the bot stops at start with `casino-shared 0.16.0 or newer is needed: run shufflectl update`.

**Database.**
- A new session waits for the database when another lane holds it locked (0.5 s up to 5 s, about 2 min in all) and shows `Waiting for the database (another lane is writing)...`. Locked too long, or another database error, still raises.
- An error the betting loop does not handle stops the lane with `STOPPED: internal error: <reason>` in status and `last_error`, and logs the traceback. A crash in any other thread is logged too.
- Only lane 1 runs the hourly bet purge, in batches of 5,000 rows with no `VACUUM` (casino-shared `purge_live_bets`). The startup purge no longer VACUUMs.
- Every connection sets `journal_size_limit` (64 MB), so the WAL file is cut back after each checkpoint that resets it.

**Lanes keep their own stop and pause.**
- `shufflectl stop K` (lanes 2+) marks the lane stopped in the registry and disables its unit. A later `shufflectl start`, `restart`, update or reboot leaves it down. `shufflectl start K` and `restart K` clear the mark and enable the unit.
- `shufflectl start 1` and `restart 1` touch lane 1 only.
- A remote pause (`SIGUSR1`) writes `~/.shuffle_autobot.paused` (lane K: `.laneK.paused`, mode 0600) and resume (`SIGUSR2`) removes it. A daemon reads it once at start, so a restart no longer resumes betting. It is never read or written per bet. shufflectl has no pause or resume verb, so only the signals set and clear it. `shufflectl lane remove K` deletes it.
- `shufflectl reset` stops every running lane before it archives the database, not only when lane 1 runs.
- New `--lane-ids autostart` and `--lane-stopped K on|off`, used by shufflectl.

**Readable config.** `--config-schema` gives each key a plain `title` and a section `group` (Strategy, Game, Bet size, Stops, Restarts, Pacing, Milestones, Account and connection, System), in the order the dashboard's Config page shows them, from one `_CONFIG_LAYOUT` table. Help for the `N:X` fields, `db_write_mode`, `dice_condition` and `strategy_key` says what they do and how to turn them off. No `choice_labels`: config-set takes no strategy or game key here.

**Presets.**
- The config gets a `presets` block: `{name: {key: value}}` (names a-z, 0-9, `_`, `-`, up to 32; at most 50). A preset holds lane settings only; a plain proxy URL is never kept.
- A lane, lane 1 included, may run from a preset: Base, then the preset, then its own overrides, then the bet split. A lane whose preset is gone runs from Base.
- `--config-set`: `preset.NAME.KEY=VALUE`, `preset.NAME.KEY=default`, `preset.NAME=delete` (refused while a lane uses it) and `laneK.preset=NAME|default`. Lanes on an edited preset reload; restart keys wait for each lane's restart.
- `--config-show --json` adds `presets` and `lane_presets`; `--config-set --dry-run --json` adds `presets` rows and lists every lane a preset change moves; `--config-schema` lists `lanes.presets.name_pattern`.
- Base is loaded on its own by `--config-show`, `--config-set` and the wizard, so a lane 1 preset is never written into Base. `--config-show` therefore shows the saved base bet, not lane 1's share under the bet split.
- The wizard's presets use the same block. On first use the old presets file is imported once (lane settings only, a name already in the config wins) and renamed `.imported`.

**Limbo payout scale.** Shuffle's `LimboPlay` sends the payout with 2 decimals, so a saved 1.2346 bet 1.23. `--config-set` now refuses a change that leaves Base, a preset or an enabled lane on Limbo with a payout of more than 2 decimals and names the place: "Lane 10: Limbo takes a payout with at most 2 decimals: use 1.23 or 1.24." A place the change does not touch is left alone. A saved one refuses the start (`START REFUSED`, exit 78, no respawn). Dice keeps 4 decimals.

**Not ported, and why.** Seed rotation (v2.66.0): Shuffle places one bet per request with no server-held auto-bet and no nonce cap. The Martingale growth check (v2.69.0): this bot raises the bet on the exact amount and rounds only when sending, so a 1-unit base at 1.26 still grows (1, 1, 2, 2, 3, ... units).

**Tests**: `tests/test_db_lock_recovery.py`, `tests/test_lane_isolation.py`, `tests/test_config_layout.py`, `tests/test_presets.py`, `tests/test_limbo_payout.py`; ctl lane tests for stop, start, bot start, lane remove and reset. The config contract copies (with their SHA-256) gain `title`, `group` and the preset fields; the `config_show` snapshot has the new help. Version pins updated.

`VERSION` `1.23.0` -> `1.24.0`; shufflectl `1.8` -> `1.9`.

## CLI v1.23.0, shufflectl 1.8 - keep a lane down when Shuffle refuses the token (2026-12-05)

- The start-up check reads the profile itself instead of through the balance read, which swallowed every error, so a token Shuffle refuses no longer passes it.
- Shuffle's `UNAUTHENTICATED` answer now exits 78 with "Login refused" and how to rotate the token. The bot and lane units list 78 in `RestartPreventExitStatus`, so systemd leaves the lane down instead of retrying every 10 s. `shufflectl update` adds the line to existing units once. Other failures still exit 1 and retry.
- `shufflectl benchmark` no longer passes `--yes` to the bot, which refused it.

### Tests
- `tests/test_login_refused.py`: a refused token exits 78 and says what to do, other failures exit 1, no token printed, the unit lines and their update migration, benchmark `--yes`.

## CLI v1.22.0 - vault keys as JSON (2026-12-05)

- `--key-list`, `--key-put`, `--key-rotate` and `--key-delete` take `--json` and then print one `{"v":1,...}` document in WolfBet's shape, for the dashboard's Keys page: each key's id, label, kind, last 4 characters, owner, dates and the lanes using it; a write answers with the key and a note, a delete with its id. Refusals answer `{"v":1,"error":{"code","message"}}` with WolfBet's codes: `invalid_argument`, `invalid_secret`, `key_exists`, `key_unknown`, `key_in_use` (exit 2) and `vault_unavailable` (exit 1). No secret is printed or logged.
- `--key-owner USER` records the dashboard user who owns a key added with `--key-put`.
- Fix: `--key-rotate` keeps the key's owner instead of clearing it.
- Without `--json` the output is unchanged.

### Tests
- `tests/test_cli_json_keys.py`: Rich output against snapshots taken before the change, each document, the owner kept on rotate, every code and exit, no secret printed or logged, the CLI flags.

## CLI v1.21.0 - reads as JSON, config schema and dry run (2026-12-05)

- `--json` now works with `--status`, `--config-show`, `--analytics` (with `--since`, `--until`, `--lane`), `--last-bets N` and `--session-bets ID`, as it did with `--stats` and `--lanes-status`: one `{"v":1,...}` document on stdout in WolfBet's shape, for the dashboard. The contracts are `casino-dashboard/contracts/schemas/shuffle-cli-*-v1.json`.
- shuffle's documents add what WolfBet's lack: the game and the casino's result text on each bet, the game on a session, and `multiplier_target`, `dice_target` and `dice_condition` in the state.
- Config: the bearer token shows only whether it is set and its ends; the proxy and events URL carry no user or password. A lane with its own vault key shows it as `lane_overrides.K.key_ref`.
- Empty and failed reads answer `{"v":1,"error":{"code","message"}}` with WolfBet's codes and exit codes: `state_unreadable` (exit 1), `no_config` (exit 1), `no_database`, `session_not_found`, `invalid_window`. A lane with no state file is `{"running":false,"state":null}`. A read with no database creates none.
- `--config-schema` prints every key `--config-set` accepts as one document: type, choices, min and max (and whether out-of-range input is clamped), aliases, default, whether a running lane reloads it live, whether a lane may override it, and its help text; plus the lane count, split and override rules.
- `--dry-run --config-set KEY=VALUE ...` validates the pairs exactly as a real set does and shows what would change (base keys, values derived from them such as `dice_target`, lane overrides, clamp warnings), writing and signalling nothing. With `--json` it is one document; errors use the codes `credentials_refused`, `invalid_argument`, `invalid_lane_override`, `invalid_value` and `no_config`, with the exit codes the real set uses.
- Fix: `--config-set` now validates every pair before it writes any. A bad base pair after lane pairs (`lane2.maxloss=1 maxloss=abc`) used to save the lane pairs and signal the lane before failing; now nothing is saved and no lane is signalled.
- The terminal output of every command is unchanged, except that an unreadable state file makes `--status` exit 1.

### Tests
- `tests/test_cli_json_documents.py`: terminal output against snapshots taken before the change, each document one valid line with no secret, seeded values, every error code and exit, no database created by a read, contract fixtures equal to the dashboard's.
- `tests/test_config_schema_dry_run.py`: real config-set output against snapshots, schema keys against the config-set tables, choices, clamps and minimums, dry run writes and signals nothing and fails as the real set does, a refused pair after lane pairs writes nothing, the CLI as a subprocess.

## CLI v1.20.0 - dashboard events (2026-12-05)

shuffle can stream what it does to the dashboard's Redis, using the shared event publisher (`casino-shared[events]`). Off by default; with it off, `redis` is never imported and no thread starts.

- `--config-set events_enabled=on events_url=redis://host:6379/0` (or env `SHUFFLE_EVENTS_URL`, which only fills a config without a URL) turns it on. `redis://`, `rediss://` and `unix://` are accepted; anything else exits 2 without echoing the URL and leaves the config file as it was. Both keys apply to all lanes and reload live on SIGHUP (the publisher restarts).
- Streams `shuffle:bets`, `shuffle:state` and `shuffle:lifecycle`, schema `shuffle-events-v1` in the dashboard contracts. A bet event carries the stored bet row (`session_id`, `game`, `amount`, `multiplier_target`, `result_value`, `result_display`, `state`, `profit`, `balance_after`) plus `session_profit`, `total_bets`, `current_streak` and `api_ms`.
- The state event is the state file, sent every 2 s; the state file gains an `events` block (enabled, running, sent, dropped, overflow, connected, last error). Lifecycle events: `start`, `session_open`, `pause`, `resume`, `reload` (proxy and events URL masked), `cycle`, `session_close`, `error`, `stop`.
- The bet path only reserves a queue slot and appends after the bet is saved; Redis down, slow or missing never slows a bet or changes a DB row, and lost events show as seq gaps and in `dropped`. The bet mutation is still sent once and never retried, so a failed publish never places a second bet.
- `--status` shows an Events row; `--events-check` pings the Redis once with a 1 s timeout and prints the URL without credentials.

### Tests
- `tests/test_dashboard_events.py`: bet event against the stored row, Redis failing, a failing publish leaves one bet request per bet, async writer, state and lifecycle events, config keys, status row, events check, contract fixtures (schema and byte copies of the dashboard's; `CASINO_DASHBOARD_DIR` points at another dashboard checkout).
- `tests/test_dashboard_bench_guard.py` (always run): 100k emits under 100 ms with a stuck sender, no garbage left by queued bets, events off never imports `redis`.
- `tests/bench_bet_path.py` (`-m bench` only): bet-path cost with the publisher off, on with a fast, refusing or 1 s Redis.

## TG v1.12.0 - CLI lanes from Telegram (2026-11-26)

- `/lanes` lists every CLI lane with its state, key (label and last 4), session and profit, with one-lane buttons: pause, resume, restart now or at session end, stop, start, remove now or at session end, plus **Key** and **Proxy** on lanes 2+. `/laneadd NAME [from K]` and `/lanerename K NAME` ask first; `/sessions [lane]` pages recent sessions and opens one.
- Owner only (`TG_OWNER_ID`); every change runs this bot's own ctl (argv, no shell, with a timeout) and answers with the ctl's own line. The picker shows saved entries by label and last 4 and never a secret. No dashboard link yet: this bot has no dashboard deployment.
- The commands come from casino-shared 0.13.0 (`shared.tg.lanes`), shared with WolfBet; with an older casino-shared the TG bot stops at start and says to run the ctl's `update`.

## CLI v1.19.0 / shufflectl v1.7 - lanes and sessions as JSON (2026-11-26)

- `shufflectl lanes --json` (`--lanes-status --json`) prints one document, `{"v":1,"lanes":[{"lane","alive","paused","state"}]}`: each registry lane's state file (`null` for a lane that never ran), the shape WolfBet prints. Telegram's lane commands read it.
- `shufflectl stats --json [--lane K] [--since/--until] [--before ID]` prints `{"v":1,"sessions":[...]}`, newest first (20, or 50 for a date window), each with id, lane, times, bets, wins, losses, wagered, profit, currency, balances, strategy, multiplier and base bet. `--before ID` keeps only sessions older than #ID, so a caller can page back.
- Errors come as `{"v":1,"error":{"code","message"}}`: `no_database` (no database file is created) and `invalid_window`.
- `--json` works with `--stats` and `--lanes-status` only, and `--before` with `--stats --json` only; anything else exits 2. Without `--json` every output is unchanged.

## CLI v1.18.0 - every session records its key (2026-11-26)

- Each session row records the vault key its lane bet with (`sessions.key_ref`): the lane's own `key_ref`, else `default`. It is written once at session start, never per bet. Rows from before read NULL and count as the main key.
- Schema: `sessions.key_ref TEXT`, added by an idempotent `ALTER` at start; a second start changes nothing.
- The lane state file carries `key_ref` (the vault id, never the secret), so Telegram can name each lane's key.

## CLI v1.17.0 / shufflectl v1.6 - every lane visible and started with the bot, rolling restart (2026-11-26)

- `shufflectl lanes` lists a registry lane that never ran (no state file yet) as `NOT RUNNING`, so a lane that should bet but doesn't is still seen; a broken state file still reads `unreadable`.
- `shufflectl start 1` and `restart 1` also start the enabled lanes that are not running; running lanes are left alone, and `stop 1` touches no other lane.
- `shufflectl restart --rolling` asks every running lane to restart on its saved config at its own session end; a stopped lane is named with `start it with: shufflectl start K`, and with the bot down it says to start it (exit 1). No unit restarts now.
- `shufflectl update` output is unchanged.

## shufflectl v1.5 - removed lanes leave nothing behind (2026-11-26)

- `shufflectl lane remove K` deletes lane K's state, pid, run and session-end files once its unit stops. Its history stays in the database, and a remove the bot refuses keeps them.
- `lane remove K --after-session` on a stopped lane removes it now (`Lane K is not running, so it is removed now.`): a stopped lane never reaches its session end.
- `restart K --at-boundary` on a stopped lane answers `Lane K is stopped; start it with: shufflectl start K` (exit 1). `--cancel-boundary` still works on it.
- `shufflectl reset` moves the database's `-wal` and `-shm` with it to the archive name, so the new database never reads the old log, and drops every session-end request.

## CLI v1.16.0 / shufflectl v1.4 - what a change costs, restarts at a session end, rolling updates (2026-11-25)

Ports WolfBet's restart classes, pending restarts, session-end restarts and rolling update (WolfBet v2.55.0, v2.56.0, v2.58.0 to v2.60.0), the same code as goated 1.17.0 without the events feed (shuffle has none).

### Restart classes
- Every setting is classed live (a running lane re-reads it), lane (it applies when that lane restarts) or service (shared, every lane restarts). `config-set mult=3` prints `Restart every lane to apply: multiplier_target (shufflectl restart).`; `lane2.loss_mult=3` prints `Restart lane 2 to apply: loss_mult (shufflectl restart 2).`; live changes print no restart line.
- `db_write_mode` is now a service setting: a running lane no longer reloads it, because the bet writer reads it only at start (the note already asked for a restart).

### What a lane waits on
- A running lane lists the saved changes it has not picked up: `shufflectl lanes` shows `Lane 2 waits for a restart: multiplier_target 2.0 -> 3.0 (shufflectl restart 2)`. The token is never listed. The state file carries `pending_restart` and `code_version`.
- The lanes table has a Code column: `new`, `waiting for session end` or `old`.

### Session-end restarts and rolling updates
- `shufflectl restart K --at-boundary` re-executes lane K in place when its session ends; `--cancel-boundary` drops the request; `shufflectl lane remove K --after-session` removes lane K then. With recurring off the restart is dropped and the lane stops as usual. The request (`~/.shuffle_autobot.drain`, `.laneK`, 0600) is read once per session close, never per bet.
- `shufflectl update` asks each running lane to restart on the new code at its session end; betting goes on. `shufflectl update --critical` restarts every lane now, as before.

### Tests
- `tests/test_lane_restarts.py`; `tests/test_shufflectl_lanes.py` (`restart K --at-boundary`, `lane remove K --after-session`, rolling and critical update). Tests that pinned the old restart note, `db_write_mode` as live or the versions updated.

## CLI v1.15.0 / TG v1.11.0 / shufflectl v1.3 - the token in the vault, a lane on its own account (2026-11-25)

Ports WolfBet's key vault and per-lane accounts (WolfBet v2.51.0 to v2.53.0, v2.57.0), the same code as goated 1.16.0 without the device id (shuffle has none). Needs casino-shared 0.11.0; with an older one the CLI prints `casino-shared 0.11.0 or newer is needed: run shufflectl update` and exits 1.

### Token vault
- When lane 1 starts with `--resume` or `--daemon`, it stores the bearer token in the host vault as `default` (`~/.casino-vault/shuffle/default.json`, 0600). Once it reads back equal, `bearer_token` leaves `~/.shuffle_autobot.json`; one 0600 copy stays at `.pre-vault`. Saving the config never writes the token back. If the vault can't be used (`Key vault unavailable: <reason>` in the log), the config keeps its copy. Lanes 2+ only read.
- `shufflectl key list | add ID [--label L] [--kind key|proxy|telegram] | rotate ID | delete ID`. The secret is read through a hidden prompt and goes to the bot on stdin, never in argv, output or the log. A key in use can't be deleted. The Telegram token is only ever `telegram`.
- The Telegram bot reads its token from the vault (`telegram`) first, then `SHUFFLE_TG_TOKEN`.

### A lane on its own account
- A lane may set `key_ref` (a vault key), `currency`, `proxy` (no password) or `proxy_ref` (a vault proxy). `config-set` still refuses `bearer_token` and `token`, with or without a `laneK.` prefix. `currency` can now be set with `config-set` (restart to apply).
- Saving a lane's key, currency or vault proxy restarts only the running lanes it changes: `Lane 3 restarted: its key, currency or proxy changed.`
- A lane whose key or vault proxy is missing logs `Lane 3: key friend-a is not in the vault` and exits instead of betting from another account. `lane3.key_ref=nobody` is refused with `Invalid lane3 override: no key named nobody in the vault`; a lane proxy with a password is refused without being echoed.
- The budget and bet splits count only the enabled lanes on the same key and currency. A vault proxy is never written to the config file.

### Tests
- `tests/test_lane_accounts.py`, `tests/test_shufflectl_lanes.py` (`key` verbs send the secret on stdin only). `tests/conftest.py` points the vault at each test's tmp dir. Lane tests updated where they pinned currency and proxy as lane-forbidden or set the lane count directly for the split.

## CLI v1.14.0 / shufflectl v1.2 - a lanes table, named lanes, one lane at a time (2026-11-25)

Ports WolfBet's lane registry and one-lane verbs (WolfBet v2.48.0 to v2.49.0, wolfctl 3.22 to 3.24), the same code as goated 1.15.0. Needs casino-shared 0.10.0; with an older one the CLI prints `casino-shared 0.10.0 or newer is needed: run shufflectl update` and exits 1.

### Lanes table
- `shuffle.py --lanes-status` prints one row per lane (state, session, uptime, run, profit, equity, bps) and the totals; a Name column appears once a lane has its own name. `shufflectl status` and `shufflectl lanes` already called it, but the flag never existed, so the table was always empty.

### Lanes
- Lanes have an id and a name: `lanes: {split, max, next_id, items: {"<id>": {name, enabled, overrides}}}`. A config with `lanes.count` reads as lanes 1..count, as before; the first lane write keeps one copy at `~/.shuffle_autobot.json.pre-registry` (0600).
- `shufflectl lane add NAME [--from K]` adds one lane (copying lane K's overrides) and starts only it. Ids are never reused.
- `shufflectl lane remove K` stops and disables only that lane: `Lane K stopped. Other lanes keep betting.` Lane 1 holds the base config and can't be removed.
- `shufflectl lane rename K NAME` (or `--config-set laneK.name=NAME`): the running lane reloads and logs `[L3 friend-A]`.
- `shufflectl start|stop|restart K` acts on one lane alone; plain `start|stop|restart` still act on every lane.
- `shufflectl lanes N` starts or stops only the difference and never restarts `shuffle`. With the `bet`/`both` split the running lanes reload their base bet share; `budget`/`both` print `Budget shares update when each lane restarts: shufflectl restart K.`
- The owner limit `lanes.max` (default 10, up to 99): `shufflectl lanes --max N` or `--config-set lanes_max=N`. Lane ids go up to 99.
- New bot flags: `--lanes-status`, `--lane-ids [enabled|all]`, `--lane-add NAME [--lane-from K]`, `--lane-remove K`.

### Tests
- `tests/test_lane_registry.py` (old shape read, `lanes=N` round trip, one-time backup, rename reloads one lane, add/remove, refusals write nothing, limit, ids above 10, `--lane-ids`, Name column, run reset, reload takes the count, the lanes table, an older casino-shared).
- `tests/test_shufflectl_lanes.py` (add starts only the new unit, remove disables only its lane, rename, one-lane stop/start/restart, unknown lanes reach no unit, bad arguments exit 2, `--max`).
- `tests/test_wolfbet_sync_e5_lanes.py`, `tests/test_wolfbet_sync_e4.py` and `tests/test_wolfbet_sync_e7.py` updated for the registry shape, ids up to 99 and the one-lane delta.

## shufflectl v1.1 + installer v1.1 - wolfctl 3.12 operations (2026-11-23)

Mirrors wolfctl 3.12 and WolfBet's installer at CLI v2.37.2, as goatedctl 1.1 does. `shuffle.py` is unchanged; every new command calls a flag it already has.

### Lanes
- `shufflectl lanes [N] [--split none|budget|bet|both]` shows or sets the lane count. Lanes 2..N run as `shuffle-lane@K` and are enabled for boot; lanes above N are stopped and disabled. With the bot stopped, the kept lanes are only boot-enabled, so nothing starts while lane 1 is down.
- `start`, `stop`, `restart`, `start-all`, `stop-all` and `update` act on every lane (`start-all` / `stop-all` keep shuffle's own summary); `status` adds the per-lane table when there is more than one; `monitor K` attaches to lane K.
- The `shuffle-lane@.service` template is written by the installer, and by `shufflectl` when it is missing.

### Statistics
- `shufflectl reset [--yes]` moves `~/.shuffle_autobot.db` to `~/.shuffle_autobot-<timestamp>.db` (never deletes it), removes the live-state files and the run files (`~/.shuffle_run*.json`) so the next start begins at session 1, and leaves the config alone. A running bot and its lanes are stopped, not restarted.
- `shufflectl archives` lists the archived DBs with session counts, date spans and sizes.
- `shufflectl run-reset [--yes]` starts a new run total for the run-wide profit increment and restarts the lanes that were running.

### Health and upkeep
- `shufflectl doctor [--fix] [--yes]` checks the unit file, whether the CLI unit is enabled for boot (`[WARN]` with `systemctl --user enable shuffle`), the venv, the `casino-shared` import, config mode 0600, DB fragmentation and `integrity_check`, the journal, disk space, daemon priority and shufflectl drift. On virtualized hosts the CPU governor advice is `[SKIP]`. `--fix` applies only safe fixes (enable the unit, chmod 600 the config, bet-row cleanup, VACUUM, journal vacuum); privileged ones are printed, never run.
- `shufflectl update` pulls with `--autostash` and lists what it stashed, keeps the pinned requirements install (stops before any restart if it fails), installs the ctl with `install -m 0755`, warns `shufflectl was stale: X -> Y` when the repo copy is newer, migrates `Restart=always` to `on-failure` and adds `Nice=-5` + IO priority to the CLI unit, and restarts the web admin, the Telegram bot and the CLI with its lanes only when they were running.
- `shufflectl refresh` reinstalls shufflectl from the repo copy in the current folder and prints the version change (no pull, no pip, no restart). `SHUFFLECTL_VERSION=1.1` is the value it and `update` compare.
- New pass-throughs: `version`, `config-show`, `config-set`, `cleanup [DAYS]`, `benchmark [N] [--lanes M] [--yes]`, `diagnose`, `last-bets [N]`, `preset NAME`.

### Installer
- The dead `../shared` copy is gone (casino-shared comes from the pinned requirements).
- The CLI unit runs at `Nice=-5` with best-effort IO priority; the lane template is written next to it.
- `systemctl --user enable shuffle` after `daemon-reload`, for boot only (no `--now`): a reboot brings the bot back, and a bot stopped by hand stays stopped.
- shufflectl is installed with `install -m 0755`. Banner text uses plain ASCII dashes.

N/A: `pipeline` (shuffle has no `pipeline_depth`).

**Tests**: `tests/test_wolfbet_sync_e7.py` (55, the ctl run under bash against a temp HOME with stubbed systemctl and python). **421 total passing.**

## CLI v1.13.0 - exit reason, session export and offline backtest (2026-11-23)

Mirrors WolfBet CLI v2.20.0 (export), v2.21.0 (backtest) and v2.37.1 (exit reason), as goated CLI v1.13.0 does. The backtest never calls the GraphQL API.

### Why the bot stopped
- The exit summary has a `Stop reason` row: the final status, or `-` when there is none.
- The daemon logs `DAEMON EXIT  session=N  bets=B  profit=+P  reason=...` after the session is saved and before the last state write, so the saved `status` and the log agree and a stop is never a silent clean exit.

### Export
- `--export PATH [--export-session-id ID]` writes one session (default: the latest). A `.json` path gives `{"session": ..., "bets": [...]}`; anything else gives CSV with the session as `# key: value` lines over the bets table. Files are mode 0600.
- `E` in the TUI exports the current session (default `~/shuffle-session-<id>.csv`).
- `shufflectl export PATH [SID]`.

### Backtest
- `--backtest --simulate N --seed S` bets virtually from shuffle's own 1% edge: win chance `99 / multiplier_target` percent, limbo draws a crash multiplier `0.99 / U`, dice rolls 0-100 against `dice_target`. The same seed gives the same result.
- `--backtest --replay-session ID` replays a stored session's win / loss sequence with the current strategy's bet sizes and multiplier.
- Config comes from `--preset NAME`, else the saved config, else Martingale limbo 2x. The run is in memory on a 1.0 sandbox balance: no API call, no DB write, no run file.
- The live loop's stats update and next-bet code moved into `_record_bet_outcome` and `_next_bet_after`; the live loop and the backtest both call them, so the maths cannot drift. Stop conditions use the same `should_stop`.
- `shufflectl backtest [args]`.

N/A or not ported: WolfBet's Rich-panel session summary (the existing summary table carries the stop reason instead); recurring restarts inside a backtest (a stop ends it); WolfBet's later `--json` export report and multi-session backtest.

**Tests**: `tests/test_wolfbet_sync_e6.py` (24). **366 total passing.**

`VERSION` `1.12.2` -> `1.13.0`.

## CLI v1.12.2 - the base bet you set is the base bet it bets (2026-11-23)

Mirrors WolfBet CLI v2.37.2. A base saved while the bot ran never reached it, a restart re-inflated a new base by every bump earned on the old one, and `--config-show` could not show what the daemon was betting.

### A saved base reaches the running daemon
- `base_bet` is live over SIGHUP, so `--config-set basebet=...` and the wizard's save apply at once and no longer list it under "need a full restart".
- A base change drops the run's bumps, records the new base and re-anchors the next milestone one step above the run's current profit, so the next bump needs fresh profit. The current bet resets to the new base.
- A change is judged against this lane's configured base, not the live bumped one, so an unrelated reload (`--config-set maxloss=5`) keeps the bumps. WolfBet compares against the live base, which drops the bumps on any reload after a bump; that differs here on purpose.

### Bumps belong to the base they were earned on
- The run file stores `base`. On start, bumps earned on another base are dropped with a `RUN base changed` warning and the milestone re-anchors above run profit; on the same base they apply as before.
- A run file written before this version keeps its bumps once and adopts the current base.

### The screen shows the live value
- `--config-show` marks the `base_bet` row `0.00005805  (live 0.00006534, +729 bumps)` when a running daemon bets a different base.
- `shufflectl start` on an active unit says `CLI bot was already running - nothing restarted.` with the `shufflectl restart` hint.

N/A: WolfBet's auto-bet restart after a base change (no server-side auto-bet here). Known interaction, unchanged: with `basebet_pct > 0` the base is recomputed from the balance, so a hand-set base is transient there. No schema change; the Telegram bot is unchanged (it already keys bumps to their base).

`VERSION` `1.12.1` -> `1.12.2`.

## Security hotfixes: web, Telegram and limits (2026-11-15)

### Web admin
- `SHUFFLE_WEB_SECRET_KEY` and `SHUFFLE_WEB_ADMIN_PASS` must be non-default (32+ bytes, 12+ chars); the app exits before binding.
- The installer generates the secret, prompts for or generates the password, writes `.env` with `printf` at 0600, refuses a weak existing `.env`, and always binds uvicorn to `127.0.0.1`.
- Login lockout and single-use Telegram links are wired through the shared auth router.
- Every `/api/users/{user_id}/...` route uses `require_user_access`.
- `web/bot_db.py` exports the bound `_connect_ro(user_id)`, so the live session socket resolves.
- The admin user page renders this service's secret keys as `hidden`.

### Telegram
- `/update` answers only to `TG_OWNER_ID`, with no fallback id and a startup warning when it is missing; the launcher is an argv list for `systemd-run` with validated paths and a 0600 log under the data dir.
- `/set` and `/tweak` reject `nan` and `inf` for every numeric parameter, and the CLI config-set path uses the same check.

### Updates
- `shufflectl update` installs the pinned requirements and stops when the install fails.

### GraphQL retry
- `_gql_post` retries only reads. `api_place_bet` and the TG client pass `idempotent=False`, so a connection reset after the server accepted a bet raises instead of sending a second one.

**Version**: see the module constants; `casino-shared` pinned to the dashboard branch.

## TG v1.10.0 - Run-wide profit increment (2026-11-15)

Follows WolfBet TG v1.21.0, which added `profit_increment_scope` (`piscope`) to Telegram after the CLI release. Uses `shared.core.run_increment` from casino-shared 0.3.0. GraphQL documents, string amounts and `windowId` unchanged.

- **Scope** - `profit_increment_scope` = `session` (default, unchanged) or `run`: profit = the user's sessions since the run started plus the current one, so a large threshold is reached across many cycles. Set with `/set piscope session|run` or `/tweak piscope`; a bad value replies "piscope must be `session` or `run`." A `/tweak` change applies to the next session.
- **One run per user** - `run.json` in the user's data dir, shared by every slot. Bumps are written under a per-user lock that keeps the highest count any slot wrote, so two slots cannot drop each other's bump; `_run_sync` after each periodic save adopts the other slots' profit and bumps.
- **Lifecycle** - a run starts at the first session; `_run_base_origin` (the base before any bump) travels through recurring restarts and resume snapshots, so the bumps are applied exactly once, as `origin + bumps x increment`. A run file pointing past the bot's last session (stats reset) starts a new run. Turning `pi` / `pt` to `none` / `off` / `0` ends the run; turning it back on starts a fresh one.
- **Display** - `/status` shows `Profit bump ... run profit` and a `Run profit` line (since #N, k bump(s)).
- **Reset** - `/runreset` refuses while a session or a scheduled restart is active, then asks for a confirmation button; the next `/bet` starts a new run from the configured base bet.
- N/A: the auto-bet UUID restart on a bump (no server-side auto-bet).
- Tests: `tests/test_wolfbet_sync_e10.py` TG half. `test_portability_v1.py` pins 1.10.0.

`tg/VERSION` `1.9.0` → `1.10.0`.

## CLI v1.12.0 - Run-wide profit increment (2026-11-15)

Mirrors WolfBet CLI v2.37.0 (`profit_increment_scope`, `0b7e71a`). Uses `shared.core.run_increment` from casino-shared 0.3.0. TG changed in the same release (its own entry). GraphQL documents, string amounts and `windowId` unchanged.

- **Scope** - `profit_increment_scope` (alias `piscope`) = `session` (default, unchanged) or `run`. Wizard asks after the increment prompts; `--config-set piscope=...` validates and needs a restart; `--config-show` shows it.
- **Merged check** - one `_check_profit_increment()` replaces the inline bump block. Scope `session` behaves exactly as before, including the per-cycle milestone reset.
- **Run file** - `~/.shuffle_run.json` (`SHUFFLE_RUN_PATH`), per lane as `.laneK.json`: `{first_session, started_at, bumps}`. On start the bumps are restored on top of the loaded base bet, the finished sessions' profit comes from the `sessions` table of that lane, and the next milestone is `(bumps + 1) x threshold`. A file past the bot's last session (stats reset) starts a new run. A recurring cycle keeps the milestone and adds the closed session's profit.
- **Off** - `pi` / `pt` at `none` / `off` / `0` remove the run file at start and on SIGHUP reload; re-enabling starts a fresh run on the current session.
- **Display** - `--status` adds a `Run Profit` row (since #N, bumps, next at X); the monitor segment reads `RunMs` in run scope.
- **Reset** - `--run-reset [--lane K]` deletes the run file(s); the next start begins a new total. `shufflectl run-reset` is not part of this change.
- N/A: the auto-bet UUID restart on a bump (no server-side auto-bet).
- Tests: `tests/test_wolfbet_sync_e10.py` CLI half. `test_portability_v1.py` pins 1.12.0.

`VERSION` `1.11.0` → `1.12.0`.

## CLI v1.11.0 — Lane split minimum bet (2026-11-15)

Completes WolfBet CLI v2.36.0 (`lane_split`, `6174b96`) with the shuffle adapt from backlog Epic 9. The rest of v2.36.0 shipped in 1.10.0. TG unchanged. GraphQL documents, string amounts and `windowId` unchanged.

- **Minimum bet** — in `bet` / `both`, a split `base_bet` or `basebet_pct` bet below shuffle's minimum (0.001) now stays full, with a warning in the log. Before, it was divided and then raised to 0.001 at bet time. Same on load and on SIGHUP reload; an untouched full bet is still saved as is. A lane's own `base_bet` override is never divided. Uses `lane_config(..., min_bet)` and `split_base_bet` from casino-shared 0.3.0.
- **No default change** — shuffle 1.10.0 already shipped `lane_split=none` as the default, so lanes never had the always-on v2.35.0 budget guard here. The budget stop applies only with `lane_split=budget` or `both`, as before.
- N/A: nothing new.
- Tests: `tests/test_wolfbet_sync_e9.py` (13). `test_portability_v1.py` pins 1.11.0.

`VERSION` `1.10.0` → `1.11.0`.

## CLI v1.10.0 — Parallel lanes (2026-11-14)

Mirrors WolfBet CLI v2.35.0 (parallel lanes) and v2.36.0 (`lane_split`), ported from WolfBet `6174b96` (the code wins over the CHANGELOG). Uses `shared.core.lanes` (casino-shared 0.2.0). TG unchanged. GraphQL documents, string amounts and `windowId` unchanged.

- **Lane identity** — `--lane K` (1-10) is applied before any command, so `--status`, `--stop`, `--monitor` and `--diagnose` act on that lane. Lanes 2..N use `~/.shuffle_autobot_live.laneK.json` and `~/.shuffle_autobot.laneK.pid`, and their log lines carry an `[LK]` prefix. Config file, stats DB and log file are shared. Lane 1 keeps today's paths, log format and `shuffle` unit. Monitor `S` stops `shuffle-lane@K` for lane K > 1 (the unit template ships in E7). A bad `--lane` still exits 1.
- **Sessions** — each new `sessions` row records its `lane`.
- **Lane split** — `lanes.split` = `none` (default: full bet, no budget), `budget` (each lane may risk balance ÷ lanes), `bet` (base bet and `basebet_pct` ÷ lanes) or `both`. With a budget, the lane's share is balance ÷ lanes at bot start. Lane equity = share + the lane's closed cycles + the current session profit. When the next bet is larger than the equity, the lane stops with `Lane budget exceeded (…)`; this reason never restarts. The chain-depth warning uses the share. The state file writes `lane`, `lanes_count`, `lane_split`, `lane_share` and `lane_equity`.
- **Per-lane overrides** — `lanes: {count, split, overrides: {"K": {…}}}` in the config. Load and SIGHUP reload merge lane K's overrides and the bet split over the base config. A lane's own `base_bet` override is never divided, and a split bet that rounds to 0 stays full. `save_config` keeps the `lanes` block and writes the full bet while the split bet is untouched. Lanes 2..N never write the config.
- **`--config-set`** — `lanes=N`, `lane_split=MODE`, `laneK.key=value`, `laneK.key=default` (also `unset` / `inherit`). Lane values pass the same `_apply_mutation` checks; derived fields come along (e.g. `dice_target` for `multiplier`). These keys are refused per lane: `bearer_token`, `currency`, `game`, `proxy`, `purge_days`, `db_write_mode`. A refused key or bad value exits 2 and leaves the file as it was. Edited lanes get SIGHUP; a base `--config-set` also signals every running lane. `--config-show` prints `Lanes: N  split: MODE` and each lane's overrides.
- **Start stagger** — lane K waits `(K-1)·2 s` before its first bet.
- **`--benchmark N --lanes M`** — the read-only `GetMyProfile` probe at 1..M concurrent clients, each with its own client (as each lane process has). Prints req/s, scaling, p50, ok and 429 per count, then `recommend_lanes` (each added lane must gain ≥ 30 %, no 429s).
- **Service note** — every lane is its own process with its own curl_cffi (or requests) client, and `windowId` is generated fresh per Limbo bet. So lanes share no client state and need no lock.
- N/A: soft pacing (no quota headers; each lane keeps the 429 / Retry-After backoff), the `/auto/start` lock (no server auto-bet), `pipeline_depth` (no pipeline), ratelimit-header columns in the lanes benchmark. `--lanes-status`, `shufflectl lanes` and the `shuffle-lane@.service` template are E7. With `--preset` the lanes block is not read (lanes run with `--resume`).
- Tests: `tests/test_wolfbet_sync_e5_lanes.py` (53). The "two lanes" tests run each lane with its own state, one after the other, on one shared fake account: `state` is module-global, one lane per process. `conftest.py` sandboxes the lane-1 base paths and restores the log formatter; `test_portability_v1.py` version pin; the E5 argparse test accepts `lanes`.

`VERSION` `1.9.0` → `1.10.0`.

## CLI v1.9.0 — Observability, retention, proxy, async writer, live editing (2026-11-14)

Mirrors WolfBet CLI v2.17.0 (API / cycle / efficiency metrics), v2.18.0 (wizard Step 5b + preset keys), v2.19.0 (`T` tweak + `_apply_mutation`), v2.22.1 / v2.32.1 (`_check_risky_config` incl. chain depth), v2.25.0 (`--config-show` / `--config-set` / `--version`), v2.26.0 (proxy, `purge_days`, `--cleanup`), v2.26.1 (`--benchmark` / `--diagnose`), v2.27.0 (async bet writer), v2.28.1 (monitor footer hints, systemd-aware stop) and v2.30.3–v2.30.5 (windowed metrics). TG unchanged. GraphQL documents, string amounts and `windowId` unchanged.

- **Metrics** — every bet request is timed (`_record_api_ms`) and every full loop iteration is timed (`_record_cycle_ms`). API last / p50 / p99 / avg / peak, on-target % (with a bet delay), cycle p50 / p99 / mean over 500-sample windows, overhead, recent BPS (1000 / cycle mean), theoretical max BPS and efficiency. Shown on two new dashboard rows and in `--status`, and written to the state file (`api_*_ms`, `cycle_*`, `bets_per_second_recent`, `efficiency_pct`, `theoretical_max_bps`, `db_writer_*`, `purge_days`, masked `proxy`).
- **`--benchmark [N]`** — N (default 20, clamped 3-200) read-only `GetMyProfile` queries through the betting session (same proxy and TLS impersonation). Prints min / p50 / mean / p99 / max / ok, theoretical BPS and the shared `benchmark_verdict` (`casino_name="Shuffle"`). No bets, no DB writes. The query string is now the module constant `_PROFILE_QUERY`, shared with `api_get_balances`.
- **`--diagnose`** — bottleneck analysis from the state file only: actual / recent / theoretical BPS, efficiency (`>100%` when the window runs ahead), cycle median / p99, the api + overhead + delay breakdown, the DB writer line, the top blocker and advice.
- **Retention** — `purge_days` (1-30, default 3). The startup purge and `--cleanup [DAYS]` use `cleanup_old_bets`: they delete the bet rows of ended sessions and keep the session rows. An hourly `Retention` thread runs `cleanup_live_bets`.
- **Proxy** — `proxy` config key (`http://`, `https://`, `socks5://`; `off` clears it), checked with `shared.core.net.validate_proxy`. `_create_http` sets `.proxies` on the curl_cffi or the requests session. So the client that `_gql_post` recreates after a connection reset keeps the proxy. A bad saved proxy is dropped with a warning. The proxy is applied on load, on `--config-set` / tweak, and on SIGHUP reload, and always shown masked.
- **Async bet writer** — `db_write_mode` `async` (default) or `sync`. The writer thread batches up to 32 rows or 0.1 s into one commit. When the 1000-row queue is full, the row is written synchronously, so no row is lost. The queue is drained before the session save on SIGTERM, daemon exit and TUI exit. A mode change takes effect on the next start.
- **Live editing** — `T` hotkey opens the runtime tweak prompt (`param value`, WolfBet aliases plus `multiplier` / `mult` → `multiplier_target`; on dice the target is re-derived). `--config-show` (token and proxy credentials masked), `--config-set KEY=VALUE…` (refuses `bearer_token`, prints `old → new` and clamp warnings, lists restart-only keys, sends SIGHUP to a running daemon), `--version`, and a help epilog with examples. Wizard Step 5b (optional): recurring, delays, streak reset, `basebet_pct`, streak tuples, milestones. The confirm step shows `_check_risky_config` heads-ups, with WolfBet keys remapped to shuffle's: Martingale-style = `2` / `6`, rules = `7`. `proxy`, `purge_days` and `db_write_mode` are in the config, preset, live-reload and tweak key lists.
- **Monitor** — a second footer line points at `--config-set` and `shufflectl stats / analytics`. `S` runs `systemctl --user stop shuffle` when the daemon runs in the `shuffle.service` cgroup, so `Restart=` can't respawn it; otherwise it sends SIGTERM.
- N/A: the rate-limit row and its advice (no quota headers), `/auto/start` quota, pipeline depth, auto-bet UUID clearing and `_derive_bet_value` (no server-side auto-bet; a `base_bet` change applies to the next bet). `--benchmark --lanes` and lane shares are. The `shufflectl` pass-throughs for these commands are E7.
- Tests: `tests/test_wolfbet_sync_e5.py` (74); `test_portability_v1.py` version pin.

`VERSION` `1.8.0` → `1.9.0`.

## CLI v1.8.0 — Stats windows, durations, analytics, lane filter (2026-11-14)

Mirrors WolfBet CLI v2.23.0 (`--analytics`), v2.30.9 (`--stats --since/--until`), v2.31.0 (date-range analytics), v2.33.0 (time-of-day window fix), v2.33.1 (wins / losses per session), v2.34.0 (durations, time span, run time) and the v2.35.0 stats / analytics lane filter. TG unchanged. GraphQL documents, string amounts and `windowId` unchanged.

- **Window fix** — `--since` / `--until` use `shared.core.stats.stats_date_window`: `--since "2026-11-13 14:00"` now starts at 14:00 instead of matching the whole day (`' ' < 'T'`), a bare `--until` date runs to `23:59:59.999999`, and a bad bound prints `Invalid --since/--until "…"` and no rows. The local `_stats_date_window` is gone.
- **`--stats` totals** — `Sessions: N  (first → last)`, `Time Span … Bet Time …` (span includes the gaps between cycles, bet time does not; `fmt_duration` format `1mo 2d 3h 4m 5s`), `Wins/Session: Max N Avg N.N`, `Losses/Session: Max N Avg N.N`. All honour the window and lane.
- **New `--analytics [--since --until --lane K]`** — Overall panel (sessions, time range, time span, bet time, sessions in profit / loss, bets, win rate, wagered, P/L, best / worst session), By game (game labels), By strategy, By lane (only when the window has 2+ lanes), Top 5 best / worst sessions. Reads only `sessions`.
- **Lanes** — new `--lane K` (1-10) filters `--stats` / `--analytics` on `sessions.lane` (old rows count as lane 1); session headers show `[LK]` for lane 2+. `init_db` adds `sessions.lane` idempotently (`ensure_sessions_lane`), also when `--stats` / `--analytics` open an older DB. Running lanes is not here yet: every new row is lane 1.
- **Run time** — the dashboard header shows `Run …` (time since the first cycle started, never reset across cycles); `--monitor` shows it from `run_uptime_sec` and omits it for older state files; `--status` gains a `Running for` row.
- **`shufflectl analytics`** pass-through (args forwarded, like `stats`).
- N/A: none; every item maps to shuffle's `sessions` table, which has the same columns as WolfBet's.
- Tests: `tests/test_wolfbet_sync_e4.py` (18); `test_portability_v1.py` window tests moved to the shared helper (until bound `T23:59:59.999999`) and version pin.

`VERSION` `1.7.0` → `1.8.0`.

## CLI v1.7.0 — Session cycles, streak reset, live reload (2026-11-14)

Mirrors WolfBet CLI v2.16.0 (recurring, streak delays, `streakbet_loss`, `basebet_pct`, milestones), v2.25.3 (`recurring_delay`), v2.28.2 (config persistence), v2.28.3 (SIGHUP reload), v2.28.4 (uptime freeze), v2.30.1 / v2.30.7 (`next_profit_milestone`, `Ms` window), v2.30.6 (delay cap), v2.32.0 (streak reset) and v2.32.1 (insufficient balance terminal). TG unchanged. GraphQL documents, string amounts and `windowId` unchanged.

- **Recurring cycles** — with `recurring` on, a stop on profit target / max bets / max wins (profit ≥ 0) closes the `sessions` row, pauses `recurring_delay` s (default 60), then opens a new row with fresh counters and streaks. The bumped `base_bet` is kept; `next_profit_milestone` re-arms from `profit_threshold`. Loss, balance-floor and insufficient-balance stops never restart. The pause stops early on `q` / SIGTERM and then opens no new row.
- **Streak reset** — `streak_reset_losses` N (0 = off) stops on the first win after N+ losses while profit ≥ 0 and restarts after `streak_reset_delay` s (default 600), **even when `recurring` is off**.
- **Streak pacing and sizing** — `streak_delay_loss` / `streak_delay_win` / `streak_delay_bets` ("N:sec") pause before the next bet; `streakbet_loss` ("N:mult") scales the next bet on every N-th loss in a row (never below `base_bet`); `basebet_pct` sets `base_bet` to that share of the balance every 10 bets; `milestone_bets/wins/losses/profit` log and show a milestone.
- **Uptime** — `uptime_sec` freezes at the last bet during a cycle pause, and `ended_at` uses that time, so bet time excludes the pause. New state-file fields: `run_uptime_sec` (never resets), `pause_remaining_sec`, `pause_total_sec`, `recurring`, `recurring_delay_sec`, `streak_reset_*`, `next_profit_milestone`. Dashboard and `--monitor` show `◐ PAUSED left/total`.
- **CFG row** — fix: `Ms` read `last_profit_milestone`, which was never set, and `Rec` never showed because the state file never wrote `recurring`. `Ms` now shows progress inside the current bump window from `next_profit_milestone`; new `SR nL→Ss` segment.
- **Persistence** — every key above is in the config file and presets; streak tuples are stored as `"N:X"` (null when off). `recurring_delay` and `streak_reset_delay` are clamped to 0..86400 on load and reload, with a message.
- **SIGHUP** reloads the live-safe keys (stops, pacing, recurring / streak reset, milestones, profit ramp, rules) without touching the session, counters or the bet ladder; other changed keys are logged as needing a restart. SIGUSR1 / SIGUSR2 pause / resume unchanged.
- **Fix: insufficient-balance match** — any API error containing "balance" stopped the bot as insufficient. It now matches "insufficient" only. Insufficient balance stays terminal: no recurring or streak-reset restart.
- N/A: server auto-bet UUID clearing and the mid-chain auto guard (no server auto-bet), `--pipeline`, lanes (E5). The `martingale_chain_depth` warning lands with `_check_risky_config` (E5). No wizard step yet for the new keys (WolfBet Step 5b, E5): set them in the config file and send SIGHUP.
- Tests: `tests/test_wolfbet_sync_e3.py` (25); `test_portability_v1.py` version pin.

`VERSION` `1.6.1` → `1.7.0`.

## TG v1.9.0 — Streak reset, delay caps, analytics window (2026-11-14)

Mirrors WolfBet TG 1.20.0: v2.30.6 (delay cap), v2.32.0 (streak reset), v2.32.1 (insufficient balance terminal), v2.33.0 (time-of-day window). CLI unchanged. GraphQL documents unchanged.

- **Streak reset** — `/set srloss N` (alias `streakreset`, `off` to disable) stops the session on the first win after N+ consecutive losses, only while profit ≥ 0. The bot then starts a new session (new `sessions` row) after `/set srdelay S` (alias `streakresetdelay`, default 600 s, 5–86400), **even when `recurring` is off**. Live `/set srloss|srdelay` carries into the next cycle; the bumped `base_bet` is kept and `next_profit_milestone` re-arms from `profit_threshold`. The streak is recorded where the win/loss is decided, before the bet is queued and before the profit-increment step. Uses `shared.core.session_rules` (`record_outcome`, `streak_reset_triggered`, `STREAK_RESET_REASON`).
- **Delay caps** — `/set recdelay` and `/set srdelay` clamp to 5..86400 and tell you when they clamp. A saved `recurring_delay` above 24 h is capped at the restart.
- **`/tweak`** gains `srloss` (live on the running engine) and `srdelay` / `recdelay` (saved; apply at the next stop).
- **`/config`, `/status`, stop message** show `Streak reset … / SR nL→Ss` when set; `/help` lists the keys; web settings page lists `streak_reset_losses` / `streak_reset_delay`; both keys are in `CONFIG_KEYS` (presets) and the `/resume` snapshot.
- **`/analytics`** builds its window with `shared.core.stats.stats_date_window`: `/analytics 2026-11-13 14:00` now starts at 14:00 instead of matching the whole day (`' ' < 'T'`). A time token after a date joins it, since Telegram splits on spaces. Bad bounds print the usage.
- **Fix: insufficient-balance match.** The GraphQL `errors` path and the `ConnectionError` path stopped the session on any message containing "balance" (`"insufficient" or "balance"`), the same bug as goated. They now match "insufficient" only, so e.g. a currency error no longer ends the session as insufficient. Insufficient balance stays terminal: no recurring or streak-reset restart. (The CLI has the same match; fixed in its E3 story.)
- N/A for TG: none of the v2.32.0–v2.33.0 TG items depend on WolfBet-only API features.
- Tests: `tests/test_wolfbet_sync_e2.py` (28); fake gains `api_error_balance`. `test_portability_v1.py` version pin and the `/analytics` source check updated for the shared helper.

`tg/__init__.py` `1.8.1` → `1.9.0`.

## CLI v1.6.1 / TG v1.8.1 — casino-shared over HTTPS (2026-11-13)

Mirrors wolfbet v2.16.11 (casino-shared dependency installs over HTTPS). No bot behaviour change.

- **`requirements.txt`, `web/requirements.txt`: `casino-shared` via `git+https://github.com/snad1/casino-shared.git` instead of `git+ssh://`.** The repo is public, so pip fetches it anonymously; fresh servers no longer need a GitHub SSH key to run `install.sh`.
- **`shufflectl update`** reinstalls casino-shared from the same HTTPS URL (it used `git+ssh` too).
- **Pinned to casino-shared `v0.2.0`** (`@v0.2.0`): the WolfBet sync helpers (`shared.core` session rules, stats, diagnostics, net, lanes and `sessions.lane`). `shufflectl update` still reinstalls the latest `main`, as `wolfctl` does.

`VERSION` `1.6.0` → `1.6.1`. `tg/__init__.py` `1.8.0` → `1.8.1`.

## CLI v1.6.0 / TG v1.8.0 — Date-range filters (2026-08-15)

Mirrors wolfbet v2.30.9. Both surfaces now filter analytics to a date window.

- **CLI `--since` / `--until`** (standalone parser args, used with `--stats`) — bare `YYYY-MM-DD` or full ISO timestamps; a bare `until` is extended to end-of-day so the day is inclusive. Shared helper `_stats_date_window()` builds the WHERE clause; both the session list (limit 50 when filtering, 20 otherwise) and totals honor the window. Headers show the window and switch to "Range Totals".
- **`shufflectl stats`** now forwards extra args — `shufflectl stats --since 2026-08-01 --until 2026-08-15` works.
- **TG `/analytics [SINCE] [UNTIL]`** — all 5 queries (lifetime, by-game, by-strategy, top-5 best/worst) honor the window; header shows `Range analytics` + window label. `>2` args prints a usage hint. `/help` updated.

`VERSION` `1.5.0` → `1.6.0`. `tg/__init__.py` `1.7.0` → `1.8.0`. Tests: 21 → 27.

## CLI v1.5.0 / TG v1.7.0 — WolfBet hardening subset ported (2026-07-19)

Same portable subset as cryptogames + duckdice v1.5.0. No bet-loop change.

- **SQLite PRAGMAs** on both CLI `_db_conn` and TG `_get_conn` (synchronous=NORMAL, busy_timeout=5000, cache_size=-32000, temp_store=MEMORY).
- **`Restart=on-failure`** in `install.sh` for both units.
- **Uptime pause bookkeeping** — `session_bet_ended_at` + `session_pause_started_at`; `pause()`/`resume()` freeze/clear; `get_status()` uses frozen bet-end; `_db_save_session(final=True)` writes frozen `ended_at`. Emits `uptime_sec` + `pause_remaining_sec` on the status dict.
- **Live monitor** — real sparkline preserved (v1.4.0 behaviour); new config-progress row `CFG …` (Ms/MaxP/MaxL/MaxB/MaxW/MinBal/Rec) added immediately after it. `bets_avail` budget adjusted from `term_h - 10` to `term_h - 11`.
- **State-file monitor** — old placeholder `" P/L —"` replaced by the same config-progress row.
- **Both monitors** share `_build_config_progress_row(d)` + `_pct_color()` — green <80%, yellow ≥80%, bold_red ≥95%; fallback `CFG — no goals set` when nothing armed.
- **TG `/diagnose`** + **TG `/analytics`** + `/help` entries.
- **First tests**: `tests/test_portability_v1.py` — 21 tests.

`VERSION` `1.4.0` → `1.5.0`. `tg/__init__.py` `1.6.10` → `1.7.0`. `shufflectl` unchanged.

## v1.6.10 — `/status` speed block trimmed (2026-06-17)

### Changed

- **Removed `Overhead` line** from the `/status` speed block — rarely actionable at a glance, adds noise.
- **`API stable` and `Efficiency` now render only when `bet_delay > 0`.** With no delay set, the theoretical-max reference is meaningless and median-vs-target has no target — both lines were pure clutter. When the user does set a delay, both lines render as before.

## v1.6.9 — Session-ended notification: green ✅ on profit, red 🛑 on loss (2026-06-17)

### Changed

- **`Session #X ended` notification now leads with `✅`** when the session ended with `profit >= 0`, keeping `🛑` for `profit < 0`. Previously every stop-notification opened with `🛑` regardless of outcome — a `max_profit` hit still triggered a red-icon push. Leading emoji is now driven by the sign of `s["profit"]`; every other line is unchanged.

## v1.6.8 — Fix: `/status` rendering as plain text — `bet_delay` opened an unclosed italic entity (2026-06-17)

### Fixed

- **`/status` rendered as PLAIN TEXT** (literal `*Session #X*`, `*Balance*`, `` `…` `` visible) because the v1.6.7 fallback was firing every invocation. Root cause: the literal token `bet_delay` on the "API stable" line sat OUTSIDE any code span — Markdown V1 read the `_` as the start of an italic entity, never found the closing `_`, and rejected the message. Renamed to `bet delay` (space, not underscore) — same meaning, no Markdown bomb. The v1.6.7 fallback remains in place as the safety net.

## v1.6.7 — Fix: `/status` silently failing on Markdown parse error (2026-06-17)

### Fixed

- **`/status` returns nothing in Telegram** when a rule description or engine status string contains an unbalanced Markdown character. `format_status` wraps user/external strings inside Markdown V1 code spans (`` `…` ``); a stray backtick splits the entity and Telegram silently rejects the message. Fixed at the render boundary — `_safe_code(s)` escapes backticks in the two leaky fields (rule descriptions, trailing engine status). Added `safe_reply_markdown(...)` wrapper for `/status` and `/monitor`; enhanced `_safe_send` and the monitor-refresh `edit_text` paths to retry as plain text on parse-error `BadRequest`. The user always sees the message; technical detail is logged server-side only.

## v1.6.6 — Fix: SQLite cross-thread error in _get_conn (defensive) (2026-06-17)

### Fixed

- **`DB flush_bets failed: SQLite objects created in a thread can only be used in that same thread.`** — `_get_conn` now opens directly with `sqlite3.connect(..., check_same_thread=False)` instead of via shared `db_connect`, so a stale pip-installed casino-shared can't reintroduce the bug.

## v1.6.5 — API stable: median + on-target % (2026-06-17)

### Added

- **`API stable: Xms median / Y% on-target`** — median = typical API time (unbiased by spikes); on-target % = bets where API ≤ bet_delay. Explains the Efficiency ceiling.

## v1.6.4 — Efficiency % indicator (2026-06-17)

### Added

- **`Efficiency: X%`** on the dashboard — bot's actual recent bps as a % of the theoretical max (= 1 / max(bet_delay, api_avg)). Single number that answers "is the bot at peak?".

## v1.6.3 — API peak time on the dashboard (2026-06-17)

### Added

- **`API: X last / Y avg / Z peak`** — third field tracks the slowest single API response observed this session.

## v1.6.2 — Cycle metric: full per-bet time (bps reciprocal) (2026-06-17)

### Added

- **`Cycle: Xms/bet`** on the dashboard — exp-smoothed time between consecutive bet starts. This is the bps reciprocal (`Cycle × bps ≈ 1000`), shown inline as `(1000/385 = 2.60 bps)`. Complements `Overhead` (post-API processing only) — `Cycle` is the honest end-to-end number.

## v1.6.1 — Per-cycle overhead diagnostic + get_status() cache (2026-06-17)

### Added

- **`Overhead: Xms/bet`** on the dashboard — exp-smoothed time per bet OUTSIDE of `bet_delay` and the API call. Healthy = ~5–15ms; 50ms+ = investigate.
- **`get_status()` cache (250ms TTL)** — eliminates the brief per-second bucket dip at milestones.

## v1.6.0 — Sliding-window BPS + non-blocking SQLite writes (2026-06-17)

### Added

- **`Now` bps (sliding 60s window)** alongside the existing cumulative `Avg` — dashboard now shows both.

### Changed

- **DB writes no longer block the event loop.** `_flush_bets`, `_db_save_session`, and `cleanup_live_bets` now run via `asyncio.to_thread`. Inline batch-size flush trigger removed. Shared `db_connect` now opens with `check_same_thread=False`.

Result: multiple concurrent sessions scale closer to single-session throughput.

## v1.5.0 — Auto-revive: systemd retry-forever + external stall watchdog (2026-06-17)

### Added

- **`Restart=always` + `StartLimitIntervalSec=0`** on both CLI and TG bot services.
- **External stall watchdog timer** — `shuffle-tg-watchdog.timer` fires every 2 min; if `/tmp/shuffle-tg.heartbeat` is older than 180s, restarts `shuffle-tg`.
- **Heartbeat task** — `_heartbeat_loop()` writes the heartbeat file every 30s from `post_init`.

If the bot crashes, systemd brings it back in 10s. If it stalls, the watchdog brings it back within ~3 min. No more SSH-and-restart.

## v1.4.6 — /update cd's into repo dir before running ctl (2026-06-11)

### Fixed

- **/update failed with "No shuffle.py in current directory"** — `systemd-run` spawns bash with cwd=/. Now `cd /root/shuffle && shufflectl update` is the bash command. Override via `BOT_REPO_DIR` env var if your layout is different.

## v1.4.5 — /update reports real errors + writes update log (2026-06-10)

### Fixed

- **/update silently failed when systemd-run errored** — Previous `subprocess.Popen` with `stderr=DEVNULL` swallowed failures. Now uses `subprocess.run --no-block` synchronously, captures stdout/stderr, surfaces real errors to Telegram. Update output goes to `/tmp/shufflectl-update.log` so you can review what happened: `cat /tmp/shufflectl-update.log`.

## v1.4.4 — /update Telegram command for self-update (2026-06-10)

### Added

- **`/update` Telegram command (owner-only)** — Pull latest code from git, copy files, reinstall `casino-shared`, restart the bot. Equivalent to running `shufflectl update` over SSH, but triggered from Telegram. Owner gate via `TG_OWNER_ID` env var (defaults to your user ID if unset). Implementation spawns `shufflectl update` via `systemd-run --user --collect` so the update survives the bot getting killed by the restart.

## v1.4.3 — Remove 5-session concurrency limit (2026-05-12)

### Changed

- **Unlimited concurrent sessions per user** — `MAX_SESSIONS = 5` cap removed from `/bet` and from the recurring-restart path. Users can now run as many concurrent sessions as they want (limited only by the casino's own API rate limits, which are shared across sessions).

## v1.4.2 — bet_delay is a minimum-interval, not a sleep-before (2026-05-11)

### Changed

- **`bet_delay` semantics** — Previously: `sleep(bet_delay)` before each bet, so cycle = `bet_delay + api_time`. Now: minimum interval since the previous bet *started*, so cycle = `max(bet_delay, api_time)`. With delay=1s and api=50ms, you get a clean 1 bet/sec; with api=1500ms there's no extra sleep so the bot keeps up. More predictable pace.

## v1.4.1 — Fix _safe_send infinite recursion (2026-05-02)

### Fixed

- **`_safe_send` infinite recursion** — The function was calling itself instead of `app.bot.send_message`, causing `RecursionError: maximum recursion depth exceeded` on every Telegram notification (stops, milestones, errors). Fixed to call `app.bot.send_message` directly.

## v1.4.0 — Recurring honors live config across all running sessions (2026-04-28)

### Fixed

- **Recurring only applied to sessions started AFTER `/set recurring on`** — Previously, `recurring_state` was registered at `/bet` time only if `config.get("recurring")` was true at that moment. If a user started a session, then later toggled recurring on and started another session, only the second one would auto-restart on stop — the first had no recurring entry. Now `recurring_state` is registered for every session unconditionally (per-slot snapshot of game/strategy preserved). At stop time the engine re-reads the user's saved config to decide whether to actually fire the restart, so toggling `/set recurring on/off` applies instantly to **every** running session regardless of game type.
- **Recurring lost across bot restart** — `load_resume_state` now also registers `recurring_state` for each resumed session so a stop after a bot update still triggers the configured restart.
- **Notification throttle now driven by live config** — The "is this a recurring session" check used for stop-message rate-limiting now reads the live `recurring` flag instead of the snapshot, matching the new behavior.

Per-session game/strategy isolation is preserved: each session's snapshot keeps its own game/strategy/rule etc., so a session restart stays the same game even with multiple games running concurrently.

## v1.3.0 — Streak Delay Bets (2026-04-21)

### Added

- **`streakdelay_bets`** — Delay every N total bets by X seconds, regardless of win/loss outcome. Format `N:seconds` (e.g. `/set streakdelay_bets 100:0.5` pauses 0.5s every 100 bets). Useful for throttling overall bet rate independent of streaks. Live-tweakable via `/tweak sdbets 100:0.5`. When multiple streak delays apply on the same bet (e.g. loss streak + bet count), the longest delay wins

## v1.2.2 — Recurring Notification Throttle (2026-04-21)

- **Telegram flood ban on fast recurring sessions** — Stop and start notifications are now rate-limited to at most one of each per 30 seconds per user during recurring cycles. Losses, errors, insufficient balance, and manual stops are always sent immediately regardless of throttle

## v1.2.1 — Recurring Restart Reliability & Task Safety (2026-04-21)

### Fixed

- **Fire-and-forget task exceptions now logged** — Added `_log_task_exception` done-callback to all `create_task` calls so unhandled exceptions are surfaced in logs instead of being silently swallowed
- **`_notify_stop` formatting errors caught** — Wrapped `format_stop` call in try/except; falls back to plain stop message so the bot never crashes on a bad status snapshot
- **`ensure_future` replaced with `create_task`** — All callback factories (`_make_on_stop`, `_make_on_milestone`, `_make_on_error`) now use `asyncio.create_task` with done-callbacks for proper error visibility
- **Recurring restart retries on engine-start failure** — When `engine.start()` returns false, the session is re-queued after the configured delay instead of being silently dropped
- **Monitor loop stays alive during restart gap** — `_monitor_loop` now continues iterating while a recurring restart timer is pending, showing "Recurring restart pending…" instead of prematurely exiting
- **Inline keyboard preserved during restart gap** — `refresh_status` callback keeps Refresh/Stop buttons visible with a pending message while waiting for the next recurring restart

## v1.2.0 — Adaptive Base Bet & Full Config Visibility (2026-04-14)

### Added

- **`basebet_pct`** — Set base bet as a fraction of current balance (e.g. `/set basebet_pct 0.001` = 0.1%). Recomputes on session start and at every profit-increment milestone, so base bet auto-shrinks during drawdowns and grows during profit. Live-tweakable via `/tweak bbpct 0.001`
- **`streakbet_loss`** — Reduce (or scale) bet after N consecutive losses. Format `N:multiplier` (e.g. `/set streakbet_loss 10:0.5` halves bet every 10 losses). Damping floor for Martingale-style strategies. Live-tweakable via `/tweak sbloss 10:0.5`

### Changed

- **Full config in every surface** — Session-start message, `/status`, and stop summary now display every active setting: streak delays, streak bet, basebet pct, profit bump + next milestone, milestone cadence, stops, pipeline, rule/value, win/loss multipliers. Single `format_full_config` helper in formatter; no more drift between surfaces

## v1.1.4 — Insufficient Balance Stop (2026-04-13)

### Fixed

- **Insufficient balance now always stops session** — Added pre-bet balance guard (`current_bet > current_balance`). Previously, deep Martingale streaks could drive `current_bet` above balance without the session stopping

## v1.1.3 — Streak Delay & Recurring Bet Fixes (2026-04-09)

### Added

- **Streak delay** — Delay next bet after N consecutive wins/losses. Configure with `/set streakdelay_loss 5:1.0` (every 5 losses → 1s delay) and `/set streakdelay_win 10:0.5`. Works with all strategies including auto-bet. Live tweak with `/tweak sdloss 5:1.0` / `/tweak sdwin off`
- **Streak delay in /config** — Displays streak delay settings in configuration output

### Fixed

- **Recurring bet preserves profit increment** — When a session stops and recurring restarts, the current (profit-incremented) base_bet is now carried forward instead of resetting to the original config value. Useful for short recurring sessions to bypass server-side throttling while maintaining bet progression

## v1.1.2 — Bug Fixes (2026-04-07)

### Fixed

- **Live bet cleanup** — ISO timestamp `T` separator caused comparison failure with SQLite's `datetime()`. Bets older than purge_days now correctly deleted during running sessions
- **Telegram timeout on session start** — Session start confirmation wrapped in try/except. Session continues even if Telegram times out
- **Help text** — Added missing cleanup, delsession, purgedays commands

---

## v1.1.1 — Safety, Cleanup, Charts (2026-04-03)

### Added

- **Live bet cleanup** — Bets older than N days auto-deleted every hour during running sessions. `/set purgedays 1` (default 1, range 1-30)
- **Chart snapshots** — Profit/balance saved every 100 bets. Web charts survive bet cleanup
- **Profit increment = 0** — Creates new sessions at profit threshold without increasing base bet

### Fixed

- **CK audit** — 65 scientific notation violations fixed across all services
- **`/tweak basebet` safety** — No longer kills strategy recovery during loss streak (applies on next win)

---

## v1.1.0 — Async Engine, /tweak, Proxy (2026-04-02)

### Added

- **Async engine** — TG betting engine converted from blocking threads to async I/O. Multiple sessions run truly concurrent instead of competing for Python's GIL
- **`/tweak` command** — Live-edit running sessions without stopping: delay, stop conditions (maxwins, maxbets, maxprofit, maxloss, minbalance), milestones, basebet, multiplier, loss/win mult
- **Per-session proxy** — Route each session through a different IP: `/set proxy http://user:pass@ip:port` or `socks5://...`
- **Production-safe errors** — `_set_error()` method ensures raw API errors never leak to users in production

### Changed

- HTTP client: `requests.Session` → `curl_cffi.AsyncSession`
- Threading: `threading.Thread` → `asyncio.create_task`
- Sleep: `time.sleep` → `asyncio.sleep`
- Callbacks: `run_coroutine_threadsafe` → `asyncio.ensure_future`
- Suppressed httpx/httpcore polling log noise

---

## v1.0.7 — Recurring Bets & Zero-Balance Start (2026-03-29)

### Added

- **Recurring bet feature** — Sessions auto-restart after configurable delay when stopped by conditions (profit target, max bets, etc). Configure with `/set recurring on|off` and `/set recurringdelay <seconds>`. Cancel with `/stop recurring`

### Fixed

- **TG engine zero-balance start** — Allow zero-balance sessions when base bet is 0 (previously blocked with "No balance found")

---

## v1.0.6 — Fix BPM Calculation (2026-03-29)

### Fixed

- **BPM calculation** — `bets_per_minute` was set to raw count of bets in the current calendar minute instead of the actual rate; now correctly derived as `bets_per_second * 60`

---

## v1.0.5 — Zero Bets & Insufficient Balance Fix (2026-03-29)

### Fixed

- **Zero-amount bets** — Allow base bet of 0 for free/test betting; MIN_BET guard changed from `amount < MIN_BET` to `0 < amount < MIN_BET` so zero passes through to the API
- **Default base bet** — Changed default `base_bet`/`current_bet` from `MIN_BET` to `0.0`
- **Insufficient balance detection** — CLI and TG now properly detect "insufficient balance" in HTTP error responses and stop the session immediately
- **TG error notification** — Added `on_error` callback; sends `⚠️ Insufficient balance` message to user via Telegram before stopping

---

## v1.0.4 — Shared Library as pip Package (2026-03-29)

### Infrastructure

- **casino-shared pip package** — `shared/` library now installable via `pip install casino-shared` from GitHub, eliminating manual file copying on servers
- **requirements.txt** — Added `casino-shared @ git+ssh://git@github.com/snad1/casino-shared.git` to both bot and web requirements
- **install.sh** — Added `shared/` copy step as fallback for offline/non-pip installs
- **shufflectl update** — Now syncs `shared/` library alongside core/tg during updates

---

## v1.0.3 — DRY Shared Library Extraction (2026-03-29)

### Infrastructure

- **Shared library extraction** — Extracted ~6,600 lines of duplicated code into `shared/` library used across all 6 casino bots
  - `web/websocket.py`, `web/database.py`, `web/auth.py`, `web/services.py`, `web/bot_db.py`, `web/routes/auth_routes.py` — thin shims delegating to shared modules
  - `tg/database.py` — thin shim binding `DATA_DIR` to shared persistence
  - `core/strategy.py` — keeps local STRATEGIES dict, delegates rule engine to shared
  - `core/database.py` — keeps local `init_db`, delegates utilities to shared
- Zero downstream import changes — all existing imports continue working

### Security

- **Shell injection fix** — Replaced `create_subprocess_shell` with `shutil.copy2` in update flow
- **Deprecated datetime fix** — Replaced `datetime.utcnow()` with `datetime.now(timezone.utc)`
- **Narrowed exception handling** — Replaced broad `except Exception` with specific types
- **Removed unused imports** — Cleaned up unused `import os` from shims

### Testing

- **114-test suite** added covering all shared modules

---

## v1.0.2 — Win Detection, Security & TG Fixes (2026-03-29)

### CLI Bot v1.0.2

#### Fixed

- **Win detection on free/zero bets** — `is_win = payout > 0` always returned false on zero-amount bets (payout is 0 even on wins). Limbo now checks `result_multiplier >= target_multiplier`, Dice checks `result > target` for ABOVE or `result < target` for BELOW
- **Connection test** — Replaced zero-bet test with read-only `GetMyProfile` query after Shuffle rejected zero bets with `ZERO_BET_LIMIT`

#### Security

- **ENV-controlled error messages** — TG bot error handlers now log full details server-side and show user-friendly messages in production. Controlled via `APP_ENV` environment variable (defaults to `production`)
- **`shufflectl` self-update safety** — Script wrapped in `{ }` block so bash reads entire file into memory before executing, preventing parse errors when `cmd_update` replaces the file mid-run

### TG Bot v1.0.2

#### Fixed

- **Win detection on free/zero bets** — Same result-based fix applied to TG engine for both Limbo and Dice
- **Connection test** — Replaced zero-bet test with profile query (same as CLI)
- **GraphQL schema** — Removed deprecated `AuthenticatedUser` type from balance query (Shuffle removed it, causing HTTP 400)
- **`/settoken` Bearer prefix** — Now handles `Bearer eyJ...` input by stripping the prefix automatically

---

## v1.0.1 — Stats, Status & Ops Improvements (2026-03-26)

### CLI Bot v1.0.1

#### Added

- **Enhanced `cmd_stats()`** — Full per-session details: speed (BPS/BPM peak/low), balance extremes, total wagered, uptime; plus an all-time totals section across all sessions
- **Enhanced `cmd_status()`** — Full session details: strategy, stop conditions, rules, speed ranges, and 30 session metrics
- **`shufflectl start-all / stop-all / status-all`** — Batch commands to start, stop, or check status of all managed services at once

#### Security

- **`_save_state_file()` permissions** — State files are now written with `0o600` permissions, preventing other users from reading session state

### Infrastructure v1.0.1

- **`run-tg.sh` helper** — Added to `install.sh` for launching the Telegram bot process directly

---

## v1.0.0 — Initial Release (2026-03-25)

### CLI Bot v1.0.0

#### Added

- **Multi-game support** — Limbo + Dice via pluggable game registry
- **GraphQL API** — Single endpoint at `shuffle.com/main-api/graphql/api/graphql` with Bearer token auth
- **7 betting strategies** — Flat, Martingale, Anti-Martingale, D'Alembert, Paroli, Delay Martingale, Rule-Based
- **Rule-based engine** — Build custom IF/THEN rules with interactive wizard
- **Named presets** — Save & load strategy configs by name
- **Pure ANSI TUI** — Direct ANSI rendering, fits any terminal, refreshes 2x/sec
- **SQLite session + bet logging** — Full history survives restarts
- **Daemon mode** — `--daemon`, `--resume`, `--status`, `--stop`, `--monitor`
- **Smart stop conditions** — Max profit, max loss, max bets, max wins, min balance
- **20% balance safety cap** — Never bets more than 20% of current balance
- **curl_cffi Chrome TLS** — Bypasses TLS fingerprinting on servers with retry-on-reset
- **Daily log rotation** — 30-day retention

### TG Bot v1.0.0

#### Added

- **Telegram Bot** (`shuffle/tg/`) — Full multi-tenant Telegram bot for Shuffle auto-betting
- **Multi-game support** — Limbo + Dice
- **Multi-session support** — Up to 5 concurrent betting sessions per user
- **22 commands** — `/settoken`, `/balance`, `/config`, `/set`, `/strategies`, `/bet`, `/stop`, `/pause`, `/resume`, `/status`, `/monitor`, `/stats`, `/session`, `/lastbets`, `/rules`, `/addrule`, `/clearrules`, `/presets`, `/savepreset`, `/loadpreset`, `/help`, `/start`
- **Live monitor** — Auto-updating status messages with inline buttons
- **Shared core module** (`shuffle/core/`) — Strategy, database, and engine logic shared between CLI and TG bot
- **Bearer token auth** — Single token, no CloudFlare bypass needed
- **curl_cffi Chrome TLS** — Handles server TLS fingerprinting with retry-on-reset
- **Batched DB writes** — Flush every 50 bets via `executemany()`
- **Periodic session save** — Stats saved every 30s
- **Auto data retention** — `/cleanup` purges old bet records
- **Preset security** — Presets exclude bearer_token

### Web Admin v0.1.0

#### Added

- **Admin dashboard** — Platform overview, system metrics, service management
- **User management** — View TG users, sessions, bets, tier management
- **Session detail** — Balance chart (TradingView Lightweight Charts), bet history with CSV export
- **Live features** — WebSocket metrics, log streaming, live session charts
- **Audit log** — Track all admin actions
- **Auth** — JWT-based admin login + Telegram user deep-link auth
- **Dark mode** — Toggle with localStorage persistence

### Infrastructure

- **`shufflectl`** — Server management CLI (setup, start, stop, monitor, update, TG/web management)
- **`install.sh`** — Automated server installer (venv, systemd, env config)
- **Web installer** — `web/install.sh` with Nginx + SSL support
