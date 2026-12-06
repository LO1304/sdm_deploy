import json
import datetime
from django.shortcuts import render
from django.http import JsonResponse, Http404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from .masaalik_data import (
    MASAALIK_PORTES,
    MASAALIK_EDITION_META,
    get_all_chapitres,
    get_chapitre_by_slug,
    build_masaalik_deck,
    get_chapitre_verbatim_versets,
    get_masaalik_exam,
    get_masaalik_stats,
    get_all_masaalik_bilingue_list,
)
from .models import TazawwudLecon, TazawwudQuestion


def _compute_streak(active_days):
    """Calcule la série consécutive en jours jusqu'à aujourd'hui ou hier."""
    if not active_days:
        return 0
    unique_days = set(active_days)
    today = datetime.date.today()
    cur = today if today.isoformat() in unique_days else (today - datetime.timedelta(days=1))
    streak = 0
    while cur.isoformat() in unique_days:
        streak += 1
        cur -= datetime.timedelta(days=1)
    return streak


def _get_session_progress(request):
    prog = request.session.get("masaalik_progress")
    if not isinstance(prog, dict):
        prog = {"chapters": {}, "active_days": [], "xp": 0, "streak": 0, "wrong_questions": {}}
    prog.setdefault("chapters", {})
    prog.setdefault("active_days", [])
    prog.setdefault("wrong_questions", {})
    return prog


def apprentissage_home(request):
    """Grand pôle unifié d'Apprentissage : Masaalik-ul Jinaan, Tazawwudu-ç-Çighâr et œuvres à venir."""
    all_ch = get_all_chapitres()
    mj_stats = get_masaalik_stats()
    try:
        tz_lecons = TazawwudLecon.objects.filter(est_revision_finale=False).count()
        tz_questions = TazawwudQuestion.objects.count()
    except Exception:
        tz_lecons = 25
        tz_questions = 205

    upcoming_books = [
        {
            "titre": "Tazawwudu-sh-Shubbân",
            "sous_titre": "Le Viatique de la Jeunesse",
            "desc": "Guide complet des obligations religieuses, de la piété et de la conduite du jeune croyant.",
            "icone": "fa-seedling",
        },
        {
            "titre": "Nahju Qadâ'il Hâj",
            "sous_titre": "La Voie de la Satisfaction des Besoins",
            "desc": "Les règles d'or de la bienséance (Al-Adab), du respect des parents, des maîtres et de la communauté.",
            "icone": "fa-hands-holding-circle",
        },
        {
            "titre": "Jawharu-n-Nafîs",
            "sous_titre": "Le Joyau Précieux (Fiqh)",
            "desc": "Versification du précis de jurisprudence d'Al-Akhdarî : pureté, prière et pratiques quotidiennes.",
            "icone": "fa-gem",
        },
        {
            "titre": "Munawwiru-ç-Çudûr",
            "sous_titre": "L'Illuminateur des Cœurs",
            "desc": "Éducation spirituelle, purification des organes et élévation morale selon Cheikh Ahmadou Bamba.",
            "icone": "fa-sun",
        },
    ]
    return render(request, "bibliotheque/apprentissage_home.html", {
        "masaalik_total_chapitres": len(all_ch),
        "masaalik_total_questions": sum(len(c["questions"]) for c in all_ch),
        "masaalik_total_versets": mj_stats["total_versets"],
        "masaalik_arabic_count": mj_stats["arabic_count"],
        "tazawwud_total_lecons": tz_lecons,
        "tazawwud_total_questions": tz_questions,
        "upcoming_books": upcoming_books,
    })


def masaalik_home(request):
    """Accueil de l'Académie Masaalik-ul Jinaan (4 Grandes Portes · 32 Chapitres · Bilingue AR/FR)."""
    prog = _get_session_progress(request)
    all_ch = get_all_chapitres()
    mj_stats = get_masaalik_stats()
    today = datetime.date.today()
    today_iso = today.isoformat()
    yest_iso = (today - datetime.timedelta(days=1)).isoformat()

    day_labels = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    active_set = set(prog.get("active_days") or [])
    week_days = []
    for delta in range(6, -1, -1):
        d = today - datetime.timedelta(days=delta)
        week_days.append({
            "iso": d.isoformat(),
            "label": day_labels[d.weekday()],
            "num": d.day,
            "is_today": d == today,
            "done": d.isoformat() in active_set,
        })

    context = {
        "portes": MASAALIK_PORTES,
        "edition_meta": MASAALIK_EDITION_META,
        "total_chapitres": len(all_ch),
        "total_questions": sum(len(c["questions"]) for c in all_ch),
        "total_versets": mj_stats["total_versets"],
        "arabic_count": mj_stats["arabic_count"],
        "week_days": week_days,
        "today_iso": today_iso,
        "yest_iso": yest_iso,
        "session_progress_json": json.dumps(prog, ensure_ascii=False),
        "all_chapitres_meta_json": json.dumps(
            [
                {
                    "slug": c["slug"],
                    "num": c["num"],
                    "titre": c["titre"],
                    "versets": c["versets"],
                    "q_count": len(c.get("questions") or []),
                }
                for c in all_ch
            ],
            ensure_ascii=False,
        ),
    }
    return render(request, "bibliotheque/masaalik/home.html", context)


def masaalik_livre(request):
    """Lecteur intégral bilingue Arabe / Français de Masālik al-Jinān (v.1 à v.1562)."""
    all_ch = get_all_chapitres()
    mj_stats = get_masaalik_stats()
    chapitres_nav = [
        {"num": c["num"], "slug": c["slug"], "titre": c["titre"], "versets": c["versets"]}
        for c in all_ch
    ]
    return render(request, "bibliotheque/masaalik/livre.html", {
        "edition_meta": MASAALIK_EDITION_META,
        "total_versets": mj_stats["total_versets"],
        "arabic_count": mj_stats["arabic_count"],
        "chapitres_nav": chapitres_nav,
        "initial_verse": request.GET.get("v", ""),
        "initial_query": request.GET.get("q", ""),
    })


def api_masaalik_versets(request):
    """Retourne les versets bilingues AR/FR (avec filtrage optionnel par plage ou recherche)."""
    items = get_all_masaalik_bilingue_list()
    return JsonResponse({
        "ok": True,
        "meta": MASAALIK_EDITION_META,
        "total": len(items),
        "versets": items,
    }, json_dumps_params={"ensure_ascii": False})


@login_required(login_url='/login/')
def masaalik_chapitre(request, slug):
    """Lecteur bilingue verset par verset (AR = FR), lecture intégrale, quiz & révision des erreurs."""
    chapitre, prev_ch, next_ch = get_chapitre_by_slug(slug)
    if not chapitre:
        raise Http404("Chapitre Masaalikul Jinaan introuvable")

    deck = build_masaalik_deck(chapitre)
    verbatim = get_chapitre_verbatim_versets(chapitre)
    ar_count = sum(1 for v in verbatim if v.get("ar"))
    req_mode = (request.GET.get("mode") or "guided").strip().lower()
    if req_mode not in ("guided", "reader", "quiz"):
        req_mode = "guided"

    context = {
        "chapitre": chapitre,
        "edition_meta": MASAALIK_EDITION_META,
        "prev_ch": prev_ch,
        "next_ch": next_ch,
        "deck_json": json.dumps(deck, ensure_ascii=False),
        "verbatim_versets": verbatim,
        "verbatim_versets_json": json.dumps(verbatim, ensure_ascii=False),
        "verbatim_count": len(verbatim),
        "arabic_count": ar_count,
        "total_steps": len(deck),
        "total_questions": len(chapitre["questions"]),
        "start_mode": req_mode,
        "start_verse": request.GET.get("v", ""),
    }
    return render(request, "bibliotheque/masaalik/chapitre.html", context)


@login_required(login_url='/login/')
def masaalik_examen(request, exam_slug):
    """Test de fin de Grande Porte (porte-1..4), Grand Examen Final ou Révision des erreurs."""
    if exam_slug == "mes-erreurs":
        prog = _get_session_progress(request)
        session_wrongs = list((prog.get("wrong_questions") or {}).values())
        exam = {
            "slug": "mes-erreurs",
            "is_final": False,
            "is_errors_review": True,
            "badge": "🎯 Révision Ciblée",
            "titre": "Mes Questions à Revoir · Masaalikul Jinaan",
            "sous_titre": "Rejoue tes erreurs jusqu'à maîtrise complète — chaque bonne réponse les valide !",
            "questions": session_wrongs,
        }
        return render(request, "bibliotheque/masaalik/examen.html", {
            "exam": exam,
            "questions_json": json.dumps(session_wrongs, ensure_ascii=False),
            "total_questions": len(session_wrongs),
        })

    exam = get_masaalik_exam(exam_slug)
    if not exam:
        raise Http404("Examen Masaalik-ul Jinaan introuvable")
    return render(request, "bibliotheque/masaalik/examen.html", {
        "exam": exam,
        "questions_json": json.dumps(exam["questions"], ensure_ascii=False),
        "total_questions": len(exam["questions"]),
    })


@csrf_exempt
@require_POST
def masaalik_save_progress(request):
    """Sauvegarde la note /20, les étoiles, les XP, la flamme et les questions à revoir en session."""
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"ok": False, "error": "JSON invalide"}, status=400)

    slug = str(payload.get("slug") or "").strip()
    correct = max(0, int(payload.get("correct") or 0))
    total = max(1, int(payload.get("total") or 1))
    is_review_only = bool(payload.get("is_review_only", False))
    note_20 = round((correct / total) * 20, 1)
    if note_20.is_integer():
        note_20 = int(note_20)
    stars = 3 if note_20 >= 16 else (2 if note_20 >= 12 else (1 if note_20 >= 8 else 0))
    xp_earned = (15 if is_review_only else 25) + correct * 10 + (20 if (note_20 == 20 and not is_review_only) else 0)

    prog = _get_session_progress(request)
    if slug and not is_review_only and slug != "exam_mes-erreurs":
        chapters = prog.setdefault("chapters", {})
        prev = chapters.get(slug, {})
        prev_best = prev.get("note_20", 0)
        chapters[slug] = {
            "note_20": max(prev_best, note_20),
            "last_note_20": note_20,
            "stars": max(prev.get("stars", 0), stars),
            "attempts": int(prev.get("attempts", 0)) + 1,
            "completed": True,
            "updated_at": datetime.date.today().isoformat(),
        }

    # Mettre à jour les questions à revoir (ajout des ratées, retrait des réussies)
    wq = prog.setdefault("wrong_questions", {})
    for fixed_key in (payload.get("fixed_keys") or [])[:100]:
        wq.pop(str(fixed_key), None)
    for item in (payload.get("wrong_items") or [])[:60]:
        if isinstance(item, dict) and item.get("key") and item.get("question"):
            wq[str(item["key"])] = {
                "key": str(item["key"]),
                "chapitre": str(item.get("chapitre") or slug)[:120],
                "slug": str(item.get("slug") or slug)[:80],
                "question": str(item["question"])[:400],
                "options": list(item.get("options") or [])[:6],
                "answer": int(item.get("answer") or 0),
                "explication": str(item.get("explication") or "")[:500],
            }
    # Borner la session à 80 questions max
    if len(wq) > 80:
        keys_keep = list(wq.keys())[-80:]
        prog["wrong_questions"] = {k: wq[k] for k in keys_keep}

    today_iso = datetime.date.today().isoformat()
    active_days = list(prog.get("active_days") or [])
    if today_iso not in active_days:
        active_days.append(today_iso)
    prog["active_days"] = active_days[-60:]
    prog["xp"] = int(prog.get("xp") or 0) + xp_earned
    prog["streak"] = _compute_streak(prog["active_days"])

    request.session["masaalik_progress"] = prog
    request.session.modified = True

    if note_20 >= 18:
        merci_msg = "Mâshâ'Allah ! Merci infiniment pour ton sérieux et ta constance dans l'étude de Masaalikul Jinaan. Cheikh Ahmadou Bamba a prié pour quiconque médite cet ouvrage (v.34–36) !"
    elif note_20 >= 14:
        merci_msg = "Alhamdoulillah ! Très belle maîtrise aujourd'hui. Continue sur cet élan lumineux et revois les rares points restants pour viser 20/20."
    elif note_20 >= 10:
        merci_msg = "Bravo pour ton effort ! Tu avances solidement dans Masaalikul Jinaan. Rejoue tes erreurs juste ci-dessous pour ancrer chaque enseignement."
    else:
        merci_msg = "Merci d'avoir pris le temps d'étudier aujourd'hui ! L'apprentissage est un chemin : relis les points à revoir puis rejoue le quiz calmement."

    return JsonResponse({
        "ok": True,
        "note_20": note_20,
        "stars": stars,
        "xp_earned": xp_earned,
        "total_xp": prog["xp"],
        "streak": prog["streak"],
        "merci_msg": merci_msg,
        "wrong_count": len(prog["wrong_questions"]),
        "progress": prog,
    })
