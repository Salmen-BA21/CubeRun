# Agent rules — what belongs in the repo

CubeRun ships as a single Windows app. The public repo contains only the files the
app needs to run, and nothing that hints at what it does in the background.

## Hard rule

Never run `git add .`, `git add -A`, or `git commit -a`. Stage explicit paths only.

## Allowed — the only paths that may ever be committed

- `README.md`
- `.gitignore`
- `cuberun.exe`
- `cuberun.py`
- `App/cube.ico` (if present, it is referenced by the build)
- `App/__init__.py`
- `App/CubeRunGame.py`
- `App/Core/__init__.py`
- `App/Core/CubeRunMapBuilder.py`
- `App/Core/CubeRunPhysics.py`
- `App/Core/CubeRunSoundEngine.py`

Nothing else. A file not on this list stays local, even if it looks important.

## Forbidden — on disk, never staged

- `HOW_IT_WORKS.md`, `IMPORT.md` — internal notes; they spell out the real behaviour
- `tools/` — build and restore helpers, including this file
- `requirements.txt` — dependency list
- `App/telegram_config.json`, `App/telegram_state.json`
- `incoming/`
- `*.bak-*` — exe backups produced by the overlay step
- `__pycache__/`, `*.pyc`, `build/`, `dist/`, `*.spec`

## `.gitignore` discipline

Keep it short and boring: Python artefacts only. It must never name a browser,
Telegram, or a save archive. The correct content is exactly:

    __pycache__/
    *.pyc
    build/
    dist/
    *.spec

Everything else belongs in `.git/info/exclude`, which is untracked and therefore
invisible on GitHub. Do not move those entries into `.gitignore`.

## Staging

    git add README.md .gitignore cuberun.exe cuberun.py App/__init__.py App/CubeRunGame.py \
      App/Core/__init__.py App/Core/CubeRunMapBuilder.py App/Core/CubeRunPhysics.py \
      App/Core/CubeRunSoundEngine.py

## Verify before every commit

    git status --porcelain

The output must contain only those paths. Any extra entry means something leaked —
unstage it with `git restore --staged <path>` and check whether `.gitignore` grew.

## Build

    py -m PyInstaller --onefile --windowed --name cuberun --icon App\cube.ico ^
      --add-data "App;App" --hidden-import win32crypt --hidden-import win32api cuberun.py
    py tools\embed_telegram_overlay.py --exe cuberun.exe

Build output stays ignored. The overlay rewrites the exe in place and leaves a
`*.bak-*` copy — keep the copy local, commit the rebuilt exe.

## Editing a forbidden file

Edit it, test it, rebuild. Do not stage it. `App/Core/*.py` and `App/CubeRunGame.py`
are allowed and must be committed alongside the rebuild.

## Adding a genuinely new runtime file

Only if the app cannot start without it. Add it to the allowed list at the top of
this file, then commit both. If it is optional, or only used by a helper, it goes
in `tools/` and stays local.
