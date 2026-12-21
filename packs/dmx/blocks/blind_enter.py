from packs.dmx import state as console_state

BLOCK = {
    "kind": "blind_enter",
    "label": "Entrer en mode aveugle",
    "category": "Logique",
    "fields": [],
    "hint": (
        "En mode aveugle, les faders « sélection courante » et le rappel de scène ne changent que "
        "le Programmeur, pas la lumière : on prépare et on enregistre une scène sans que ça se "
        "voie. « Aveugle : appliquer et sortir » envoie ces valeurs à la sortie, "
        "« Aveugle : annuler et sortir » les oublie."
    ),
    # `blind` après l'entrée : de quoi colorer un pad (bloc Couleur) pour savoir où on en est.
    "outputs": ["blind"],
}


async def run(ctx, config, pl):
    console_state.enter_blind()
    return "blind"
