import datetime
import json
import uuid

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .fedapay_service import (
    creer_transaction_masaalik,
    valider_achat_confirme,
    verifier_transaction_fedapay,
)
from .masaalik_data import (
    MASAALIK_EDITION_META,
    MASAALIK_PORTES,
    build_masaalik_deck,
    get_all_chapitres,
    get_all_masaalik_bilingue_list,
    get_chapitre_by_slug,
    get_chapitre_verbatim_versets,
    get_masaalik_exam,
    get_masaalik_stats,
)
from .models import MasaalikAchat, TazawwudLecon, TazawwudQuestion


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


def _build_unlock_roadmap(summary):
    """Prépare la liste ordonnée des 5 épreuves payantes de Masaalikul Jinaan."""
    labels = [
        ("porte-1", "Test Final · Porte I", "Débloque la Porte II (Ch. 12–18)"),
        ("porte-2", "Test Final · Porte II", "Débloque la Porte III (Ch. 19–24)"),
        ("porte-3", "Test Final · Porte III", "Débloque la Porte IV (Ch. 25–32)"),
        ("porte-4", "Test Final · Porte IV", "Ouvre l'accès au Grand Examen Final"),
        ("examen-final", "Grand Examen Final", "25 questions sur tout le livre (v.1–1562)"),
    ]
    rows = []
    for slug, titre, desc in labels:
        paid = (slug in summary["paid_targets"]) or summary["has_full_pack"]
        rows.append({
            "slug": slug,
            "titre": titre,
            "desc": desc,
            "prix": MasaalikAchat.UNIT_PRICE,
            "paid": paid,
        })
    return rows


def _render_masaalik_paywall(request, target_slug="porte-1", reason_label=None):
    """Affiche l'écran de verrouillage Wave / DexPay pour Masaalikul Jinaan."""
    summary = MasaalikAchat.get_access_summary(request.user)
    if target_slug not in MasaalikAchat.ORDERED_TARGETS and target_slug != "COMPLET":
        target_slug = "porte-1"

    target_label = MasaalikAchat.TARGET_LABELS.get(target_slug, "Test Final Masaalikul Jinaan")
    roadmap = _build_unlock_roadmap(summary)

    pending_achat = None
    if request.user.is_authenticated:
        pending_achat = MasaalikAchat.objects.filter(
            user=request.user, statut="PENDING"
        ).order_by("-date_creation").first()

    return render(request, "bibliotheque/masaalik/verrouille.html", {
        "edition_meta": MASAALIK_EDITION_META,
        "target_slug": target_slug,
        "target_label": target_label,
        "reason_label": reason_label or f"Le déblocage via Wave vérifié (DexPay) est requis pour accéder à : {target_label}.",
        "unit_price": MasaalikAchat.UNIT_PRICE,
        "full_raw_price": MasaalikAchat.FULL_RAW_PRICE,
        "full_promo_price": MasaalikAchat.FULL_PROMO_PRICE,
        "access_summary": summary,
        "roadmap": roadmap,
        "pending_achat": pending_achat,
    })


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
            "desc": "Éducation spirituelle, purification des organes et élévation morale selon Cheikh Ahmadou Bamba (KLM).",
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
    summary = MasaalikAchat.get_access_summary(request.user)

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

    portes_view = []
    for porte in MASAALIK_PORTES:
        p_copy = dict(porte)
        p_id = porte["id"]
        p_code = porte["code"]
        p_copy["door_unlocked"] = p_id in summary["unlocked_doors"]
        p_copy["exam_unlocked"] = p_code in summary["unlocked_exams"]
        p_copy["required_unlock_target"] = (
            MasaalikAchat.get_required_unlock_target_for_door(summary, p_id)
            or MasaalikAchat.get_required_unlock_target_for_exam(summary, p_code)
            or p_code
        )
        portes_view.append(p_copy)

    first_missing_target = next(
        (t for t in MasaalikAchat.ORDERED_TARGETS if t not in summary["paid_targets"]),
        "porte-1",
    )

    context = {
        "portes": portes_view,
        "edition_meta": MASAALIK_EDITION_META,
        "total_chapitres": len(all_ch),
        "total_questions": sum(len(c["questions"]) for c in all_ch),
        "total_versets": mj_stats["total_versets"],
        "arabic_count": mj_stats["arabic_count"],
        "week_days": week_days,
        "today_iso": today_iso,
        "yest_iso": yest_iso,
        "access_summary": summary,
        "unit_price": MasaalikAchat.UNIT_PRICE,
        "full_raw_price": MasaalikAchat.FULL_RAW_PRICE,
        "full_promo_price": MasaalikAchat.FULL_PROMO_PRICE,
        "final_exam_unlocked": "examen-final" in summary["unlocked_exams"],
        "first_missing_target": first_missing_target,
        "session_progress_json": json.dumps(prog, ensure_ascii=False),
        "all_chapitres_meta_json": json.dumps(
            [
                {
                    "slug": c["slug"],
                    "num": c["num"],
                    "titre": c["titre"],
                    "versets": c["versets"],
                    "q_count": len(c.get("questions") or []),
                    "door_unlocked": c["porte_id"] in summary["unlocked_doors"],
                }
                for c in all_ch
            ],
            ensure_ascii=False,
        ),
    }
    return render(request, "bibliotheque/masaalik/home.html", context)


def masaalik_livre(request):
    """Lecteur bilingue Arabe / Français de Masālik al-Jinān (respecte les Portes débloquées)."""
    all_ch = get_all_chapitres()
    mj_stats = get_masaalik_stats()
    summary = MasaalikAchat.get_access_summary(request.user)
    max_verse = summary["max_verse"]

    chapitres_nav = [
        {
            "num": c["num"],
            "slug": c["slug"],
            "titre": c["titre"],
            "versets": c["versets"],
            "unlocked": c["porte_id"] in summary["unlocked_doors"],
        }
        for c in all_ch
        if c["porte_id"] in summary["unlocked_doors"]
    ]
    next_missing = next(
        (t for t in MasaalikAchat.ORDERED_TARGETS if t not in summary["paid_targets"]),
        "porte-1",
    )

    return render(request, "bibliotheque/masaalik/livre.html", {
        "edition_meta": MASAALIK_EDITION_META,
        "total_versets": max_verse,
        "book_total_versets": mj_stats["total_versets"],
        "arabic_count": mj_stats["arabic_count"],
        "chapitres_nav": chapitres_nav,
        "initial_verse": request.GET.get("v", ""),
        "initial_query": request.GET.get("q", ""),
        "access_summary": summary,
        "is_partial_lock": not summary["has_full_pack"],
        "next_unlock_target": next_missing,
        "unit_price": MasaalikAchat.UNIT_PRICE,
    })


def api_masaalik_versets(request):
    """Retourne les versets bilingues AR/FR accessibles pour le compte (Portes débloquées)."""
    summary = MasaalikAchat.get_access_summary(request.user)
    max_verse = summary["max_verse"]

    req_slug = (request.GET.get("slug") or "").strip()
    if req_slug:
        chapitre, _, _ = get_chapitre_by_slug(req_slug)
        if not chapitre:
            return JsonResponse({"ok": False, "error": "Chapitre introuvable."}, status=404)
        missing = MasaalikAchat.get_required_unlock_target_for_door(summary, chapitre["porte_id"])
        if missing:
            return JsonResponse({
                "ok": False,
                "requires_payment": True,
                "unlock_target": missing,
                "error": "Cette Grande Porte est verrouillée. Débloquez l'épreuve précédente via Wave (250 FCFA) ou le Pack -15%.",
            }, status=403)
        versets = get_chapitre_verbatim_versets(chapitre)
        return JsonResponse({
            "ok": True,
            "meta": MASAALIK_EDITION_META,
            "total": len(versets),
            "versets": versets,
        }, json_dumps_params={"ensure_ascii": False})

    all_items = get_all_masaalik_bilingue_list()
    items = [v for v in all_items if int(v.get("n") or 0) <= max_verse]
    return JsonResponse({
        "ok": True,
        "meta": MASAALIK_EDITION_META,
        "total": len(items),
        "max_verse": max_verse,
        "is_partial_lock": not summary["has_full_pack"],
        "versets": items,
    }, json_dumps_params={"ensure_ascii": False})


@login_required(login_url='/login/')
def masaalik_chapitre(request, slug):
    """Lecteur bilingue verset par verset (AR = FR), lecture intégrale, quiz & révision des erreurs."""
    chapitre, prev_ch, next_ch = get_chapitre_by_slug(slug)
    if not chapitre:
        raise Http404("Chapitre Masaalikul Jinaan introuvable")

    summary = MasaalikAchat.get_access_summary(request.user)
    missing_target = MasaalikAchat.get_required_unlock_target_for_door(summary, chapitre["porte_id"])
    if missing_target:
        return _render_masaalik_paywall(
            request,
            target_slug=missing_target,
            reason_label=(
                f"La {chapitre['porte_titre']} (Ch.{chapitre['num']}) est verrouillée sans paiement. "
                f"Débloquez d'abord le test final précédent (250 FCFA) ou tout Masaalikul Jinaan (-15%) par Wave."
            ),
        )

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
        "porte_exam_unlocked": chapitre.get("porte_code") in summary["unlocked_exams"],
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

    summary = MasaalikAchat.get_access_summary(request.user)
    missing_target = MasaalikAchat.get_required_unlock_target_for_exam(summary, exam_slug)
    if missing_target:
        return _render_masaalik_paywall(
            request,
            target_slug=missing_target,
            reason_label=(
                f"« {exam['titre']} » est un test final payant ({MasaalikAchat.UNIT_PRICE} FCFA). "
                f"Réglez par Wave (DexPay) ou profitez du Pack Complet -15% pour continuer."
            ),
        )

    return render(request, "bibliotheque/masaalik/examen.html", {
        "exam": exam,
        "questions_json": json.dumps(exam["questions"], ensure_ascii=False),
        "total_questions": len(exam["questions"]),
    })


@login_required(login_url='/login/')
def masaalik_debloquer(request):
    """Page dédiée de déblocage Wave / DexPay pour Masaalikul Jinaan."""
    target = (request.GET.get("target") or "porte-1").strip()
    return _render_masaalik_paywall(request, target_slug=target)


@login_required(login_url='/login/')
@require_POST
def masaalik_initier_paiement(request):
    """Initie un paiement Wave vérifié via DexPay (250 FCFA par test final ou Pack Complet -15%)."""
    target_slug = (request.POST.get("target_slug") or "COMPLET").strip()
    summary = MasaalikAchat.get_access_summary(request.user)

    if summary["has_full_pack"]:
        return redirect("masaalik_home")

    if target_slug == "COMPLET":
        type_achat = "COMPLET"
        montant = summary["pack_price"]
        if montant <= 0:
            return redirect("masaalik_home")
        item_name = f"Masaalikul Jinaan - Pack Complet Promo -15% ({montant} FCFA)"
    elif target_slug in MasaalikAchat.ORDERED_TARGETS:
        if target_slug in summary["paid_targets"]:
            return redirect("masaalik_home")
        type_achat = "FINAL" if target_slug == "examen-final" else "PORTE"
        montant = MasaalikAchat.UNIT_PRICE
        item_name = f"Masaalikul Jinaan - {MasaalikAchat.TARGET_LABELS.get(target_slug, target_slug)}"
    else:
        return redirect("masaalik_debloquer")

    reference = f"MSJ-{timezone.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    achat = MasaalikAchat.objects.create(
        user=request.user,
        type_achat=type_achat,
        target_slug=target_slug,
        montant=montant,
        reference=reference,
        statut="PENDING",
    )

    callback_url = request.build_absolute_uri(reverse("masaalik_paiement_callback"))
    webhook_url = request.build_absolute_uri(reverse("masaalik_paiement_webhook"))
    customer_data = {
        "firstname": request.user.first_name or request.user.username,
        "lastname": request.user.last_name or "SDM",
        "email": request.user.email,
        "phone": (request.POST.get("telephone") or "").strip(),
    }

    result = creer_transaction_masaalik(achat, item_name, customer_data, callback_url, webhook_url=webhook_url)
    if result.get("success") and result.get("checkout_url"):
        return redirect(result["checkout_url"])

    return render(request, "bibliotheque/masaalik/paiement_status.html", {
        "achat": achat,
        "statut_visuel": "erreur",
        "message": result.get("error", "Impossible d'initier la session de paiement Wave / DexPay."),
    })


def _verify_and_finalize_masaalik_achat(achat):
    """Interroge DexPay côté serveur et valide l'achat uniquement si approuvé pour le bon montant."""
    tx_check = verifier_transaction_fedapay(achat.reference or achat.fedapay_transaction_id)
    if not tx_check.get("success"):
        return "error", "Impossible de vérifier la transaction auprès de DexPay pour le moment."

    status = str(tx_check.get("status") or "").lower()
    tx_data = tx_check.get("data") or {}
    if status == "approved":
        reported_amount = tx_data.get("amount")
        if reported_amount is not None:
            try:
                if int(float(reported_amount)) < int(achat.montant):
                    achat.statut = "DECLINED"
                    achat.save(update_fields=["statut"])
                    return "declined", "Le montant confirmé est inférieur au tarif requis."
            except (TypeError, ValueError):
                pass
        valider_achat_confirme(achat, tx_data)
        return "approved", "Paiement Wave confirmé ! Votre accès Masaalikul Jinaan est immédiatement débloqué."

    if status == "pending":
        return "pending", "Paiement en attente de confirmation Wave / DexPay. Validez dans l'app Wave puis actualisez."

    achat.statut = "DECLINED" if status in ("declined", "failed") else "CANCELED"
    achat.save(update_fields=["statut"])
    return "declined", f"Le paiement n'a pas abouti (statut : {status}). Aucun accès n'a été débloqué."


def _post_unlock_redirect_info(achat):
    """Retourne l'URL et le libellé du bouton principal après validation du paiement Masaalik."""
    if achat.target_slug in ("porte-1", "porte-2", "porte-3", "porte-4", "examen-final"):
        return reverse("masaalik_examen", args=[achat.target_slug]), f"Lancer : {MasaalikAchat.TARGET_LABELS.get(achat.target_slug, achat.target_slug)}"
    return reverse("masaalik_home"), "Continuer Masaalikul Jinaan"


@login_required(login_url='/login/')
def masaalik_paiement_callback(request):
    """Retour après paiement Wave / DexPay avec vérification stricte côté serveur."""
    tx_id = request.GET.get("id")
    reference = request.GET.get("reference") or request.GET.get("ref")

    achat = None
    if reference:
        achat = MasaalikAchat.objects.filter(reference=str(reference)).first()
    if not achat and tx_id:
        achat = MasaalikAchat.objects.filter(fedapay_transaction_id=str(tx_id)).first()

    if not achat or (achat.user_id != request.user.id and not request.user.is_superuser):
        return render(request, "bibliotheque/masaalik/paiement_status.html", {
            "statut_visuel": "erreur",
            "message": "Transaction introuvable ou non autorisée pour ce compte.",
        })

    outcome, msg = _verify_and_finalize_masaalik_achat(achat)
    next_url, next_label = _post_unlock_redirect_info(achat)
    visual = {"approved": "succes", "pending": "attente"}.get(outcome, "echec")
    return render(request, "bibliotheque/masaalik/paiement_status.html", {
        "achat": achat,
        "statut_visuel": visual,
        "message": msg,
        "next_url": next_url,
        "next_label": next_label,
    })


@login_required(login_url='/login/')
def masaalik_verifier_paiement(request, reference):
    """Permet de revérifier manuellement auprès de DexPay une transaction Wave en attente."""
    achat = get_object_or_404(MasaalikAchat, reference=reference)
    if achat.user_id != request.user.id and not request.user.is_superuser:
        raise Http404("Transaction introuvable.")

    outcome, msg = _verify_and_finalize_masaalik_achat(achat)
    next_url, next_label = _post_unlock_redirect_info(achat)
    visual = {"approved": "succes", "pending": "attente"}.get(outcome, "echec")
    return render(request, "bibliotheque/masaalik/paiement_status.html", {
        "achat": achat,
        "statut_visuel": visual,
        "message": msg,
        "next_url": next_url,
        "next_label": next_label,
    })


@csrf_exempt
def masaalik_paiement_webhook(request):
    """Webhook IPN DexPay pour valider de manière idempotente les achats Masaalikul Jinaan."""
    if request.method != "POST":
        return HttpResponse("Method not allowed", status=405)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        event_name = str(payload.get("event") or payload.get("name") or payload.get("type") or "").lower()
        entity = payload.get("data") or payload.get("entity") or payload
        ref = entity.get("reference") or payload.get("reference")
        tx_id = entity.get("id") or payload.get("id")

        achat = None
        if ref:
            achat = MasaalikAchat.objects.filter(reference=str(ref)).first()
        if not achat and tx_id:
            achat = MasaalikAchat.objects.filter(fedapay_transaction_id=str(tx_id)).first()
        if not achat:
            return HttpResponse("No matching Masaalik transaction", status=400)

        raw_status = str(entity.get("status") or payload.get("status") or "").lower()
        if raw_status in ("completed", "paid", "success", "succeeded", "approved") or any(
            k in event_name for k in ("completed", "paid", "success", "approved")
        ):
            reported_amount = entity.get("amount")
            if reported_amount is not None and int(float(reported_amount)) < int(achat.montant):
                achat.statut = "DECLINED"
                achat.save(update_fields=["statut"])
                return HttpResponse("Amount mismatch", status=400)
            valider_achat_confirme(achat, payload)
        elif raw_status in ("failed", "declined", "canceled", "cancelled", "expired") or any(
            k in event_name for k in ("failed", "declined", "cancel")
        ):
            achat.statut = "CANCELED" if "cancel" in (raw_status + event_name) else "DECLINED"
            achat.save(update_fields=["statut"])

        return HttpResponse("Webhook processed successfully", status=200)
    except Exception as exc:
        return HttpResponse(f"Webhook error: {exc}", status=400)


@login_required(login_url='/login/')
def masaalik_paiement_simulation(request, reference):
    """Simulateur réservé strictement aux transactions de test sandbox (sim_*)."""
    achat = get_object_or_404(MasaalikAchat, reference=reference, user=request.user)
    if not str(achat.fedapay_transaction_id or "").startswith("sim_"):
        raise Http404("Simulateur indisponible pour une transaction réelle.")

    if request.method == "POST":
        if request.POST.get("action") == "payer":
            valider_achat_confirme(achat, {"simulateur": "bac_a_sable_msj"})
            next_url, _ = _post_unlock_redirect_info(achat)
            return redirect(next_url)
        achat.statut = "CANCELED"
        achat.save(update_fields=["statut"])
        return redirect("masaalik_home")

    return render(request, "bibliotheque/masaalik/paiement_status.html", {
        "achat": achat,
        "statut_visuel": "simulation",
        "message": "Mode Bac à sable actif (aucune clé live DexPay détectée).",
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
        merci_msg = "Mâshâ'Allah ! Merci infiniment pour ton sérieux et ta constance dans l'étude de Masaalikul Jinaan. Cheikh Ahmadou Bamba (KLM) a prié pour quiconque médite cet ouvrage (v.34–36) !"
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
