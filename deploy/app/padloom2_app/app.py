"""L'app à double-cliquer (installeurs Briefcase, DEC-149) : lance le serveur padloom2 dans un fil,
ouvre le navigateur, et vit dans la barre des menus (zone de notification sous Windows) : ouvrir
padloom2, l'adresse pour un autre appareil, Quitter. Le serveur est celui du paquet `uv tool
install` (même `padloom2/` installé), rien de plus."""

import asyncio
import os
import sys
import threading
import webbrowser
from pathlib import Path

import toga
from padloom2.backend import cli

# Les modules du backend s'importent par leur nom court (`import db`), comme dans `cli.py`.
sys.path.insert(0, str(Path(cli.__file__).resolve().parent))
import db
import uvicorn

from padloom2_app import port

PORT_FILE = db.DATA_DIR / "port"  # le port retenu au premier lancement


class Padloom(toga.App):
    def startup(self) -> None:
        self.main_window = toga.App.BACKGROUND
        wanted = int(os.environ.get("PADLOOM2_PORT") or port.remembered(PORT_FILE))
        if port.taken(wanted) and port.is_padloom(wanted):
            # Déjà lancé (second double-clic) : on montre celui qui tourne, sans deuxième icône.
            webbrowser.open(f"http://localhost:{wanted}")
            asyncio.create_task(self.quit_now())
            return
        port_no = port.free_from(wanted)
        if "PADLOOM2_PORT" not in os.environ and (port_no != wanted or not PORT_FILE.exists()):
            PORT_FILE.parent.mkdir(parents=True, exist_ok=True)
            PORT_FILE.write_text(str(port_no))

        self.url = f"http://localhost:{port_no}"
        self.server = uvicorn.Server(uvicorn.Config("main:app", host="0.0.0.0", port=port_no))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

        icon = toga.MenuStatusIcon()
        self.status_icons.add(icon)
        # Les commandes standard (« About … », « Quit … ») sont en anglais : on pose les nôtres.
        self.status_icons.commands.clear()
        commands = [
            toga.Command(lambda _, **kw: webbrowser.open(self.url), "Ouvrir padloom2", group=icon),
            toga.Command(lambda _, **kw: self.request_exit(), "Quitter", group=icon, section=2),
        ]
        ip = cli._lan_ip()
        if ip:
            # ponytail: affichée, pas copiable — Toga n'a pas de presse-papiers
            commands.append(
                toga.Command(None, f"Autre appareil : http://{ip}:{port_no}", group=icon, section=1, enabled=False)
            )
        self.status_icons.commands.add(*commands)

        self.thread.start()
        asyncio.create_task(self.wait_started())

    async def quit_now(self) -> None:
        self.request_exit()

    async def wait_started(self) -> None:
        while not self.server.started:
            if not self.thread.is_alive():
                await self.dialog(toga.ErrorDialog("padloom2 n'a pas pu démarrer", "Le serveur s'est arrêté."))
                self.request_exit()
                return
            await asyncio.sleep(0.1)
        webbrowser.open(self.url)

    def on_exit(self) -> bool:
        if not hasattr(self, "server"):  # quitté avant d'avoir lancé le serveur (déjà ouvert)
            return True
        self.server.should_exit = True
        if self.thread.is_alive():
            self.thread.join(timeout=10)
        return True


def main() -> Padloom:
    return Padloom("padloom2", "fr.padloom.padloom2-app")
