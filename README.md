# padloom2

Une régie de spectacle à construire soi-même et à piloter depuis un navigateur ou une tablette :
des vues tactiles (pads, faders, XY…), la lumière DMX (Art-Net ou USB), le son, le MIDI, l'OSC, des
séquences calées sur la musique et un simulateur lumière en 3D.

Site, téléchargements et guide : https://padloom2.to-doo.fr/

## Installer

[Mac Apple Silicon](https://padloom2.to-doo.fr/dl/padloom2-mac-arm64.dmg) ·
[Mac Intel](https://padloom2.to-doo.fr/dl/padloom2-mac-intel.dmg) ·
[Windows](https://padloom2.to-doo.fr/dl/padloom2-windows.msi) ·
[Linux .deb](https://padloom2.to-doo.fr/dl/padloom2-linux-amd64.deb)

Ou avec [uv](https://docs.astral.sh/uv/), sans Python ni Node :

```bash
uv tool install padloom2 --find-links https://padloom2.to-doo.fr/dl/
```

## Lancer depuis les sources

Il faut Python 3.12 ou plus récent, et Node 24.

```bash
cd frontend && npm ci && npm run build && cd ..
python3 -m venv backend/.venv && backend/.venv/bin/pip install -e '.[dev]'
cd backend && .venv/bin/uvicorn main:app
```

Puis http://localhost:8000. Les tests : `cd backend && .venv/bin/python -m pytest`.

## Se repérer

| | |
|---|---|
| `docs/user-guide.md` | le guide de l'utilisateur |
| `docs/pl.md` | écrire du code dans padloom2 |
| `docs/ARCHITECTURE.md` | comment c'est fait |
| `backend/`, `frontend/` | le noyau, qui ne connaît ni lumière ni son |
| `packs/` | les familles de briques : lumière, son, MIDI, OSC, séquences, simulateur… Un dossier = un pack |
| `deploy/app/` | l'application à double-cliquer |

## Licence

LGPL-3.0-or-later, voir `COPYING.LESSER` et `COPYING`.
