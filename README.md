# sneak_game

Windows, Chromium-family profile export/transfer. Saved passwords + cookies. Not Firefox/Safari/app-bound `v20`.

## Layout
- `sneak_game.exe` — launcher (game + export/send modes)
- `App\` — scripts
- `App\Import-ProfileArchive.py` — imports an exported zip into a chosen browser profile
- `Keys\`, `Logs\`, `Exports\` — SSH key, logs, sample export
- `requirements.txt` — Python deps

## Transfer flow (shared Google Drive)

Python 3.x must be installed. On first export, the launcher auto-installs `cryptography`/`pywin32` if missing.

**Both PCs**
- Install Google Drive for Desktop.
- Create a shared Drive folder named `incoming`.
- On this PC, set Drive's local folder location to this `sneak_game` folder, so the synced `incoming` folder becomes `sneak_game\incoming` — where `Import-ProfileArchive.py` looks by default.

**Sender PC**
Double-click `sneak_game.exe`. Its default flow starts the game, exports all browsers, then calls `App\Core\SneakAudio.ps1`, which now copies `Documents\AllBrowsers-<timestamp>.zip` into the local Google Drive `incoming` folder instead of scp. The folder must be owned by **your** (Salmen's) Google account and shared with the sender's account as **Editor**. On the sender's PC, open Drive → "Shared with me" → that folder → "Add shortcut to Drive", so Drive for Desktop syncs it into the sender's local `Google Drive\incoming`. A file copied there lands in **your** Drive, not the sender's. No link is needed by the script — it finds the synced folder, usually `C:\Users\<user>\Google Drive\incoming`.

If Drive syncs elsewhere, set the environment variable `Google Drive` folder accordingly, or call directly:
```powershell
powershell -File App\Core\SneakAudio.ps1 -DriveFolder "C:\path\to\Google Drive\incoming"
```
Legacy SSH upload still exists via `-Scp`. (Google Drive relay removed.)
**This PC**
Wait for Drive to sync the zip into `sneak_game\incoming`, then:
```powershell
py App\Import-ProfileArchive.py --target Brave
```
Targets: `Chrome`, `Edge`, `Brave`, `Opera`, `OperaGX`, `Vivaldi`, `Chromium`, `Custom` (use `--target-root` with `Custom`). `--target-profile` defaults to the profile marked `last_used` in that browser's `Local State`; `--zip` overrides the auto-detected newest zip.

## Legacy SSH mode (still present, not used in Drive flow)
`sneak_game.exe receive -RemoteAddress <ip> [-Incoming <path>]` starts `sshd` and restricts the firewall. `send -Destination user@host:C:/path/` uses scp with `Keys\ProfileTransferKey`. Manual modes: `export`, `send`, `export-send`, `receive`, `test`. Add `--game` to run the game alongside. No args = game + export + send.

## Verify
- `%TEMP%\Export-AllBrowsers.log`: exported browser list + zip path
- `sneak_game\incoming`: downloaded zip
- Importer prints per-browser login/cookie counts; backups go to `%TEMP%\BrowserToBrowserTransferBackups`

## Security
- The zip contains live session cookies and passwords. Delete it from Drive and disk after import; enable 2FA on the Google account.
- `v20` app-bound values are skipped; they need a plaintext cookie export from the running browser.
- Imported cookies are written as plaintext values in the target profile.
