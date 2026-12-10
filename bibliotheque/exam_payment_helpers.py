import uuid

from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .fedapay_service import (
    build_wave_direct_url,
    creer_transaction_parcours,
    enregistrer_declaration_wave,
    valider_achat_confirme,
    verifier_transaction_fedapay,
)


def _post_unlock_redirect_info(achat, cfg):
    """Retourne l'URL et le libellé du bouton principal après validation d'un paiement d'examen."""
    if achat.target_slug in ("porte-1", "porte-2", "porte-3", "porte-4", "examen-final"):
        label = cfg["model"].TARGET_LABELS.get(achat.target_slug, achat.target_slug)
        return reverse(cfg["examen_url"], args=[achat.target_slug]), f"Lancer : {label}"
    return reverse(cfg["home_url"]), f"Continuer {cfg['short_name']}"


def render_exam_paywall(request, cfg, target_slug="examen-final", reason_label=None):
    """Affiche l'écran de paiement Wave / Orange Money pour le Grand Examen Final d'un parcours."""
    model_cls = cfg["model"]
    summary = model_cls.get_access_summary(
        request.user,
        include_staff=(request.GET.get("apercu") == "1"),
    )

    pending_achat = None
    if request.user.is_authenticated:
        for cand in model_cls.objects.filter(user=request.user, statut="PENDING").order_by("-date_creation")[:5]:
            if cand.fedapay_transaction_id or (cand.metadata_json or {}).get("declared_at"):
                pending_achat = cand
                break

    return render(request, cfg["verrouille_template"], {
        "edition_meta": cfg["edition_meta"],
        "target_slug": "examen-final",
        "target_label": cfg["target_label"],
        "reason_label": reason_label or cfg["default_reason"],
        "final_price": model_cls.FINAL_EXAM_PRICE,
        "access_summary": summary,
        "pending_achat": pending_achat,
        "exam_cfg": cfg,
        "home_url": reverse(cfg["home_url"]),
        "initier_url": reverse(cfg["initier_url"]),
        "apercu_url": f"{reverse(cfg['examen_url'], args=['examen-final'])}?apercu=1",
        "pending_verify_url": reverse(cfg["verifier_id_url"], args=[pending_achat.id]) if pending_achat else "",
    })


def initier_exam_paiement(request, cfg):
    """Initie un paiement sécurisé (Wave / NabooPay / DexPay / Wave direct) pour le Grand Examen Final."""
    model_cls = cfg["model"]
    summary = model_cls.get_access_summary(
        request.user,
        include_staff=(request.GET.get("apercu") == "1"),
    )
    if summary.get("final_exam_unlocked"):
        return redirect(cfg["examen_url"], exam_slug="examen-final")

    montant = model_cls.FINAL_EXAM_PRICE
    item_name = cfg["item_name_tpl"].format(montant=montant)
    reference = f"{cfg['ref_prefix']}-{timezone.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    achat = model_cls.objects.create(
        user=request.user,
        type_achat="FINAL",
        target_slug="examen-final",
        montant=montant,
        reference=reference,
        statut="PENDING",
    )

    callback_url = request.build_absolute_uri(reverse(cfg["callback_url"]))
    webhook_url = request.build_absolute_uri(reverse(cfg["webhook_url"]))
    customer_data = {
        "firstname": request.user.first_name or request.user.username,
        "lastname": request.user.last_name or "SDM",
        "email": request.user.email,
        "phone": (request.POST.get("telephone") or "").strip(),
    }

    result = creer_transaction_parcours(
        cfg["module_key"], achat, item_name, customer_data, callback_url, webhook_url=webhook_url
    )
    checkout_url = str(result.get("checkout_url") or "").strip()
    if result.get("success") and (checkout_url.startswith(("http://", "https://", "/"))):
        return redirect(checkout_url)

    status_ctx = {
        "achat": achat,
        "exam_cfg": cfg,
        "home_url": reverse(cfg["home_url"]),
        "debloquer_url": reverse(cfg["debloquer_url"]),
        "verifier_id_url": reverse(cfg["verifier_id_url"], args=[achat.id]),
        "declarer_wave_url": reverse(cfg["declarer_wave_url"], args=[achat.id]),
    }
    if result.get("use_wave_direct"):
        status_ctx.update({
            "statut_visuel": "wave_direct",
            "wave_direct_url": result.get("wave_direct_url") or build_wave_direct_url(achat.montant),
            "prefill_phone": customer_data.get("phone", ""),
            "message": "Effectuez le paiement sur Wave puis confirmez votre transfert ci-dessous.",
        })
        return render(request, cfg["status_template"], status_ctx)

    status_ctx.update({
        "statut_visuel": "erreur",
        "message": result.get("error", "Le paiement en ligne est momentanément indisponible. Veuillez réessayer dans quelques instants."),
    })
    return render(request, cfg["status_template"], status_ctx)


def verify_and_finalize_exam_achat(achat):
    """Vérifie le statut réel côté serveur (Wave / NabooPay / DexPay) avant déblocage de l'examen."""
    if achat.statut == "APPROVED":
        return "approved", "Paiement confirmé ! Votre accès au Grand Examen Final est débloqué."

    meta = achat.metadata_json or {}
    if meta.get("mode") == "wave_direct" and not str(achat.fedapay_transaction_id or "").strip():
        if achat.statut in ("DECLINED", "CANCELED"):
            return "declined", "Cette demande n'a pas été validée. Vous pouvez réessayer avec Wave."
        if meta.get("declared_at"):
            return "pending", "Votre transfert Wave a bien été transmis. Dès vérification, votre accès sera activé."
        return "wave_direct", "Finalisez votre paiement sur Wave puis confirmez votre transfert."

    tx_check = verifier_transaction_fedapay(achat.fedapay_transaction_id or achat.reference)
    if not tx_check.get("success"):
        return "error", "Impossible de confirmer votre paiement pour le moment. Réessayez dans quelques secondes."

    status = str(tx_check.get("status") or "").lower()
    tx_data = tx_check.get("data") or {}
    if status == "approved":
        reported_amount = tx_data.get("amount") or tx_data.get("amount_paid")
        if reported_amount is not None:
            try:
                if int(float(reported_amount)) < int(achat.montant):
                    achat.statut = "DECLINED"
                    achat.save(update_fields=["statut"])
                    return "declined", "Le montant reçu est inférieur au tarif requis."
            except (TypeError, ValueError):
                pass
        valider_achat_confirme(achat, tx_data)
        return "approved", "Paiement confirmé ! Votre accès au Grand Examen Final est immédiatement débloqué."

    if status == "pending":
        return "pending", "Votre paiement est en cours de validation. Confirmez dans votre application puis actualisez."

    achat.statut = "DECLINED" if status in ("declined", "failed") else "CANCELED"
    achat.save(update_fields=["statut"])
    return "declined", "Le paiement n'a pas été finalisé. Aucun montant n'a été débité."


def render_exam_verify_response(request, cfg, achat):
    """Rend l'écran de statut de paiement après contrôle d'appartenance (anti-IDOR)."""
    if achat.user_id != request.user.id and not request.user.is_superuser:
        raise Http404("Transaction introuvable.")
    outcome, msg = verify_and_finalize_exam_achat(achat)
    next_url, next_label = _post_unlock_redirect_info(achat, cfg)
    visual = {"approved": "succes", "pending": "attente", "wave_direct": "wave_direct"}.get(outcome, "echec")
    return render(request, cfg["status_template"], {
        "achat": achat,
        "exam_cfg": cfg,
        "statut_visuel": visual,
        "wave_direct_url": build_wave_direct_url(achat.montant),
        "message": msg,
        "next_url": next_url,
        "next_label": next_label,
        "home_url": reverse(cfg["home_url"]),
        "debloquer_url": reverse(cfg["debloquer_url"]),
        "verifier_id_url": reverse(cfg["verifier_id_url"], args=[achat.id]),
        "declarer_wave_url": reverse(cfg["declarer_wave_url"], args=[achat.id]),
    })


def exam_paiement_callback(request, cfg):
    """Point de retour après checkout passerelle avec lookup sécurisé par référence ou tx_id."""
    model_cls = cfg["model"]
    tx_id = request.GET.get("id") or request.GET.get("order_id")
    reference = request.GET.get("reference") or request.GET.get("ref")

    achat = None
    if reference:
        achat = model_cls.objects.filter(reference=str(reference)).first()
    if not achat and tx_id:
        achat = model_cls.objects.filter(fedapay_transaction_id=str(tx_id)).first()

    if not achat or (achat.user_id != request.user.id and not request.user.is_superuser):
        return render(request, cfg["status_template"], {
            "exam_cfg": cfg,
            "statut_visuel": "erreur",
            "message": "Transaction introuvable ou non autorisée pour ce compte.",
            "home_url": reverse(cfg["home_url"]),
            "debloquer_url": reverse(cfg["debloquer_url"]),
        })

    return render_exam_verify_response(request, cfg, achat)


def declarer_exam_wave(request, cfg, achat_id):
    """Enregistre la déclaration de transfert Wave direct sans jamais auto-approuver."""
    achat = get_object_or_404(cfg["model"], id=achat_id)
    if achat.user_id != request.user.id and not request.user.is_superuser:
        raise Http404("Transaction introuvable.")

    common_ctx = {
        "achat": achat,
        "exam_cfg": cfg,
        "home_url": reverse(cfg["home_url"]),
        "debloquer_url": reverse(cfg["debloquer_url"]),
        "verifier_id_url": reverse(cfg["verifier_id_url"], args=[achat.id]),
        "declarer_wave_url": reverse(cfg["declarer_wave_url"], args=[achat.id]),
    }

    if achat.statut == "APPROVED":
        next_url, next_label = _post_unlock_redirect_info(achat, cfg)
        common_ctx.update({
            "statut_visuel": "succes",
            "message": "Votre accès au Grand Examen Final est déjà activé !",
            "next_url": next_url,
            "next_label": next_label,
        })
        return render(request, cfg["status_template"], common_ctx)

    wave_phone = (request.POST.get("telephone") or "").strip()
    wave_info = (request.POST.get("wave_info") or "").strip()
    digits = "".join(ch for ch in wave_phone if ch.isdigit())
    if len(digits) < 8:
        common_ctx.update({
            "statut_visuel": "wave_direct",
            "wave_direct_url": build_wave_direct_url(achat.montant),
            "prefill_phone": wave_phone,
            "form_error": "Veuillez indiquer votre numéro Wave complet (ex : 77 123 45 67) pour que nous puissions identifier votre transfert.",
            "message": "Finalisez votre paiement sur Wave puis confirmez votre transfert.",
        })
        return render(request, cfg["status_template"], common_ctx)

    enregistrer_declaration_wave(
        achat,
        wave_phone=wave_phone,
        wave_info=wave_info,
        product_label=f"Grand Examen Final {cfg['short_name']} ({achat.montant} FCFA)",
    )
    common_ctx.update({
        "statut_visuel": "attente",
        "message": f"Merci ! Votre transfert Wave ({wave_phone}) est transmis pour vérification. Dès validation, votre accès s'ouvre et vous recevrez une notification.",
    })
    return render(request, cfg["status_template"], common_ctx)


def exam_paiement_simulation(request, cfg, reference):
    """Simulateur réservé strictement aux transactions de test sandbox (sim_*)."""
    achat = get_object_or_404(cfg["model"], reference=reference, user=request.user)
    if not str(achat.fedapay_transaction_id or "").startswith("sim_"):
        raise Http404("Simulateur indisponible pour une transaction réelle.")

    if request.method == "POST":
        if request.POST.get("action") == "payer":
            valider_achat_confirme(achat, {"simulateur": f"bac_a_sable_{cfg['ref_prefix'].lower()}"})
            next_url, _ = _post_unlock_redirect_info(achat, cfg)
            return redirect(next_url)
        achat.statut = "CANCELED"
        achat.save(update_fields=["statut"])
        return redirect(cfg["home_url"])

    return render(request, cfg["status_template"], {
        "achat": achat,
        "exam_cfg": cfg,
        "statut_visuel": "simulation",
        "message": "Mode test local actif.",
        "home_url": reverse(cfg["home_url"]),
        "debloquer_url": reverse(cfg["debloquer_url"]),
    })
