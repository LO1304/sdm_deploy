import hashlib
import hmac
import json
import logging
import re
import requests
from urllib.parse import urlparse
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)
_UUID_RE = re.compile(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')


def build_wave_direct_url(montant):
    """Construit le lien marchand officiel Wave avec le montant pré-rempli."""
    base = str(getattr(settings, 'WAVE_MERCHANT_URL', '') or 'https://pay.wave.com/m/M_sn_oKJOjytvdNuN/c/sn/').strip()
    sep = '&' if '?' in base else '?'
    return f"{base}{sep}amount={int(montant)}"


def creer_session_wave_api(achat, callback_url, error_url):
    """
    Appelle directement l'API officielle Wave Checkout (si WAVE_API_KEY est configurée).
    """
    wave_key = str(getattr(settings, 'WAVE_API_KEY', '') or '').strip()
    if not wave_key:
        return None
    payload = {
        'amount': str(int(achat.montant)),
        'currency': 'XOF',
        'client_reference': achat.reference,
        'success_url': callback_url,
        'error_url': error_url,
    }
    try:
        resp = requests.post(
            'https://api.wave.com/v1/checkout/sessions',
            json=payload,
            headers={
                'Authorization': f'Bearer {wave_key}',
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
            timeout=(8, 15),
        )
        data = _safe_json(resp)
        if resp.status_code in (200, 201) and _is_valid_checkout_url(data.get('wave_launch_url')):
            tx_id = str(data.get('id') or achat.reference)[:100]
            achat.fedapay_transaction_id = tx_id
            meta = dict(achat.metadata_json or {})
            meta.update({'provider': 'wave_api', 'mode': 'wave_api', 'wave_session': data})
            achat.metadata_json = meta
            achat.save()
            return {
                'success': True,
                'is_simulation': False,
                'checkout_url': data['wave_launch_url'].strip(),
                'transaction_id': tx_id,
            }
        logger.error("Wave API Checkout Error (%s): %s", resp.status_code, (resp.text or '')[:400])
    except Exception as exc:
        logger.warning("Wave API Checkout indisponible: %s", exc)
    return None


def creer_session_naboopay(achat, item_name, customer_data, callback_url, error_url, metadata_extra=None):
    """
    Crée une session de paiement officielle via NabooPay API v2 (Wave & Orange Money) :
    POST https://api.naboopay.com/api/v2/transactions
    """
    naboo_key = str(getattr(settings, 'NABOOPAY_API_KEY', '') or '').strip()
    if not naboo_key:
        return None

    payload = {
        'method_of_payment': ['wave', 'orange_money'],
        'success_url': callback_url,
        'error_url': error_url,
        'is_escrow': False,
        'fees_customer_side': False,
        'products': [
            {
                'name': str(item_name or 'SDM Mouride')[:100],
                'price': int(achat.montant),
                'quantity': 1,
                'description': f"SDM Mouride ({achat.reference})"[:160],
            }
        ],
    }

    try:
        resp = requests.post(
            'https://api.naboopay.com/api/v2/transactions',
            json=payload,
            headers={
                'Authorization': f'Bearer {naboo_key}',
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
            timeout=(6, 12),
        )
        data = _safe_json(resp)
        checkout_url = data.get('checkout_url') or (data.get('data') or {}).get('checkout_url')
        order_id = str(data.get('order_id') or (data.get('data') or {}).get('order_id') or '').strip()
        if resp.status_code in (200, 201) and _is_valid_checkout_url(checkout_url) and order_id:
            achat.fedapay_transaction_id = order_id[:100]
            meta = dict(achat.metadata_json or {})
            meta.update({
                'provider': 'naboopay',
                'mode': 'naboopay_v2',
                'order_id': order_id,
                'methods': data.get('method_of_payment') or ['wave', 'orange_money'],
                'checkout_url': checkout_url.strip(),
            })
            if metadata_extra:
                meta.update(metadata_extra)
            achat.metadata_json = meta
            achat.save()
            return {
                'success': True,
                'is_simulation': False,
                'checkout_url': checkout_url.strip(),
                'transaction_id': order_id,
            }
        logger.error("NabooPay Create Error (%s): %s", resp.status_code, (resp.text or '')[:400])
    except Exception as exc:
        logger.warning("NabooPay API indisponible: %s", exc)
    return None


def get_dexpay_keys():
    api_key = getattr(settings, 'DEXPAY_API_KEY', '') or getattr(settings, 'FEDAPAY_PUBLIC_KEY', '')
    api_secret = getattr(settings, 'DEXPAY_API_SECRET', '') or getattr(settings, 'FEDAPAY_SECRET_KEY', '')
    return api_key.strip(), api_secret.strip()


def get_dexpay_base_url():
    """
    Détermine automatiquement l'URL de base de l'API DexPay :
    - Sandbox / Test (pk_test_ / sk_test_) : https://api-sandbox.dexpay.africa/api/v1
    - Production (pk_live_ / sk_live_)     : https://api.dexpay.africa/api/v1
    """
    api_key, api_secret = get_dexpay_keys()
    env = getattr(settings, 'DEXPAY_ENVIRONMENT', 'test').lower()

    if api_key.startswith('pk_test_') or api_secret.startswith('sk_test_') or env in ['test', 'sandbox']:
        return 'https://api-sandbox.dexpay.africa/api/v1'
    return 'https://api.dexpay.africa/api/v1'


def get_dexpay_headers():
    api_key, api_secret = get_dexpay_keys()
    return {
        'x-api-key': api_key,
        'x-api-secret': api_secret,
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    }


def _safe_json(resp):
    """Parse JSON sans jamais lever JSONDecodeError si la passerelle renvoie du HTML."""
    if not resp or not getattr(resp, 'content', None):
        return {}
    try:
        parsed = resp.json()
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _is_valid_checkout_url(url_val):
    if not isinstance(url_val, str):
        return False
    u = url_val.strip()
    return u.startswith('https://') or u.startswith('http://') or u.startswith('/')


def _normalize_public_url(url_str, fallback_path='/tazawwud/paiement/callback/'):
    """
    DexPay valide strictement que success_url, failure_url et webhook_url
    soient des URLs publiques avec nom de domaine valide (pas localhost / testserver).
    """
    if not url_str:
        return f"https://sdm-mourit.onrender.com{fallback_path}"
    parsed = urlparse(url_str)
    host = (parsed.hostname or '').lower()
    if host in ['localhost', '127.0.0.1', 'testserver', '0.0.0.0', '']:
        path_and_query = parsed.path or fallback_path
        if parsed.query:
            path_and_query += f"?{parsed.query}"
        return f"https://sdm-mourit.onrender.com{path_and_query}"
    if url_str.startswith('http://') and ('onrender.com' in host or 'sdm-mouride.com' in host):
        return 'https://' + url_str[len('http://'):]
    return url_str


def creer_session_dexpay(achat, item_name, customer_data, callback_url, webhook_url=None, simulation_url=None, default_callback_path='/tazawwud/paiement/callback/', default_webhook_path='/tazawwud/paiement/webhook/', metadata_extra=None):
    """
    Helper générique partagé créant une session de paiement DexPay Africa
    (POST /api/v1/checkout-sessions), compatible Wave, Orange Money, Free Money et Carte.
    """
    api_key, api_secret = get_dexpay_keys()
    env = getattr(settings, 'DEXPAY_ENVIRONMENT', 'production').lower()
    is_sandbox_missing_keys = (not api_key or not api_secret or 'demo' in api_secret or 'mock' in api_secret)

    # Fallback simulation uniquement en l'absence de clés live (ou clé démo/mock explicite en local)
    if is_sandbox_missing_keys and env in ['test', 'sandbox', 'local', 'dev']:
        logger.warning("DexPay: Clés absentes ou démo, utilisation du mode simulation.")
        achat.fedapay_transaction_id = f"sim_{achat.reference}"
        meta = {
            'provider': 'dexpay_simulation',
            'simulated_at': timezone.now().isoformat(),
        }
        if metadata_extra:
            meta.update(metadata_extra)
        achat.metadata_json = meta
        achat.save()
        return {
            'success': True,
            'is_simulation': True,
            'checkout_url': simulation_url or f"/tazawwud/paiement/simulation/{achat.reference}/",
            'transaction_id': achat.fedapay_transaction_id,
        }

    if not api_key or not api_secret:
        logger.error("Configuration de passerelle paiement manquante sur le serveur.")
        wave_direct = build_wave_direct_url(achat.montant)
        meta = dict(achat.metadata_json or {})
        meta.update({'mode': 'wave_direct', 'provider': 'wave_direct'})
        achat.metadata_json = meta
        achat.save(update_fields=['metadata_json'])
        return {
            'success': False,
            'use_wave_direct': True,
            'wave_direct_url': wave_direct,
            'error_code': 'wave_direct_fallback',
            'error': "Effectuez le paiement directement avec Wave puis confirmez votre transfert.",
        }

    base_url = get_dexpay_base_url()
    clean_callback = _normalize_public_url(callback_url, default_callback_path)
    sep = '&' if '?' in clean_callback else '?'
    success_url = f"{clean_callback}{sep}reference={achat.reference}&status=success"
    failure_url = f"{clean_callback}{sep}reference={achat.reference}&status=failed"

    # Priorité 1 : Wave Checkout API officiel direct (si WAVE_API_KEY configurée)
    wave_res = creer_session_wave_api(achat, success_url, failure_url)
    if wave_res:
        return wave_res

    # Priorité 2 : NabooPay API v2 Live (Wave & Orange Money) si NABOOPAY_API_KEY configurée
    naboo_key = str(getattr(settings, 'NABOOPAY_API_KEY', '') or '').strip()
    if naboo_key:
        naboo_res = creer_session_naboopay(
            achat, item_name, customer_data, success_url, failure_url, metadata_extra=metadata_extra
        )
        if naboo_res:
            return naboo_res
        wave_direct = build_wave_direct_url(achat.montant)
        meta = dict(achat.metadata_json or {})
        meta.update({'mode': 'wave_direct', 'provider': 'wave_direct', 'gateway_fallback_reason': 'naboopay_unavailable'})
        achat.metadata_json = meta
        achat.save(update_fields=['metadata_json'])
        return {
            'success': False,
            'use_wave_direct': True,
            'wave_direct_url': wave_direct,
            'error_code': 'wave_direct_fallback',
            'error': "Finalisez votre paiement directement sur Wave ci-dessous.",
        }

    if not webhook_url:
        webhook_url = clean_callback.replace('/callback/', '/webhook/')
    clean_webhook = _normalize_public_url(webhook_url, default_webhook_path)

    payload = {
        "reference": achat.reference,
        "item_name": str(item_name)[:120],
        "amount": int(achat.montant),
        "currency": "XOF",
        "success_url": success_url,
        "failure_url": failure_url,
        "webhook_url": clean_webhook,
    }
    if customer_data and isinstance(customer_data, dict):
        phone = str(customer_data.get('phone') or '').strip()
        if phone and phone != '00000000':
            payload["customer_phone"] = phone

    try:
        if cache.get('sdm_dexpay_inactive_v1'):
            meta = dict(achat.metadata_json or {})
            meta.update({'mode': 'wave_direct', 'provider': 'wave_direct', 'gateway_fallback_reason': 'org_inactive_cached'})
            achat.metadata_json = meta
            achat.save(update_fields=['metadata_json'])
            return {
                'success': False,
                'use_wave_direct': True,
                'wave_direct_url': build_wave_direct_url(achat.montant),
                'error_code': 'org_inactive',
                'error': "Finalisez votre paiement directement sur Wave ci-dessous.",
            }
        url = f"{base_url}/checkout-sessions"
        resp = requests.post(url, json=payload, headers=get_dexpay_headers(), timeout=(4, 6))
        data = _safe_json(resp)

        if resp.status_code in [200, 201]:
            session_data = data.get('data') if isinstance(data.get('data'), dict) else data
            payment_url = (
                session_data.get('payment_url')
                or session_data.get('checkout_url')
                or session_data.get('url')
                or session_data.get('sandbox_payment_url')
                or (session_data.get('payment_attempt') or {}).get('cashout_url')
            )
            if not _is_valid_checkout_url(payment_url):
                logger.error("DexPay session creee sans URL de paiement valide: %s", str(data)[:400])
                meta = dict(achat.metadata_json or {})
                meta.update({'mode': 'wave_direct', 'provider': 'wave_direct'})
                achat.metadata_json = meta
                achat.save(update_fields=['metadata_json'])
                return {
                    'success': False,
                    'use_wave_direct': True,
                    'wave_direct_url': build_wave_direct_url(achat.montant),
                    'error_code': 'missing_checkout_url',
                    'error': "Effectuez le paiement directement avec Wave puis confirmez votre transfert.",
                }

            tx_ref = session_data.get('id') or session_data.get('reference') or achat.reference
            if tx_ref:
                achat.fedapay_transaction_id = str(tx_ref)[:100]
            meta = {
                'provider': 'dexpay',
                'session': session_data,
            }
            if metadata_extra:
                meta.update(metadata_extra)
            achat.metadata_json = meta
            achat.save()

            return {
                'success': True,
                'is_simulation': False,
                'checkout_url': payment_url.strip(),
                'transaction_id': str(tx_ref),
            }
        else:
            raw_msg = str(data.get('message') or '')
            logger.error("DexPay Create Error (%s): %s", resp.status_code, (resp.text or '')[:500])
            error_code = 'org_inactive' if 'not active' in raw_msg.lower() else f'http_{resp.status_code}'
            if error_code == 'org_inactive':
                cache.set('sdm_dexpay_inactive_v1', True, 900)
            meta = dict(achat.metadata_json or {})
            meta.update({'mode': 'wave_direct', 'provider': 'wave_direct', 'gateway_fallback_reason': error_code})
            achat.metadata_json = meta
            achat.save(update_fields=['metadata_json'])
            return {
                'success': False,
                'use_wave_direct': True,
                'wave_direct_url': build_wave_direct_url(achat.montant),
                'error_code': error_code,
                'error': "Finalisez votre paiement directement sur Wave ci-dessous.",
            }

    except requests.Timeout:
        logger.warning("Timeout lors de la creation de session DexPay pour %s", achat.reference)
        meta = dict(achat.metadata_json or {})
        meta.update({'mode': 'wave_direct', 'provider': 'wave_direct', 'gateway_fallback_reason': 'timeout'})
        achat.metadata_json = meta
        achat.save(update_fields=['metadata_json'])
        return {
            'success': False,
            'use_wave_direct': True,
            'wave_direct_url': build_wave_direct_url(achat.montant),
            'error_code': 'timeout',
            'error': "Finalisez votre paiement directement sur Wave ci-dessous.",
        }
    except Exception as e:
        logger.exception("Erreur lors de la communication avec DexPay: %s", e)
        meta = dict(achat.metadata_json or {})
        meta.update({'mode': 'wave_direct', 'provider': 'wave_direct', 'gateway_fallback_reason': 'network_error'})
        achat.metadata_json = meta
        achat.save(update_fields=['metadata_json'])
        return {
            'success': False,
            'use_wave_direct': True,
            'wave_direct_url': build_wave_direct_url(achat.montant),
            'error_code': 'network_error',
            'error': "Finalisez votre paiement directement sur Wave ci-dessous.",
        }


def creer_transaction_fedapay(achat, customer_data, callback_url, webhook_url=None):
    """
    Crée une session de paiement auprès de l'API officielle DexPay pour Tazawwudu-ç-Çighâr.
    """
    if achat.type_achat == 'COMPLET':
        item_name = "Tazawwudu-ç-Çighâr — Forfait Complet Révisions (Tout le Livre)"
    elif achat.module:
        item_name = f"Tazawwudu-ç-Çighâr — Révision Partie {achat.module.numero} ({achat.module.titre})"
    else:
        item_name = f"Tazawwudu-ç-Çighâr — {achat.get_type_achat_display()}"

    return creer_session_dexpay(
        achat=achat,
        item_name=item_name,
        customer_data=customer_data,
        callback_url=callback_url,
        webhook_url=webhook_url,
        simulation_url=f"/tazawwud/paiement/simulation/{achat.reference}/",
        default_callback_path='/tazawwud/paiement/callback/',
        default_webhook_path='/tazawwud/paiement/webhook/',
    )


def creer_transaction_parcours(module_key, achat, item_name, customer_data, callback_url, webhook_url=None):
    """Crée une session de paiement Wave / Mobile Money / NabooPay / DexPay pour un parcours Xam Xam."""
    prefix = f"/{module_key}"
    return creer_session_dexpay(
        achat=achat,
        item_name=item_name,
        customer_data=customer_data,
        callback_url=callback_url,
        webhook_url=webhook_url,
        simulation_url=f"{prefix}/paiement/simulation/{achat.reference}/",
        default_callback_path=f"{prefix}/paiement/callback/",
        default_webhook_path=f"{prefix}/paiement/webhook/",
        metadata_extra={'preferred_method': 'wave', 'module': module_key},
    )


def creer_transaction_masaalik(achat, item_name, customer_data, callback_url, webhook_url=None):
    """Crée une session de paiement Wave / Mobile Money pour Masaalikul Jinaan."""
    return creer_transaction_parcours('masaalik', achat, item_name, customer_data, callback_url, webhook_url=webhook_url)


def creer_transaction_nahju(achat, item_name, customer_data, callback_url, webhook_url=None):
    """Crée une session de paiement Wave / Mobile Money pour Nahju Qadâ'il Hâj."""
    return creer_transaction_parcours('nahju', achat, item_name, customer_data, callback_url, webhook_url=webhook_url)


def verifier_transaction_fedapay(transaction_id_or_ref):
    """
    Vérifie le statut réel d'une session de paiement directement auprès du serveur DexPay :
    GET {base_url}/checkout-sessions/{reference}
    Retourne: {'success': bool, 'status': 'approved'|'pending'|'declined'|'canceled', 'data': dict}
    """
    if not transaction_id_or_ref:
        return {'success': False, 'error': 'Référence manquante'}

    if str(transaction_id_or_ref).startswith('sim_'):
        return {
            'success': True,
            'status': 'approved',
            'is_simulation': True,
            'data': {'simulated': True},
        }

    wave_key = str(getattr(settings, 'WAVE_API_KEY', '') or '').strip()
    if wave_key and str(transaction_id_or_ref).startswith('cos-'):
        try:
            r_w = requests.get(
                f'https://api.wave.com/v1/checkout/sessions/{str(transaction_id_or_ref).strip()}',
                headers={'Authorization': f'Bearer {wave_key}', 'Accept': 'application/json'},
                timeout=(8, 15),
            )
            if r_w.status_code == 200:
                w_data = _safe_json(r_w)
                c_stat = str(w_data.get('checkout_status') or '').lower()
                p_stat = str(w_data.get('payment_status') or '').lower()
                if c_stat == 'complete' or p_stat == 'succeeded':
                    norm = 'approved'
                elif p_stat in ('cancelled', 'failed') or c_stat == 'expired':
                    norm = 'declined'
                else:
                    norm = 'pending'
                return {'success': True, 'status': norm, 'raw_status': p_stat or c_stat, 'data': w_data}
        except Exception as exc:
            logger.warning("Erreur verification Wave API: %s", exc)

    naboo_key = str(getattr(settings, 'NABOOPAY_API_KEY', '') or '').strip()
    ref_str = str(transaction_id_or_ref).strip()
    if naboo_key and _UUID_RE.match(ref_str):
        try:
            r_n = requests.get(
                f'https://api.naboopay.com/api/v2/transactions/{ref_str}',
                headers={'Authorization': f'Bearer {naboo_key}', 'Accept': 'application/json'},
                timeout=(6, 12),
            )
            if r_n.status_code == 200:
                n_data = _safe_json(r_n)
                n_stat = str(n_data.get('transaction_status') or n_data.get('status') or '').lower()
                if n_stat in ('paid', 'paid_and_done', 'paid_and_blocked', 'done', 'completed', 'succeeded', 'approved'):
                    norm = 'approved'
                elif n_stat in ('cancel', 'cancelled', 'canceled', 'failed', 'declined', 'expired', 'error'):
                    norm = 'declined'
                else:
                    norm = 'pending'
                return {'success': True, 'status': norm, 'raw_status': n_stat, 'data': n_data}
            logger.error("NabooPay Verify Error (%s) pour %s", r_n.status_code, ref_str)
            return {'success': False, 'error': "Impossible de vérifier ce paiement pour le moment."}
        except Exception as exc:
            logger.warning("Erreur verification NabooPay API: %s", exc)
            return {'success': False, 'error': "Impossible de vérifier ce paiement pour le moment."}

    base_url = get_dexpay_base_url()
    candidate_urls = (
        [f"{base_url}/checkout-sessions/reference/{ref_str}", f"{base_url}/checkout-sessions/{ref_str}"]
        if ref_str.startswith(('MSJ-', 'TZW-', 'NHJ-'))
        else [f"{base_url}/checkout-sessions/{ref_str}", f"{base_url}/checkout-sessions/reference/{ref_str}"]
    )
    try:
        resp = None
        for url in candidate_urls:
            r = requests.get(url, headers=get_dexpay_headers(), timeout=(8, 15))
            resp = r
            if r.status_code == 200:
                break
        if resp is not None and resp.status_code == 200:
            raw = _safe_json(resp)
            tx = raw.get('data') if isinstance(raw.get('data'), dict) else raw
            raw_status = str(tx.get('status') or '').lower()
            attempt_status = str((tx.get('payment_attempt') or {}).get('status') or '').lower()
            completed_at = tx.get('completed_at')
            total_payments = int(tx.get('total_payments') or 0)

            if (
                raw_status in ['completed', 'paid', 'success', 'succeeded', 'approved']
                or attempt_status in ['completed', 'paid', 'success', 'succeeded', 'approved']
                or completed_at is not None
                or total_payments > 0
            ):
                norm_status = 'approved'
            elif raw_status in ['failed', 'declined', 'expired', 'error'] or attempt_status in ['failed', 'declined']:
                norm_status = 'declined'
            elif raw_status in ['canceled', 'cancelled'] or attempt_status in ['canceled', 'cancelled']:
                norm_status = 'canceled'
            else:
                norm_status = 'pending'

            return {
                'success': True,
                'status': norm_status,
                'raw_status': raw_status,
                'data': tx,
            }
        else:
            status_code = resp.status_code if resp is not None else 0
            logger.error("DexPay Verify Error (%s) pour %s", status_code, ref_str)
            return {
                'success': False,
                'error': "Impossible de vérifier ce paiement pour le moment.",
            }
    except Exception as e:
        logger.exception("Erreur lors de la vérification DexPay: %s", e)
        return {
            'success': False,
            'error': "Impossible de vérifier ce paiement pour le moment.",
        }


def valider_achat_confirme(achat, transaction_details=None):
    """
    Passe l'achat en APPROVED de manière idempotente et accorde l'accès.
    """
    if achat.statut == 'APPROVED':
        return True  # Déjà validé (idempotence)

    achat.statut = 'APPROVED'
    achat.date_confirmation = timezone.now()
    if transaction_details:
        current_meta = achat.metadata_json or {}
        current_meta['confirmation'] = transaction_details
        achat.metadata_json = current_meta
    achat.save()
    logger.info(f"Achat {achat.reference} ({achat.type_achat}) validé pour {achat.user.username}")
    return True


def enregistrer_declaration_wave(achat, wave_phone, wave_info='', product_label='Examen'):
    """Enregistre la déclaration structurée d'un transfert Wave direct et notifie l'administrateur."""
    from django.contrib.auth import get_user_model
    from .models import Notification

    meta = dict(achat.metadata_json or {})
    meta.update({
        'mode': 'wave_direct',
        'provider': 'wave_direct',
        'wave_phone': str(wave_phone or '').strip()[:30],
        'wave_info': str(wave_info or '').strip()[:120],
        'declared_at': timezone.now().isoformat(),
    })
    achat.metadata_json = meta
    achat.save(update_fields=['metadata_json'])

    try:
        User = get_user_model()
        admins = User.objects.filter(is_superuser=True, is_active=True)[:5]
        info_txt = f" ({wave_info})" if wave_info else ""
        for adm in admins:
            Notification.objects.create(
                user=adm,
                titre=f"Transfert Wave à valider ({achat.montant} F)",
                message=f"{achat.user.username} a déclaré un transfert Wave depuis le {wave_phone}{info_txt} pour {product_label}.",
                type_notif='RAPPEL',
                url_action='/admin/',
            )
    except Exception as exc:
        logger.warning("Notification admin Wave Direct non envoyée: %s", exc)


def valider_achat_et_notifier(achat, product_label='Votre contenu', unlock_url='/', source='admin_wave'):
    """Valide un achat en base et notifie immédiatement l'étudiant."""
    from .models import Notification

    valider_achat_confirme(achat, {'validated_by': source, 'validated_at': timezone.now().isoformat()})
    try:
        Notification.objects.create(
            user=achat.user,
            titre="Paiement Wave confirmé !",
            message=f"Votre paiement de {achat.montant} FCFA pour « {product_label} » est validé. Votre accès est activé !",
            type_notif='RAPPEL',
            url_action=unlock_url,
        )
    except Exception as exc:
        logger.warning("Notification confirmation étudiant non envoyée: %s", exc)


def _verify_wave_hmac_signature(request, raw_body_bytes):
    """Vérifie la signature HMAC entrante (Wave-Signature ou X-Naboopay-Signature / X-Signature)."""
    naboo_secret = str(getattr(settings, 'NABOOPAY_WEBHOOK_SECRET', '') or '').strip()
    naboo_sig = str(
        request.headers.get('X-Naboopay-Signature') or request.headers.get('X-Signature') or ''
    ).strip()
    if naboo_secret and naboo_sig:
        expected_naboo = hmac.new(naboo_secret.encode('utf-8'), raw_body_bytes, hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected_naboo, naboo_sig):
            return True

    secret = str(getattr(settings, 'WAVE_WEBHOOK_SECRET', '') or '').strip()
    sig_header = str(request.headers.get('Wave-Signature') or '').strip()
    if not secret or not sig_header:
        return False
    parts = {}
    for kv in sig_header.split(','):
        if '=' in kv:
            k, v = kv.split('=', 1)
            parts[k.strip()] = v.strip()
    ts = parts.get('t', '')
    v1 = parts.get('v1', '')
    if not ts or not v1:
        return False
    signed_payload = f"{ts}".encode('utf-8') + raw_body_bytes
    expected = hmac.new(secret.encode('utf-8'), signed_payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, v1)


def traiter_webhook_paiement(request, model_class, validate_amount=True):
    """
    Traite un webhook Wave/DexPay de façon cryptographiquement sûre :
    - Vérifie HMAC Wave-Signature si présent et secret configuré ;
    - Sinon, ne fait JAMAIS confiance au JSON entrant seul et re-interroge le serveur passerelle.
    """
    if request.method != 'POST':
        return 405, "Method not allowed"

    raw_bytes = request.body or b''
    try:
        payload = json.loads(raw_bytes.decode('utf-8'))
    except Exception:
        return 400, "Invalid JSON"

    event_name = str(payload.get('event') or payload.get('name') or payload.get('type') or '').lower()
    entity = payload.get('data') or payload.get('entity') or payload
    if not isinstance(entity, dict):
        entity = {}

    ref = (
        entity.get('client_reference')
        or entity.get('reference')
        or payload.get('reference')
        or (entity.get('custom_metadata') or {}).get('reference')
    )
    tx_id = (
        entity.get('order_id')
        or payload.get('order_id')
        or entity.get('id')
        or payload.get('id')
    )

    achat = None
    if ref:
        achat = model_class.objects.filter(reference=str(ref)).first()
    if not achat and tx_id:
        achat = model_class.objects.filter(fedapay_transaction_id=str(tx_id)).first()
    if not achat:
        return 400, "No matching transaction"

    hmac_verified = _verify_wave_hmac_signature(request, raw_bytes)

    raw_status = str(
        entity.get('transaction_status')
        or payload.get('transaction_status')
        or entity.get('payment_status')
        or entity.get('status')
        or payload.get('status')
        or ''
    ).lower()
    claims_approved = raw_status in (
        'completed', 'paid', 'paid_and_done', 'paid_and_blocked', 'done', 'success', 'succeeded', 'approved'
    ) or any(k in event_name for k in ('completed', 'paid', 'success', 'approved'))
    claims_declined = raw_status in ('failed', 'declined', 'cancel', 'canceled', 'cancelled', 'expired') or any(
        k in event_name for k in ('failed', 'declined', 'cancel')
    )

    if not claims_approved and not claims_declined:
        return 200, "Webhook ignored"

    # Anti-spoofing : sans HMAC vérifié, re-interroger impérativement l'API officielle Wave/DexPay
    server_data = entity
    server_status = 'approved' if claims_approved else ('canceled' if 'cancel' in (raw_status + event_name) else 'declined')
    if not hmac_verified:
        tx_check = verifier_transaction_fedapay(achat.fedapay_transaction_id or achat.reference)
        if not tx_check.get('success'):
            logger.warning("Webhook non vérifié rejeté pour %s", achat.reference)
            return 403, "Unverified webhook payload"
        server_status = str(tx_check.get('status') or '').lower()
        server_data = tx_check.get('data') or {}

    if server_status == 'approved':
        if validate_amount:
            reported_amount = server_data.get('amount')
            if reported_amount is not None:
                try:
                    if int(float(reported_amount)) < int(achat.montant):
                        achat.statut = 'DECLINED'
                        achat.save(update_fields=['statut'])
                        return 400, "Amount mismatch"
                except (TypeError, ValueError):
                    pass
        valider_achat_confirme(achat, server_data or payload)
    elif server_status in ('declined', 'canceled'):
        if achat.statut != 'APPROVED':
            achat.statut = 'CANCELED' if server_status == 'canceled' else 'DECLINED'
            achat.save(update_fields=['statut'])

    return 200, "Webhook processed successfully"
