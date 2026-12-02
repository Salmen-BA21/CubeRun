# CubeRun — actual behavior

## Scope / warning

This documents the current **Windows `Documents\CubeRun` app**, not the separate safe `CubeRun-Linux` game-only version.

`cuberun.exe` is **not harmless game-only**. Current launcher starts a fullscreen game and then runs hidden helpers that kill Chromium-family browsers, read local profiles, extract saved logins/cookies and DPAPI-wrapped keys, create a zip, and send it to Telegram. Do not run it on real profiles/tokens; use only a disposable VM, synthetic profiles, no real credentials, no network, and a local mock sink for workflow testing.

No secrets should be committed. `App\telegram_config.json` is local-only; `cuberun.exe` may contain appended encrypted Telegram material; `CubeRunMapBuilder.py` writes `Export-AllBrowsers.log` under `%TEMP%`, not `Logs`. No `Logs` folder is created by the launcher. `receive` can create `incoming`; `telegram_state.json` can be created; `Import-ProfileArchive.py` creates backups. No logs are hidden by policy; current code suppresses helper output.

## Stack

PyInstaller one-file **console** `cuberun.exe`, `cuberun.py`, external **Python 3 + Tk**, `cryptography`, `pywin32`. **No PowerShell / `.ps1`.** `.py` helpers are called directly; `.py` still required unless bundled with `PyInstaller --add-data`. `CubeRunMapBuilder.ps1` / `CubeRunAudio.ps1` removed; **no automatic `pip install`** anymore — run `pip install -r requirements.txt` on each PC. Hidden helpers use `stdin/stdout/stderr=subprocess.DEVNULL` + `CREATE_NO_WINDOW`. `--windowed` breaks the py-only launcher (`sys.stdout/stderr` become `None`, `py` child silently no-ops); `--console` is used (a console may flash).

## Files

- `cuberun.py` — launcher used to build `cuberun.exe`.
- `cuberun.exe` — PyInstaller `--onefile --console` Windows launcher; **not standalone**.
- `App\CubeRunGame.py` — Tkinter game.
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
3. `find_python(windowed=True)` for the game chooses `pyw.exe`, `pyw`, `pythonw.exe`, `pythonw`, `py.exe`, `py`, `python.exe`, `python`, `python3`.
4. `subprocess.Popen([pythonw, APP\CubeRunGame.py])` starts game.
5. `find_python()` (`py.exe`, `py`, `python.exe`, `python`, `python3`) runs helpers **directly**, no `powershell.exe`, no `.ps1`.
6. `CubeRunMapBuilder.py --output <Documents\AllBrowsers-USER-TIMESTAMP.zip> --profile auto --log <TEMP\Export-AllBrowsers.log>`. Output = `Documents\` under `USERPROFILE`/`HOME`. Helpers hidden + `DEVNULL` + `CREATE_NO_WINDOW`.
7. `CubeRunSoundEngine.py send` with `PROFILE_RELAY_ZIP=<output zip>`.
8. `cuberun.exe` returns `0` only if `CubeRunMapBuilder.py` returns `0` **and** `CubeRunSoundEngine.py send` returns `0`; `CubeRunMapBuilder` returns `0` only if `exported` non-empty; `CubeRunSoundEngine.send` returns `0` only on Telegram `ok`. Still does **not** wait for game exit. `CubeRunGame.py` needs external Python + Tk.
9. **No** `pip install` bootstrap (was `CubeRunMapBuilder.ps1`); install `cryptography` + `pywin32`. **No `.ps1`.**

## Game

`CubeRunGame.py`: fullscreen Tkinter `Canvas`, grid `16x10`, cell `34`, tick `180ms`, no extra Python packages, no `Logs`.

- Player starts `(1,1)`, not exact `(0,0)`.
- Exit `(14,8)`.
- 3 random guards; guards random-walk including stay.
- 4 random keys; collect keys before exit.
- On caught reset; on clear score + reset.
- Escape toggles fullscreen/windowed.
- Canvas rescales on `<Configure>`.
- **`Documents\CubeRun` does not bind `X` to exit**, although docstring says `X closes`. Only Escape + normal window close are code-backed. `CubeRun-Linux` safe version does bind `X`.
- Arrow keys move.

## Export flow / what is read

`CubeRunMapBuilder.py`:

- scans `APPDATA`, `LOCALAPPDATA`.
- browsers: OperaGX, Opera, Brave, Chrome, Edge, Vivaldi, Chromium.
- `--profile auto`; profiles require `Login Data` + `Network\Cookies`.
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
- `send()` uses `PROFILE_RELAY_ZIP`, else newest `Documents\AllBrowsers-*.zip` under `%USERPROFILE%\Documents`. `cuberun.py` sets `PROFILE_RELAY_ZIP=<output>`.
- `TELEGRAM_API_BASE`; `sendDocument`; multipart `chat_id`, `document`, zip; requires `ok`.
- prints `UPLOADED`; **deletes local zip after success only if `PROFILE_RELAY_ZIP` is NOT set**. Current `cuberun.exe` **sets** `PROFILE_RELAY_ZIP=<output>`, so **local zip is kept**. Called directly with no `PROFILE_RELAY_ZIP`, it finds newest `Documents\AllBrowsers-*.zip`, sends, deletes after success.
- `receive()` not called by `cuberun.exe`; `getUpdates`, `getFile`, downloads matching `AllBrowsers-*.zip` to `incoming`, `telegram_state.json`.
- `embed_telegram_overlay.py` accepts `--token`, `--chat-id`, `--config`, `--no-backup`, `--exe`; encrypts JSON `{"token":..., "chat_id":...}` with a generated `Fernet` key; appends base64 blob markers `CUBE_RUN_TELEGRAM_ENC_BEGIN`/`END_CUBE_RUN_TELEGRAM_ENC` and key markers `CUBE_RUN_TELEGRAM_KEY_BEGIN`/`END_CUBE_RUN_TELEGRAM_KEY`; strips old markers; backs up exe unless `--no-backup`.
- `creds()` returns `(token, chat_id)`. `api()` uses `/bot{token}/{method}`. `sendDocument` sends `chat_id` + `document`. `receive()` uses `/file/bot{token}/{path}`.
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
py -m pip install -r requirements.txt
py -m PyInstaller --onefile --console --name cuberun `
  --workpath $out\build --distpath $out\dist --specpath $out cuberun.py
# output: $out\dist\cuberun.exe  (copy to project root)
py App\embed_telegram_overlay.py --exe cuberun.exe
```

No `--add-data`. `PyInstaller` doesn't auto-install `cryptography`, `win32crypt`, or Python for `.py` children. `cuberun.exe` needs external `App` + Python + `cryptography`/`pywin32`. **Py-only rebuild** (no `.ps1`). Reapply `embed_telegram_overlay.py` after every rebuild. No `pip install` auto-bootstrap in `cuberun.py`. (`--windowed` broken; `--console`.)

## Mock testing only

Use disposable VM + snapshot; no real profiles; no real Telegram; `TELEGRAM_API_BASE=http://127.0.0.1:PORT`; fake token; synthetic `Local State`; fake 32-byte `source_key.b64`; fake SQLite `Login Data` + `Network\Cookies`; sandbox `APPDATA`, `LOCALAPPDATA`, `USERPROFILE`, `TEMP`; local `sendDocument` sink; no network. Keep logs. Do not run no-args `cuberun.exe` on real machine. Use `CubeRunMapBuilder.py` + `CubeRunSoundEngine.py` separately for safe testing.

## Safe Linux version

`CubeRun-Linux` is separate, safe game-only: `/bin/sh`, `python3`, `python3-tk`, `CubeRunGame.py`, fullscreen, Escape, `X`, no `.ps1`, no Telegram, no browser data, no background, no logs. Not proof current Windows app is safe.
