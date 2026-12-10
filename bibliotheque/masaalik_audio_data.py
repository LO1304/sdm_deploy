"""
Données & helpers pour le premier livre en audio de Xam Xam :
« Diangue Massalikoul Djinane ak Serigne Alioune Badara Ndiaye »
(83 étapes ordonnées de la Partie 1 à la Partie 80, alignées sur les 1 562 versets
arabes vocalisés + traductions FR & WO de Masaalik-ul Jinaan).
"""
import json
import os
import re
from functools import lru_cache

from .masaalik_data import MASAALIK_PORTES, load_masaalik_versets_bilingue

AUDIO_LESSONS_JSON_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "masaalik_audio_lessons.json",
)


def _format_duration(seconds):
    sec = max(0, int(seconds or 0))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}h{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


@lru_cache(maxsize=1)
def load_masaalik_audio_lessons():
    if not os.path.exists(AUDIO_LESSONS_JSON_PATH):
        return []
    try:
        with open(AUDIO_LESSONS_JSON_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []

    lessons = data.get("lessons", []) if isinstance(data, dict) else data
    out = []
    for item in lessons:
        entry = dict(item)
        entry["duration_str"] = entry.get("duration_str") or _format_duration(entry.get("duration", 0))
        out.append(entry)
    return out


def get_masaalik_audio_stats():
    lessons = load_masaalik_audio_lessons()
    total_sec = sum(int(l.get("duration") or 0) for l in lessons)
    total_hours = round(total_sec / 3600.0, 1) if total_sec else 0.0
    with_audio = sum(1 for l in lessons if str(l.get("audio_url") or "").strip())
    return {
        "total_steps": len(lessons),
        "total_parties": 80,
        "with_audio": with_audio,
        "total_seconds": total_sec,
        "total_hours": total_hours,
        "total_versets": 1562,
    }


def _verse_bounds_of_chapitre(ch):
    nums = [int(x) for x in re.findall(r"\d+", str(ch.get("versets", "")))]
    if not nums:
        return (1, 1562)
    return (nums[0], nums[-1])


def _porte_for_verse(v_num):
    if not v_num or v_num <= 0:
        return (0, "Introduction & Plan de l'ouvrage", "Présentation générale de Masaalik-ul Jinaan")
    for p in MASAALIK_PORTES:
        chs = p.get("chapitres") or []
        if not chs:
            continue
        p_start, _ = _verse_bounds_of_chapitre(chs[0])
        _, p_end = _verse_bounds_of_chapitre(chs[-1])
        if p_start <= v_num <= p_end:
            return (p["id"], p["titre"], p.get("sous_titre", ""))
    last = MASAALIK_PORTES[-1]
    return (last["id"], last["titre"], last.get("sous_titre", ""))


def get_masaalik_audio_grouped_by_porte():
    lessons = load_masaalik_audio_lessons()
    groups = {}
    order = []
    for l in lessons:
        p_num, p_titre, p_sub = _porte_for_verse(int(l.get("v_start") or 0))
        if p_num not in groups:
            groups[p_num] = {
                "numero": p_num,
                "titre": p_titre,
                "sous_titre": p_sub,
                "lessons": [],
            }
            order.append(p_num)
        groups[p_num]["lessons"].append(l)
    return [groups[k] for k in order]


def get_masaalik_audio_step(step_num):
    lessons = load_masaalik_audio_lessons()
    target = None
    idx = -1
    for i, l in enumerate(lessons):
        if int(l.get("step", 0)) == int(step_num):
            target = dict(l)
            idx = i
            break
    if target is None:
        return None

    versets = []
    v_start = int(target.get("v_start") or 0)
    v_end = int(target.get("v_end") or 0)
    if v_start > 0 and v_end >= v_start:
        v_map = load_masaalik_versets_bilingue()
        for n in range(v_start, v_end + 1):
            rec = v_map.get(n)
            if not rec:
                continue
            versets.append(
                {
                    "n": n,
                    "h1": rec.get("h1", ""),
                    "h2": rec.get("h2", ""),
                    "fr": rec.get("fr", ""),
                    "wo": rec.get("wo", ""),
                    "tar": rec.get("titre_ar", ""),
                    "tfr": rec.get("titre_fr", ""),
                    "two": rec.get("titre_wo", ""),
                }
            )

    p_num, p_titre, p_sub = _porte_for_verse(v_start)
    target["porte_numero"] = p_num
    target["porte_titre"] = p_titre
    target["porte_sous_titre"] = p_sub
    target["versets"] = versets
    target["verset_count"] = len(versets)
    target["prev_step"] = lessons[idx - 1] if idx > 0 else None
    target["next_step"] = lessons[idx + 1] if idx < len(lessons) - 1 else None
    return target
