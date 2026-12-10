import datetime
import json

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .exam_payment_helpers import (
    declarer_exam_wave,
    exam_paiement_callback,
    exam_paiement_simulation,
    initier_exam_paiement,
    render_exam_paywall,
    render_exam_verify_response,
)
from .fedapay_service import traiter_webhook_paiement
from .masaalik_views import _compute_streak
from .models import NahjuAchat
from .nahju_data import (
    NAHJU_EDITION_META,
    NAHJU_PORTES,
    build_nahju_deck,
    get_all_chapitres,
    get_all_nahju_bilingue_list,
    get_chapitre_by_slug,
    get_chapitre_verbatim_versets,
    get_nahju_exam,
    get_nahju_stats,
)


NAHJU_PAYMENT_CFG = {
    "model": NahjuAchat,
    "module_key": "nahju",
    "ref_prefix": "NHJ",
    "short_name": "Nahju Qadâ'il Hâj",
    "edition_meta": NAHJU_EDITION_META,
    "target_label": "Grand Examen Final (100 Questions) · Nahju Qadâ'il Hâj",
    "item_name_tpl": "Nahju Qadâ'il Hâj - Grand Examen Final 100 Questions ({montant} FCFA)",
    "default_reason": (
        "Toutes les 4 Grandes Portes, les 12 chapitres et les 4 Tests de Fin de Porte sont gratuits. "
        "Seul le Grand Examen Final Certifiant (100 questions multi-formats sur tout le livre) requiert 500 FCFA via Wave."
    ),
    "chapters_count": 12,
    "versets_label": "244 versets AR/FR",
    "q_count": 100,
    "home_url": "nahju_home",
    "examen_url": "nahju_examen",
    "debloquer_url": "nahju_debloquer",
    "initier_url": "nahju_initier_paiement",
    "callback_url": "nahju_paiement_callback",
    "webhook_url": "nahju_paiement_webhook",
    "verifier_id_url": "nahju_verifier_paiement_id",
    "declarer_wave_url": "nahju_declarer_wave",
    "verrouille_template": "bibliotheque/nahju/verrouille.html",
    "status_template": "bibliotheque/nahju/paiement_status.html",
}


def _get_session_progress(request):
    prog = request.session.get("nahju_progress")
    if not isinstance(prog, dict):
        prog = {"chapters": {}, "active_days": [], "xp": 0, "streak": 0, "wrong_questions": {}}
    prog.setdefault("chapters", {})
    prog.setdefault("active_days", [])
    prog.setdefault("wrong_questions", {})
    return prog


def nahju_home(request):
    """Accueil du parcours Nahju Qadâ'il Hâj (4 Grandes Portes · 12 Chapitres · 244 Versets AR/FR)."""
    prog = _get_session_progress(request)
    all_ch = get_all_chapitres()
    nj_stats = get_nahju_stats()
    summary = NahjuAchat.get_access_summary(
        request.user,
        include_staff=(request.GET.get("apercu") == "1"),
    )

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
        "portes": NAHJU_PORTES,
        "edition_meta": NAHJU_EDITION_META,
        "total_chapitres": len(all_ch),
        "total_questions": sum(len(c["questions"]) for c in all_ch),
        "total_versets": nj_stats["total_versets"],
        "arabic_count": nj_stats["arabic_count"],
        "week_days": week_days,
        "today_iso": today_iso,
        "yest_iso": yest_iso,
        "access_summary": summary,
        "final_price": NahjuAchat.FINAL_EXAM_PRICE,
        "final_exam_unlocked": summary["final_exam_unlocked"],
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
    return render(request, "bibliotheque/nahju/home.html", context)


def nahju_livre(request):
    """Lecteur intégral bilingue Arabe / Français de Nahju Qadâ'il Hâj (v.1 à v.244, gratuit)."""
    all_ch = get_all_chapitres()
    nj_stats = get_nahju_stats()
    chapitres_nav = [
        {"num": c["num"], "slug": c["slug"], "titre": c["titre"], "versets": c["versets"]}
        for c in all_ch
    ]
    return render(request, "bibliotheque/nahju/livre.html", {
        "edition_meta": NAHJU_EDITION_META,
        "total_versets": nj_stats["total_versets"],
        "arabic_count": nj_stats["arabic_count"],
        "chapitres_nav": chapitres_nav,
        "initial_verse": request.GET.get("v", ""),
        "initial_query": request.GET.get("q", ""),
    })


def api_nahju_versets(request):
    """Retourne les 244 versets bilingues AR/FR (ou filtrés par chapitre via ?slug=)."""
    req_slug = (request.GET.get("slug") or "").strip()
    if req_slug:
        chapitre, _, _ = get_chapitre_by_slug(req_slug)
        if not chapitre:
            return JsonResponse({"ok": False, "error": "Chapitre introuvable."}, status=404)
        versets = get_chapitre_verbatim_versets(chapitre)
        return JsonResponse({
            "ok": True,
            "meta": NAHJU_EDITION_META,
            "total": len(versets),
            "versets": versets,
        }, json_dumps_params={"ensure_ascii": False})

    items = get_all_nahju_bilingue_list()
    return JsonResponse({
        "ok": True,
        "meta": NAHJU_EDITION_META,
        "total": len(items),
        "max_verse": 244,
        "versets": items,
    }, json_dumps_params={"ensure_ascii": False})


def nahju_chapitre(request, slug):
    """Lecteur bilingue verset par verset (AR = FR), lecture intégrale, quiz & révision des erreurs."""
    chapitre, prev_ch, next_ch = get_chapitre_by_slug(slug)
    if not chapitre:
        raise Http404("Chapitre Nahju Qadâ'il Hâj introuvable")

    deck = build_nahju_deck(chapitre)
    verbatim = get_chapitre_verbatim_versets(chapitre)
    ar_count = sum(1 for v in verbatim if v.get("ar"))
    req_mode = (request.GET.get("mode") or "guided").strip().lower()
    if req_mode not in ("guided", "reader", "quiz"):
        req_mode = "guided"

    return render(request, "bibliotheque/nahju/chapitre.html", {
        "chapitre": chapitre,
        "edition_meta": NAHJU_EDITION_META,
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
    })


def nahju_examen(request, exam_slug):
    """Test de fin de Porte (gratuit), Examen Final 100 Q (500 FCFA) ou Révision des erreurs."""
    if exam_slug == "mes-erreurs":
        prog = _get_session_progress(request)
        session_wrongs = list((prog.get("wrong_questions") or {}).values())
        exam = {
            "slug": "mes-erreurs",
            "is_final": False,
            "is_errors_review": True,
            "badge": "🎯 Révision Ciblée",
            "titre": "Mes Questions à Revoir · Nahju Qadâ'il Hâj",
            "sous_titre": "Rejoue tes erreurs jusqu'à maîtrise complète — chaque bonne réponse les valide !",
            "questions": session_wrongs,
        }
        return render(request, "bibliotheque/nahju/examen.html", {
            "exam": exam,
            "questions_json": json.dumps(session_wrongs, ensure_ascii=False),
            "total_questions": len(session_wrongs),
        })

    exam = get_nahju_exam(exam_slug)
    if not exam:
        raise Http404("Examen Nahju Qadâ'il Hâj introuvable")

    if exam_slug == "examen-final":
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), login_url="/login/")
        summary = NahjuAchat.get_access_summary(
            request.user,
            include_staff=(request.GET.get("apercu") == "1"),
        )
        missing_target = NahjuAchat.get_required_unlock_target_for_exam(summary, exam_slug)
        if missing_target:
            return render_exam_paywall(
                request,
                NAHJU_PAYMENT_CFG,
                target_slug=missing_target,
                reason_label=(
                    f"Les 4 Grandes Portes et leurs tests sont entièrement gratuits. "
                    f"Le Grand Examen Final Certifiant (100 questions variées sur tout le livre) coûte {NahjuAchat.FINAL_EXAM_PRICE} FCFA."
                ),
            )

    return render(request, "bibliotheque/nahju/examen.html", {
        "exam": exam,
        "questions_json": json.dumps(exam["questions"], ensure_ascii=False),
        "total_questions": len(exam["questions"]),
    })


@login_required(login_url='/login/')
def nahju_debloquer(request):
    """Page de paiement Wave / Orange Money pour le Grand Examen Final 100 Q (500 FCFA)."""
    return render_exam_paywall(request, NAHJU_PAYMENT_CFG, target_slug="examen-final")


@login_required(login_url='/login/')
@require_POST
def nahju_initier_paiement(request):
    """Initie un paiement Wave vérifié (500 FCFA pour le Grand Examen Final 100 Q)."""
    return initier_exam_paiement(request, NAHJU_PAYMENT_CFG)


@login_required(login_url='/login/')
def nahju_paiement_callback(request):
    """Retour après paiement Wave / DexPay avec vérification stricte côté serveur."""
    return exam_paiement_callback(request, NAHJU_PAYMENT_CFG)


@login_required(login_url='/login/')
def nahju_verifier_paiement(request, reference):
    """Vérifie le statut d'un achat Nahju par référence."""
    return render_exam_verify_response(request, NAHJU_PAYMENT_CFG, get_object_or_404(NahjuAchat, reference=reference))


@login_required(login_url='/login/')
def nahju_verifier_paiement_id(request, achat_id):
    """Vérifie le statut d'un achat Nahju sans exposer de référence interne dans l'URL."""
    return render_exam_verify_response(request, NAHJU_PAYMENT_CFG, get_object_or_404(NahjuAchat, id=achat_id))


@login_required(login_url='/login/')
@require_POST
def nahju_declarer_wave(request, achat_id):
    """Enregistre le numéro Wave et l'info de transfert après paiement sur Wave."""
    return declarer_exam_wave(request, NAHJU_PAYMENT_CFG, achat_id)


@csrf_exempt
def nahju_paiement_webhook(request):
    """Webhook sécurisé (HMAC ou double vérification serveur) pour Nahju Qadâ'il Hâj."""
    code, body = traiter_webhook_paiement(request, NahjuAchat, validate_amount=True)
    return HttpResponse(body, status=code)


@login_required(login_url='/login/')
def nahju_paiement_simulation(request, reference):
    """Simulateur réservé strictement aux transactions de test sandbox (sim_*)."""
    return exam_paiement_simulation(request, NAHJU_PAYMENT_CFG, reference)


@csrf_exempt
@require_POST
def nahju_save_progress(request):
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

    wq = prog.setdefault("wrong_questions", {})
    for fixed_key in (payload.get("fixed_keys") or [])[:100]:
        wq.pop(str(fixed_key), None)
    for item in (payload.get("wrong_items") or [])[:60]:
        if isinstance(item, dict) and item.get("key") and item.get("question"):
            entry = {
                "key": str(item["key"]),
                "type": str(item.get("type") or "qcm")[:24],
                "chapitre": str(item.get("chapitre") or slug)[:120],
                "slug": str(item.get("slug") or slug)[:80],
                "question": str(item["question"])[:400],
                "options": list(item.get("options") or [])[:6],
                "answer": int(item.get("answer") or 0),
                "explication": str(item.get("explication") or "")[:500],
            }
            for extra_k in ("accepts", "correct_display", "chips", "paires"):
                if item.get(extra_k) is not None:
                    entry[extra_k] = item[extra_k]
            wq[str(item["key"])] = entry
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

    request.session["nahju_progress"] = prog
    request.session.modified = True

    if note_20 >= 18:
        merci_msg = "Mâshâ'Allah ! Cheikh Ahmadou Bamba (KLM) a prié pour que Nahju Qadâ'il Hâj réforme les états spirituels de quiconque l'étudie et l'applique (v.38) !"
    elif note_20 >= 14:
        merci_msg = "Alhamdoulillah ! Très belle maîtrise des règles d'al-adab. Revois les rares points restants pour viser 20/20."
    elif note_20 >= 10:
        merci_msg = "Bravo pour ton effort ! Chaque verset médité rapproche du noble comportement. Rejoue tes erreurs ci-dessous pour ancrer chaque règle."
    else:
        merci_msg = "Merci pour ton assiduité ! Relis les versets bilingues AR/FR calmement puis rejoue le quiz à ton rythme."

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
