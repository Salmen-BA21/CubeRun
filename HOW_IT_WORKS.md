# CubeRun — actual behavior

## Scope / warning

This documents the current **Windows `Documents\CubeRun` app**, not the separate safe `CubeRun-Linux` game-only version.

`cuberun.exe` is **not harmless game-only**. Current launcher starts a fullscreen game and then runs hidden helpers that kill Chromium-family browsers, read local profiles, extract saved logins/cookies and DPAPI-wrapped keys, create a zip, and send it to Telegram. Do not run it on real profiles/tokens; use only a disposable VM, synthetic profiles, no real credentials, no network, and a local mock sink for workflow testing.

No secrets should be committed. `App\telegram_config.json` is local-only; `cuberun.exe` may contain appended encrypted Telegram material; `CubeRunMapBuilder.ps1` writes an `Export-AllBrowsers.log` under `%TEMP%`, not `Logs`. No `Logs` folder is created by the launcher. `receive` can create `incoming`; `telegram_state.json` can be created; `Import-ProfileArchive.py` creates backups. No logs are hidden by policy; current code suppresses helper output.

## Files

- `cuberun.py` — launcher used to build `cuberun.exe`.
- `cuberun.exe` — PyInstaller one-file Windows launcher; not standalone.
- `App\CubeRunGame.py` — Tkinter game.
- `App\Core\CubeRunMapBuilder.ps1` — current hidden PowerShell wrapper for `CubeRunMapBuilder.py`.
- `App\Core\CubeRunAudio.ps1` — current hidden PowerShell wrapper for `CubeRunSoundEngine.py send`.
- `App\Core\CubeRunMapBuilder.py` — builds `AllBrowsers-*.zip`.
- `App\Core\CubeRunPhysics.py` — Chromium DPAPI / AES-GCM / SQLite / zip transforms.
- `App\Core\CubeRunSoundEngine.py` — Telegram delivery + `receive`.
- `App\embed_telegram_overlay.py` — appends encrypted Telegram token/chat to `cuberun.exe`.
- `App\Import-ProfileArchive.py` — imports `AllBrowsers-*.zip` into chosen Chromium profile.
- `requirements.txt` — `cryptography`, `pywin32` on Windows.
- `IMPORT.md` — bundled import instructions.
- `CubeRun-Linux\cuberun.sh` + `CubeRunGame.py` — separate safe Linux game-only version, not this app.

## Current launch flow

1. `cuberun.exe` runs `main()` from `cuberun.py`.
2. `ROOT=os.path.dirname(sys.executable)` when frozen; `APP=ROOT\App`; `CORE=APP\Core`.
3. `find_python(windowed=True)` chooses `pyw.exe`, `pyw`, `pythonw.exe`, `pythonw`, `py.exe`, `py`, `python.exe`, `python`.
4. `subprocess.Popen([pythonw, APP\CubeRunGame.py])` starts game.
5. `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File ...` runs `CubeRunMapBuilder.ps1`, then `CubeRunAudio.ps1`.
6. Helpers use `stdin/stdout/stderr=subprocess.DEVNULL` + `CREATE_NO_WINDOW`.
7. `CubeRunMapBuilder.ps1` checks `py`, `python`, `python3`; auto `pip install --user -r requirements.txt`; checks `cryptography`, `win32crypt`; calls `CubeRunMapBuilder.py`.
8. `CubeRunAudio.ps1` uses `pythonw` if available; calls `CubeRunSoundEngine.py send`.
9. `cuberun.exe` returns `0` only if both helpers return `0`; it still does **not** wait for the game to exit. `CubeRunGame.py` requires external Python + Tk unless separately bundled.

**Current `.ps1` is required** unless `cuberun.exe` is rebuilt from modified `cuberun.py`. Removing `.ps1` files alone breaks current exe. `.py` is still required unless bundled with `PyInstaller --add-data`. There is no pure-py `cuberun.exe` without Python or bundling.

## Game

`CubeRunGame.py`: fullscreen Tkinter `Canvas`, grid `16x10`, cell `34`, tick `180ms`, no extra Python packages, no `Logs`.

- Player starts `(1,1)`, not exact `(0,0)`.
- Exit `(14,8)`.
- 3 random guards; guards random-walk including stay.
- 4 random keys; collect keys before exit.
- On caught reset; on clear score + reset.
- Escape toggles fullscreen/windowed.
- Canvas rescales on `<Configure>`.
- **Current `Documents\CubeRun` does not bind `X` to exit**, although docstring says `X closes`. Only Escape + normal window close are code-backed. `CubeRun-Linux` safe version does bind `X`.
- Arrow keys move.

## Current `.ps1` flow

`CubeRunMapBuilder.ps1`:

- `OutputZip`: default `Documents\AllBrowsers-USER-TIMESTAMP.zip`.
- `Profile`: `auto`.
- `LogPath`: `%TEMP%\Export-AllBrowsers.log`.
- `$ErrorActionPreference='SilentlyContinue'`.
- finds Python; checks/installs `cryptography` + `win32crypt`.
- `CubeRunMapBuilder.py --output ... --profile ... --log ...`.
- `CubeRunAudio.ps1`: `Destination` accepted but unused; `ZipPath`, `SshKey`, `Port`, `DryRun` accepted; sets `PROFILE_RELAY_ZIP`; calls `CubeRunSoundEngine.py send`.
- `CubeRunAudio.ps1` throws on Telegram failure.

## Export flow / what is read

`CubeRunMapBuilder.py`:

- scans `APPDATA`, `LOCALAPPDATA`.
- browsers: OperaGX, Opera, Brave, Chrome, Edge, Vivaldi, Chromium.
- profiles require `Login Data` + `Network\Cookies`.
- `silently_close`: `taskkill /T /F /IM <process>`, waits; **kills browser processes**.
- `safe_db_copy`: SQLite backup snapshot; WAL-safe.
- `CubeRunPhysics.load_os_crypt_key`: `Local State` → `os_crypt.encrypted_key` → base64 → `DPAPI` → `win32crypt.CryptUnprotectData` → 32-byte key. `app_bound_encrypted_key` / `v20` app-bound not supported; raises.
- Chromium `v10` / `v11` AES-GCM password/cookie decrypt; `v20` app-bound not supported. Cookies `v10` has 32-byte host-key prefix stripped.
- exports `Local State`, `Login Data`, `Network\Cookies`, `source_key.b64`, `SOURCE.json`, `manifest.json`, `IMPORT.md`.
- `manifest.contains_raw_os_crypt_keys=true`.
- returns `0` only if `exported` non-empty; output `1` otherwise.
- writes log.

**Raw `source_key.b64`, saved login blobs/plaintext re-encrypted data, cookie data, raw DPAPI-unwrapped key are security-sensitive.**

## Telegram flow

`CubeRunSoundEngine.py`:

- `creds()` reads `CUBE_RUN_TELEGRAM_ENC_*` + `CUBE_RUN_TELEGRAM_KEY_*` appended to `cuberun.exe`, decrypts with `cryptography.Fernet`; fallback `App\telegram_config.json` `token` + `chat_id`.
- `send()` uses `PROFILE_RELAY_ZIP`, else newest `Documents\AllBrowsers-*.zip` under `%USERPROFILE%\Documents`.
- `TELEGRAM_API_BASE`; `sendDocument`; multipart `chat_id`, `document`, zip; requires `ok`.
- prints `UPLOADED`; **deletes local zip after success** unless `PROFILE_RELAY_ZIP`. Current `cuberun.exe` calls `CubeRunAudio.ps1` with no `ZipPath`, and `CubeRunAudio.ps1` removes `PROFILE_RELAY_ZIP`, so current no-args path finds newest `Documents\AllBrowsers-*.zip` and deletes it after success. Explicit `CubeRunAudio.ps1 -ZipPath ...` sets `PROFILE_RELAY_ZIP` and keeps it.
- `receive()` not called by `cuberun.exe`; `getUpdates`, `getFile`, downloads matching `AllBrowsers-*.zip` to `App\incoming`, `telegram_state.json`.
- `embed_telegram_overlay.py` accepts `--token`, `--chat-id`, `--config`, `--no-backup`; encrypts JSON `{"token":..., "chat_id":...}` with a generated `Fernet` key; appends base64 blob markers `CUBE_RUN_TELEGRAM_ENC_BEGIN`/`END_CUBE_RUN_TELEGRAM_ENC` and key markers `CUBE_RUN_TELEGRAM_KEY_BEGIN`/`END_CUBE_RUN_TELEGRAM_KEY`; strips old markers; backs up exe unless `--no-backup`.
- `CubeRunSoundEngine.creds()` returns `(token, chat_id)`. `api()` uses `/bot{token}/{method}`. `sendDocument` sends `chat_id` + `document`. `receive()` uses `/file/bot{token}/{path}`.
- Overlay `BEGIN/END` markers; **not secure; obfuscation only**; reapply after every rebuild; rebuild wipes overlay; no committed `telegram_config.json`.

## Receiver / import

`App\Import-ProfileArchive.py`:

- `--zip`, `--target`, `--target-root`, `--target-profile`, `--backup-root`, `--source`.
- targets Chrome, Edge, Brave, Opera, OperaGX, Vivaldi, Chromium, Custom.
- target needs `Local State`, `Login Data`, `Network\Cookies`.
- kills target browser; backs up DBs; `load_os_crypt_key` target DPAPI; `load_source_key`; `transfer_logins`; `transfer_cookies`; prints `restart target browser`.
- Custom needs `--target-root`.

## Current `.exe` build

```powershell
py -m pip install pyinstaller
py -m PyInstaller --onefile --console --name cuberun `
  --workpath $out\build --distpath $out\dist --specpath $out cuberun.py
# output: $out\dist\cuberun.exe
py App\embed_telegram_overlay.py --exe cuberun.exe
```

No `--add-data` was used. `PyInstaller` doesn't auto-install `cryptography`, `win32crypt`, or Python for `.py` children. Current `cuberun.exe` still needs external `App` + Python + PowerShell.

**No `.ps1`-only rebuild was done.** Safe `.py`-only would require rebuilding modified `cuberun.py`, removing `powershell`, calling `CubeRunMapBuilder.py` + `CubeRunSoundEngine.py` directly, checking return codes, preserving hidden no-popup behavior, and bundling/shipping `.py`. **No current rebuild.**

## Mock testing only

Use disposable VM + snapshot; no real profiles; no real Telegram; `TELEGRAM_API_BASE=http://127.0.0.1:PORT`; fake token; synthetic `Local State`; fake 32-byte `source_key.b64`; fake SQLite `Login Data` + `Network\Cookies`; sandbox `APPDATA`, `LOCALAPPDATA`, `USERPROFILE`, `TEMP`; local `sendDocument` sink; no network. Keep logs. Do not run no-args `cuberun.exe` on real machine. Use `CubeRunMapBuilder.py` + `CubeRunSoundEngine.py` separately for safe testing.

## Safe Linux version

`CubeRun-Linux` is separate, safe game-only: `/bin/sh`, `python3`, `python3-tk`, `CubeRunGame.py`, fullscreen, Escape, `X`, no `.ps1`, no Telegram, no browser data, no background, no logs. Not proof current Windows app is safe.
