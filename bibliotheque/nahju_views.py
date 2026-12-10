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
    from .progression_rules import (
        PASS_NOTE_20,
        build_sequential_curriculum_state,
        is_staff_preview,
    )
    prog = _get_session_progress(request)
    all_ch = get_all_chapitres()
    nj_stats = get_nahju_stats()
    staff_preview = is_staff_preview(request)
    seq = build_sequential_curriculum_state(NAHJU_PORTES, prog, staff_preview=staff_preview)
    summary = NahjuAchat.get_access_summary(
        request.user,
        include_staff=staff_preview,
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
        "portes": seq["portes_view"],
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
        "min_pass_note": int(PASS_NOTE_20),
        "staff_preview": staff_preview,
        "seq_state": seq,
        "session_progress_json": json.dumps(prog, ensure_ascii=False),
        "all_chapitres_meta_json": json.dumps(
            [
                {
                    "slug": c["slug"],
                    "num": c["num"],
                    "titre": c["titre"],
                    "versets": c["versets"],
                    "q_count": len(c.get("questions") or []),
                    "door_unlocked": seq["chapters_state"].get(c["slug"], {}).get("is_unlocked", False),
                    "is_passed": seq["chapters_state"].get(c["slug"], {}).get("is_passed", False),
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
    from .progression_rules import (
        PASS_NOTE_20,
        build_sequential_curriculum_state,
        guard_curriculum_step,
        is_staff_preview,
    )
    chapitre, prev_ch, next_ch = get_chapitre_by_slug(slug)
    if not chapitre:
        raise Http404("Chapitre Nahju Qadâ'il Hâj introuvable")

    prog = _get_session_progress(request)
    staff_preview = is_staff_preview(request)
    seq = build_sequential_curriculum_state(NAHJU_PORTES, prog, staff_preview=staff_preview)
    locked_resp = guard_curriculum_step(
        request,
        course_title="Nahju Qadâ'il Hâj",
        target_label=f"Chapitre {chapitre['num']} · {chapitre['titre']}",
        seq_state=seq,
        step_kind="chapter",
        step_key=slug,
        chapter_url_name="nahju_chapitre",
        home_url_name="nahju_home",
    )
    if locked_resp:
        return locked_resp

    ch_state = seq["chapters_state"].get(slug, {})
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
        "current_is_passed": bool(ch_state.get("is_passed") or staff_preview),
        "current_best_note": ch_state.get("best_note_20", 0),
        "min_pass_note": int(PASS_NOTE_20),
        "staff_preview": staff_preview,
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

    if exam_slug.startswith("porte-"):
        from .progression_rules import (
            build_sequential_curriculum_state,
            guard_curriculum_step,
            is_staff_preview,
        )
        prog = _get_session_progress(request)
        seq = build_sequential_curriculum_state(
            NAHJU_PORTES, prog, staff_preview=is_staff_preview(request)
        )
        locked_resp = guard_curriculum_step(
            request,
            course_title="Nahju Qadâ'il Hâj",
            target_label=exam["titre"],
            seq_state=seq,
            step_kind="exam",
            step_key=exam_slug,
            chapter_url_name="nahju_chapitre",
            home_url_name="nahju_home",
        )
        if locked_resp:
            return locked_resp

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


def _nahju_merci_msg(*, note_20, attempt_passed, already_passed, is_review_only):
    from .progression_rules import PASS_NOTE_20
    if is_review_only:
        return "Bravo ! Chaque erreur maîtrisée renforce durablement ta conduite (al-adab)."
    if note_20 >= 18:
        return "Mâshâ'Allah ! Cheikh Ahmadou Bamba (KLM) a prié pour que Nahju Qadâ'il Hâj réforme les états spirituels de quiconque l'étudie et l'applique (v.38) !"
    if attempt_passed:
        return "Alhamdoulillah ! Chapitre validé (≥ 12/20) : l'étape suivante est désormais débloquée."
    if already_passed:
        return f"Note de {note_20}/20 (déjà validé précédemment). Rejoue tes erreurs pour viser 20/20 !"
    return f"Moyenne insuffisante ({note_20}/20) : obtiens au moins {int(PASS_NOTE_20)}/20 pour valider ce chapitre et débloquer le suivant."


@csrf_exempt
@require_POST
def nahju_save_progress(request):
    """Sauvegarde la note /20, les étoiles, les XP, la flamme et valide à partir de 12/20."""
    from .progression_rules import save_curriculum_progress
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"ok": False, "error": "JSON invalide"}, status=400)

    return save_curriculum_progress(
        request,
        prog=_get_session_progress(request),
        session_key="nahju_progress",
        portes=NAHJU_PORTES,
        payload=payload,
        valid_slugs={c["slug"] for c in get_all_chapitres()},
        merci_builder_fn=_nahju_merci_msg,
    )
