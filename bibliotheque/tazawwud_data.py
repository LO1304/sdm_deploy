"""
Données bilingues intégrales (Arabe vocalisé + Français) de Tazawwudu-ç-Çighâr (308 vers).
Œuvre de Cheikh Ahmadou Bamba (KLM).
Source : Édition bilingue Arabe / Français (v.1 à v.308).
"""

import json
import os
from functools import lru_cache

TAZAWWUD_EDITION_META = {
    "titre_ar": "تَزَوُّدُ الصِّغَارِ",
    "titre_fr": "Tazawwudu-ç-Çighâr — Le Viatique des Adolescents",
    "auteur": "Cheikh Ahmadou Bamba (KLM)",
    "source_url": "https://cheikhibrafall.com/khassaide/tassawoudi-zikhar-ar-fr/index.html",
    "total_versets": 308,
}
try:
    _tz_json = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tazawwud_versets_bilingue.json")
    with open(_tz_json, "r", encoding="utf-8") as _f:
        _tz_ed = json.load(_f).get("edition") or {}
    for _k in ("basmala_ar", "intro_ar", "intro_fr", "intro_wo"):
        if _tz_ed.get(_k):
            TAZAWWUD_EDITION_META[_k] = _tz_ed[_k]
except Exception:
    pass

# Correspondance exacte des 25 leçons régulières (5 Modules) avec les versets 1 à 308
TAZAWWUD_LECON_BOUNDARIES = [
    # Module 1 — Les Fondations de la Foi (Al-Imân & At-Tawhîd)
    (1, 1, 1, 11, "Avant-propos et Intentions"),
    (1, 2, 12, 18, "Préambule"),
    (1, 3, 19, 21, "Les 3 parties de la Religion"),
    (1, 4, 22, 42, "Les Attributs de Dieu"),
    (1, 5, 43, 50, "Les Anges"),
    (1, 6, 51, 57, "Les Livres Célestes"),
    (1, 7, 58, 70, "Les Envoyés"),
    (1, 8, 71, 82, "Le Jour Ultime"),
    (1, 9, 83, 92, "Le Décret Divin"),
    # Module 2 — Les Bases de la Pratique & la Pureté de l'Âme (Al-Islâm I)
    (2, 1, 93, 94, "Les 5 Piliers de l'Islam"),
    (2, 2, 95, 98, "Le Dhikr"),
    (2, 3, 99, 115, "L'Obligation de la Prière"),
    (2, 4, 116, 118, "La Pureté Légale"),
    (2, 5, 119, 163, "Connaître ses obligations"),
    # Module 3 — La Prière et la Purification en Détail (Al-Islâm II)
    (3, 1, 164, 173, "Les Actes Obligatoires de la Prière"),
    (3, 2, 174, 186, "Les Actes Traditionnels de la Prière"),
    (3, 3, 187, 197, "Les Ablutions et la Purification Majeure"),
    (3, 4, 198, 205, "Le Tayammum"),
    # Module 4 — Jeûne, Zakat, Pèlerinage & Rattrapage des Prières (Al-Islâm III)
    (4, 1, 206, 209, "Le Jeûne"),
    (4, 2, 210, 214, "L'Aumône Légale (Zakat)"),
    (4, 3, 215, 231, "Le Pèlerinage"),
    (4, 4, 232, 273, "Le Rattrapage des Prières"),
    # Module 5 — La Perfection Spirituelle & le Soufisme (Al-Ihsân & At-Tasawwuf)
    (5, 1, 274, 276, "L'Ihsân"),
    (5, 2, 277, 292, "Les Vertus et le Guide Éclairé"),
    (5, 3, 293, 308, "Les 5 Situations et l'Épilogue"),
]

_JSON_PATH = os.path.join(os.path.dirname(__file__), "tazawwud_versets_bilingue.json")


def _locate_lesson_meta(v_num):
    for mod_num, lec_num, d, f, titre in TAZAWWUD_LECON_BOUNDARIES:
        if d <= v_num <= f:
            return {
                "module_num": mod_num,
                "lecon_num": lec_num,
                "lecon_titre": titre,
            }
    return {"module_num": 1, "lecon_num": 1, "lecon_titre": "Tazawwudu-ç-Çighâr"}


@lru_cache(maxsize=1)
def get_all_tazawwud_versets():
    """Charge et normalise la liste complète des versets bilingues AR/FR (v.1 à v.308)."""
    if not os.path.exists(_JSON_PATH):
        return []
    try:
        with open(_JSON_PATH, "r", encoding="utf-8") as fp:
            raw = json.load(fp)
    except Exception:
        return []

    rows = raw.get("versets") if isinstance(raw, dict) else raw
    if not isinstance(rows, list):
        return []

    out = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        try:
            num = int(item.get("n") or item.get("num") or 0)
        except (TypeError, ValueError):
            continue
        if num < 1:
            continue
        h1 = (item.get("h1") or "").strip()
        h2 = (item.get("h2") or "").strip()
        ar = (item.get("ar") or "").strip()
        if not ar and (h1 or h2):
            ar = f"{h1}  ۞  {h2}".strip(" ۞") if (h1 and h2) else (h1 or h2)
        fr = (item.get("fr") or item.get("texte") or "").strip()
        wo = (item.get("wo") or "").strip()
        sec_ar = (item.get("section_ar") or item.get("titre_ar") or "").strip()
        sec_fr = (item.get("section_fr") or item.get("titre_fr") or "").strip()
        sec_wo = (item.get("section_wo") or item.get("titre_wo") or "").strip()
        lmeta = _locate_lesson_meta(num)
        out.append({
            "n": num,
            "num": num,
            "h1": h1,
            "h2": h2,
            "ar": ar,
            "fr": fr,
            "wo": wo,
            "texte": fr,
            "section_ar": sec_ar,
            "section_fr": sec_fr,
            "section_wo": sec_wo,
            "titre_ar": sec_ar,
            "titre_fr": sec_fr,
            "titre_wo": sec_wo,
            "module_num": lmeta["module_num"],
            "lecon_num": lmeta["lecon_num"],
            "lecon_titre": lmeta["lecon_titre"],
        })

    out.sort(key=lambda x: x["num"])
    return out


def clear_tazawwud_cache():
    get_all_tazawwud_versets.cache_clear()


def get_tazawwud_versets_map():
    return {v["num"]: v for v in get_all_tazawwud_versets()}


def get_lecon_verse_bounds(lecon):
    """Retourne (vers_debut, vers_fin) pour une leçon régulière."""
    if not lecon or getattr(lecon, "est_revision_finale", False):
        return None, None
    vd = getattr(lecon, "vers_debut", None)
    vf = getattr(lecon, "vers_fin", None)
    if vd and vf:
        return int(vd), int(vf)
    mod_num = getattr(getattr(lecon, "module", None), "numero", None)
    lec_num = getattr(lecon, "numero", None)
    for m, l, d, f, _ in TAZAWWUD_LECON_BOUNDARIES:
        if m == mod_num and l == lec_num:
            return d, f
    return None, None


def get_versets_for_lecon(lecon):
    """Retourne la liste des versets bilingues AR/FR couverts par la leçon."""
    vd, vf = get_lecon_verse_bounds(lecon)
    if not vd or not vf:
        return []
    return [v for v in get_all_tazawwud_versets() if vd <= v["num"] <= vf]


def get_all_tazawwud_bilingue_api_list():
    """Format léger sérialisable pour l'API JSON du lecteur complet /tazawwud/livre/."""
    return [
        {
            "n": v["num"],
            "h1": v["h1"],
            "h2": v["h2"],
            "fr": v["fr"],
            "wo": v.get("wo", ""),
            "tar": v["section_ar"],
            "tfr": v["section_fr"],
            "two": v.get("section_wo", ""),
            "mod": v["module_num"],
            "lec": v["lecon_num"],
            "lt": v["lecon_titre"],
        }
        for v in get_all_tazawwud_versets()
    ]


def get_tazawwud_stats():
    versets = get_all_tazawwud_versets()
    return {
        "total_versets": len(versets) or 308,
        "arabic_count": sum(1 for v in versets if v.get("h1") or v.get("ar")),
        "french_count": sum(1 for v in versets if v.get("fr")),
        "wolof_count": sum(1 for v in versets if v.get("wo")),
    }
