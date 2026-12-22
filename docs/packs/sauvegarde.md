# Pack `sauvegarde` — Sauvegardes automatiques

Garde des copies de la base de padloom2 : les projets, les vues, les blocs posés dans les vues, les
mémoires, les périphériques. Rien à régler, rien à lancer.

## Ce qu'il apporte

| | |
|---|---|
| Blocs | aucun |
| Widgets | aucun |
| Tâche de fond | une copie au démarrage, puis une à chaque nouveau jour |

Les copies vont dans le dossier `sauvegardes`, à côté de la base, et portent leur date et leur
heure : `padloom2-2026-12-21-183000.db` est celle du 21 décembre 2026 à 18 h 30. **Les dix
dernières sont gardées.** La copie ne gêne pas ce qui joue : padloom2 continue de répondre pendant
ce temps.

À savoir :

- Si **rien n'a changé** depuis la dernière copie, il n'y en a pas de nouvelle : relancer padloom2
  dix fois de suite ne fait pas disparaître les copies des jours précédents.
- La copie du jour se fait dans l'heure qui suit minuit, ou dans l'heure qui suit la sortie de
  veille si l'ordinateur dormait.
- Si une copie échoue (disque plein, dossier protégé), padloom2 l'écrit dans son journal, continue
  de marcher, garde toutes les anciennes copies et réessaie une heure plus tard.
- Une copie que tu **renommes** (`padloom2-avant-tournee.db`) n'est plus jamais effacée.
- Une base qui n'est pas un fichier SQLite n'est pas copiée.

**Ce que les copies ne protègent pas** : les sons, les images et les vidéos importés, et les blocs que tu as écrits, qui sont
des fichiers à part ; ni une panne du disque, puisqu'elles sont sur le même que la base.

Remettre une copie en place : [guide, §3](../user-guide.md#revenir-à-une-sauvegarde).

**Supprimer `packs/sauvegarde/` arrête les copies** ; celles déjà faites restent dans leur dossier.
