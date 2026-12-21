# Pack `scheduler` — Planificateur

Lance un flow à une heure donnée ou à intervalle régulier, sans que personne appuie sur rien.

## Ce qu'il apporte

| | |
|---|---|
| Blocs | aucun |
| Déclenchement | `trigger/schedule.svelte` — l'horaire, porté par le nœud Déclencheur |

Le panneau du bloc Déclencheur gagne une rubrique **Planifié** avec deux réglages, qui se
cumulent :

- **Toutes les N secondes** (1 au minimum) : le flow part N secondes après son enregistrement,
  puis à chaque intervalle ;
- **À HH:MM** : le flow part à cette heure, tous les jours ou seulement les jours cochés.

Vide = pas de déclenchement planifié. Le flow s'exécute comme si tu avais appuyé sur le widget,
avec `v` à 1 et une origine `"schedule"` (le bloc *Selon l'origine* la fait sortir par `schedule`).

À savoir :

- L'heure est celle de la machine qui fait tourner padloom2.
- La vue n'a **pas** besoin d'être ouverte dans un Player : un flow prévu à 18 h 30 part même
  si personne n'est connecté.
- Un déclenchement manqué — serveur arrêté à 18 h 30, par exemple — est **sauté**, pas rattrapé
  au redémarrage.
- Si le flow d'un widget tourne encore quand l'échéance suivante arrive, celle-ci est sautée.
- La précision est d'environ une seconde.

**Supprimer `packs/scheduler/` retire tout ça proprement** : la rubrique Planifié disparaît du
panneau, les horaires déjà saisis restent dans les flows mais ne déclenchent plus rien.
