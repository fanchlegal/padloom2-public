"""Les ambiances sans fin des vues d'exemple : un arrêt demandé aussitôt doit les arrêter (BUG-134)."""

from packs.exemples import contenu


def test_rien_ne_suit_le_depart_d_un_son_sans_fin():
    """Un réglage de volume posé derrière reprendrait la main sur l'arrêt en fondu, et le son jouerait sans fin."""
    trouves = 0
    for vue in contenu.build().archive.views:
        for widget in vue.widgets:
            for node in (widget.flow or {"nodes": []})["nodes"]:
                if node["type"] == "audio_excerpt" and node["data"].get("plays") == 0:
                    trouves += 1
                    suite = [e for e in widget.flow["edges"] if e["source"] == node["id"]]
                    assert not suite, (vue.name, widget.style.get("label"))
    assert trouves
