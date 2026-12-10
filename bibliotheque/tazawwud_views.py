import json
import random
import re
import unicodedata
import uuid
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse, HttpResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.db.models import Sum, Count, Q
from django.urls import reverse

from .models import (
    TazawwudModule, TazawwudLecon, TazawwudQuestion, TazawwudChoix,
    TazawwudProgression, TazawwudReponseHistorique, TazawwudAchat,
    TazawwudCompagnon, TazawwudDefi, TazawwudBadge
)
from .fedapay_service import (
    build_wave_direct_url, creer_transaction_fedapay,
    enregistrer_declaration_wave, traiter_webhook_paiement,
    verifier_transaction_fedapay, valider_achat_confirme
)
from .tazawwud_data import (
    TAZAWWUD_EDITION_META,
    get_all_tazawwud_bilingue_api_list,
    get_tazawwud_stats,
    get_versets_for_lecon,
)
from .progression_rules import (
    PASS_NOTE_20,
    build_tazawwud_progression_state,
    guard_tazawwud_lecon,
    is_staff_preview,
)


def _normalize_short_answer(text):
    """Normalise une réponse courte (accents, casse, espaces, ponctuation légère)."""
    s = unicodedata.normalize('NFKD', str(text or '').strip().lower())
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[\"'`’.,;:!?()\-_/]+", ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def _clean_tazawwud_text(raw):
    """Nettoie les artefacts OCR bénins sans jamais altérer le sens du texte source."""
    if not raw:
        return ''
    txt = str(raw).replace('\r\n', '\n').replace('\r', '\n')
    # Réduire les espaces multiples à l'intérieur des lignes
    txt = '\n'.join(re.sub(r'[ \t]{2,}', ' ', ln).strip() for ln in txt.split('\n'))
    # Corriger les coupures OCR évidentes courantes dans la base Tazawwud
    fixes = [
        (r'\bBienfaisan ce\b', 'Bienfaisance'),
        (r'\bd e\b', 'de'),
        (r'\bleç ons\b', 'leçons'),
        (r'\bl e\b', 'le'),
        (r'\bl a\b', 'la'),
        (r'\bd u\b', 'du'),
        (r'\bq u\'', "qu'"),
        (r'\bd\' ', "d'"),
        (r'\bl\' ', "l'"),
        (r'\s+([,.;:!?])', r'\1'),
    ]
    for pat, rep in fixes:
        txt = re.sub(pat, rep, txt)
    return txt.strip()


def _parse_tazawwud_verses(raw):
    """Extrait les versets numérotés ('12. Texte...') d'un texte_source Tazawwud."""
    cleaned = _clean_tazawwud_text(raw)
    if not cleaned:
        return []
    blocks = [b.strip() for b in re.split(r'\n+', cleaned) if b.strip()]
    verses = []
    for blk in blocks:
        m = re.match(r'^(\d{1,3})\s*[.)\-:]\s*(.+)$', blk)
        if m:
            verses.append({'num': int(m.group(1)), 'texte': m.group(2).strip()})
        elif verses and not blk.startswith(('۞', '•', '—', '#', 'Bâb', 'CHAPITRE', 'PARTIE')):
            verses[-1]['texte'] = (verses[-1]['texte'] + ' ' + blk).strip()
    return verses


def _get_question_correct_text(question):
    """Retourne un libellé lisible de la bonne réponse pour l'affichage 'À revoir'."""
    if question.type_question in ('qcm', 'vrai_faux'):
        c = question.choix.filter(est_correct=True).first()
        return c.texte if c else ''
    if question.type_question == 'texte_court':
        acc = (question.donnees_extra or {}).get('reponses_acceptees') or []
        return acc[0] if acc else ''
    if question.type_question == 'association':
        paires = (question.donnees_extra or {}).get('paires') or []
        return ' · '.join(f"{p.get('gauche', '')} → {p.get('droite', '')}" for p in paires[:4])
    return ''


def _get_active_erreurs(user, module_id=None, lecon_id=None):
    """
    Retourne (active_errors_list, mastered_from_errors_count) :
    Une question est 'à revoir' UNIQUEMENT si la DERNIÈRE tentative de l'utilisateur
    est fausse. Dès qu'il la réussit en révision/quiz, elle passe en 'maîtrisée' !
    """
    qs = TazawwudReponseHistorique.objects.filter(user=user).select_related(
        'question', 'question__lecon', 'question__lecon__module'
    ).prefetch_related('question__choix').order_by('-date_tentative', '-id')
    if module_id:
        qs = qs.filter(question__lecon__module_id=module_id)
    if lecon_id:
        qs = qs.filter(question__lecon_id=lecon_id)

    latest_by_q = {}
    ever_wrong_q = set()
    for h in qs:
        qid = h.question_id
        if qid not in latest_by_q:
            latest_by_q[qid] = h
        if not h.est_correct:
            ever_wrong_q.add(qid)

    active = []
    mastered_count = 0
    for qid, h in latest_by_q.items():
        if not h.est_correct:
            h.bonne_reponse = _get_question_correct_text(h.question)
            active.append(h)
        elif qid in ever_wrong_q:
            mastered_count += 1
    return active, mastered_count


def get_rappels_tazawwud():
    """
    Extrait les rappels spirituels vérifiés (versets sources et synthèses à retenir)
    directement depuis les leçons de Tazawwudu-ç-Çighâr.
    """
    lecons = TazawwudLecon.objects.filter(est_revision_finale=False).select_related('module').order_by('module__numero', 'numero')
    rappels = []
    arabic_headers = {
        1: "بَابُ الْمُقَدِّمَةِ وَالتَّوْبَةِ",
        2: "بَابُ الْإِيمَانِ وَالتَّوْحِيدِ",
        3: "بَابُ الْإِسْلَامِ وَالطَّهَارَةِ",
        4: "بَابُ الصَّلَاةِ وَالصِّيَامِ",
        5: "بَابُ الْإِحْسَانِ وَالتَّصَوُّفِ",
    }
    for l in lecons:
        bilingue = get_versets_for_lecon(l)
        if bilingue:
            first_v = bilingue[0]
            verset_extrait = f"v.{first_v['num']} · {first_v['fr']}"[:220]
            ar_vers = first_v.get('ar') or arabic_headers.get(l.module.numero if l.module else 1, "تَزَوُّدُ الصِّغَارِ")
        else:
            verset_extrait = (l.texte_source or "").strip().split('\n')[0][:220]
            ar_vers = arabic_headers.get(l.module.numero if l.module else 1, "تَزَوُّدُ الصِّغَارِ")
        retenir_lignes = [line.strip("•-* \t") for line in (l.a_retenir or "").strip().split('\n') if line.strip()]
        sagesse = retenir_lignes[0] if retenir_lignes else l.description
        rappels.append({
            'lecon_id': l.id,
            'numero': l.numero,
            'titre': l.titre,
            'chapitre': f"Partie {l.module.numero} · {l.module.titre}" if l.module else "Le Viatique",
            'arabe': ar_vers,
            'verset': verset_extrait,
            'sagesse': sagesse,
            'points_cles': retenir_lignes[:3],
        })
    return rappels


GRANDES_ETAPES_META = {
    1: {
        'plage_vers': 'Vers 1 à 92 · 92 vers',
        'arabe': 'بَابُ الْمُقَدِّمَةِ وَالْإِيمَانِ وَالتَّوْحِيدِ',
        'sous_titre': 'Al-Muqaddimah & Al-Imân (La Profession de Foi)',
        'objectif_spirituel': "Enraciner la croyance authentique (Aqîdah) dans le cœur et connaître son Créateur par Ses Attributs de perfection.",
        'piliers_cles': [
            'Intention & Jeunesse',
            'Imân · Islâm · Ihsân',
            'Tawhîd (41 Attributs)',
            'Les 10 Grands Anges',
            'Les 104 Livres Célestes',
            'Les 25 Prophètes & Envoyés',
            'Jour Ultime & Décret Divin',
        ],
        'chiffres_cles': '41 Attributs · 10 Anges · 104 Livres · 6 Piliers de la Foi',
    },
    2: {
        'plage_vers': 'Vers 93 à 163 · 71 vers',
        'arabe': 'بَابُ الْإِسْلَامِ وَالتَّزْكِيَةِ وَالتَّوْبَةِ',
        'sous_titre': 'Al-Islâm I · Piliers, Pureté & Garde des 7 Membres',
        'objectif_spirituel': "Purifier son corps, ses habits et ses 7 organes par le repentir sincère avant de se tenir devant Allah.",
        'piliers_cles': [
            'Les 5 Piliers de l\'Islâm',
            'Shahâdah & Excellence du Dhikr',
            'Sacralité des 5 Prières',
            'Pureté Légale (Tahârah)',
            'Garde des 7 Organes',
            'Repentir Sincère (At-Tawbah)',
            'Distinction Fard / Sunnah',
        ],
        'chiffres_cles': '5 Piliers · 3 Puretés · 7 Organes à garder · 4 Conditions du Repentir',
    },
    3: {
        'plage_vers': 'Vers 164 à 205 · 42 vers',
        'arabe': 'بَابُ فَرَائِضِ الصَّلَاةِ وَالطَّهَارَةِ',
        'sous_titre': 'Al-Islâm II · Fiqh de la Prière, du Wudû\', du Ghusl & du Tayammum',
        'objectif_spirituel': "Accomplir ses ablutions, son bain rituel et sa prière exactement selon les règles validées par les savants malikites.",
        'piliers_cles': [
            '15 Obligations de la Prière',
            '18 Sunan (8 Mu\'akkadah)',
            'Ablutions Wudû\' (7 Fard / 8 Sunan)',
            'Bain Rituel Ghusl (5 Fard / 4 Sunan)',
            'Tayammum (8 Fard / 3 Sunan)',
        ],
        'chiffres_cles': '15 Fard Prière · 7 Fard Wudû\' · 5 Fard Ghusl · 8 Fard Tayammum',
    },
    4: {
        'plage_vers': 'Vers 206 à 273 · 68 vers',
        'arabe': 'بَابُ الصِّيَامِ وَالزَّكَاةِ وَالْحَجِّ وَالْقَضَاءِ',
        'sous_titre': 'Al-Islâm III · Jeûne, Zakât, Hajj & Rattrapage des Prières',
        'objectif_spirituel': "Maîtriser le Jeûne, la Zakât, le Hajj et savoir rattraper sans erreur toute unité de prière manquée derrière l'Imam.",
        'piliers_cles': [
            'Jeûne Siyâm (2 Fard / 3 Sunan)',
            'Aumône Zakât (4 Fard / 3 Sunan)',
            'Pèlerinage Hajj (4 Piliers / 12 Sunan)',
            'Invocation après le Wudû\'',
            'Rattrapage derrière l\'Imam (Masbûq)',
            'Prière du Malade',
        ],
        'chiffres_cles': '2 Fard Jeûne · 4 Fard Zakât · 4 Piliers Hajj · 5 Cas de Rattrapage',
    },
    5: {
        'plage_vers': 'Vers 274 à 308 · 35 vers',
        'arabe': 'بَابُ الْإِحْسَانِ وَالتَّصَوُّفِ وَالْخَاتِمَةِ',
        'sous_titre': 'Al-Ihsân & At-Tasawwuf · Excellence Spirituelle & Sagesse Finale',
        'objectif_spirituel': "Atteindre la présence du cœur (Ihsân), polir son âme auprès d'un Guide éclairé et saisir les 5 trésors de la vie.",
        'piliers_cles': [
            'Degré suprême de l\'Ihsân',
            'Science & Scrupule (Wara\')',
            'Sincérité (Ikhlâs) & Gratitude',
            'Guide Spirituel Éclairé (Cheikh)',
            'Les 5 Situations avant leurs 5 contraires',
            'Épilogue & Du\'â de Bonne Fin',
        ],
        'chiffres_cles': '2 Stations de l\'Ihsân · 4 Vertus Cardinales · 5 Trésors de la Vie',
    },
}


def tazawwud_livre(request):
    """Lecteur intégral bilingue Arabe / Français de Tazawwudu-ç-Çighâr (v.1 à v.308)."""
    modules_nav = [
        {"numero": m.numero, "titre": m.titre}
        for m in TazawwudModule.objects.all().order_by("numero")
    ]
    lecon_id_map = {
        f"{l.module.numero}:{l.numero}": l.id
        for l in TazawwudLecon.objects.filter(est_revision_finale=False).select_related("module")
        if l.module
    }
    stats = get_tazawwud_stats()
    return render(request, "bibliotheque/tazawwud/livre.html", {
        "edition_meta": TAZAWWUD_EDITION_META,
        "total_versets": stats["total_versets"],
        "arabic_count": stats["arabic_count"],
        "modules_nav": modules_nav,
        "lecon_id_map_json": json.dumps(lecon_id_map),
        "initial_verse": request.GET.get("v", ""),
        "initial_query": request.GET.get("q", ""),
    })


def api_tazawwud_versets(request):
    """Retourne les 308 vers bilingues AR/FR de Tazawwudu-ç-Çighâr au format JSON."""
    items = get_all_tazawwud_bilingue_api_list()
    req_mod = (request.GET.get("module") or "").strip()
    if req_mod.isdigit():
        mod_num = int(req_mod)
        items = [v for v in items if v.get("mod") == mod_num]
    return JsonResponse({
        "ok": True,
        "meta": TAZAWWUD_EDITION_META,
        "total": len(items),
        "versets": items,
    }, json_dumps_params={"ensure_ascii": False})


# ── 1. ACCUEIL DU PARCOURS TAZAWWUD ──

@login_required
def tazawwud_home(request):
    """Page d'accueil du parcours avec la route d'apprentissage."""
    modules = TazawwudModule.objects.all().order_by('numero')
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)
    progression.verifier_semaine_reset()

    total_lecons = TazawwudLecon.objects.filter(est_revision_finale=False).count()
    terminees_ids = set(progression.lecons_terminees.values_list('id', flat=True))
    lecons_ord_terminees_count = TazawwudLecon.objects.filter(
        est_revision_finale=False, id__in=terminees_ids
    ).count()
    pourcentage = int((lecons_ord_terminees_count / total_lecons * 100) if total_lecons > 0 else 0)

    # Vérification des accès aux révisions intensives
    a_forfait_complet = TazawwudAchat.a_acces_revision(request.user)
    modules_payes_ids = list(TazawwudAchat.objects.filter(
        user=request.user, type_achat='MODULE', statut='APPROVED'
    ).values_list('module_id', flat=True))

    # Réponses ACTIVES à revoir (dernière tentative incorrecte — disparaissent dès maîtrise !)
    active_erreurs, nb_erreurs_maitrisees = _get_active_erreurs(request.user)
    nb_erreurs = len(active_erreurs)
    erreurs_par_module = {}
    erreurs_par_lecon = {}
    for err in active_erreurs:
        lid = err.question.lecon_id if err.question else None
        mid = err.question.lecon.module_id if err.question and err.question.lecon else None
        if lid:
            erreurs_par_lecon[lid] = erreurs_par_lecon.get(lid, 0) + 1
        if mid:
            erreurs_par_module[mid] = erreurs_par_module.get(mid, 0) + 1

    bab_gradients = {
        1: 'from-emerald-600 to-teal-700',
        2: 'from-amber-600 to-yellow-700',
        3: 'from-sky-600 to-teal-700',
        4: 'from-teal-600 to-emerald-800',
        5: 'from-yellow-600 to-amber-700',
    }

    staff_preview = is_staff_preview(request)
    tz_state = build_tazawwud_progression_state(
        request.user, request.session, staff_preview=staff_preview
    )
    lecon_states = tz_state['lecon_states']
    modules_data = []
    for m in modules:
        m_lecons = list(m.lecons.exclude(numero=99).order_by('numero'))
        m_ord = [l for l in m_lecons if not l.est_revision_finale]
        m_rev = next((l for l in m_lecons if l.est_revision_finale), None)
        m_total = len(m_ord)
        m_done = sum(1 for l in m_ord if lecon_states.get(l.id, {}).get('is_passed', l.id in terminees_ids))
        m_pct = int((m_done / m_total * 100) if m_total > 0 else 0)
        is_unlocked = bool(
            tz_state['module_rev_unlocked'].get(m.id, False)
        )
        meta = GRANDES_ETAPES_META.get(m.numero, {})
        nb_questions_mod = TazawwudQuestion.objects.filter(lecon__module=m).exclude(lecon__numero=99).count()
        ord_items = []
        for l in m_ord:
            lst = lecon_states.get(l.id, {})
            l_unlocked = bool(lst.get('is_unlocked', staff_preview))
            l_done = bool(lst.get('is_passed', l.id in terminees_ids))
            l_errs = erreurs_par_lecon.get(l.id, 0)
            l_note = lst.get('best_note_20', 0)
            l_retake = bool(lst.get('needs_retake', False))
            ord_items.append({
                'lecon': l,
                'done': l_done,
                'unlocked': l_unlocked,
                'best_note_20': l_note,
                'needs_retake': l_retake,
                'blocking_lecon': lst.get('blocking_lecon'),
                'nb_erreurs': l_errs,
                'nb_questions': l.questions.count(),
                'vers_label': f"v.{l.vers_debut}–{l.vers_fin}" if (l.vers_debut and l.vers_fin) else '',
                'status': (
                    'locked'
                    if not l_unlocked
                    else ('errors' if l_errs > 0 else ('retake' if l_retake else ('done' if l_done else 'todo')))
                ),
            })
        door_unlocked = bool(staff_preview or any(it['unlocked'] for it in ord_items))
        modules_data.append({
            'module': m,
            'couleur': bab_gradients.get(m.numero, 'from-emerald-600 to-teal-700'),
            'total_lecons': m_total,
            'lecons_terminees': m_done,
            'pourcentage': m_pct,
            'revision_payee': True,
            'revision_unlocked': is_unlocked,
            'door_unlocked': door_unlocked,
            'meta': meta,
            'lecons_list': m_lecons,
            'ord_items': ord_items,
            'revision_lecon': m_rev,
            'nb_questions': nb_questions_mod,
            'nb_erreurs': erreurs_par_module.get(m.id, 0),
        })

    # Leçon réelle de la Grande Révision Finale (évite le 404 de l'ID 99 codé en dur)
    revision_finale_lecon = TazawwudLecon.objects.filter(numero=99).first() or TazawwudLecon.objects.filter(
        est_revision_finale=True, titre__icontains='finale'
    ).first()

    # Rappels vivants du Viatique
    rappels_list = get_rappels_tazawwud()
    rappel_du_jour = rappels_list[timezone.now().day % len(rappels_list)] if rappels_list else None

    # ── ÉVOLUTION 7 JOURS & COACH "MODE DUOLINGO" (série, jours faits vs jours sautés) ──
    today_d = timezone.now().date()
    day_names_fr = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
    jours_7 = []
    for i in range(6, -1, -1):
        jd = today_d - timedelta(days=i)
        done_day = TazawwudReponseHistorique.objects.filter(
            user=request.user, date_tentative__date=jd
        ).exists()
        jours_7.append({
            'label': day_names_fr[jd.weekday()],
            'num': jd.day,
            'done': done_day,
            'is_today': (jd == today_d),
            'missed': (not done_day and jd < today_d),
        })

    done_today = jours_7[-1]['done']
    missed_yesterday = jours_7[-2]['missed'] if len(jours_7) >= 2 else False
    missed_days_count = sum(1 for j in jours_7[:-1] if j['missed'])

    # Calcul de la série active réelle (consécutive jusqu'à aujourd'hui ou hier)
    streak_live = progression.serie_jours or 0
    if done_today and streak_live == 0:
        streak_live = 1

    # Prochaine leçon recommandée (première leçon non terminée)
    next_lecon = TazawwudLecon.objects.filter(est_revision_finale=False).exclude(
        id__in=terminees_ids
    ).order_by('module__numero', 'numero').first() or TazawwudLecon.objects.filter(
        est_revision_finale=False
    ).order_by('module__numero', 'numero').first()

    if done_today:
        coach_mode = 'done_today'
        coach_title = f"Bravo ! Journée validée · Série {streak_live} jour(s) 🔥"
        coach_msg = "Tu as nourri ton âme aujourd'hui avec Tazawwudu-ç-Çighâr. Reviens demain ou continue une étape bonus !"
    elif missed_yesterday:
        coach_mode = 'missed'
        coach_title = "🔥 Rappel de Série : Tu as sauté hier !"
        coach_msg = f"Attention ! {missed_days_count} jour(s) manqué(s) cette semaine. Cheikh Ahmadou Bamba t'attend : fais juste 2 minutes maintenant pour rallumer ta flamme !"
    else:
        coach_mode = 'todo_today'
        coach_title = f"🔥 Ta flamme de {streak_live} jour(s) attend ta leçon du jour !" if streak_live > 0 else "🔥 Lance ta série quotidienne Tazawwudu-ç-Çighâr !"
        coach_msg = "Ne laisse pas passer la journée sans lire 3 petites cartes du livre et répondre aux questions intermédiaires (2 min) !"

    context = {
        'modules_data': modules_data,
        'terminees_ids': terminees_ids,
        'progression': progression,
        'total_lecons_ord': total_lecons,
        'lecons_ord_terminees': lecons_ord_terminees_count,
        'total_questions_count': TazawwudQuestion.objects.count(),
        'pourcentage': pourcentage,
        'a_forfait_complet': a_forfait_complet,
        'nb_erreurs': nb_erreurs,
        'nb_erreurs_maitrisees': nb_erreurs_maitrisees,
        'active_erreurs_preview': active_erreurs[:3],
        'revision_finale_lecon': revision_finale_lecon,
        'rappel_du_jour': rappel_du_jour,
        'rappels_json': json.dumps(rappels_list, ensure_ascii=False),
        'jours_7': jours_7,
        'streak_live': streak_live,
        'done_today': done_today,
        'coach_mode': coach_mode,
        'coach_title': coach_title,
        'coach_msg': coach_msg,
        'next_lecon': next_lecon,
        'tazawwud_stats': get_tazawwud_stats(),
        'min_pass_note': int(PASS_NOTE_20),
        'first_blocking': tz_state['first_blocking'],
    }
    return render(request, 'bibliotheque/tazawwud/home.html', context)


# ── 2. TABLEAU DE BORD DE L'ÉLÈVE ──

@login_required
def tazawwud_dashboard(request):
    """
    Tableau de bord complet de l'élève :
    - Progression dans chaque grande partie du livre
    - Résultats et réponses à revoir
    - Activité de la semaine (7 derniers jours) et streak
    - Quiz gratuits vs révisions payantes
    - Compagnons & Classement de la semaine
    """
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)
    progression.verifier_semaine_reset()

    modules = TazawwudModule.objects.all().order_by('numero')
    a_forfait_complet = TazawwudAchat.a_acces_revision(request.user)
    modules_payes_ids = set(TazawwudAchat.objects.filter(
        user=request.user, type_achat='MODULE', statut='APPROVED'
    ).values_list('module_id', flat=True))

    terminees_ids = set(progression.lecons_terminees.values_list('id', flat=True))

    # Détail par module
    modules_stats = []
    for m in modules:
        lecons = m.lecons.all()
        lecons_ord = lecons.filter(est_revision_finale=False)
        revision = lecons.filter(est_revision_finale=True).first()

        nb_ord_total = lecons_ord.count()
        nb_ord_done = lecons_ord.filter(id__in=terminees_ids).count()
        rev_done = (revision.id in terminees_ids) if revision else False
        is_rev_unlocked = True

        modules_stats.append({
            'module': m,
            'nb_lecons': nb_ord_total,
            'nb_terminees': nb_ord_done,
            'pourcentage': int((nb_ord_done / nb_ord_total * 100) if nb_ord_total > 0 else 0),
            'revision': revision,
            'revision_terminee': rev_done,
            'revision_debloquee': is_rev_unlocked,
            'prix_fcfa': 0,
        })

    # Réponses ACTIVES à revoir (dernière tentative incorrecte, distinctes par question)
    active_erreurs, nb_erreurs_maitrisees = _get_active_erreurs(request.user)
    erreurs = active_erreurs[:20]

    # Taux de réussite global
    total_attempts = TazawwudReponseHistorique.objects.filter(user=request.user).count()
    correct_attempts = TazawwudReponseHistorique.objects.filter(user=request.user, est_correct=True).count()
    taux_precision = int(round((correct_attempts / total_attempts) * 100)) if total_attempts > 0 else 0

    # Activité des 7 derniers jours (calendrier / barres — libellés français garantis)
    today = timezone.now().date()
    day_names_fr = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
    jours_activite = []
    max_pts_jour = 10
    for i in range(6, -1, -1):
        j_date = today - timedelta(days=i)
        cnt = TazawwudReponseHistorique.objects.filter(
            user=request.user, date_tentative__date=j_date
        ).count()
        pts = cnt * 10
        if pts > max_pts_jour:
            max_pts_jour = pts
        jours_activite.append({
            'date': j_date,
            'nom_jour': day_names_fr[j_date.weekday()],
            'reponses': cnt,
            'points': pts,
            'est_aujourdhui': (j_date == today),
        })

    # Compagnons
    amis_ids = list(TazawwudCompagnon.objects.filter(
        Q(demandeur=request.user) | Q(ami=request.user),
        statut='ACCEPTE'
    ).values_list('demandeur_id', 'ami_id'))
    compagnons_ids = set()
    for d, a in amis_ids:
        compagnons_ids.add(d if d != request.user.id else a)

    compagnons = TazawwudProgression.objects.filter(
        user_id__in=compagnons_ids, est_profil_public=True
    ).select_related('user').order_by('-points_semaine')[:5]

    # Classement hebdomadaire général (profils publics)
    classement_hebdo = TazawwudProgression.objects.filter(
        est_profil_public=True, points_semaine__gt=0
    ).select_related('user').order_by('-points_semaine')[:10]

    rappels_list = get_rappels_tazawwud()
    rappel_du_jour = rappels_list[timezone.now().day % len(rappels_list)] if rappels_list else None

    context = {
        'progression': progression,
        'modules_stats': modules_stats,
        'erreurs': erreurs,
        'nb_erreurs': len(active_erreurs),
        'nb_erreurs_maitrisees': nb_erreurs_maitrisees,
        'total_attempts': total_attempts,
        'taux_precision': taux_precision,
        'jours_activite': jours_activite,
        'max_pts_jour': max_pts_jour,
        'a_forfait_complet': a_forfait_complet,
        'compagnons': compagnons,
        'classement_hebdo': classement_hebdo,
        'rappel_du_jour': rappel_du_jour,
        'rappels_json': json.dumps(rappels_list, ensure_ascii=False),
    }
    return render(request, 'bibliotheque/tazawwud/dashboard.html', context)


# ── 3. DÉTAIL D'UN MODULE & LEÇONS ──

@login_required
def tazawwud_module(request, module_id):
    """Affiche la liste des leçons d'un module, les erreurs actives et l'étape de révision."""
    module = get_object_or_404(TazawwudModule, id=module_id)
    lecons = module.lecons.exclude(numero=99).annotate(nb_q=Count('questions')).order_by('numero')
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)

    staff_preview = is_staff_preview(request)
    tz_state = build_tazawwud_progression_state(
        request.user, request.session, staff_preview=staff_preview
    )
    lecon_states = tz_state['lecon_states']

    terminees_ids = set(progression.lecons_terminees.values_list('id', flat=True))
    a_acces_revision = tz_state['module_rev_unlocked'].get(module.id, False)
    a_forfait_complet = TazawwudAchat.a_acces_revision(request.user)
    meta = GRANDES_ETAPES_META.get(module.numero, {})

    mod_erreurs, mod_maitrisees = _get_active_erreurs(request.user, module_id=module.id)
    err_by_lecon = {}
    for err in mod_erreurs:
        lid = err.question.lecon_id
        err_by_lecon[lid] = err_by_lecon.get(lid, 0) + 1

    lecons_ord = [l for l in lecons if not l.est_revision_finale]
    done_ord = sum(1 for l in lecons_ord if lecon_states.get(l.id, {}).get('is_passed', l.id in terminees_ids))
    mod_pct = int((done_ord / len(lecons_ord) * 100) if lecons_ord else 0)
    next_lecon_mod = next(
        (
            l for l in lecons_ord
            if lecon_states.get(l.id, {}).get('is_unlocked', staff_preview)
            and not lecon_states.get(l.id, {}).get('is_passed', False)
        ),
        None,
    )
    mod_locked = not any(
        lecon_states.get(l.id, {}).get('is_unlocked', staff_preview)
        for l in lecons_ord
    ) if lecons_ord else False

    lecons_enriched = []
    for l in lecons:
        lst = lecon_states.get(l.id, {})
        l_unlocked = bool(lst.get('is_unlocked', staff_preview))
        l_passed = bool(lst.get('is_passed', l.id in terminees_ids))
        lecons_enriched.append({
            'lecon': l,
            'is_done': l_passed,
            'is_unlocked': l_unlocked,
            'best_note_20': lst.get('best_note_20', 0),
            'needs_retake': bool(lst.get('needs_retake', False)),
            'blocking_lecon': lst.get('blocking_lecon'),
            'nb_questions': l.nb_q,
            'nb_erreurs': err_by_lecon.get(l.id, 0),
            'vers_label': f"v.{l.vers_debut}–{l.vers_fin}" if (l.vers_debut and l.vers_fin) else '',
            'points_apercu': [
                ln.lstrip('•-*— \t').strip()
                for ln in (l.a_retenir or '').splitlines()
                if ln.strip()
            ][:2],
        })

    context = {
        'module': module,
        'meta': meta,
        'lecons': lecons,
        'lecons_enriched': lecons_enriched,
        'done_ord': done_ord,
        'total_ord': len(lecons_ord),
        'mod_pct': mod_pct,
        'next_lecon_mod': next_lecon_mod,
        'mod_locked': mod_locked,
        'first_blocking': tz_state['first_blocking'],
        'min_pass_note': int(PASS_NOTE_20),
        'nb_erreurs_mod': len(mod_erreurs),
        'mod_maitrisees': mod_maitrisees,
        'terminees_ids': list(terminees_ids),
        'progression': progression,
        'a_acces_revision': a_acces_revision,
        'a_forfait_complet': a_forfait_complet,
    }
    return render(request, 'bibliotheque/tazawwud/module.html', context)


def _chunk_text_for_small_screen(raw_text, max_chars=230):
    """
    Découpe fidèlement le texte du livre en courtes cartes calibrées pour un petit écran mobile
    (2 à 4 lignes max par écran, sans pavés à scroller, sans modifier le sens du livre).
    """
    import re
    if not raw_text:
        return []
    paragraphs = [p.strip() for p in raw_text.replace('\r', '').split('\n') if p.strip()]
    chunks = []
    cur = ''
    for para in paragraphs:
        # Si le paragraphe est déjà court, on essaie de le regrouper ou de le garder seul
        sentences = re.split(r'(?<=[.!?؛؟])\s+', para)
        for sent in sentences:
            sent = sent.strip()
            if not sent:
                continue
            if not cur:
                cur = sent
            elif len(cur) + 1 + len(sent) <= max_chars:
                cur = cur + '\n' + sent if len(sent) > 70 else cur + ' ' + sent
            else:
                chunks.append(cur)
                cur = sent
        if cur and len(cur) >= max_chars * 0.6:
            chunks.append(cur)
            cur = ''
    if cur:
        chunks.append(cur)
    return chunks


def _build_duolingo_lesson_deck(lecon):
    """
    Construit un parcours étape par étape façon Duolingo :
    - Petites cartes de lecture fidèles au livre (calibrées petit écran)
    - Cartes « Ce que dit le livre » (résumé objectif issu des points clés du texte)
    - Questions intermédiaires riches (DB + questions objectives générées directement sur le texte du livre)
      intercalées AU MILIEU de la leçon (6 à 10 questions par chapitre au lieu de 2–3 !).
    """
    import re
    rng = random.Random(f"tazawwud_deck_{lecon.id}")

    source_cards = _chunk_text_for_small_screen(lecon.texte_source or '', max_chars=225)
    summary_lines = [
        line.lstrip('•-*— \t').strip()
        for line in (lecon.a_retenir or '').splitlines()
        if len(line.lstrip('•-*— \t').strip()) >= 18
    ]
    explication_cards = _chunk_text_for_small_screen(lecon.explication or '', max_chars=220)

    # 1. Collecter les questions existantes en base (QCM / Vrai-Faux)
    db_questions = []
    for q in lecon.questions.prefetch_related('choix').order_by('ordre', 'id'):
        choix = [{'id': c.id, 'texte': c.texte, 'est_correct': c.est_correct} for c in q.choix.all()]
        if len(choix) >= 2:
            rng.shuffle(choix)
            db_questions.append({
                'kind': 'question',
                'db_id': q.id,
                'badge': 'Question du Chapitre',
                'texte': q.texte,
                'explication': q.explication_reponse or "Vérifié d'après le texte de Tazawwudu-ç-Çighâr.",
                'points': q.points or 15,
                'choix': choix,
            })

    # 2. Enrichir automatiquement avec des questions intermédiaires OBJECTIVES fidèles au livre
    # (pour passer de 2-3 questions à 7-9 questions par leçon !)
    other_points_pool = list(
        TazawwudLecon.objects.exclude(id=lecon.id)
        .values_list('a_retenir', flat=True)[:25]
    )
    distractor_sentences = []
    for blob in other_points_pool:
        for ln in (blob or '').splitlines():
            cl = ln.lstrip('•-*— \t').strip()
            if 22 <= len(cl) <= 135:
                distractor_sentences.append(cl)

    generated_qs = []

    # 2a. Questions « Compléter la phrase du livre » à partir des points clés de cette leçon
    stop_words = {
        'cette', 'celui', 'celle', 'celles', 'ceux', 'dans', 'pour', 'avec', 'entre',
        'comme', 'toute', 'toutes', 'leçon', 'livre', 'cheikh', 'bamba', 'selon',
        'doit', 'être', 'aussi', 'notre', 'votre', 'leurs', 'avoir', 'faire', 'avant',
        'après', 'toujours', 'jamais', 'contre', 'envers', 'devant', 'parmi', 'chaque',
    }
    for idx, pt in enumerate(summary_lines):
        if len(db_questions) + len(generated_qs) >= 8:
            break
        words = [
            w for w in re.findall(r"[A-Za-zÀ-ÿ'\-]{5,}", pt)
            if w.lower() not in stop_words and not w.startswith("'")
        ]
        if not words:
            continue
        target_word = max(words, key=len)
        blanked = re.sub(r'\b' + re.escape(target_word) + r'\b', '________', pt, count=1)
        if blanked == pt:
            continue
        other_words = sorted({
            w for s in distractor_sentences
            for w in re.findall(r"[A-Za-zÀ-ÿ'\-]{5,}", s)
            if w.lower() != target_word.lower() and w.lower() not in stop_words and not w.startswith("'")
        })
        if len(other_words) < 3:
            other_words = ['Sincérité', 'Ablution', 'Patience', 'Obligation', 'Prophète', 'Prière']
        wrongs = rng.sample(other_words, 3)
        if target_word[0].isupper():
            wrongs = [w[0].upper() + w[1:] for w in wrongs]
        else:
            wrongs = [w.lower() for w in wrongs]
        choix = [{'id': 0, 'texte': target_word, 'est_correct': True}] + [
            {'id': 0, 'texte': w, 'est_correct': False} for w in wrongs
        ]
        rng.shuffle(choix)
        generated_qs.append({
            'kind': 'question',
            'db_id': None,
            'badge': 'Compléter le Texte',
            'texte': f"Complétez cet enseignement fidèle au livre :\n« {blanked} »",
            'explication': f"Phrase complète d'après le livre : « {pt} »",
            'points': 10,
            'choix': choix,
        })

    # 2b. Questions « Ce que dit le livre » (reconnaître l'enseignement exact de cette leçon parmi 4)
    for pt in summary_lines[:3]:
        if len(db_questions) + len(generated_qs) >= 9:
            break
        if len(pt) <= 135 and len(distractor_sentences) >= 3:
            pool_w = [s for s in distractor_sentences if s.lower() != pt.lower()]
            if len(pool_w) < 3:
                continue
            wrongs = rng.sample(pool_w, 3)
            choix = [{'id': 0, 'texte': pt, 'est_correct': True}] + [
                {'id': 0, 'texte': w, 'est_correct': False} for w in wrongs
            ]
            rng.shuffle(choix)
            generated_qs.append({
                'kind': 'question',
                'db_id': None,
                'badge': 'Vérification du Chapitre',
                'texte': f"Lequel de ces enseignements appartient directement à « {lecon.titre} » ?",
                'explication': f"Exact ! Dans « {lecon.titre} », le livre enseigne : {pt}",
                'points': 10,
                'choix': choix,
            })

    all_questions = db_questions + generated_qs

    # 3. Construire la liste des cartes de lecture (1 verset bilingue AR = FR par carte, comme Masaalikul Jinaan !)
    parsed_verses = get_versets_for_lecon(lecon) or _parse_tazawwud_verses(lecon.texte_source or '')
    deck = []
    q_idx = 0

    if parsed_verses:
        vers_span = f"v.{parsed_verses[0]['num']}" if len(parsed_verses) == 1 else f"v.{parsed_verses[0]['num']}–{parsed_verses[-1]['num']}"
        deck.append({
            'kind': 'intro',
            'badge': f"Bâb {lecon.module.numero if lecon.module else 1} · Dars {lecon.numero} · {vers_span}",
            'ref': vers_span,
            'title': lecon.titre,
            'texte': lecon.description or "Étude bilingue Arabe vocalisé et Français fidèle à Tazawwudu-ç-Çighâr.",
            'points': summary_lines[:4],
            'meta': f"{len(parsed_verses)} vers Arabe & Français · {len(all_questions)} questions interactives",
        })

        v_cards = []
        total_v = len(parsed_verses)
        for vi, v in enumerate(parsed_verses, 1):
            v_cards.append({
                'kind': 'book',
                'badge': f"v.{v['num']} ({vi}/{total_v})",
                'ref': f"v.{v['num']}",
                'v_index': vi,
                'v_total': total_v,
                'title': lecon.titre,
                'versets': [v],
                'texte': v.get('fr') or v.get('texte', ''),
                'footer': f"Tazawwudu-ç-Çighâr · v.{v['num']}",
            })

        half_qs = max(1, len(all_questions) // 2) if len(all_questions) > 1 else len(all_questions)
        gap = max(2, len(v_cards) // (half_qs + 1)) if len(v_cards) >= 4 else 2
        for idx_v, vc in enumerate(v_cards):
            deck.append(vc)
            if q_idx < half_qs and (idx_v + 1) % gap == 0:
                deck.append(all_questions[q_idx])
                q_idx += 1

        if summary_lines or lecon.explication:
            deck.append({
                'kind': 'summary',
                'badge': f'Synthèse · {vers_span}',
                'title': "L'essentiel à retenir avant la validation",
                'points': summary_lines[:6],
                'texte': _clean_tazawwud_text(lecon.explication or '') or '\n\n'.join(f'۞ {p}' for p in summary_lines[:5]),
                'footer': f'Dars {lecon.numero} · {lecon.titre}',
            })

        while q_idx < len(all_questions):
            deck.append(all_questions[q_idx])
            q_idx += 1

        return deck, len(all_questions)

    # Repli pour les révisions sans découpage par versets
    read_cards = []
    cleaned_source_cards = _chunk_text_for_small_screen(_clean_tazawwud_text(lecon.texte_source or ''), max_chars=240)
    for i, sc in enumerate(cleaned_source_cards[:10], 1):
        read_cards.append({
            'kind': 'book',
            'badge': f'Texte du Livre · Passage {i}/{min(len(cleaned_source_cards), 10)}',
            'ref': f'Passage {i}',
            'title': lecon.titre,
            'versets': [],
            'texte': sc,
            'footer': 'Tazawwudu-ç-Çighâr · Cheikh Ahmadou Bamba (KLM)',
        })

    cleaned_expl = _chunk_text_for_small_screen(_clean_tazawwud_text(lecon.explication or ''), max_chars=260)
    for i, ec in enumerate(cleaned_expl[:4], 1):
        read_cards.append({
            'kind': 'summary',
            'badge': f'Explication · {i}/{min(len(cleaned_expl), 4)}',
            'title': 'Comprendre le passage',
            'texte': ec,
            'footer': 'Éclairage fidèle au texte du livre',
        })
    if summary_lines:
        for i in range(0, min(len(summary_lines), 8), 3):
            group = summary_lines[i:i + 3]
            read_cards.append({
                'kind': 'summary',
                'badge': 'Points Clés à Retenir',
                'title': 'À ancrer dans votre mémoire',
                'points': group,
                'texte': '\n\n'.join(f'۞ {p}' for p in group),
                'footer': f'Leçon : {lecon.titre}',
            })

    for idx_r, rcard in enumerate(read_cards):
        deck.append(rcard)
        if q_idx < len(all_questions) and ((idx_r + 1) % 2 == 0 or idx_r == len(read_cards) - 1):
            deck.append(all_questions[q_idx])
            q_idx += 1

    while q_idx < len(all_questions):
        deck.append(all_questions[q_idx])
        q_idx += 1

    return deck, len(all_questions)


@login_required
def tazawwud_lecon(request, lecon_id):
    """Parcours étape par étape propre : lecture verset par verset, fiche intégrale, quiz & révision des erreurs."""
    lecon = get_object_or_404(TazawwudLecon, id=lecon_id)
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)

    is_finale_livre = (lecon.numero == 99 or 'finale' in lecon.titre.lower())
    if lecon.est_revision_finale:
        a_acces = TazawwudAchat.a_acces_revision(
            request.user,
            None if is_finale_livre else lecon.module,
            include_staff=(request.GET.get('apercu') == '1'),
        )
        if not a_acces:
            return redirect('tazawwud_revision', lecon_id=lecon.id)

    staff_preview = is_staff_preview(request)
    tz_state = build_tazawwud_progression_state(
        request.user, request.session, staff_preview=staff_preview
    )
    locked_resp = guard_tazawwud_lecon(request, lecon, tz_state=tz_state)
    if locked_resp:
        return locked_resp

    lec_state = tz_state['lecon_states'].get(lecon.id, {})

    deck, total_questions = _build_duolingo_lesson_deck(lecon)
    parsed_verses = get_versets_for_lecon(lecon) or _parse_tazawwud_verses(lecon.texte_source or '')
    arabic_count = sum(1 for v in parsed_verses if v.get('h1') or v.get('ar'))
    a_retenir_list = [
        ln.lstrip('•-*— \t').strip()
        for ln in (lecon.a_retenir or '').splitlines()
        if ln.strip()
    ]
    lecon_errs, _ = _get_active_erreurs(request.user, lecon_id=lecon.id)

    prev_lecon = TazawwudLecon.objects.filter(
        module=lecon.module, numero__lt=lecon.numero, est_revision_finale=False
    ).order_by('-numero').first()
    next_lecon = TazawwudLecon.objects.filter(
        module=lecon.module, numero__gt=lecon.numero, est_revision_finale=False
    ).order_by('numero').first() or TazawwudLecon.objects.filter(
        module__numero__gt=lecon.module.numero, est_revision_finale=False
    ).order_by('module__numero', 'numero').first()

    req_mode = (request.GET.get('mode') or '').strip().lower()
    if req_mode in ('full', ''):
        start_mode = 'guided'
    elif req_mode in ('guided', 'reader', 'quiz'):
        start_mode = req_mode
    else:
        start_mode = 'guided'

    context = {
        'lecon': lecon,
        'progression': progression,
        'is_revision_dossier': lecon.est_revision_finale,
        'is_finale_livre': is_finale_livre,
        'deck_json': json.dumps(deck, ensure_ascii=False),
        'total_steps': len(deck),
        'total_questions': total_questions,
        'db_questions_count': lecon.questions.count(),
        'active_lecon_errors_count': len(lecon_errs),
        'parsed_verses': parsed_verses,
        'parsed_verses_json': json.dumps(parsed_verses, ensure_ascii=False),
        'arabic_count': arabic_count,
        'initial_verse': request.GET.get('v', ''),
        'edition_meta': TAZAWWUD_EDITION_META,
        'clean_source_text': _clean_tazawwud_text(lecon.texte_source or ''),
        'clean_explication': _clean_tazawwud_text(lecon.explication or ''),
        'a_retenir_list': a_retenir_list,
        'start_mode': start_mode,
        'start_quiz_only': (start_mode == 'quiz'),
        'prev_lecon': prev_lecon,
        'next_lecon': next_lecon,
        'current_is_passed': bool(lec_state.get('is_passed') or staff_preview),
        'current_best_note': lec_state.get('best_note_20', 0),
        'min_pass_note': int(PASS_NOTE_20),
        'staff_preview': staff_preview,
    }
    return render(request, 'bibliotheque/tazawwud/lecon.html', context)


# ── 4. QUIZ, RÉVISIONS ET SYSTÈME DE VIES ──

def formater_questions_pour_js(questions_queryset):
    """Encode les questions pour le moteur interactif JS (QCM, V/F, Association, Texte Court)."""
    questions_data = []
    for q in questions_queryset:
        choix_list = [{'id': c.id, 'texte': c.texte, 'est_correct': c.est_correct} for c in q.choix.all()]
        random.shuffle(choix_list)

        q_dict = {
            'id': q.id,
            'texte': q.texte,
            'type_question': q.type_question,
            'difficulte': q.difficulte,
            'points': q.points,
            'explication': q.explication_reponse,
            'choix': choix_list,
            'donnees_extra': q.donnees_extra or {},
        }
        questions_data.append(q_dict)
    return questions_data


@login_required
def tazawwud_quiz(request, lecon_id):
    """Quiz régulier de validation de leçon (gratuit, rejouable à volonté)."""
    lecon = get_object_or_404(TazawwudLecon, id=lecon_id)
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)

    staff_preview = is_staff_preview(request)
    tz_state = build_tazawwud_progression_state(
        request.user, request.session, staff_preview=staff_preview
    )
    locked_resp = guard_tazawwud_lecon(request, lecon, tz_state=tz_state)
    if locked_resp:
        return locked_resp

    lec_state = tz_state['lecon_states'].get(lecon.id, {})

    questions = list(lecon.questions.prefetch_related('choix').order_by('ordre', 'id'))
    if request.GET.get('shuffle') == '1':
        random.shuffle(questions)
    questions_data = formater_questions_pour_js(questions)

    next_lecon = TazawwudLecon.objects.filter(
        module=lecon.module, numero__gt=lecon.numero, est_revision_finale=False
    ).order_by('numero').first() or TazawwudLecon.objects.filter(
        module__numero__gt=lecon.module.numero, est_revision_finale=False
    ).order_by('module__numero', 'numero').first()

    context = {
        'lecon': lecon,
        'module': lecon.module,
        'next_lecon': next_lecon,
        'progression': progression,
        'questions_json': json.dumps(questions_data, ensure_ascii=False),
        'is_revision': False,
        'mode_entrainement': False,
        'current_is_passed': bool(lec_state.get('is_passed') or staff_preview),
        'min_pass_note': int(PASS_NOTE_20),
        'staff_preview': staff_preview,
    }
    return render(request, 'bibliotheque/tazawwud/quiz.html', context)


@login_required
def tazawwud_revision(request, lecon_id):
    """
    Révision intensive de fin de module (500 FCFA) ou Examen Final 100 Questions (1 000 FCFA).
    """
    lecon = TazawwudLecon.objects.filter(id=lecon_id).first()
    if not lecon and int(lecon_id) == 99:
        lecon = TazawwudLecon.objects.filter(numero=99).first()
    if not lecon:
        lecon = get_object_or_404(TazawwudLecon, id=lecon_id)
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)

    is_finale_livre = (lecon.numero == 99 or 'finale' in lecon.titre.lower())
    if not is_finale_livre:
        locked_resp = guard_tazawwud_lecon(request, lecon)
        if locked_resp:
            return locked_resp

    # Vérification des droits d'accès (la Révision Finale 99 requiert le forfait COMPLET ; ?apercu=1 pour staff)
    a_acces = TazawwudAchat.a_acces_revision(
        request.user,
        None if is_finale_livre else lecon.module,
        include_staff=(request.GET.get('apercu') == '1'),
    )

    if not a_acces:
        meta = GRANDES_ETAPES_META.get(lecon.module.numero, {}) if lecon.module else {}
        nb_questions_exclusives = lecon.questions.count()
        nb_questions_chapitre = TazawwudQuestion.objects.filter(
            lecon__module=lecon.module
        ).exclude(lecon__numero=99).count() if lecon.module else 0
        total_questions_banque = TazawwudQuestion.objects.count()
        apercu_points = [
            line.lstrip('-•* ').strip()
            for line in (lecon.a_retenir or '').splitlines()
            if line.strip()
        ][:4]
        exemple_question = lecon.questions.filter(type_question='qcm').first()

        modules_payes_ids = set(TazawwudAchat.objects.filter(
            user=request.user, type_achat='MODULE', statut='APPROVED'
        ).values_list('module_id', flat=True))
        a_forfait_complet = TazawwudAchat.a_acces_revision(request.user)

        modules_inclus = []
        for m in TazawwudModule.objects.all().order_by('numero'):
            rev_lecon = m.lecons.filter(est_revision_finale=True).exclude(numero=99).first()
            modules_inclus.append({
                'module': m,
                'meta': GRANDES_ETAPES_META.get(m.numero, {}),
                'rev_lecon': rev_lecon,
                'nb_q_rev': rev_lecon.questions.count() if rev_lecon else 15,
                'debloque': a_forfait_complet or (m.id in modules_payes_ids),
            })

        context = {
            'lecon': lecon,
            'module': lecon.module,
            'meta': meta,
            'is_finale_livre': is_finale_livre,
            'nb_questions_exclusives': nb_questions_exclusives,
            'nb_questions_chapitre': nb_questions_chapitre,
            'total_questions_banque': total_questions_banque,
            'apercu_points': apercu_points,
            'exemple_question': exemple_question,
            'modules_inclus': modules_inclus,
            'prix_module': 500,
            'prix_complet': 1000,
        }
        return render(request, 'bibliotheque/tazawwud/verrouille.html', context)

    # Si c'est la révision finale de tout le livre (lecon 99 ou titre 'Révision Finale')
    if is_finale_livre:
        # Tirer 100 questions variées et équilibrées couvrant tout le livre (QCM, V/F, Associations, Texte court)
        all_qs = list(TazawwudQuestion.objects.select_related('lecon__module').prefetch_related('choix').all())
        by_type = {}
        for q in all_qs:
            by_type.setdefault(q.type_question or 'qcm', []).append(q)
        selected = []
        used_ids = set()
        # Assurer la représentation de chaque format de question puis compléter jusqu'à 100
        for t_list in by_type.values():
            random.shuffle(t_list)
            for item in t_list[:20]:
                if len(selected) < 100 and item.id not in used_ids:
                    selected.append(item)
                    used_ids.add(item.id)
        remaining = [q for q in all_qs if q.id not in used_ids]
        random.shuffle(remaining)
        for item in remaining:
            if len(selected) >= 100:
                break
            selected.append(item)
        random.shuffle(selected)
        questions = selected
    else:
        # Révision du module : les 15 questions exclusives de la révision + 5 questions du chapitre = 20 questions
        rev_q_ids = list(lecon.questions.values_list('id', flat=True))
        other_q_ids = list(
            TazawwudQuestion.objects.filter(lecon__module=lecon.module)
            .exclude(lecon_id=lecon.id)
            .exclude(lecon__numero=99)
            .values_list('id', flat=True)
        )
        sampled_other = random.sample(other_q_ids, min(len(other_q_ids), 5))
        combined_ids = rev_q_ids + sampled_other
        questions = list(TazawwudQuestion.objects.filter(id__in=combined_ids))
        random.shuffle(questions)

    questions_data = formater_questions_pour_js(questions)

    context = {
        'lecon': lecon,
        'module': lecon.module,
        'progression': progression,
        'questions_json': json.dumps(questions_data, ensure_ascii=False),
        'is_revision': True,
        'is_finale_livre': is_finale_livre,
        'mode_entrainement': False,
    }
    return render(request, 'bibliotheque/tazawwud/quiz.html', context)


@login_required
def tazawwud_entrainement(request):
    """
    Mode entraînement gratuit (toujours accessible même à 0 vie).
    Cible en priorité les questions ACTUELLEMENT à revoir (dernière tentative fausse),
    avec filtrage optionnel ?module=<id> ou ?lecon=<id>, et recharge les 3 vies !
    """
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)
    module_id = request.GET.get('module')
    lecon_id = request.GET.get('lecon')
    filter_module = TazawwudModule.objects.filter(id=module_id).first() if (module_id and module_id.isdigit()) else None
    filter_lecon = TazawwudLecon.objects.filter(id=lecon_id).first() if (lecon_id and lecon_id.isdigit()) else None

    active_errs, _ = _get_active_erreurs(
        request.user,
        module_id=filter_module.id if filter_module else None,
        lecon_id=filter_lecon.id if filter_lecon else None,
    )
    erreurs_q_ids = [h.question_id for h in active_errs]

    if erreurs_q_ids:
        sample_ids = erreurs_q_ids[:12]
        questions = list(TazawwudQuestion.objects.filter(id__in=sample_ids).prefetch_related('choix'))
        random.shuffle(questions)
        entrainement_label = f"Révision ciblée · {len(erreurs_q_ids)} notion(s) à maîtriser"
    else:
        base_qs = TazawwudQuestion.objects.prefetch_related('choix')
        if filter_lecon:
            base_qs = base_qs.filter(lecon=filter_lecon)
        elif filter_module:
            base_qs = base_qs.filter(lecon__module=filter_module).exclude(lecon__est_revision_finale=True)
        else:
            base_qs = base_qs.filter(lecon__est_revision_finale=False)
        questions = list(base_qs.order_by('?')[:8])
        entrainement_label = "Entraînement libre · Consolidation"

    questions_data = formater_questions_pour_js(questions)

    context = {
        'progression': progression,
        'module': filter_module or (filter_lecon.module if filter_lecon else None),
        'lecon': filter_lecon,
        'questions_json': json.dumps(questions_data, ensure_ascii=False),
        'is_revision': False,
        'mode_entrainement': True,
        'active_errors_count': len(erreurs_q_ids),
        'entrainement_label': entrainement_label,
    }
    return render(request, 'bibliotheque/tazawwud/quiz.html', context)


@login_required
def tazawwud_recharger_vies(request):
    """Recharge les vies de l'utilisateur."""
    if request.method == 'POST':
        progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)
        progression.recharger_vies()
        return JsonResponse({'status': 'success', 'vies': progression.vies_actuelles})
    return JsonResponse({'status': 'error'}, status=405)


# ── 5. APIS DE VALIDATION DES RÉPONSES & SAUVEGARDE ──

@csrf_exempt
@login_required
def api_tazawwud_reponse(request):
    """
    Valide une réponse individuelle, met à jour les vies et enregistre l'historique.
    Supporte : QCM, Vrai/Faux, Association, Réponse Courte.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error'}, status=405)

    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        reponse_user = data.get('reponse')
        mode_entrainement = data.get('mode_entrainement', False)

        question = get_object_or_404(TazawwudQuestion, id=question_id)
        progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)

        est_correct = False
        bonne_reponse_id = None
        bonne_reponse_txt = _get_question_correct_text(question)

        if question.type_question in ['qcm', 'vrai_faux']:
            choix_correct = question.choix.filter(est_correct=True).first()
            if choix_correct:
                bonne_reponse_id = choix_correct.id
                bonne_reponse_txt = choix_correct.texte
                if str(reponse_user) == str(choix_correct.id) or _normalize_short_answer(reponse_user) == _normalize_short_answer(choix_correct.texte):
                    est_correct = True

        elif question.type_question == 'texte_court':
            reponses_valides = (question.donnees_extra or {}).get('reponses_acceptees', [])
            val_clean = _normalize_short_answer(reponse_user)
            if val_clean and val_clean in [_normalize_short_answer(r) for r in reponses_valides]:
                est_correct = True

        elif question.type_question == 'association':
            paires_officielles = (question.donnees_extra or {}).get('paires', [])
            paires_dict = {
                _normalize_short_answer(p.get('gauche')): _normalize_short_answer(p.get('droite'))
                for p in paires_officielles
            }
            if isinstance(reponse_user, dict) and paires_dict:
                user_dict = {
                    _normalize_short_answer(k): _normalize_short_answer(v)
                    for k, v in reponse_user.items()
                }
                if user_dict == paires_dict:
                    est_correct = True

        # Enregistrement dans l'historique pour analyse & résolution des erreurs
        TazawwudReponseHistorique.objects.create(
            user=request.user,
            question=question,
            est_correct=est_correct,
            reponse_donnee=str(reponse_user)[:500]
        )

        vies_restantes = progression.vies_actuelles
        if not est_correct and not mode_entrainement:
            vies_restantes = progression.perdre_vie()

        return JsonResponse({
            'status': 'success',
            'est_correct': est_correct,
            'bonne_reponse': bonne_reponse_txt,
            'bonne_reponse_id': bonne_reponse_id,
            'explication': question.explication_reponse,
            'vies_restantes': vies_restantes,
            'points_gagnes': question.points if est_correct else 0,
        })

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@csrf_exempt
@login_required
def api_tazawwud_save_score(request):
    """Valide la fin de session de quiz ou révision (note >= 12/20 requise pour débloquer)."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error'}, status=405)

    try:
        data = json.loads(request.body)
        lecon_id = data.get('lecon_id')
        score = int(data.get('score', 0) or 0)
        mode_entrainement = bool(data.get('mode_entrainement', False))

        progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)

        if mode_entrainement:
            # En mode entraînement, on recharge automatiquement les vies
            progression.recharger_vies()
            return JsonResponse({'status': 'success', 'message': 'Vies rechargées !'})

        note_20 = None
        best_note = 0.0
        attempt_passed = True
        is_now_passed = True

        if lecon_id:
            lecon = get_object_or_404(TazawwudLecon, id=lecon_id)
            tz_state = build_tazawwud_progression_state(
                request.user, request.session, staff_preview=is_staff_preview(request)
            )
            lst = tz_state['lecon_states'].get(lecon.id)
            if lst and not lst.get('is_unlocked'):
                return JsonResponse(
                    {
                        'status': 'locked',
                        'error': f"Terminez d'abord les leçons précédentes avec au moins {int(PASS_NOTE_20)}/20.",
                    },
                    status=403,
                )

            if 'correct' in data and 'total' in data:
                total_q = int(data.get('total') or 0)
                correct_q = max(0, int(data.get('correct') or 0))
                note_20 = round((correct_q / total_q) * 20.0, 1) if total_q > 0 else 20.0
            elif 'note_20' in data:
                note_20 = round(float(data.get('note_20') or 0), 1)
            else:
                note_20 = 20.0 if lecon.questions.count() == 0 else 0.0

            if float(note_20).is_integer():
                note_20 = int(note_20)

            grades = dict(request.session.get('tazawwud_grades') or {})
            prev = grades.get(str(lecon.id)) if isinstance(grades.get(str(lecon.id)), dict) else {}
            prev_best = float(prev.get('note_20', 0) or 0)
            best_note = max(prev_best, float(note_20))
            if float(best_note).is_integer():
                best_note = int(best_note)

            attempt_passed = float(note_20) >= PASS_NOTE_20
            already_db_passed = progression.lecons_terminees.filter(id=lecon.id).exists()
            is_now_passed = already_db_passed or (float(best_note) >= PASS_NOTE_20)

            grades[str(lecon.id)] = {
                'note_20': best_note,
                'last_note_20': note_20,
                'attempts': int(prev.get('attempts', 0) or 0) + 1,
                'passed': bool(is_now_passed),
            }
            request.session['tazawwud_grades'] = grades
            request.session.modified = True

            if float(best_note) >= PASS_NOTE_20:
                progression.lecons_terminees.add(lecon)

        progression.ajouter_points(score)
        return JsonResponse({
            'status': 'success',
            'nouveau_score': progression.score_total,
            'note_20': note_20,
            'best_note_20': best_note,
            'passed': bool(is_now_passed),
            'attempt_passed': bool(attempt_passed),
            'min_pass_note': int(PASS_NOTE_20),
        })

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


# ── 6. PAIEMENTS FEDAPAY (RÉVISIONS PAYANTES) ──

@login_required
def tazawwud_initier_paiement(request):
    """
    Initie une transaction Wave / DexPay :
    - 500 FCFA par module (type_achat='MODULE')
    - 1000 FCFA pour le forfait complet & Examen Final 100 questions (type_achat='COMPLET')
    """
    if request.method != 'POST':
        return redirect('tazawwud_dashboard')

    type_achat = request.POST.get('type_achat', 'COMPLET')
    if type_achat == 'MODULE':
        return redirect('tazawwud_dashboard')

    module = None
    type_achat = 'COMPLET'
    montant = 1000

    if TazawwudAchat.a_acces_revision(request.user, None):
        return redirect('tazawwud_dashboard')

    reference = f"TZW-{timezone.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

    achat = TazawwudAchat.objects.create(
        user=request.user,
        type_achat=type_achat,
        module=module,
        montant=montant,
        reference=reference,
        statut='PENDING'
    )

    callback_url = request.build_absolute_uri(reverse('tazawwud_paiement_callback'))
    webhook_url = request.build_absolute_uri(reverse('tazawwud_paiement_webhook'))

    customer_data = {
        'firstname': request.user.first_name or request.user.username,
        'lastname': request.user.last_name or 'SDM',
        'email': request.user.email,
        'phone': (request.POST.get('telephone') or '').strip()
    }

    result = creer_transaction_fedapay(achat, customer_data, callback_url, webhook_url=webhook_url)
    checkout_url = str(result.get('checkout_url') or '').strip()

    if result.get('success') and (checkout_url.startswith('http://') or checkout_url.startswith('https://') or checkout_url.startswith('/')):
        return redirect(checkout_url)

    if result.get('use_wave_direct'):
        return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
            'achat': achat,
            'statut_visuel': 'wave_direct',
            'wave_direct_url': result.get('wave_direct_url') or build_wave_direct_url(achat.montant),
            'prefill_phone': customer_data.get('phone', ''),
            'message': "Effectuez votre transfert sur Wave puis confirmez-le juste en dessous.",
        })

    return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
        'achat': achat,
        'statut_visuel': 'erreur',
        'message': result.get('error', "Le paiement en ligne est momentanément indisponible. Veuillez réessayer dans quelques instants.")
    })


def _get_tazawwud_unlocked_revisions(achat):
    if achat.type_achat == 'COMPLET':
        return TazawwudLecon.objects.filter(
            est_revision_finale=True
        ).select_related('module').order_by('module__numero', 'numero')
    return TazawwudLecon.objects.filter(
        module=achat.module, est_revision_finale=True
    ).exclude(numero=99).select_related('module')


def _render_tazawwud_status_for_achat(request, achat, tx_id=None):
    if achat.statut == 'APPROVED':
        return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
            'achat': achat,
            'revisions_debloquees': _get_tazawwud_unlocked_revisions(achat),
            'statut_visuel': 'succes',
            'message': "Paiement Wave confirmé ! Votre révision et son dossier de synthèse sont débloqués.",
        })

    meta = achat.metadata_json or {}
    if meta.get('mode') == 'wave_direct' and not str(achat.fedapay_transaction_id or '').strip():
        if achat.statut in ('DECLINED', 'CANCELED'):
            return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
                'achat': achat,
                'statut_visuel': 'echec',
                'message': "Cette demande n'a pas été validée. Vous pouvez réessayer avec Wave.",
            })
        if meta.get('declared_at'):
            return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
                'achat': achat,
                'statut_visuel': 'attente',
                'message': "Votre transfert Wave a bien été transmis. Dès vérification, votre accès sera activé.",
            })
        return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
            'achat': achat,
            'statut_visuel': 'wave_direct',
            'wave_direct_url': build_wave_direct_url(achat.montant),
            'message': "Effectuez votre transfert sur Wave puis confirmez-le juste en dessous.",
        })

    tx_check = verifier_transaction_fedapay(achat.fedapay_transaction_id or achat.reference or tx_id)
    if tx_check.get('success'):
        status = tx_check.get('status', '').lower()
        tx_data = tx_check.get('data') or {}
        if status == 'approved':
            reported_amount = tx_data.get('amount') or tx_data.get('amount_paid')
            if reported_amount is not None:
                try:
                    if int(float(reported_amount)) < int(achat.montant):
                        achat.statut = 'DECLINED'
                        achat.save(update_fields=['statut'])
                        return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
                            'achat': achat,
                            'statut_visuel': 'echec',
                            'message': "Le montant reçu est inférieur au tarif requis.",
                        })
                except (TypeError, ValueError):
                    pass
            valider_achat_confirme(achat, tx_data)
            return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
                'achat': achat,
                'revisions_debloquees': _get_tazawwud_unlocked_revisions(achat),
                'statut_visuel': 'succes',
                'message': "Paiement confirmé avec succès ! Votre révision intensive et son dossier de synthèse sont débloqués."
            })
        elif status == 'pending':
            return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
                'achat': achat,
                'statut_visuel': 'attente',
                'message': "Votre paiement est en cours de validation. Veuillez patienter ou actualiser dans un instant."
            })
        else:
            achat.statut = 'DECLINED' if status in ['declined', 'failed'] else 'CANCELED'
            achat.save()
            return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
                'achat': achat,
                'statut_visuel': 'echec',
                'message': "Le paiement n'a pas été finalisé. Aucun montant n'a été débité."
            })

    return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
        'achat': achat,
        'statut_visuel': 'erreur',
        'message': "Impossible de confirmer votre paiement pour le moment. Réessayez dans quelques secondes."
    })


@login_required
def tazawwud_paiement_callback(request):
    """
    Retour après paiement avec vérification formelle côté serveur avant déblocage.
    """
    tx_id = request.GET.get('id') or request.GET.get('order_id')
    reference = request.GET.get('reference') or request.GET.get('ref')

    achat = None
    if reference:
        achat = TazawwudAchat.objects.filter(reference=reference).first()
    if not achat and tx_id:
        achat = TazawwudAchat.objects.filter(fedapay_transaction_id=str(tx_id)).first()

    if not achat or (achat.user_id != request.user.id and not request.user.is_superuser):
        return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
            'statut_visuel': 'erreur',
            'message': "Aucun paiement correspondant trouvé pour ce compte."
        })

    return _render_tazawwud_status_for_achat(request, achat, tx_id=tx_id)


@login_required
def tazawwud_verifier_paiement(request, achat_id):
    """Actualise le statut d'un achat Tazawwud sans exposer la référence."""
    achat = get_object_or_404(TazawwudAchat, id=achat_id)
    if achat.user_id != request.user.id and not request.user.is_superuser:
        raise Http404("Transaction introuvable.")
    return _render_tazawwud_status_for_achat(request, achat)


@login_required
def tazawwud_declarer_wave(request, achat_id):
    """Enregistre la confirmation du transfert Wave pour Tazawwudu-ç-Çighâr."""
    if request.method != 'POST':
        return redirect('tazawwud_verifier_paiement', achat_id=achat_id)

    achat = get_object_or_404(TazawwudAchat, id=achat_id)
    if achat.user_id != request.user.id and not request.user.is_superuser:
        raise Http404("Transaction introuvable.")

    if achat.statut == 'APPROVED':
        return _render_tazawwud_status_for_achat(request, achat)

    wave_phone = (request.POST.get('telephone') or '').strip()
    wave_info = (request.POST.get('wave_info') or '').strip()
    digits = ''.join(ch for ch in wave_phone if ch.isdigit())
    if len(digits) < 8:
        return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
            'achat': achat,
            'statut_visuel': 'wave_direct',
            'wave_direct_url': build_wave_direct_url(achat.montant),
            'prefill_phone': wave_phone,
            'form_error': "Veuillez saisir votre numéro Wave complet (ex : 77 123 45 67).",
            'message': "Effectuez votre transfert sur Wave puis confirmez-le juste en dessous.",
        })

    prod = f"Tazawwudu-ç-Çighâr ({achat.get_type_achat_display()})"
    enregistrer_declaration_wave(achat, wave_phone=wave_phone, wave_info=wave_info, product_label=prod)
    return render(request, 'bibliotheque/tazawwud/paiement_status.html', {
        'achat': achat,
        'statut_visuel': 'attente',
        'message': f"Merci ! Votre transfert Wave ({wave_phone}) est transmis pour vérification. Dès validation, votre accès s'ouvre et vous recevrez une notification.",
    })


@csrf_exempt
def tazawwud_paiement_webhook(request):
    """Webhook sécurisé (HMAC ou double vérification serveur) pour Tazawwudu-ç-Çighâr."""
    code, body = traiter_webhook_paiement(request, TazawwudAchat, validate_amount=True)
    return HttpResponse(body, status=code)


@login_required
def tazawwud_paiement_simulation(request, reference):
    """
    Page de simulation locale / bac à sable pour tester le déblocage
    instantané sans carte bancaire lorsque FEDAPAY_ENVIRONMENT est en démo.
    """
    achat = get_object_or_404(TazawwudAchat, reference=reference, user=request.user)
    if not str(achat.fedapay_transaction_id or '').startswith('sim_'):
        raise Http404("Simulateur indisponible pour une transaction réelle.")

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'payer':
            valider_achat_confirme(achat, {'simulateur': 'bac_a_sable_sdm'})
            return redirect('tazawwud_dashboard')
        else:
            achat.statut = 'CANCELED'
            achat.save()
            return redirect('tazawwud_dashboard')

    return render(request, 'bibliotheque/tazawwud/simulation_paiement.html', {'achat': achat})


# ── 7. COMPAGNONS & FONCTIONNALITÉS SOCIALES ──

@login_required
def tazawwud_compagnons(request):
    """Page sociale : liste des compagnons, demandes reçues et recherche."""
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)

    # Compagnons confirmés
    liens = TazawwudCompagnon.objects.filter(
        Q(demandeur=request.user) | Q(ami=request.user),
        statut='ACCEPTE'
    ).select_related('demandeur', 'ami')

    amis = []
    for l in liens:
        autre = l.ami if l.demandeur == request.user else l.demandeur
        autre_prog = TazawwudProgression.objects.filter(user=autre).first()
        amis.append({
            'user': autre,
            'progression': autre_prog,
            'lien_id': l.id,
        })

    # Demandes reçues en attente
    demandes_recues = TazawwudCompagnon.objects.filter(ami=request.user, statut='EN_ATTENTE')

    context = {
        'progression': progression,
        'amis': amis,
        'demandes_recues': demandes_recues,
    }
    return render(request, 'bibliotheque/tazawwud/compagnons.html', context)


@csrf_exempt
@login_required
def api_tazawwud_ajouter_compagnon(request):
    """Envoie une demande de compagnon par nom d'utilisateur."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error'}, status=405)

    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()
        cible = User.objects.filter(username__iexact=username).first()

        if not cible:
            return JsonResponse({'status': 'error', 'message': "Utilisateur introuvable."})
        if cible == request.user:
            return JsonResponse({'status': 'error', 'message': "Vous ne pouvez pas vous ajouter vous-même."})

        # Vérifier si lien existe déjà
        existant = TazawwudCompagnon.objects.filter(
            Q(demandeur=request.user, ami=cible) | Q(demandeur=cible, ami=request.user)
        ).first()

        if existant:
            if existant.statut == 'ACCEPTE':
                return JsonResponse({'status': 'error', 'message': "Vous êtes déjà compagnons !"})
            elif existant.statut == 'EN_ATTENTE':
                return JsonResponse({'status': 'error', 'message': "Une demande est déjà en attente."})

        TazawwudCompagnon.objects.create(demandeur=request.user, ami=cible, statut='EN_ATTENTE')
        return JsonResponse({'status': 'success', 'message': f"Demande envoyée à {cible.username} !"})

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@csrf_exempt
@login_required
def api_tazawwud_repondre_compagnon(request):
    """Accepte ou refuse une demande de compagnon."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error'}, status=405)

    try:
        data = json.loads(request.body)
        demande_id = data.get('demande_id')
        decision = data.get('decision') # 'accepter' ou 'refuser'

        demande = get_object_or_404(TazawwudCompagnon, id=demande_id, ami=request.user)
        if decision == 'accepter':
            demande.statut = 'ACCEPTE'
            demande.save()
        else:
            demande.statut = 'REFUSE'
            demande.save()

        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@csrf_exempt
@login_required
def tazawwud_toggle_visibilite(request):
    """Active ou désactive la visibilité publique du profil et de la progression."""
    if request.method == 'POST':
        progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)
        progression.est_profil_public = not progression.est_profil_public
        progression.save()
        return JsonResponse({'status': 'success', 'est_public': progression.est_profil_public})
    return JsonResponse({'status': 'error'}, status=405)


@login_required
def tazawwud_classement_hebdo(request):
    """Classement hebdomadaire des élèves avec remise à zéro chaque semaine."""
    progression, _ = TazawwudProgression.objects.get_or_create(user=request.user)
    progression.verifier_semaine_reset()

    top_eleves = TazawwudProgression.objects.filter(
        est_profil_public=True
    ).select_related('user').order_by('-points_semaine')[:30]

    context = {
        'progression': progression,
        'top_eleves': top_eleves,
    }
    return render(request, 'bibliotheque/tazawwud/classement.html', context)


# ── 8. DÉFIS ENTRE COMPAGNONS ──

@login_required
def tazawwud_creer_defi(request):
    """Crée un duel de quiz entre compagnons."""
    module_id = request.POST.get('module_id')
    module = get_object_or_404(TazawwudModule, id=module_id) if module_id else None

    # Sélection de 5 questions aléatoires
    if module:
        q_ids = list(TazawwudQuestion.objects.filter(lecon__module=module).values_list('id', flat=True))
    else:
        q_ids = list(TazawwudQuestion.objects.values_list('id', flat=True))

    selected = random.sample(q_ids, min(len(q_ids), 5))
    code = f"DEF-{uuid.uuid4().hex[:6].upper()}"

    defi = TazawwudDefi.objects.create(
        createur=request.user,
        code=code,
        module=module,
        questions_ids=selected,
        statut='EN_ATTENTE'
    )
    return redirect('tazawwud_jouer_defi', code=code)


@login_required
def tazawwud_jouer_defi(request, code):
    """Joue la partie d'un défi."""
    defi = get_object_or_404(TazawwudDefi, code=code)
    questions = TazawwudQuestion.objects.filter(id__in=defi.questions_ids)
    questions_data = formater_questions_pour_js(questions)

    # Si c'est l'adversaire qui rejoint
    if defi.createur != request.user and not defi.adversaire:
        defi.adversaire = request.user
        defi.save()

    context = {
        'defi': defi,
        'questions_json': json.dumps(questions_data),
        'est_createur': (defi.createur == request.user),
    }
    return render(request, 'bibliotheque/tazawwud/defi_play.html', context)
