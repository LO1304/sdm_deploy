import os
import re
import unicodedata
import datetime
import requests
import json
import hashlib
import uuid
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction
from django.db.models import Sum, Count
from django.contrib.contenttypes.models import ContentType
from django.contrib import messages

from django.utils.timezone import now
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.middleware.csrf import get_token

# Import de tes modèles
from django.core.management import call_command
from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.conf import settings

def trigger_daily_tasks(request):
    token = request.GET.get('token')
    # On utilise SECRET_KEY comme token de sécurité (les 20 premiers caractères)
    expected_token = settings.SECRET_KEY[:20]
    
    if token != expected_token:
        return HttpResponse("Non autorisé", status=403)
        
    try:
        call_command('run_daily_tasks')
        return JsonResponse({"status": "success", "message": "Tâches quotidiennes exécutées avec succès."})
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=500)

from .models import (
    Khassida, Coran, Zikr, Wird, EtapeWird, HistoriqueWird, ProgressionWird, Son, Profile, HistoriqueConsultation, Favori, Telechargement, ContenuDuJour, ParametresPriere, ProgressionLecture, Historique, HistoriqueZikr, ProgressionGenerale,
    SessionZikrCommunautaire, ParticipationZikrCommunautaire, Notification,
    SessionKaamil, JukkiKaamil, AbonnementAchat, clean_khassida_title, infer_coran_jukki_num
)
from .forms import ModernRegisterForm


# --- HELPER : VÉRIFICATION PREMIUM ---

def _user_is_premium(user):
    """Vérifie si un utilisateur est Premium."""
    if not user.is_authenticated:
        return False
    try:
        return user.profile.est_premium
    except Profile.DoesNotExist:
        return False


def _check_premium_access(request, content_obj):
    """Vérifie l'accès premium et retourne une redirection si bloqué, sinon None."""
    if getattr(content_obj, 'est_premium', False) and not _user_is_premium(request.user):
        return render(request, 'bibliotheque/premium_required.html', {
            'contenu_titre': getattr(content_obj, 'titre', 'Contenu Premium'),
        })
    return None


# --- HELPER : DOSSIERS EXISTANTS & PROFILS DE KOURELS / MAÎTRES ---

AUDIO_FOLDER_META = {
    'KHASSIDA': {
        'label': 'Khassidas & Kourels',
        'subtitle': 'Kourels Hizbut Tarqiyyah, Touba & Maîtres',
        'icon': 'fa-feather-pointed',
        'gradient': 'linear-gradient(135deg, #D4AF37, #78350F)',
        'order': 1,
    },
    'WAKHTANE': {
        'label': 'Wakhtane & Wolofals',
        'subtitle': 'Wolofals sacrés, récits & enseignements',
        'icon': 'fa-microphone-lines',
        'gradient': 'linear-gradient(135deg, #F59E0B, #9A3412)',
        'order': 2,
    },
    'XAM_XAM': {
        'label': 'Xam Xam & Daara',
        'subtitle': 'Sciences religieuses & explications',
        'icon': 'fa-graduation-cap',
        'gradient': 'linear-gradient(135deg, #38BDF8, #1E3A8A)',
        'order': 3,
    },
    'CORAN': {
        'label': 'Saint Coran (Audio)',
        'subtitle': 'Les 114 Sourates complètes',
        'icon': 'fa-book-quran',
        'gradient': 'linear-gradient(135deg, #10B981, #064E3B)',
        'order': 4,
    },
    'ZIKR': {
        'label': 'Zikr & Invocations',
        'subtitle': 'Litanies et pratiques spirituelles',
        'icon': 'fa-hands-praying',
        'gradient': 'linear-gradient(135deg, #A855F7, #4C1D95)',
        'order': 5,
    },
    'RAJASS': {
        'label': 'Rajass & Chants',
        'subtitle': 'Chants mourides traditionnels',
        'icon': 'fa-music',
        'gradient': 'linear-gradient(135deg, #F43F5E, #881337)',
        'order': 6,
    },
    'BASSIROU_KHELCOM': {
        'label': 'Serigne Bassirou Mbacké Khelcom',
        'subtitle': 'Wakhtanes, Khassidas & Enseignements intégraux',
        'icon': 'fa-microphone-lines',
        'gradient': 'linear-gradient(135deg, #F59E0B, #065F46)',
        'order': 2,
    },
    'ADHAN': {
        'label': 'Adhan & Appels',
        'subtitle': 'Appels à la prière',
        'icon': 'fa-mosque',
        'gradient': 'linear-gradient(135deg, #14B8A6, #134E4A)',
        'order': 8,
    },
}

PROFILE_PALETTES = [
    'linear-gradient(135deg, #D4AF37, #78350F)',
    'linear-gradient(135deg, #10B981, #064E3B)',
    'linear-gradient(135deg, #38BDF8, #1E3A8A)',
    'linear-gradient(135deg, #F59E0B, #9A3412)',
    'linear-gradient(135deg, #A855F7, #4C1D95)',
    'linear-gradient(135deg, #F43F5E, #881337)',
    'linear-gradient(135deg, #14B8A6, #134E4A)',
]


PROFILE_IMAGES = [
    '/static/images/audio_thumbs/touba.jpg',
    '/static/images/audio_thumbs/khassida.jpg',
    '/static/images/audio_thumbs/mosquee.jpg',
    '/static/images/audio_thumbs/auth_or.jpg',
    '/static/images/audio_thumbs/medine.jpg',
    '/static/images/audio_thumbs/kaaba.jpg',
    '/static/images/audio_thumbs/parchemin.jpg',
    '/static/images/audio_thumbs/firdaws.jpg',
    '/static/images/audio_thumbs/aurore.jpg',
    '/static/images/audio_thumbs/pattern.jpg',
]

FOLDER_IMAGES = {
    'KHASSIDA': '/static/images/audio_thumbs/touba.jpg',
    'BASSIROU_KHELCOM': '/static/images/audio_thumbs/serigne_touba.jpg',
    'WAKHTANE': '/static/images/audio_thumbs/serigne_touba.jpg',
    'XAM_XAM': '/static/images/audio_thumbs/parchemin.jpg',
    'CORAN': '/static/images/audio_thumbs/kaaba.jpg',
    'ZIKR': '/static/images/audio_thumbs/medine.jpg',
    'RAJASS': '/static/images/audio_thumbs/aurore.jpg',
    'ADHAN': '/static/images/audio_thumbs/mosquee.jpg',
}


def _pick_profile_image(name, cat):
    low = (name or '').lower()
    if any(k in low for k in ('bamba', 'touba', 'bassirou', 'saliou', 'abdou', 'mback')):
        return '/static/images/audio_thumbs/touba.jpg'
    if any(k in low for k in ('ahlu', 'khadim', 'hizbut', 'kourel', 'kurel', 'khassida')):
        return '/static/images/audio_thumbs/khassida.jpg'
    if cat == 'CORAN':
        return '/static/images/audio_thumbs/kaaba.jpg'
    if cat == 'XAM_XAM':
        return '/static/images/audio_thumbs/parchemin.jpg'
    return PROFILE_IMAGES[sum(ord(c) for c in (name or 'SDM')) % len(PROFILE_IMAGES)]


def _is_bassirou_khelcom_author(auteur_voix):
    low = (auteur_voix or '').lower()
    return ('bassirou' in low) and ('mback' in low or 'khelcom' in low)


def _build_audio_folders_and_profiles(queryset):
    """
    Regroupe les profils existants (Kourels, Maîtres, Récitants) directement à l'intérieur
    de leurs dossiers/catégories existants (Khassidas, Serigne Bassirou Mbacké Khelcom, Wakhtane, Xam Xam, Coran, etc.)
    avec une image nette existante par dossier et par profil.
    """
    cat_labels = dict(Son.CATEGORIES)
    folder_map = {}
    flat_profiles = {}

    rows = queryset.values('categorie', 'auteur_voix').annotate(total=Count('id')).order_by('-total')
    for row in rows:
        raw_name = (row['auteur_voix'] or '').strip()
        if _is_bassirou_khelcom_author(raw_name):
            cat = 'BASSIROU_KHELCOM'
            name = 'Serigne Bassirou Mbacké Khelcom'
        else:
            cat = (row['categorie'] or 'KHASSIDA').upper()
            name = raw_name or cat_labels.get(cat, 'Collection SDM')
        words = [w for w in name.replace('—', ' ').replace('-', ' ').split() if w]
        initials = (words[0][0] + (words[1][0] if len(words) > 1 else '')).upper() if words else 'SD'
        gradient = PROFILE_PALETTES[sum(ord(c) for c in name) % len(PROFILE_PALETTES)]
        p_image = _pick_profile_image(name, cat)

        if cat not in folder_map:
            meta = AUDIO_FOLDER_META.get(cat, {
                'label': cat_labels.get(cat, cat),
                'subtitle': 'Collection audio',
                'icon': 'fa-folder',
                'gradient': 'linear-gradient(135deg, #D4AF37, #065F46)',
                'order': 99,
            })
            folder_map[cat] = {
                'code': cat,
                'label': meta['label'],
                'subtitle': meta['subtitle'],
                'icon': meta['icon'],
                'gradient': meta['gradient'],
                'image': FOLDER_IMAGES.get(cat, '/static/images/audio_thumbs/touba.jpg'),
                'order': meta['order'],
                'total_tracks': 0,
                'profiles_dict': {},
            }

        f_entry = folder_map[cat]
        f_entry['total_tracks'] += row['total']
        pkey = name.lower()
        if pkey not in f_entry['profiles_dict']:
            f_entry['profiles_dict'][pkey] = {
                'nom': name,
                'initials': initials,
                'categorie': cat,
                'categorie_label': f_entry['label'],
                'count': 0,
                'gradient': gradient,
                'image': p_image,
            }
        f_entry['profiles_dict'][pkey]['count'] += row['total']

        # Profil à plat (pour recherche / banner profil actif)
        if pkey not in flat_profiles:
            flat_profiles[pkey] = {
                'nom': name,
                'initials': initials,
                'categorie': cat,
                'categorie_label': f_entry['label'],
                'count': 0,
                'gradient': gradient,
                'image': p_image,
            }
        flat_profiles[pkey]['count'] += row['total']

    folders_tree = []
    for f in sorted(folder_map.values(), key=lambda x: (x['order'], -x['total_tracks'])):
        profs = sorted(f['profiles_dict'].values(), key=lambda x: (-x['count'], x['nom']))
        folders_tree.append({
            'code': f['code'],
            'label': f['label'],
            'subtitle': f['subtitle'],
            'icon': f['icon'],
            'gradient': f['gradient'],
            'image': f['image'],
            'total_tracks': f['total_tracks'],
            'total_profiles': len(profs),
            'profiles': profs,
            'preview_profiles': profs[:4],
        })

    collections_profiles = sorted(flat_profiles.values(), key=lambda x: (-x['count'], x['nom']))
    return folders_tree, collections_profiles, flat_profiles


# --- HELPER : DOSSIERS PAR TITRE D'ŒUVRE AVEC IMAGES EXISTANTES ---

TITLE_FOLDER_RULES = [
    ('mawahibou-nafih', 'Mawahibou Nâfih', ['mawahib', 'mawaahib'], 'khassida.png'),
    ('jazbul-qulub', 'Jazbul Qulûb', ['jazbu', 'jazbo', 'jusbu', 'djazbu'], 'mosque_touba.png'),
    ('midaadi', 'Midaadi Wa Aqlâmî', ['midad', 'midaad'], 'mouride.jpg'),
    ('farij', 'Farij (Ramadan)', ['farij', 'farji'], 'mosquee.jpg'),
    ('lam-yabdu', 'Lam Yabdu', ['lamyabd', 'lam yabd'], 'islamic_pattern.png'),
    ('matlabul-fawzayni', 'Matlabul Fawzayni & Chifâ\'', ['matlabu', 'matlabo'], 'mosque_touba.png'),
    ('sindidi', 'Sindidi', ['sindid'], 'khassida.png'),
    ('huqqal-bukau', 'Huqqal Bukâ\'u', ['huqqa', 'houqqa'], 'mouride.jpg'),
    ('jaalibatul-marakhib', 'Jaalibatul Marakhib', ['jaalibat', 'jalibat', 'dialibat', 'djalibat'], 'mosque_touba.png'),
    ('chahru-ramadan', 'Chahru Ramadan', ['chahru ramadan', 'bichahri', 'shahru ramadan'], 'mosquee.jpg'),
    ('ya-khayra', 'Yâ Khayra Dayfin', ['yakhayra', 'ya khayra'], 'islamic_pattern.png'),
    ('asmaul-husna', 'Asma\'ul Husna', ['asmaoul', 'asmaul', 'asmaa'], 'auth_bg.png'),
    ('bismillahil-lazi', 'Bismillâhil Lazî', ['bismilah', 'bismillah'], 'khassida.png'),
    ('ajabani', 'Ajabanî Rabbou Samâ', ['ajabani', 'adjabani'], 'mosque_touba.png'),
    ('ahbabtu', 'Ahbabtu', ['ahbabtu'], 'mouride.jpg'),
    ('taysirul-assir', 'Taysîrul Assîr', ['taysir'], 'mosquee.jpg'),
    ('tawbatun-nasuh', 'Tawbatun Nasûh', ['tawbat'], 'islamic_pattern.png'),
    ('wakana-haqqan', 'Wakâna Haqqan', ['wakana', 'wakaana'], 'mosque_touba.png'),
    ('muqaddimatul-amdah', 'Muqaddimâtul Amdâh', ['moukhadimat', 'muqaddimat', 'mouxadimat', 'mukhadimat'], 'khassida.png'),
    ('mimiya', 'Mîmiya', ['mimiya', 'miimiya'], 'mouride.jpg'),
    ('minanul-baqil-qadim', 'Minanul Bâqil Qadîm', ['minan'], 'mosquee.jpg'),
    ('irwaun-nadim', 'Irwâ\'un Nadîm', ['irwa', 'irwaa'], 'islamic_pattern.png'),
    ('buchra-lana', 'Buchrâ Lanâ', ['buchra', 'bouchra'], 'mosque_touba.png'),
    ('madal-khabiru', 'Madal Khabîru & Lissânu Chukr', ['madal', 'lissanu', 'lissanou'], 'khassida.png'),
    ('astaghfirullaha-bihi', 'Astaghfirullâha Bihi', ['astahfir', 'astaghfir'], 'mouride.jpg'),
    ('ya-mukrima', 'Yâ Mukrima Dayf', ['yaamoukrima', 'yamukrima', 'ya mukrima'], 'mosquee.jpg'),
    ('walaqad-karamna', 'Walaqad Karamna', ['walaqad', 'walakhad'], 'islamic_pattern.png'),
    ('tazawwudu-cighar', 'Tazawwudu-ç-Çighâr', ['tasawud', 'tazawwud', 'tazawud'], 'mosque_touba.png'),
    ('nahju-qadail-haj', 'Nahju Qadâ\'il Hâj', ['nahju', 'nahjou'], 'khassida.png'),
    ('fuzti', 'Fuzti / Fuztu', ['fuzti', 'fuztu', 'fouzti'], 'mouride.jpg'),
    ('ila-nabiyyin', 'Ilâ Nabiyyin', ['ilaanabiyin', 'ilaa nabiyin', 'ila nabiy'], 'mosquee.jpg'),
    ('ala-innani', 'Alâ Innanî', ['alaa inani', 'ala inani', 'ala innani'], 'islamic_pattern.png'),
    ('wolofal-mouride', 'Wolofal Mouride', ['wolofal', 'wsmd', 'smdikhate', 'dajale'], 'mouride.jpg'),
    ('sourates-coran', 'Sourates du Saint Coran', ['sourate', 'surah'], 'mosquee.jpg'),
    ('xam-xam-cours', 'Xam Xam & Enseignements', ['xam xam', 'tafsir', 'imamul', 'hazali', 'ghazali', 'jeunesse', 'jataay', 'ndiguel'], 'auth_bg.png'),
]

EXISTING_FALLBACK_IMAGES = [
    '/static/images/mosque_touba.png',
    '/static/images/khassida.png',
    '/static/images/mouride.jpg',
    '/static/images/mosquee.jpg',
    '/static/images/islamic_pattern.png',
    '/static/images/auth_bg.png',
]


def _classify_title_folder(titre, categorie):
    low = (titre or '').lower()
    for slug, label, keywords, img_name in TITLE_FOLDER_RULES:
        if any(k in low for k in keywords):
            return slug, label, f'/static/images/{img_name}'
    if categorie == 'CORAN':
        return 'sourates-coran', 'Sourates du Saint Coran', '/static/images/mosquee.jpg'
    if categorie == 'WAKHTANE':
        return 'wolofal-mouride', 'Wolofal & Wakhtane', '/static/images/mouride.jpg'
    if categorie == 'XAM_XAM':
        return 'xam-xam-cours', 'Xam Xam & Enseignements', '/static/images/auth_bg.png'
    return 'autres-khassidas', 'Autres Khassidas & Œuvres', '/static/images/khassida.png'


def _build_audio_title_folders(sons_list):
    """
    Regroupe les sons par Dossier Titre d'Œuvre (Mawahibou, Jazbul Qulub, Midaadi, Farij, etc.)
    en associant automatiquement les images existantes (miniatures Khassidas PDF ou images static/images).
    """
    # Index rapide des Khassidas PDF existants pour réutiliser leurs vraies images/couvertures
    khassida_thumbs = []
    try:
        for kh in Khassida.objects.only('id', 'titre', 'image_couverture'):
            t_low = (kh.titre or '').lower()
            img_url = kh.image_couverture.url if kh.image_couverture else f'/thumb-pdf/khassida/{kh.id}/'
            khassida_thumbs.append((t_low, img_url))
    except Exception:
        pass

    buckets = {}
    son_to_slug = {}
    for s in sons_list:
        slug, label, fallback_img = _classify_title_folder(s.titre, s.categorie)
        son_to_slug[s.id] = slug
        if slug not in buckets:
            # Chercher une miniature de 1re page / couverture Khassida existante correspondante
            thumb_img = fallback_img
            matched_keywords = next((kws for sl, _, kws, _ in TITLE_FOLDER_RULES if sl == slug), [])
            if matched_keywords and slug not in ('sourates-coran', 'wolofal-mouride', 'xam-xam-cours', 'farij'):
                for kh_low, kh_img in khassida_thumbs:
                    if any(k in kh_low for k in matched_keywords):
                        thumb_img = kh_img
                        break
            buckets[slug] = {
                'slug': slug,
                'titre': label,
                'image': thumb_img,
                'fallback_image': fallback_img,
                'count': 0,
                'profiles': set(),
            }
        buckets[slug]['count'] += 1
        if s.auteur_voix:
            buckets[slug]['profiles'].add(s.auteur_voix)

    title_folders = []
    for b in sorted(buckets.values(), key=lambda x: (-x['count'], x['titre'])):
        title_folders.append({
            'slug': b['slug'],
            'titre': b['titre'],
            'image': b['image'],
            'fallback_image': b['fallback_image'],
            'count': b['count'],
            'profiles_count': len(b['profiles']),
        })
    return title_folders, son_to_slug


def _invalidate_catalog_cache():
    cache.delete_many([
        'sdm_audio_catalog_v3',
        f'sdm_home_public_v1_{datetime.date.today().isoformat()}',
    ])


def _get_cached_audio_catalog():
    """Construit et met en cache en mémoire le catalogue audio complet (dossiers, profils, titres, pistes compactes)."""
    cached = cache.get('sdm_audio_catalog_v3')
    if cached is not None:
        return cached

    cat_labels = dict(Son.CATEGORIES)
    all_qs = Son.objects.all().order_by('-date_ajout', 'titre')
    folders_tree, collections_profiles, profile_buckets = _build_audio_folders_and_profiles(all_qs)
    all_sons_list = list(all_qs)
    title_folders, son_to_slug = _build_audio_title_folders(all_sons_list)

    counts_map = {}
    compact_tracks = []
    for s in all_sons_list:
        audio_url = ''
        if s.lien_audio_externe:
            audio_url = s.lien_audio_externe
        elif s.fichier_audio:
            try:
                audio_url = s.fichier_audio.url
            except Exception:
                audio_url = ''
        if not audio_url:
            continue
        raw_auteur = (s.auteur_voix or '').strip()
        if _is_bassirou_khelcom_author(raw_auteur):
            cat = 'BASSIROU_KHELCOM'
            auteur = 'Serigne Bassirou Mbacké Khelcom'
        else:
            cat = (s.categorie or 'KHASSIDA').upper()
            auteur = raw_auteur or cat_labels.get(cat, 'Collection SDM')
        counts_map[cat] = counts_map.get(cat, 0) + 1
        compact_tracks.append([
            s.id,
            s.titre or 'Sans titre',
            auteur,
            cat,
            audio_url,
            son_to_slug.get(s.id, 'autres-khassidas'),
        ])

    data = {
        'folders_tree': folders_tree,
        'collections_profiles': collections_profiles,
        'profile_buckets': profile_buckets,
        'title_folders': title_folders,
        'counts_map': counts_map,
        'total_all_sons': len(compact_tracks),
        'compact_tracks': compact_tracks,
    }
    cache.set('sdm_audio_catalog_v3', data, 300)
    return data


# --- VUES PRINCIPALES ---

def home(request):
    """Page d'accueil mobile ultra-rapide avec cache mémoire des agrégats publics."""
    import datetime

    today_key = datetime.date.today().isoformat()
    pub_cache_key = f'sdm_home_public_v3_{today_key}'
    pub = cache.get(pub_cache_key)

    if pub is None:
        tous_les_contenus = ContenuDuJour.objects.order_by('id')
        contenu = None
        if tous_les_contenus.exists():
            jour_annee = datetime.date.today().timetuple().tm_yday
            count = tous_les_contenus.count()
            if count > 0:
                raw_contenu = tous_les_contenus[jour_annee % count]

                def parse_text(text):
                    parts = text.split('\n— ')
                    main_text = parts[0]
                    ref = parts[1] if len(parts) > 1 else ""
                    sub_parts = main_text.split('\n\n')
                    ar = sub_parts[0] if len(sub_parts) > 1 else ""
                    fr = sub_parts[1] if len(sub_parts) > 1 else sub_parts[0]
                    return {'arabe': ar, 'francais': fr, 'ref': ref}

                contenu = {
                    'verset': parse_text(raw_contenu.verset_du_jour),
                    'beuyit': parse_text(raw_contenu.beuyit_du_jour),
                    'rappel': parse_text(raw_contenu.rappel_dujour),
                }

        recents_khassidas = list(
            Khassida.objects
            .exclude(fichier_pdf='')
            .exclude(fichier_pdf__isnull=True)
            .only('id', 'titre', 'auteur', 'image_couverture', 'fichier_pdf')
            .order_by('-id')[:6]
        )
        for kh in recents_khassidas:
            kh.titre = clean_khassida_title(kh.titre, getattr(kh.fichier_pdf, 'name', ''), kh.id)
        config = ParametresPriere.objects.first()
        total_khassidas = Khassida.objects.count()
        total_corans = Coran.objects.count()
        total_zikrs = Zikr.objects.count()

        catalog = _get_cached_audio_catalog()
        total_sons = catalog['total_all_sons']
        audio_folders = catalog['folders_tree']
        top_audio_profiles = catalog['collections_profiles'][:10]

        sdm_rappels_all = []
        rappels_json_path = os.path.join(settings.BASE_DIR, 'daily_rappels_sdm.json')
        if os.path.isfile(rappels_json_path):
            try:
                with open(rappels_json_path, 'r', encoding='utf-8') as rf:
                    sdm_rappels_all = json.load(rf)
            except Exception:
                sdm_rappels_all = []

        if not sdm_rappels_all and contenu:
            sdm_rappels_all = [{
                'id': 'sdm_default_1',
                'badge': 'Rappel Spirituel SDM',
                'arabe': contenu.get('verset', {}).get('arabe', ''),
                'texte': contenu.get('rappel', {}).get('francais', 'La constance dans le Zikr illumine le cœur.'),
                'source': contenu.get('rappel', {}).get('ref', 'SDM · Sagesse'),
                'theme_image': '/static/images/sdm_rappels/sdm_touba_emerald.jpg',
            }]

        rappel_du_jour_index = 0
        rappel_du_jour_sdm = None
        if sdm_rappels_all:
            day_num = datetime.date.today().toordinal()
            rappel_du_jour_index = day_num % len(sdm_rappels_all)
            rappel_du_jour_sdm = sdm_rappels_all[rappel_du_jour_index]

        pub = {
            'contenu': contenu,
            'recents': recents_khassidas,
            'config': config,
            'total_khassidas': total_khassidas,
            'total_corans': total_corans,
            'total_sons': total_sons,
            'total_zikrs': total_zikrs,
            'audio_folders': audio_folders,
            'top_audio_profiles': top_audio_profiles,
            'rappel_du_jour_sdm': rappel_du_jour_sdm,
            'sdm_rappels_json': json.dumps(sdm_rappels_all, ensure_ascii=False, separators=(',', ':')),
            'rappel_du_jour_index': rappel_du_jour_index % max(1, len(sdm_rappels_all)),
            'sdm_rappels_total': len(sdm_rappels_all),
        }
        cache.set(pub_cache_key, pub, 300)

    # Données réservées aux utilisateurs connectés
    derniere_lecture = None
    dernier_son = None
    wird_mahuz = None
    wird_en_cours = None
    total_zikr_user = 0
    niveau_spirituel = 1
    total_ecoutes = 0

    if request.user.is_authenticated:
        derniere_progression = ProgressionLecture.objects.filter(user=request.user).order_by('-derniere_mise_a_jour').first()
        if derniere_progression and derniere_progression.content_object:
            derniere_lecture = {
                'obj': derniere_progression.content_object,
                'page': derniere_progression.page_actuelle,
                'categorie': 'coran' if isinstance(derniere_progression.content_object, Coran) else 'khassida'
            }

        try:
            son_ct = ContentType.objects.get_for_model(Son)
            dernier_historique_son = Historique.objects.filter(user=request.user, content_type=son_ct).order_by('-date_lecture').first()
            dernier_son = dernier_historique_son.content_object if dernier_historique_son else None
        except Exception:
            dernier_son = None

        zikr_aggr = HistoriqueZikr.objects.filter(user=request.user).aggregate(total=Sum('nombre_total'))
        total_zikr_user = zikr_aggr['total'] or 0
        wird_mahuz = Wird.objects.filter(titre__icontains='Mahuz').first()
        wird_en_cours = ProgressionWird.objects.filter(user=request.user).order_by('-derniere_modif').first()
        total_ecoutes = Historique.objects.filter(user=request.user).count()
        points = (total_zikr_user // 100) + total_ecoutes
        niveau_spirituel = 1 + (points // 50)

    sdm_card_themes = [
        {'id': 'touba', 'label': 'Touba', 'src': '/static/images/sdm_rappels/sdm_touba_emerald.jpg', 'thumb': '/static/images/sdm_rappels/thumbs/sdm_touba_emerald.jpg'},
        {'id': 'parchemin', 'label': 'Parchemin', 'src': '/static/images/sdm_rappels/sdm_parchemin_royal.jpg', 'thumb': '/static/images/sdm_rappels/thumbs/sdm_parchemin_royal.jpg'},
        {'id': 'medine', 'label': 'Médine', 'src': '/static/images/sdm_rappels/sdm_nuit_medine.jpg', 'thumb': '/static/images/sdm_rappels/thumbs/sdm_nuit_medine.jpg'},
        {'id': 'kaaba', 'label': 'Or Noir', 'src': '/static/images/sdm_rappels/sdm_kaaba_or.jpg', 'thumb': '/static/images/sdm_rappels/thumbs/sdm_kaaba_or.jpg'},
        {'id': 'jade', 'label': 'Firdaws', 'src': '/static/images/sdm_rappels/sdm_firdaws_jade.jpg', 'thumb': '/static/images/sdm_rappels/thumbs/sdm_firdaws_jade.jpg'},
        {'id': 'soufi', 'label': 'Aurore', 'src': '/static/images/sdm_rappels/sdm_sufi_dawn.jpg', 'thumb': '/static/images/sdm_rappels/thumbs/sdm_sufi_dawn.jpg'},
    ]

    context = {
        **pub,
        'derniere_lecture': derniere_lecture,
        'dernier_son': dernier_son,
        'wird_mahuz': wird_mahuz,
        'wird_en_cours': wird_en_cours,
        'total_zikr_user': total_zikr_user,
        'niveau_spirituel': niveau_spirituel,
        'total_ecoutes': total_ecoutes,
        'sdm_card_themes': sdm_card_themes,
    }
    return render(request, 'bibliotheque/index.html', context)

def liste_dynamique(request, categorie):
    """Affiche les listes filtrées par catégorie (Khassida, Coran, etc.)."""
    query = request.GET.get('search')
    template_name = 'bibliotheque/liste.html'
    items = []

    if categorie == 'khassida':
        compact_kh = cache.get('sdm_khassidas_list_v2')
        if compact_kh is None:
            compact_kh = []
            for kh in Khassida.objects.only('id', 'titre', 'auteur', 'est_premium', 'image_couverture', 'fichier_pdf').order_by('titre', 'id'):
                cover = ''
                if kh.image_couverture:
                    try:
                        cover = kh.image_couverture.url
                    except Exception:
                        cover = ''
                compact_kh.append([
                    kh.id,
                    clean_khassida_title(kh.titre, getattr(kh.fichier_pdf, 'name', ''), kh.id),
                    kh.auteur or 'Cheikh Ahmadou Bamba',
                    1 if getattr(kh, 'est_premium', False) else 0,
                    cover,
                ])
            compact_kh.sort(key=lambda item: (item[1].lower(), item[0]))
            cache.set('sdm_khassidas_list_v2', compact_kh, 300)
        if query:
            filtered_kh = _sdm_search_rank_items(query, compact_kh, lambda k: (k[1], k[2]))
        else:
            filtered_kh = compact_kh
        favoris_ids = []
        if request.user.is_authenticated:
            try:
                kh_ct = ContentType.objects.get_for_model(Khassida)
                favoris_ids = list(Favori.objects.filter(user=request.user, content_type=kh_ct).values_list('object_id', flat=True))
            except Exception:
                pass
        return render(request, template_name, {
            'items': [],
            'items_count': len(filtered_kh),
            'khassidas_json': json.dumps(filtered_kh, ensure_ascii=False, separators=(',', ':')),
            'favoris_ids_json': json.dumps(favoris_ids),
            'categorie': categorie,
            'query': query,
        })
    elif categorie == 'zikr':
        return redirect('zikr_compteur_default')
    elif categorie == 'wird':
        all_wirds = list(Wird.objects.all())
        items = _sdm_search_rank_items(query, all_wirds, lambda w: (w.titre, getattr(w, 'description', ''))) if query else all_wirds
    elif categorie == 'coran':
        all_corans = list(Coran.objects.exclude(fichier_pdf='').exclude(fichier_pdf__isnull=True).order_by('numero', 'id'))
        jukki_by_num = {}
        mushafs_pdfs = []
        for c in all_corans:
            inferred_num = c.numero if (c.numero and 1 <= c.numero <= 30) else infer_coran_jukki_num(c.titre, getattr(c.fichier_pdf, 'name', ''))
            if inferred_num and inferred_num not in jukki_by_num:
                jukki_by_num[inferred_num] = c
            elif not inferred_num:
                mushafs_pdfs.append(c)
        jukkis_pdfs = [jukki_by_num[n] for n in sorted(jukki_by_num)]

        # Métadonnées officielles des 30 Jukkis (Juz 1 à 30) : nom arabe, sourate de début, plage de sourates
        JUKKI_INFOS = {
            1:  ("الجزء ١ · الم", "Al-Fâtiha (1) → Al-Baqara (2:141)", 1),
            2:  ("الجزء ٢ · سيقول", "Al-Baqara (2:142 → 2:252)", 2),
            3:  ("الجزء ٣ · تلك الرسل", "Al-Baqara (2:253) → Âl-'Imrân (3:92)", 3),
            4:  ("الجزء ٤ · لن تنالوا", "Âl-'Imrân (3:93) → An-Nisâ' (4:23)", 3),
            5:  ("الجزء ٥ · والمحصنات", "An-Nisâ' (4:24 → 4:147)", 4),
            6:  ("الجزء ٦ · لا يحب الله", "An-Nisâ' (4:148) → Al-Mâ'ida (5:81)", 5),
            7:  ("الجزء ٧ · وإذا سمعوا", "Al-Mâ'ida (5:82) → Al-An'âm (6:110)", 6),
            8:  ("الجزء ٨ · ولو أننا", "Al-An'âm (6:111) → Al-A'râf (7:87)", 7),
            9:  ("الجزء ٩ · قال الملأ", "Al-A'râf (7:88) → Al-Anfâl (8:40)", 7),
            10: ("الجزء ١٠ · واعلموا", "Al-Anfâl (8:41) → At-Tawba (9:92)", 8),
            11: ("الجزء ١١ · يعتذرون", "At-Tawba (9:93) → Hûd (11:5)", 10),
            12: ("الجزء ١٢ · وما من دابة", "Hûd (11:6) → Yûsuf (12:52)", 11),
            13: ("الجزء ١٣ · وما أبرئ", "Yûsuf (12:53) → Ibrâhîm (14:52)", 12),
            14: ("الجزء ١٤ · ربما", "Al-Hijr (15:1) → An-Nahl (16:128)", 15),
            15: ("الجزء ١٥ · سبحان الذي", "Al-Isrâ' (17:1) → Al-Kahf (18:74)", 17),
            16: ("الجزء ١٦ · قال ألم", "Al-Kahf (18:75) → Tâ-Hâ (20:135)", 19),
            17: ("الجزء ١٧ · اقترب", "Al-Anbiyâ' (21:1) → Al-Hajj (22:78)", 21),
            18: ("الجزء ١٨ · قد أفلح", "Al-Mu'minûn (23:1) → Al-Furqân (25:20)", 23),
            19: ("الجزء ١٩ · وقال الذين", "Al-Furqân (25:21) → An-Naml (27:55)", 26),
            20: ("الجزء ٢٠ · أمن خلق", "An-Naml (27:56) → Al-'Ankabût (29:45)", 28),
            21: ("الجزء ٢١ · اتل ما أوحي", "Al-'Ankabût (29:46) → Al-Ahzâb (33:30)", 30),
            22: ("الجزء ٢٢ · ومن يقنت", "Al-Ahzâb (33:31) → Yâ-Sîn (36:27)", 34),
            23: ("الجزء ٢٣ · وما لي", "Yâ-Sîn (36:28) → Az-Zumar (39:31)", 36),
            24: ("الجزء ٢٤ · فمن أظلم", "Az-Zumar (39:32) → Fussilat (41:46)", 40),
            25: ("الجزء ٢٥ · إليه يرد", "Fussilat (41:47) → Al-Jâthiya (45:37)", 42),
            26: ("الجزء ٢٦ · حم", "Al-Ahqâf (46:1) → Adh-Dhâriyât (51:30)", 46),
            27: ("الجزء ٢٧ · قال فما خطبكم", "Adh-Dhâriyât (51:31) → Al-Hadîd (57:29)", 55),
            28: ("الجزء ٢٨ · قد سمع الله", "Al-Mujâdala (58:1) → At-Tahrîm (66:12)", 58),
            29: ("الجزء ٢٩ · تبارك الذي", "Al-Mulk (67:1) → Al-Mursalât (77:50)", 67),
            30: ("الجزء ٣٠ · عمّ يتساءلون", "Juz Amma : An-Naba' (78) → An-Nâs (114)", 78),
        }
        jukki_by_num = jukki_by_num
        jukkis_list = []
        for num in range(1, 31):
            ar_lbl, fr_range, start_surah = JUKKI_INFOS[num]
            doc = jukki_by_num.get(num)
            jukkis_list.append({
                'numero': num,
                'ar_label': ar_lbl,
                'fr_range': fr_range,
                'start_surah': start_surah,
                'hizb_range': f"Hizb {num * 2 - 1} – {num * 2}",
                'pdf_id': doc.id if doc else None,
                'titre': doc.titre if doc else f"Jukki {num} (Juz {num})",
            })

        return render(request, 'bibliotheque/coran_interactif.html', {
            'jukkis_list': jukkis_list,
            'mushafs_pdfs': mushafs_pdfs,
            'coran_pdfs': jukkis_pdfs + mushafs_pdfs,
            'categorie': 'coran',
        })

    if query and items:
        items = items.filter(titre__icontains=query)

    return render(request, template_name, {
        'items': items,
        'categorie': categorie,
        'query': query
    })

def _resolve_pdf_url(document):
    """Retourne l'URL directe d'un PDF (externe HTTPS ou Cloudinary/média local)."""
    if not document or not getattr(document, 'fichier_pdf', None):
        return ''
    raw_name = str(document.fichier_pdf).strip()
    if raw_name.startswith(('http://', 'https://')):
        return raw_name
    if raw_name.startswith('//'):
        return 'https:' + raw_name
    try:
        raw_url = document.fichier_pdf.url
        return ('https:' + raw_url) if raw_url.startswith('//') else raw_url
    except (ValueError, Exception):
        return ''


def lire_pdf(request, categorie, id):
    """Lecteur PDF pour le Coran et les Khassidas."""
    if categorie == 'coran':
        target_model = Coran
    else:
        target_model = Khassida
        
    if categorie == 'wird':
        from .models import Wird
        wird = get_object_or_404(Wird, id=id)
        return redirect('lire_wird', slug=wird.slug)
        
    document = get_object_or_404(target_model, id=id)

    # Vérifier l'accès Premium
    premium_block = _check_premium_access(request, document)
    if premium_block:
        return premium_block
    
    # Récupérer la progression
    page_reprise = 1
    if request.user.is_authenticated:
        content_type = ContentType.objects.get_for_model(target_model)
        prog = ProgressionLecture.objects.filter(user=request.user, content_type=content_type, object_id=id).first()
        if prog:
            page_reprise = prog.page_actuelle

    # Fetch recent sounds for background audio player (limité pour ouverture PDF instantanée)
    sons = Son.objects.only('id', 'titre', 'auteur_voix', 'categorie', 'lien_audio_externe', 'fichier_audio').order_by('-date_ajout')[:60]

    # Préparer l'URL directe du PDF comme fallback rapide (sans appel API synchrone bloquant)
    direct_pdf_url = _resolve_pdf_url(document)

    return render(request, 'bibliotheque/lecteur.html', {
        'document': document,
        'categorie': categorie,
        'page_reprise': page_reprise,
        'sons': sons,
        'direct_pdf_url': direct_pdf_url,
    })


def _get_pdf_bytes_cached(categorie, document):
    """
    Récupère les octets du fichier PDF avec mise en cache sur disque local
    pour éviter de retélécharger le ZIP Cloudinary à chaque ouverture ou miniature.
    """
    import tempfile
    import zipfile
    import io
    import cloudinary
    import cloudinary.utils
    from django.conf import settings as conf_settings

    if not document.fichier_pdf:
        return None

    cache_dir = os.path.join(tempfile.gettempdir(), 'sdm_pdf_cache')
    os.makedirs(cache_dir, exist_ok=True)
    cache_file = os.path.join(cache_dir, f"{categorie}_{document.id}.pdf")

    if os.path.exists(cache_file) and os.path.getsize(cache_file) > 500:
        try:
            with open(cache_file, 'rb') as f:
                return f.read()
        except Exception:
            pass

    pdf_name = str(document.fichier_pdf).strip()
    pdf_url = _resolve_pdf_url(document)
    if not pdf_url and not pdf_name:
        return None

    browser_headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
        'Accept': 'application/pdf,application/octet-stream;q=0.9,*/*;q=0.8',
    }

    # 1. URL externe directe (ex: https://khassidaenpdf.net/BOOKS/...) — ne jamais passer par Cloudinary
    if pdf_name.startswith(('http://', 'https://', '//')):
        ext_url = ('https:' + pdf_name) if pdf_name.startswith('//') else pdf_name
        for attempt in range(2):
            try:
                r_ext = requests.get(ext_url, headers=browser_headers, timeout=(6, 18 if attempt == 0 else 25), allow_redirects=True)
                if r_ext.status_code == 200 and len(r_ext.content) > 500 and (r_ext.content[:4] == b'%PDF' or b'%PDF' in r_ext.content[:1024]):
                    with open(cache_file, 'wb') as f:
                        f.write(r_ext.content)
                    return r_ext.content
                if r_ext.status_code in (404, 410):
                    break
            except Exception as e:
                print(f"[_get_pdf_bytes_cached] External fetch failed attempt={attempt + 1} ({ext_url}): {e}")
        return None

    # 2. Fichier local dans MEDIA_ROOT
    if pdf_url.startswith('/') and not pdf_url.startswith('//'):
        file_path = os.path.join(conf_settings.MEDIA_ROOT, pdf_name)
        if os.path.exists(file_path):
            with open(file_path, 'rb') as f:
                data = f.read()
            return data
        return None

    # 2. Fichier distant (Cloudinary)
    cloud_config = getattr(conf_settings, 'CLOUDINARY_STORAGE', {})
    cloudinary.config(
        cloud_name=cloud_config.get('CLOUD_NAME', os.environ.get('CLOUDINARY_CLOUD_NAME', 'dcajqzg2h')),
        api_key=cloud_config.get('API_KEY', os.environ.get('CLOUDINARY_API_KEY', '')),
        api_secret=cloud_config.get('API_SECRET', os.environ.get('CLOUDINARY_API_SECRET', '')),
        secure=True,
    )

    # Tentative A : URL directe rapide si accessible (ignorer Cloudinary raw/upload qui renvoie toujours 401)
    full_direct_url = ('https:' + pdf_url) if pdf_url.startswith('//') else pdf_url
    is_cloudinary_raw = ('res.cloudinary.com/' in full_direct_url and '/raw/upload/' in full_direct_url)
    if full_direct_url.startswith('http') and not is_cloudinary_raw:
        try:
            r_direct = requests.get(full_direct_url, headers=browser_headers, timeout=(6, 16), allow_redirects=True)
            if r_direct.status_code == 200 and len(r_direct.content) > 500 and (r_direct.content[:4] == b'%PDF' or b'%PDF' in r_direct.content[:1024]):
                with open(cache_file, 'wb') as f:
                    f.write(r_direct.content)
                return r_direct.content
        except Exception:
            pass

    # Tentative B : Contournement Cloudinary Raw via ZIP signé
    try:
        zip_url = cloudinary.utils.download_zip_url(
            public_ids=[pdf_name],
            resource_type='raw'
        )
        remote = requests.get(zip_url, timeout=25)
        if remote.status_code == 200:
            z = zipfile.ZipFile(io.BytesIO(remote.content))
            filename_in_zip = z.namelist()[0]
            pdf_data = z.read(filename_in_zip)
            if len(pdf_data) > 500:
                with open(cache_file, 'wb') as f:
                    f.write(pdf_data)
                return pdf_data
    except Exception as e:
        print(f"[_get_pdf_bytes_cached] ZIP workaround failed: {e}")

    # Tentative C : API Admin Cloudinary en dernier recours
    try:
        import cloudinary.api
        resource_info = cloudinary.api.resource(pdf_name, resource_type='raw', type='upload')
        real_url = resource_info.get('secure_url', '')
        if real_url:
            remote = requests.get(real_url, timeout=20)
            if remote.status_code == 200 and len(remote.content) > 500:
                with open(cache_file, 'wb') as f:
                    f.write(remote.content)
                return remote.content
    except Exception as e:
        print(f"[_get_pdf_bytes_cached] API fallback failed: {e}")

    return None


def proxy_pdf(request, categorie, id):
    """Proxy ultra-rapide avec cache disque serveur pour les PDF."""
    target_model = Coran if categorie == 'coran' else Khassida
    document = get_object_or_404(target_model, id=id)

    if request.user.is_authenticated:
        try:
            content_type = ContentType.objects.get_for_model(target_model)
            Telechargement.objects.get_or_create(
                user=request.user,
                content_type=content_type,
                object_id=id
            )
        except Exception:
            pass

    pdf_data = _get_pdf_bytes_cached(categorie, document)
    if pdf_data:
        res = HttpResponse(pdf_data, content_type='application/pdf')
        res['Access-Control-Allow-Origin'] = '*'
        res['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        res['Cache-Control'] = 'public, max-age=604800, immutable'
        safe_title = "".join(c if c.isalnum() or c in ('-', '_') else '_' for c in document.titre)
        res['Content-Disposition'] = f'inline; filename="{safe_title}.pdf"'
        return res

    return HttpResponse(
        "Impossible de charger le PDF. Le fichier est restreint ou temporairement indisponible.",
        status=502
    )


def thumb_pdf(request, categorie, id):
    """
    Extrait et renvoie l'image JPEG réelle de la 1re page (Page 1) du PDF
    avec mise en cache disque et navigateur longue durée.
    """
    import tempfile
    import io

    target_model = Coran if categorie == 'coran' else Khassida
    document = get_object_or_404(target_model, id=id)
    is_hd = request.GET.get('hd') == '1'

    thumb_dir = os.path.join(tempfile.gettempdir(), 'sdm_thumb_cache')
    os.makedirs(thumb_dir, exist_ok=True)
    suffix = 'hd' if is_hd else 'sm'
    thumb_path = os.path.join(thumb_dir, f"{categorie}_{id}_p1_{suffix}.jpg")

    if os.path.exists(thumb_path) and os.path.getsize(thumb_path) > 300:
        try:
            with open(thumb_path, 'rb') as f:
                res = HttpResponse(f.read(), content_type='image/jpeg')
                res['Cache-Control'] = 'public, max-age=31536000, immutable'
                res['Access-Control-Allow-Origin'] = '*'
                return res
        except Exception:
            pass

    pdf_data = _get_pdf_bytes_cached(categorie, document)
    if pdf_data:
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(stream=pdf_data, filetype="pdf")
            if doc.page_count > 0:
                def _render_page(idx):
                    pg = doc.load_page(idx)
                    rect = pg.rect
                    target_w = 680.0 if is_hd else 300.0
                    scale = max(0.5, min(2.5, target_w / max(rect.width, 1.0)))
                    return pg.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)

                pix = _render_page(0)
                if doc.page_count > 1:
                    samples = pix.samples[::3]
                    non_white = sum(1 for b in samples[:24000:4] if b < 220)
                    if non_white < 6:
                        pix_alt = _render_page(1)
                        alt_samples = pix_alt.samples[::3]
                        alt_non_white = sum(1 for b in alt_samples[:24000:4] if b < 220)
                        if alt_non_white > non_white * 3 + 12:
                            pix = pix_alt

                jpg_bytes = pix.tobytes("jpeg", jpg_quality=84 if is_hd else 76)
                doc.close()

                with open(thumb_path, 'wb') as f:
                    f.write(jpg_bytes)

                # Sauvegarde PERMANENTE dans la base de données Supabase + Cloudinary (pour l'éternité)
                if not is_hd and categorie == 'khassida' and not document.image_couverture:
                    def _persist_cover_forever(doc_id, raw_jpg):
                        try:
                            import cloudinary.uploader
                            up = cloudinary.uploader.upload(
                                raw_jpg,
                                folder="couvertures_page1",
                                public_id=f"khassida_{doc_id}_page1",
                                overwrite=True,
                                resource_type="image"
                            )
                            sec_url = up.get('secure_url')
                            if sec_url:
                                Khassida.objects.filter(id=doc_id).update(image_couverture=sec_url)
                        except Exception:
                            pass
                    import threading
                    threading.Thread(target=_persist_cover_forever, args=(document.id, jpg_bytes), daemon=True).start()

                res = HttpResponse(jpg_bytes, content_type='image/jpeg')
                res['Cache-Control'] = 'public, max-age=31536000, immutable'
                res['Access-Control-Allow-Origin'] = '*'
                return res
        except Exception as e:
            print(f"[thumb_pdf] PyMuPDF error: {e}")

    # Ne jamais renvoyer un faux rectangle vide en HTTP 200 (empoisonnerait le cache navigateur/SW) :
    # 503 + no-store déclenche onerror côté client pour afficher le manuscrit enluminé avec le titre.
    res = HttpResponse("Miniature indisponible", status=503, content_type='text/plain; charset=utf-8')
    res['Cache-Control'] = 'no-store, no-cache, must-revalidate'
    res['X-SDM-Thumb-Fallback'] = '1'
    return res

@csrf_exempt
def sauvegarder_progression_pdf(request):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'ignored', 'message': 'Non connecté'}, status=200)
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            categorie = data.get('categorie')
            doc_id = data.get('id')
            page = data.get('page')

            if not all([categorie, doc_id, page]):
                return JsonResponse({'status': 'error', 'message': 'Données manquantes'}, status=400)

            target_model = Coran if categorie == 'coran' else Khassida
            document = get_object_or_404(target_model, id=doc_id)
            content_type = ContentType.objects.get_for_model(target_model)

            progression, created = ProgressionLecture.objects.get_or_create(
                user=request.user,
                content_type=content_type,
                object_id=document.id,
                defaults={'page_actuelle': page}
            )
            
            if not created:
                progression.page_actuelle = page
                progression.save()

            return JsonResponse({'status': 'success'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)

# --- GESTION DU ZIKR ---

DEFAULT_ZIKRS_SEED = [
    {
        "titre": "Lâ ilâha illallâh",
        "texte_arabe": "لَا إِلَٰهَ إِلَّا ٱللَّٰهُ",
        "transcription": "Lâ ilâha illallâh (Il n'y a de divinité digne d'adoration qu'Allah)",
        "objectif_par_defaut": 100,
    },
    {
        "titre": "Astaghfiroullâh",
        "texte_arabe": "أَسْتَغْفِرُ ٱللَّٰهَ",
        "transcription": "Astaghfiroullâh al-'Azîm (Je demande pardon à Allah)",
        "objectif_par_defaut": 100,
    },
    {
        "titre": "Salâtou 'alâ Nabî (Salâtoul Fâtihi)",
        "texte_arabe": "ٱللَّٰهُمَّ صَلِّ عَلَىٰ سَيِّدِنَا مُحَمَّدٍ ٱلْفَاتِحِ لِمَا أُغْلِقَ",
        "transcription": "Allâhoumma salli 'alâ Sayyidinâ Mouhammadin al-Fâtihi limâ oughliqa",
        "objectif_par_defaut": 100,
    },
    {
        "titre": "SoubhânAllâh",
        "texte_arabe": "سُبْحَانَ ٱللَّٰهِ",
        "transcription": "SoubhânAllâh (Gloire et pureté à Allah)",
        "objectif_par_defaut": 33,
    },
    {
        "titre": "Alhamdoulillâh",
        "texte_arabe": "ٱلْحَمْدُ لِلَّٰهِ",
        "transcription": "Alhamdoulillâh (Louange à Allah)",
        "objectif_par_defaut": 33,
    },
    {
        "titre": "Allâhou Akbar",
        "texte_arabe": "ٱللَّٰهُ أَكْبَرُ",
        "transcription": "Allâhou Akbar (Allah est le Plus Grand)",
        "objectif_par_defaut": 33,
    },
    {
        "titre": "Hasbounallâhou wa ni'mal Wakîl",
        "texte_arabe": "حَسْبُنَا ٱللَّٰهُ وَنِعْمَ ٱلْوَكِيلُ",
        "transcription": "Hasbounallâhou wa ni'mal Wakîl (Allah nous suffit, Il est notre meilleur Garant)",
        "objectif_par_defaut": 313,
    },
]


def _ensure_default_zikrs():
    try:
        # Supprimer ou corriger les anciens Zikrs de test incomplets ('salatou', 'salaat')
        Zikr.objects.filter(titre__in=['salatou', 'salaat'], texte_arabe='').delete()
        existing_titles = set(Zikr.objects.values_list('titre', flat=True))
        for item in DEFAULT_ZIKRS_SEED:
            if item["titre"] not in existing_titles:
                Zikr.objects.create(
                    titre=item["titre"],
                    texte_arabe=item["texte_arabe"],
                    transcription=item["transcription"],
                    objectif_par_defaut=item["objectif_par_defaut"],
                )
    except Exception:
        pass


@csrf_exempt
def api_supprimer_zikr(request, zikr_id):
    """Supprime un Zikr personnalisé de la base de données."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error'}, status=405)
    try:
        Zikr.objects.filter(id=zikr_id).delete()
        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


def zikr_compteur(request, id=None):
    """Interface complète du Chapelet Électronique & Gestionnaire de Zikrs et Objectifs."""
    _ensure_default_zikrs()

    if id:
        zikr = get_object_or_404(Zikr, id=id)
    else:
        zikr = Zikr.objects.first()
        if not zikr:
            zikr = Zikr.objects.create(
                titre="Lâ ilâha illallâh",
                texte_arabe="لَا إِلَٰهَ إِلَّا ٱللَّٰهُ",
                transcription="Il n'y a de divinité qu'Allah",
                objectif_par_defaut=100,
            )

    if hasattr(zikr, 'est_premium') and getattr(zikr, 'id', 0) != 0:
        premium_block = _check_premium_access(request, zikr)
        if premium_block:
            return premium_block

    tous_les_zikrs = list(Zikr.objects.all().order_by('id'))
    historique_recent = []
    total_grains_user = 0
    if request.user.is_authenticated:
        historique_recent = list(
            HistoriqueZikr.objects.filter(user=request.user)
            .select_related('zikr')
            .order_by('-date_seance')[:10]
        )
        total_grains_user = (
            HistoriqueZikr.objects.filter(user=request.user)
            .aggregate(total=Sum('nombre_total'))['total'] or 0
        )

    return render(request, 'bibliotheque/zikr_compteur.html', {
        'zikr': zikr,
        'tous_les_zikrs': tous_les_zikrs,
        'historique_recent': historique_recent,
        'total_grains_user': total_grains_user,
    })


@csrf_exempt
def api_creer_zikr(request):
    """
    Crée ou met à jour un Zikr ET son Objectif simultanément en base de données.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)

    try:
        data = json.loads(request.body or '{}')
        titre = (data.get('titre') or data.get('nom') or '').strip()
        texte_arabe = (data.get('texte_arabe') or data.get('arabe') or '').strip()
        transcription = (data.get('transcription') or data.get('trans') or '').strip()
        try:
            objectif = max(1, int(data.get('objectif') or data.get('goal') or 33))
        except (ValueError, TypeError):
            objectif = 33

        if not titre:
            return JsonResponse({'status': 'error', 'message': 'Veuillez saisir le nom du Zikr.'}, status=400)

        zikr, created = Zikr.objects.get_or_create(
            titre=titre,
            defaults={
                'texte_arabe': texte_arabe,
                'transcription': transcription,
                'objectif_par_defaut': objectif,
            }
        )
        if not created:
            zikr.objectif_par_defaut = objectif
            if texte_arabe:
                zikr.texte_arabe = texte_arabe
            if transcription:
                zikr.transcription = transcription
            zikr.save()

        return JsonResponse({
            'status': 'success',
            'created': created,
            'zikr': {
                'id': zikr.id,
                'nom': zikr.titre,
                'arabe': zikr.texte_arabe or '',
                'trans': zikr.transcription or '',
                'goal': zikr.objectif_par_defaut,
            }
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@csrf_exempt
def api_modifier_objectif_zikr(request):
    """
    Enregistre immédiatement un nouvel objectif pour un Zikr existant ou personnalisé.
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)

    try:
        data = json.loads(request.body or '{}')
        zikr_id = data.get('zikr_id')
        nom_salat = (data.get('nom_salat') or '').strip()
        objectif = max(1, int(data.get('objectif') or 33))

        zikr = None
        if zikr_id and str(zikr_id).isdigit() and int(zikr_id) > 0:
            zikr = Zikr.objects.filter(id=int(zikr_id)).first()
        if not zikr and nom_salat:
            zikr, _ = Zikr.objects.get_or_create(
                titre=nom_salat,
                defaults={'objectif_par_defaut': objectif}
            )
        if zikr:
            zikr.objectif_par_defaut = objectif
            zikr.save(update_fields=['objectif_par_defaut'])

        return JsonResponse({
            'status': 'success',
            'objectif': objectif,
            'zikr_id': zikr.id if zikr else 0,
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@csrf_exempt
def enregistrer_seance(request):
    """API pour sauvegarder une séance de Zikr (à tout moment ou à la fin de l'objectif)."""
    if request.method == 'POST':
        try:
            data = json.loads(request.body or '{}')
            zikr_id = data.get('zikr_id')
            nom_salat = (data.get('nom_salat') or '').strip()
            arabe = (data.get('arabe') or '').strip()
            trans = (data.get('trans') or '').strip()
            total = int(data.get('total') or 0)
            objectif = max(1, int(data.get('objectif') or 33))

            if total <= 0:
                return JsonResponse({'status': 'error', 'message': 'Faites au moins 1 répétition avant d\'enregistrer.'}, status=400)

            zikr = None
            if nom_salat:
                zikr = Zikr.objects.filter(titre__iexact=nom_salat).first()
            if not zikr and zikr_id and str(zikr_id).isdigit() and int(zikr_id) > 0:
                zikr = Zikr.objects.filter(id=int(zikr_id)).first()
            if not zikr:
                zikr = Zikr.objects.create(
                    titre=nom_salat or "Zikr Personnel",
                    texte_arabe=arabe,
                    transcription=trans,
                    objectif_par_defaut=objectif,
                )
            else:
                if zikr.objectif_par_defaut != objectif:
                    zikr.objectif_par_defaut = objectif
                    zikr.save(update_fields=['objectif_par_defaut'])

            if request.user.is_authenticated:
                seance = HistoriqueZikr.objects.create(
                    user=request.user,
                    zikr=zikr,
                    nombre_total=total
                )
                total_cumule = (
                    HistoriqueZikr.objects.filter(user=request.user)
                    .aggregate(t=Sum('nombre_total'))['t'] or total
                )
                return JsonResponse({
                    'status': 'success',
                    'saved_in_db': True,
                    'zikr_id': zikr.id,
                    'zikr_titre': zikr.titre,
                    'total': total,
                    'total_cumule': total_cumule,
                    'date': seance.date_seance.strftime('%d/%m/%Y %H:%M'),
                })
            else:
                return JsonResponse({
                    'status': 'success',
                    'saved_in_db': False,
                    'zikr_id': zikr.id,
                    'zikr_titre': zikr.titre,
                    'total': total,
                    'date': timezone.now().strftime('%d/%m/%Y %H:%M'),
                    'message': 'Séance enregistrée sur votre appareil !'
                })
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)

# --- GESTION DES SONS ---

def liste_sons(request):
    """Audiothèque mobile ultra-rapide : catalogue en cache mémoire + rendu virtuel JS instantané (0 rechargement par dossier/profil)."""
    categorie_filter = (request.GET.get('cat') or '').strip().upper() or None
    profil_filter = (request.GET.get('profil') or '').strip() or None
    oeuvre_filter = (request.GET.get('oeuvre') or '').strip().lower() or None

    catalog = _get_cached_audio_catalog()
    all_folders = catalog['folders_tree']
    all_tracks = catalog['compact_tracks']
    title_folders = catalog['title_folders']
    counts_map = catalog['counts_map']
    total_all_sons = catalog['total_all_sons']

    if categorie_filter:
        matched_folder = next((f for f in all_folders if f['code'] == categorie_filter), None)
        collections_profiles = matched_folder['profiles'] if matched_folder else []
        profile_buckets = {p['nom'].lower(): p for p in collections_profiles}
        base_tracks = [t for t in all_tracks if t[3] == categorie_filter]
    else:
        collections_profiles = catalog['collections_profiles']
        profile_buckets = catalog['profile_buckets']
        base_tracks = all_tracks

    active_profil_obj = profile_buckets.get(profil_filter.lower()) if profil_filter else None
    active_folder_meta = AUDIO_FOLDER_META.get(categorie_filter) if categorie_filter else None
    active_oeuvre_obj = next((tf for tf in title_folders if tf['slug'] == oeuvre_filter), None) if oeuvre_filter else None

    if profil_filter:
        pf_low = profil_filter.lower()
        filtered_tracks = sorted([t for t in base_tracks if t[2].lower() == pf_low], key=lambda x: x[1].lower())
    elif oeuvre_filter:
        filtered_tracks = [t for t in base_tracks if t[5] == oeuvre_filter]
    else:
        filtered_tracks = base_tracks

    categories = Son.CATEGORIES
    all_cat_pairs = [('KHASSIDA', 'Khassidas & Kourels'), ('BASSIROU_KHELCOM', 'Serigne Bassirou Mbacké Khelcom')] + [
        (code, label) for code, label in Son.CATEGORIES if code != 'KHASSIDA'
    ]
    categories_with_counts = [
        (code, AUDIO_FOLDER_META.get(code, {}).get('label', label), counts_map.get(code, 0))
        for code, label in all_cat_pairs
    ]

    favoris_ids = []
    if request.user.is_authenticated:
        try:
            son_ct = ContentType.objects.get_for_model(Son)
            favoris_ids = list(Favori.objects.filter(user=request.user, content_type=son_ct).values_list('object_id', flat=True))
        except Exception:
            pass

    return render(request, 'bibliotheque/liste_sons.html', {
        'sons_count': len(filtered_tracks),
        'sons_json': json.dumps(filtered_tracks, ensure_ascii=False, separators=(',', ':')),
        'favoris_ids_json': json.dumps(favoris_ids),
        'categories': categories,
        'categories_with_counts': categories_with_counts,
        'folders_tree': all_folders,
        'title_folders': title_folders,
        'active_folder_meta': active_folder_meta,
        'collections_profiles': collections_profiles,
        'active_profil': profil_filter,
        'active_profil_obj': active_profil_obj,
        'active_oeuvre': oeuvre_filter,
        'active_oeuvre_obj': active_oeuvre_obj,
        'total_all_sons': total_all_sons,
        'active_cat': categorie_filter,
        'favoris_ids': favoris_ids,
    })

def run_import_xamxam(request):
    """View to trigger the xamxam audio import directly from the web."""
    from django.core.management import call_command
    import threading
    
    def run_cmd():
        call_command('import_xamxam')
        
    thread = threading.Thread(target=run_cmd)
    thread.start()
    return HttpResponse("Import XamXam démarré en arrière-plan. Vérifiez les sons dans quelques minutes.")


def _extract_telegram_audio_info(tg_url):
    """
    Extrait le flux audio (MP3/OGG/M4A) et le titre depuis un lien Telegram public (https://t.me/<canal>/<id>).
    Retourne (audio_url, extracted_title, extracted_author) ou (None, None, None).
    """
    import re
    import html as html_lib
    try:
        m = re.search(r't\.me/(?:s/)?([A-Za-z0-9_]+)/(\d+)', tg_url)
        if not m:
            return None, None, None
        channel, post_id = m.group(1), m.group(2)
        headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36'
        }
        for candidate_url in [
            f"https://t.me/{channel}/{post_id}?embed=1&mode=tme",
            f"https://t.me/s/{channel}/{post_id}",
        ]:
            resp = requests.get(candidate_url, headers=headers, timeout=15)
            if resp.status_code != 200:
                continue
            page = resp.text

            # Chercher une source audio ou voice/video directe dans l'embed Telegram
            media_match = (
                re.search(r'<audio[^>]+src=["\']([^"\']+)["\']', page)
                or re.search(r'data-audio=["\']([^"\']+)["\']', page)
                or re.search(r'<source[^>]+src=["\'](https://[^"\']+\.(?:mp3|m4a|ogg|opus|wav|aac)[^"\']*)["\']', page, re.I)
                or re.search(r'(https://cdn\d*\.telesco\.pe/file/[^"\'\s<>]+)', page)
                or re.search(r'(https://[^"\'\s<>]+telesco\.pe/file/[^"\'\s<>]+)', page)
                or re.search(r'<video[^>]+src=["\'](https://[^"\']+)["\']', page)
            )
            if media_match:
                media_url = html_lib.unescape(media_match.group(1))
                title_match = re.search(r'class=["\']tgme_widget_message_audio_title["\'][^>]*>([^<]+)<', page)
                perf_match = re.search(r'class=["\']tgme_widget_message_audio_performer["\'][^>]*>([^<]+)<', page)
                text_match = re.search(r'class=["\']tgme_widget_message_text[^"\']*["\'][^>]*>(.*?)</div>', page, re.S)
                ext_title = html_lib.unescape(title_match.group(1)).strip() if title_match else ''
                ext_author = html_lib.unescape(perf_match.group(1)).strip() if perf_match else f"Telegram @{channel}"
                if not ext_title and text_match:
                    clean_txt = re.sub(r'<[^>]+>', ' ', text_match.group(1))
                    ext_title = html_lib.unescape(clean_txt).strip()[:90]
                return media_url, (ext_title or f"Audio Telegram {channel} #{post_id}"), ext_author
    except Exception:
        pass
    return None, None, None


def _is_catalog_admin(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def api_ajouter_son(request):
    """
    RESERVE STRICTEMENT A L'ADMINISTRATEUR (is_staff / is_superuser).
    Ajoute un ou plusieurs sons (depuis fichiers audio ou lien direct) sur Cloudinary (resource_type='video').
    """
    if not _is_catalog_admin(request.user):
        return JsonResponse({'status': 'error', 'message': "Accès interdit : réservé à l'administrateur."}, status=403)
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)

    try:
        import cloudinary.uploader
        import re

        titre_saisi = (request.POST.get('titre') or '').strip()
        auteur_saisi = (request.POST.get('auteur_voix') or '').strip() or 'Kourel / Telegram'
        categorie = (request.POST.get('categorie') or 'KHASSIDA').strip().upper()
        valid_cats = {c[0] for c in Son.CATEGORIES}
        if categorie not in valid_cats:
            categorie = 'KHASSIDA'

        lien = (request.POST.get('lien_audio') or '').strip()
        fichiers = request.FILES.getlist('fichiers_audio') or request.FILES.getlist('fichier_audio')

        created_sons = []

        # Cas 1 : Fichiers audio envoyés depuis le téléphone / PC (ex: audios téléchargés depuis Telegram)
        if fichiers:
            for idx, f in enumerate(fichiers):
                raw_name = os.path.splitext(f.name)[0]
                ext = os.path.splitext(f.name)[1].lower() or '.mp3'
                clean_name = re.sub(r'[_\-]+', ' ', raw_name).strip()
                track_title = titre_saisi if (titre_saisi and len(fichiers) == 1) else (
                    f"{titre_saisi} ({idx + 1})" if titre_saisi else (clean_name or "Son Telegram")
                )

                secure_url = ''
                # 1. Essayer Cloudinary (resource_type='video' pour streaming Range HTTP)
                try:
                    upload_res = cloudinary.uploader.upload(
                        f,
                        resource_type='video',
                        folder=f'media/audios/{categorie.lower()}',
                        use_filename=True,
                        unique_filename=True,
                    )
                    secure_url = upload_res.get('secure_url') or ''
                except Exception:
                    secure_url = ''

                # 2. Fallback automatique en stockage local dans l'application si Cloudinary est plein/indisponible
                if not secure_url:
                    local_dir = os.path.join(settings.BASE_DIR, 'static', 'audios_locaux', categorie.lower())
                    os.makedirs(local_dir, exist_ok=True)
                    safe_slug = re.sub(r'[^a-zA-Z0-9_\-]+', '_', clean_name)[:70] or f'audio_{idx}'
                    local_fname = f"{safe_slug}_{int(timezone.now().timestamp())}{ext}"
                    local_path = os.path.join(local_dir, local_fname)
                    f.seek(0)
                    with open(local_path, 'wb+') as dest:
                        for chunk in f.chunks():
                            dest.write(chunk)
                    secure_url = f"/static/audios_locaux/{categorie.lower()}/{local_fname}"

                son = Son.objects.create(
                    titre=track_title[:200],
                    auteur_voix=auteur_saisi[:150],
                    categorie=categorie,
                    lien_audio_externe=secure_url,
                )
                created_sons.append({
                    'id': son.id,
                    'titre': son.titre,
                    'auteur': son.auteur_voix or son.get_categorie_display(),
                    'categorie': son.categorie,
                    'url': son.lien_audio_externe,
                })

        # Cas 2 : Lien Telegram (https://t.me/...) ou lien audio direct (.mp3, .m4a, .ogg...)
        elif lien:
            target_media_url = lien
            auto_title = ''
            auto_author = ''

            if 't.me/' in lien or 'telegram.me/' in lien:
                extracted_url, ext_title, ext_author = _extract_telegram_audio_info(lien)
                if not extracted_url:
                    return JsonResponse({
                        'status': 'error',
                        'message': (
                            "Ce post Telegram ne contient pas de flux audio web public direct (fichier > 20 Mo ou canal privé). "
                            "Téléchargez l'audio dans Telegram puis sélectionnez-le via « Choisir un fichier Audio Telegram » ci-dessus."
                        )
                    }, status=400)
                target_media_url = extracted_url
                auto_title = ext_title or ''
                auto_author = ext_author or ''

            # Envoyer le flux distant sur Cloudinary (video/upload) pour une persistance éternelle
            try:
                upload_res = cloudinary.uploader.upload(
                    target_media_url,
                    resource_type='video',
                    folder='media/audios/telegram',
                )
                final_url = upload_res.get('secure_url') or target_media_url
            except Exception:
                final_url = target_media_url

            final_title = titre_saisi or auto_title or "Audio Telegram"
            final_author = (request.POST.get('auteur_voix') or '').strip() or auto_author or "Kourel / Telegram"

            son = Son.objects.create(
                titre=final_title[:200],
                auteur_voix=final_author[:150],
                categorie=categorie,
                lien_audio_externe=final_url,
            )
            created_sons.append({
                'id': son.id,
                'titre': son.titre,
                'auteur': son.auteur_voix or son.get_categorie_display(),
                'categorie': son.categorie,
                'url': son.lien_audio_externe,
            })
        else:
            return JsonResponse({
                'status': 'error',
                'message': 'Veuillez sélectionner un fichier audio Telegram ou coller un lien audio.'
            }, status=400)

        _invalidate_catalog_cache()
        return JsonResponse({
            'status': 'success',
            'count': len(created_sons),
            'sons': created_sons,
            'message': f"{len(created_sons)} son(s) ajouté(s) avec succès !"
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': f"Erreur lors de l'ajout : {str(e)}"}, status=400)


def api_supprimer_son(request, son_id):
    """RESERVE STRICTEMENT A L'ADMINISTRATEUR : Supprime définitivement un son de l'audiothèque."""
    if not _is_catalog_admin(request.user):
        return JsonResponse({'status': 'error', 'message': "Accès interdit : réservé à l'administrateur."}, status=403)
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)
    try:
        deleted, _ = Son.objects.filter(id=son_id).delete()
        _invalidate_catalog_cache()
        return JsonResponse({'status': 'success', 'deleted': deleted > 0, 'id': son_id})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


def api_modifier_son(request, son_id):
    """RESERVE STRICTEMENT A L'ADMINISTRATEUR : Permet de renommer un son ou modifier son auteur/catégorie."""
    if not _is_catalog_admin(request.user):
        return JsonResponse({'status': 'error', 'message': "Accès interdit : réservé à l'administrateur."}, status=403)
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)
    try:
        data = json.loads(request.body or '{}')
        son = Son.objects.filter(id=son_id).first()
        if not son:
            return JsonResponse({'status': 'error', 'message': 'Son introuvable'}, status=404)

        nouveau_titre = (data.get('titre') or '').strip()
        nouvel_auteur = (data.get('auteur_voix') or '').strip()
        nouvelle_cat = (data.get('categorie') or '').strip().upper()

        if nouveau_titre:
            son.titre = nouveau_titre[:200]
        if nouvel_auteur:
            son.auteur_voix = nouvel_auteur[:150]
        valid_cats = {c[0] for c in Son.CATEGORIES}
        if nouvelle_cat in valid_cats:
            son.categorie = nouvelle_cat
        son.save()
        _invalidate_catalog_cache()

        return JsonResponse({
            'status': 'success',
            'son': {
                'id': son.id,
                'titre': son.titre,
                'auteur': son.auteur_voix or son.get_categorie_display(),
                'categorie': son.categorie,
            }
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


def api_liste_sons_json(request):
    """Retourne la playlist JSON complète pour le lecteur global persistant."""
    sons = Son.objects.all().order_by('-date_ajout')
    playlist = []
    for s in sons:
        url = s.lien_audio_externe or (s.fichier_audio.url if s.fichier_audio else '')
        if not url:
            continue
        playlist.append({
            'id': s.id,
            'titre': s.titre,
            'auteur': s.auteur_voix or s.get_categorie_display(),
            'categorie': s.categorie,
            'url': url,
        })
    return JsonResponse({'status': 'success', 'playlist': playlist})


def proxy_audio(request, son_id):
    """
    Proxy Audio CORS-safe avec support complet HTTP Range (206 Partial Content)
    pour streaming fluide sans micro-pauses et téléchargement hors-ligne fiable.
    """
    from django.http import StreamingHttpResponse, FileResponse
    son = get_object_or_404(Son, id=son_id)
    url = (son.lien_audio_externe or '').strip()
    if not url and son.fichier_audio:
        url = son.fichier_audio.url

    if not url:
        return HttpResponse("Aucun fichier audio associé.", status=404)

    range_header = (request.META.get('HTTP_RANGE') or '').strip()

    # Cas d'un fichier stocké localement dans /static/audios_locaux/
    if url.startswith('/static/'):
        rel_path = url[len('/static/'):].lstrip('/')
        abs_path = os.path.join(settings.BASE_DIR, 'static', rel_path)
        if os.path.isfile(abs_path):
            file_size = os.path.getsize(abs_path)
            m_range = re.match(r'^bytes=(\d+)-(\d*)$', range_header) if range_header else None
            if m_range:
                start = int(m_range.group(1))
                end = int(m_range.group(2)) if m_range.group(2) else (file_size - 1)
                end = min(end, file_size - 1)
                if start >= file_size or start > end:
                    resp = HttpResponse(status=416)
                    resp['Content-Range'] = f'bytes */{file_size}'
                    return resp
                length = (end - start) + 1
                def _file_range_gen(path, offset, remaining):
                    with open(path, 'rb') as fh:
                        fh.seek(offset)
                        while remaining > 0:
                            chunk = fh.read(min(65536, remaining))
                            if not chunk:
                                break
                            remaining -= len(chunk)
                            yield chunk
                resp = StreamingHttpResponse(_file_range_gen(abs_path, start, length), status=206, content_type='audio/mpeg')
                resp['Content-Range'] = f'bytes {start}-{end}/{file_size}'
                resp['Content-Length'] = str(length)
            else:
                resp = FileResponse(open(abs_path, 'rb'), content_type='audio/mpeg')
                resp['Content-Length'] = str(file_size)
            resp['Accept-Ranges'] = 'bytes'
            resp['Access-Control-Allow-Origin'] = '*'
            resp['Cache-Control'] = 'public, max-age=604800'
            return resp
        return HttpResponse("Fichier audio local introuvable.", status=404)

    try:
        req_headers = {'User-Agent': 'Mozilla/5.0 (compatible; SDMMouride/2.0)'}
        if range_header:
            req_headers['Range'] = range_header
        upstream = requests.get(
            url,
            stream=True,
            timeout=(10, 60),
            headers=req_headers,
        )
        if upstream.status_code not in (200, 206):
            upstream.close()
            upstream.raise_for_status()
        content_type = upstream.headers.get('Content-Type') or 'audio/mpeg'

        def _stream_upstream():
            try:
                for chunk in upstream.iter_content(chunk_size=65536):
                    if chunk:
                        yield chunk
            finally:
                try:
                    upstream.close()
                except Exception:
                    pass

        resp = StreamingHttpResponse(
            _stream_upstream(),
            status=upstream.status_code,
            content_type=content_type,
        )
        for h_name in ('Content-Length', 'Content-Range', 'ETag', 'Last-Modified'):
            if upstream.headers.get(h_name):
                resp[h_name] = upstream.headers[h_name]
        resp['Accept-Ranges'] = upstream.headers.get('Accept-Ranges') or 'bytes'
        resp['Access-Control-Allow-Origin'] = '*'
        resp['Cache-Control'] = 'public, max-age=604800'
        return resp
    except Exception as e:
        return HttpResponse(f"Erreur proxy audio : {e}", status=502)

# --- AUTHENTIFICATION & PROFIL ---

def login_view(request):
    """Vue de connexion sécurisée avec session persistante 365 jours (Mobile/Web)."""
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            request.session.set_expiry(60 * 60 * 24 * 365)  # 365 jours
            next_url = request.GET.get('next', 'home')
            if next_url == 'home' or not next_url:
                return redirect('home')
            return redirect(next_url)
    else:
        form = AuthenticationForm()
    return render(request, 'bibliotheque/login.html', {'form': form})

def register_view(request):
    """Gestion de l'inscription utilisateur avec session persistante 365 jours."""
    if request.user.is_authenticated:
        return redirect('home')
        
    if request.method == 'POST':
        form = ModernRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            request.session.set_expiry(60 * 60 * 24 * 365)  # 365 jours
            return redirect('home') 
    else:
        form = ModernRegisterForm()
    return render(request, 'bibliotheque/register.html', {'form': form})


def password_reset_simple(request):
    """
    Réinitialisation simplifiée du mot de passe :
      Étape 1 : l'utilisateur saisit son email (ou nom d'utilisateur).
                Si un serveur SMTP est configuré, un code à 6 chiffres lui est envoyé ;
                sinon, passage fluide direct à la création du nouveau mot de passe.
      Étape 2 : vérification du code (si SMTP actif) + définition du nouveau mot de passe + connexion auto.
    """
    from django.contrib.auth import get_user_model
    from django.core.mail import send_mail
    import random

    User = get_user_model()
    step = request.session.get('pwd_reset_step', 'email')
    reset_uid = request.session.get('pwd_reset_uid')
    reset_email_mask = request.session.get('pwd_reset_email_mask', '')
    need_code = request.session.get('pwd_reset_need_code', False)
    error_msg = None
    info_msg = None

    if request.GET.get('restart') == '1':
        for k in ('pwd_reset_step', 'pwd_reset_uid', 'pwd_reset_code', 'pwd_reset_email_mask', 'pwd_reset_need_code'):
            request.session.pop(k, None)
        return redirect('password_reset_simple')

    if request.method == 'POST':
        action = request.POST.get('action', 'find_account')

        if action == 'find_account':
            ident = (request.POST.get('identifier') or '').strip()
            user = None
            if ident:
                user = User.objects.filter(email__iexact=ident).first() or User.objects.filter(username__iexact=ident).first()
            if not user:
                error_msg = "Aucun compte trouvé avec cet email ou ce nom d'utilisateur."
            else:
                code = f"{random.randint(100000, 999999)}"
                email_sent = False
                smtp_configured = bool(getattr(settings, 'EMAIL_HOST_USER', '') and getattr(settings, 'EMAIL_HOST_PASSWORD', ''))
                if smtp_configured and user.email:
                    try:
                        send_mail(
                            subject="SDM Mouride — Code de réinitialisation de mot de passe",
                            message=f"Assalamou Alaykoum {user.username},\n\nVoici votre code de vérification SDM : {code}\n\nSi vous n'êtes pas à l'origine de cette demande, ignorez cet email.",
                            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', settings.EMAIL_HOST_USER),
                            recipient_list=[user.email],
                            fail_silently=False,
                        )
                        email_sent = True
                    except Exception:
                        email_sent = False

                em = user.email or user.username
                mask = (em[:2] + '***' + em[em.find('@'):]) if '@' in em else (em[:2] + '***')
                request.session['pwd_reset_uid'] = user.id
                request.session['pwd_reset_code'] = code
                request.session['pwd_reset_email_mask'] = mask
                request.session['pwd_reset_need_code'] = email_sent
                request.session['pwd_reset_step'] = 'new_password'
                step = 'new_password'
                reset_uid = user.id
                reset_email_mask = mask
                need_code = email_sent
                info_msg = (
                    f"Un code à 6 chiffres a été envoyé à {mask}. Saisissez-le avec votre nouveau mot de passe."
                    if email_sent else
                    f"Compte trouvé ({mask}) ! Choisissez directement votre nouveau mot de passe ci-dessous."
                )

        elif action == 'set_password' and reset_uid:
            user = User.objects.filter(id=reset_uid).first()
            p1 = (request.POST.get('new_password1') or '').strip()
            p2 = (request.POST.get('new_password2') or '').strip()
            code_in = (request.POST.get('code') or '').strip()
            expected_code = request.session.get('pwd_reset_code', '')

            if not user:
                error_msg = "Session expirée. Veuillez recommencer."
                step = 'email'
            elif need_code and code_in != expected_code:
                error_msg = "Le code de vérification saisi est incorrect."
            elif len(p1) < 6:
                error_msg = "Le nouveau mot de passe doit contenir au moins 6 caractères."
            elif p1 != p2:
                error_msg = "Les deux mots de passe ne correspondent pas."
            else:
                user.set_password(p1)
                user.save()
                for k in ('pwd_reset_step', 'pwd_reset_uid', 'pwd_reset_code', 'pwd_reset_email_mask', 'pwd_reset_need_code'):
                    request.session.pop(k, None)
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                request.session.set_expiry(60 * 60 * 24 * 365)
                messages.success(request, "Votre mot de passe a été modifié avec succès. Bienvenue !")
                return redirect('home')

    return render(request, 'bibliotheque/password_reset_simple.html', {
        'step': step,
        'email_mask': reset_email_mask,
        'need_code': need_code,
        'error_msg': error_msg,
        'info_msg': info_msg,
    })

@csrf_exempt
def api_restore_session(request):
    """
    Restaure automatiquement la session Django à partir du jeton signé
    stocké dans localStorage sur mobile (Android / iOS / WebView / PWA).
    """
    from .debug_middleware import verify_persistent_auth_token, create_persistent_auth_token, PERSISTENT_AUTH_MAX_AGE
    from django.contrib.auth import get_user_model

    if request.user.is_authenticated:
        token = create_persistent_auth_token(request.user.id)
        return JsonResponse({
            'status': 'authenticated',
            'username': request.user.username,
            'token': token,
        })

    token = request.GET.get('token') or request.headers.get('X-SDM-Auth-Token')
    if not token and request.method == 'POST':
        try:
            body = json.loads(request.body or '{}')
            token = body.get('token')
        except Exception:
            token = request.POST.get('token')

    uid = verify_persistent_auth_token(token)
    if uid:
        User = get_user_model()
        user = User.objects.filter(id=uid, is_active=True).first()
        if user:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            request.session.set_expiry(PERSISTENT_AUTH_MAX_AGE)
            new_token = create_persistent_auth_token(user.id)
            res = JsonResponse({
                'status': 'restored',
                'username': user.username,
                'token': new_token,
            })
            res.set_cookie(
                'sdm_remember_token',
                new_token,
                max_age=PERSISTENT_AUTH_MAX_AGE,
                httponly=False,
                samesite='Lax',
            )
            return res

    return JsonResponse({'status': 'anonymous'}, status=200)

@login_required
def profil_view(request):
    """Page de profil utilisateur avec modification des infos, mot de passe et statistiques spirituelles."""
    profile, created = Profile.objects.get_or_create(user=request.user)
    profile_saved_msg = None
    profile_error_msg = None

    if request.method == 'POST' and request.POST.get('action') == 'update_profile':
        new_username = (request.POST.get('username') or '').strip()
        new_first = (request.POST.get('first_name') or '').strip()
        new_last = (request.POST.get('last_name') or '').strip()
        new_email = (request.POST.get('email') or '').strip()
        new_ville = (request.POST.get('ville') or '').strip()
        new_pwd = (request.POST.get('new_password') or '').strip()

        u = request.user
        if new_username and new_username != u.username:
            if User.objects.filter(username__iexact=new_username).exclude(id=u.id).exists():
                profile_error_msg = "Ce nom d'utilisateur est déjà pris par un autre compte."
            else:
                u.username = new_username
        if not profile_error_msg:
            u.first_name = new_first[:80]
            u.last_name = new_last[:80]
            if new_email:
                u.email = new_email[:150]
            if new_pwd:
                if len(new_pwd) < 6:
                    profile_error_msg = "Le nouveau mot de passe doit contenir au moins 6 caractères."
                else:
                    u.set_password(new_pwd)
            if not profile_error_msg:
                u.save()
                if new_pwd:
                    login(request, u, backend='django.contrib.auth.backends.ModelBackend')
                if hasattr(profile, 'ville') and new_ville:
                    profile.ville = new_ville[:100]
                    profile.save(update_fields=['ville'])
                profile_saved_msg = "Vos informations de profil ont été mises à jour ✓"

    # Stats Zikr
    zikr_stats = HistoriqueZikr.objects.filter(user=request.user).aggregate(
        total=Sum('nombre_total'),
        nb_seances=Count('id')
    )
    total_zikr = zikr_stats['total'] or 0
    nb_seances_zikr = zikr_stats['nb_seances'] or 0

    # Wird complétés
    wird_completes = HistoriqueWird.objects.filter(user=request.user, complete=True).count()
    wird_en_cours = ProgressionWird.objects.filter(user=request.user).order_by('-derniere_modif').first()

    # Écoutes
    total_ecoutes = Historique.objects.filter(user=request.user).count()

    # Favoris
    nb_favoris = Favori.objects.filter(user=request.user).count()
    favoris_recents = Favori.objects.filter(user=request.user).order_by('-date_ajout')[:4]

    # Lectures terminées
    lectures_terminees = ProgressionGenerale.objects.filter(user=request.user, termine=True).count()

    # Historique récent (5 derniers)
    historique_recent = Historique.objects.filter(user=request.user).order_by('-date_lecture')[:5]

    # Streak (jours consécutifs d'activité)
    today = timezone.now().date()
    streak_jours = 0
    check_date = today
    while True:
        has_activity = (
            HistoriqueZikr.objects.filter(user=request.user, date_seance__date=check_date).exists() or
            Historique.objects.filter(user=request.user, date_lecture__date=check_date).exists()
        )
        if has_activity:
            streak_jours += 1
            check_date -= datetime.timedelta(days=1)
        else:
            break
        if streak_jours > 365:  # Safety limit
            break

    # Niveau spirituel
    points = (total_zikr // 100) + total_ecoutes + lectures_terminees
    niveau_spirituel = 1 + (points // 50)
    points_vers_prochain = points % 50
    # Progression Tazawwud
    from .models import TazawwudProgression, TazawwudLecon, TazawwudAchat
    from .tazawwud_views import get_rappels_tazawwud, _get_active_erreurs
    taz_prog, _ = TazawwudProgression.objects.get_or_create(user=request.user)
    taz_prog.verifier_semaine_reset()
    total_lecons_taz = TazawwudLecon.objects.filter(est_revision_finale=False).count()
    lecons_terminees_taz = taz_prog.lecons_terminees.filter(est_revision_finale=False).count()
    taz_pourcentage = int((lecons_terminees_taz / total_lecons_taz * 100) if total_lecons_taz > 0 else 0)
    taz_a_forfait_complet = TazawwudAchat.a_acces_revision(request.user)
    taz_modules_payes_count = TazawwudAchat.objects.filter(user=request.user, type_achat='MODULE', statut='APPROVED').count()
    taz_active_errs, _ = _get_active_erreurs(request.user)
    taz_nb_erreurs = len(taz_active_errs)

    context = {
        'profile': profile,
        'total_zikr': total_zikr,
        'nb_seances_zikr': nb_seances_zikr,
        'wird_completes': wird_completes,
        'wird_en_cours': wird_en_cours,
        'total_ecoutes': total_ecoutes,
        'nb_favoris': nb_favoris,
        'favoris_recents': favoris_recents,
        'lectures_terminees': lectures_terminees,
        'historique_recent': historique_recent,
        'streak_jours': streak_jours,
        'niveau_spirituel': niveau_spirituel,
        'points_vers_prochain': points_vers_prochain,
        # Tazawwud
        'taz_prog': taz_prog,
        'taz_pourcentage': taz_pourcentage,
        'taz_lecons_terminees': lecons_terminees_taz,
        'total_lecons_taz': total_lecons_taz,
        'taz_a_forfait_complet': taz_a_forfait_complet,
        'taz_modules_payes_count': taz_modules_payes_count,
        'taz_nb_erreurs': taz_nb_erreurs,
        'taz_rappel_du_jour': (get_rappels_tazawwud()[timezone.now().day % len(get_rappels_tazawwud())] if get_rappels_tazawwud() else None),
        'taz_rappels_json': json.dumps(get_rappels_tazawwud()),
        'profile_saved_msg': profile_saved_msg,
        'profile_error_msg': profile_error_msg,
    }
    return render(request, 'bibliotheque/profile.html', context)

# --- ABONNEMENT ---

def _activate_user_premium(user, achat=None):
    prof, _ = Profile.objects.get_or_create(user=user)
    prof.est_premium = True
    prof.type_soutien = 'ABO'
    prof.date_expiration = timezone.now().date() + datetime.timedelta(days=30)
    prof.save()
    return prof


def _get_abonnement_context(request, extra=None):
    from .fedapay_service import build_wave_direct_url
    profile, _ = Profile.objects.get_or_create(user=request.user)
    pending_obj = AbonnementAchat.objects.filter(user=request.user, statut='PENDING').order_by('-date_creation').first()
    abo_pending = None
    naboo_pending_ref = None
    if pending_obj:
        meta = pending_obj.metadata_json or {}
        if meta.get('declared_at'):
            abo_pending = {
                'id': pending_obj.id,
                'wave_phone': meta.get('wave_phone', ''),
            }
        elif pending_obj.fedapay_transaction_id:
            naboo_pending_ref = pending_obj.reference
    ctx = {
        'is_premium': bool(profile.est_premium),
        'wave_direct_url': build_wave_direct_url(AbonnementAchat.ABONNEMENT_PRICE),
        'abo_pending': abo_pending,
        'naboo_pending_ref': naboo_pending_ref,
    }
    if extra:
        ctx.update(extra)
    return ctx


@login_required
def page_abonnement(request):
    return render(request, 'bibliotheque/abonnement.html', _get_abonnement_context(request))


@login_required
@require_POST
def abonnement_initier_paiement(request):
    """Initie le paiement Abonnement Premium via Wave Business API (si configurée) ou redirection Wave directe."""
    from .fedapay_service import build_wave_direct_url, creer_session_dexpay

    profile, _ = Profile.objects.get_or_create(user=request.user)
    if profile.est_premium:
        return redirect('abonnement')

    ref = f"ABO-{timezone.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    achat = AbonnementAchat.objects.create(
        user=request.user,
        montant=AbonnementAchat.ABONNEMENT_PRICE,
        reference=ref,
        statut='PENDING',
    )
    callback_url = request.build_absolute_uri(reverse('abonnement_paiement_callback'))
    webhook_url = request.build_absolute_uri(reverse('abonnement_paiement_webhook'))
    res = creer_session_dexpay(
        achat,
        "SDM Mouride — Abonnement Premium 1 mois",
        {'phone': ''},
        callback_url,
        webhook_url=webhook_url,
        default_callback_path='/abonnement/paiement/callback/',
        default_webhook_path='/abonnement/paiement/webhook/',
    )
    checkout_url = str(res.get('checkout_url') or '').strip()
    if res.get('success') and (checkout_url.startswith('http://') or checkout_url.startswith('https://')):
        return redirect(checkout_url)

    return redirect(build_wave_direct_url(AbonnementAchat.ABONNEMENT_PRICE))


@login_required
def abonnement_paiement_callback(request):
    """Vérifie strictement auprès du serveur Wave/passerelle avant d'activer Premium."""
    from .fedapay_service import valider_achat_confirme, verifier_transaction_fedapay

    ref = request.GET.get('reference') or request.GET.get('ref')
    tx_id = request.GET.get('id') or request.GET.get('order_id')
    achat = None
    if ref:
        achat = AbonnementAchat.objects.filter(reference=str(ref), user=request.user).first()
    if not achat and tx_id:
        achat = AbonnementAchat.objects.filter(fedapay_transaction_id=str(tx_id), user=request.user).first()
    if not achat:
        return redirect('abonnement')

    if achat.statut == 'APPROVED':
        _activate_user_premium(request.user, achat)
        return redirect('abonnement')

    tx_check = verifier_transaction_fedapay(achat.fedapay_transaction_id or achat.reference)
    if tx_check.get('success') and tx_check.get('status') == 'approved':
        tx_data = tx_check.get('data') or {}
        reported_amount = tx_data.get('amount') or tx_data.get('amount_paid')
        if reported_amount is not None:
            try:
                if int(float(reported_amount)) < int(achat.montant):
                    achat.statut = 'DECLINED'
                    achat.save(update_fields=['statut'])
                    return render(
                        request,
                        'bibliotheque/abonnement.html',
                        _get_abonnement_context(request, {'abo_msg': "Le montant reçu est inférieur au tarif requis."}),
                    )
            except (TypeError, ValueError):
                pass
        valider_achat_confirme(achat, tx_data)
        _activate_user_premium(request.user, achat)
        return redirect('abonnement')

    return render(
        request,
        'bibliotheque/abonnement.html',
        _get_abonnement_context(request, {'abo_msg': "Paiement en cours de vérification sur NabooPay (Wave / Orange Money). Actualisez dans quelques secondes."}),
    )


@csrf_exempt
def abonnement_paiement_webhook(request):
    """Webhook sécurisé (HMAC ou vérification serveur) pour Abonnement Premium."""
    from .fedapay_service import traiter_webhook_paiement

    code, body = traiter_webhook_paiement(request, AbonnementAchat, validate_amount=True)
    if code == 200:
        try:
            payload = json.loads((request.body or b'{}').decode('utf-8'))
            ent = payload.get('data') or payload.get('entity') or payload
            ref = ent.get('client_reference') or ent.get('reference') or payload.get('reference')
            tx_id = ent.get('order_id') or payload.get('order_id') or ent.get('id') or payload.get('id')
            achat = (
                AbonnementAchat.objects.filter(reference=str(ref)).first()
                if ref else None
            ) or (
                AbonnementAchat.objects.filter(fedapay_transaction_id=str(tx_id)).first()
                if tx_id else None
            )
            if achat and achat.statut == 'APPROVED':
                _activate_user_premium(achat.user, achat)
        except Exception:
            pass
    return HttpResponse(body, status=code)


@login_required
def paiement_reussi(request):
    """Enregistre une déclaration de transfert Wave sans jamais auto-activer Premium sans preuve."""
    if request.method != 'POST':
        return redirect('abonnement')

    from .fedapay_service import enregistrer_declaration_wave

    profile, _ = Profile.objects.get_or_create(user=request.user)
    if profile.est_premium:
        return redirect('abonnement')

    wave_phone = (request.POST.get('telephone') or '').strip()
    wave_info = (request.POST.get('wave_info') or '').strip()
    digits = ''.join(ch for ch in wave_phone if ch.isdigit())
    if len(digits) < 8:
        return render(
            request,
            'bibliotheque/abonnement.html',
            _get_abonnement_context(request, {'abo_msg': "Veuillez saisir votre numéro Wave complet (ex : 77 123 45 67)."}),
        )

    achat = AbonnementAchat.objects.filter(user=request.user, statut='PENDING').order_by('-date_creation').first()
    if not achat:
        ref = f"ABO-{timezone.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
        achat = AbonnementAchat.objects.create(
            user=request.user,
            montant=AbonnementAchat.ABONNEMENT_PRICE,
            reference=ref,
            statut='PENDING',
        )
    enregistrer_declaration_wave(
        achat,
        wave_phone=wave_phone,
        wave_info=wave_info,
        product_label="Abonnement SDM Premium (1 000 FCFA)",
    )
    return render(request, 'bibliotheque/abonnement.html', _get_abonnement_context(request))

# --- HISTORIQUE & DÉTAILS ---

def details_contenu(request, id):
    """Affiche les détails et enregistre la consultation dans l'historique."""
    contenu = get_object_or_404(Khassida, id=id)
    if request.user.is_authenticated:
        obj_type = ContentType.objects.get_for_model(contenu)
        Historique.objects.update_or_create(
            user=request.user,
            content_type=obj_type,
            object_id=contenu.id
        )
    return render(request, 'bibliotheque/details.html', {'contenu': contenu})

@csrf_exempt
def enregistrer_ecoute_son(request, id):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'ignored', 'message': 'Non connecté'}, status=200)
    if request.method == 'POST':
        try:
            son = get_object_or_404(Son, id=id)
            obj_type = ContentType.objects.get_for_model(Son)
            Historique.objects.update_or_create(
                user=request.user,
                content_type=obj_type,
                object_id=son.id
            )
            return JsonResponse({'status': 'success'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error'}, status=405)

def voir_historique(request):
    """Historique complet et organisé du Zikr avec total des grains et répartition."""
    historique = []
    total_grains = 0
    total_seances = 0
    par_zikr = []
    if request.user.is_authenticated:
        historique = HistoriqueZikr.objects.filter(user=request.user).select_related('zikr').order_by('-date_seance')
        total_grains = historique.aggregate(Sum('nombre_total'))['nombre_total__sum'] or 0
        total_seances = historique.count()
        par_zikr = list(
            HistoriqueZikr.objects.filter(user=request.user)
            .values('zikr__titre')
            .annotate(total=Sum('nombre_total'), seances=Count('id'))
            .order_by('-total')
        )
    return render(request, 'bibliotheque/historique.html', {
        'historique': historique,
        'total_grains': total_grains,
        'total_seances': total_seances,
        'par_zikr': par_zikr,
    })

def voir_historique_zikr(request):
    return voir_historique(request)

@login_required
def voir_historique_general(request):
    consultations = HistoriqueConsultation.objects.filter(user=request.user).order_by('-date_vue')
    return render(request, 'bibliotheque/historique_general.html', {'consultations': consultations})

def toggle_favori(request, model_name, object_id):
    from django.apps import apps
    is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'
    if not request.user.is_authenticated:
        if is_ajax:
            return JsonResponse({'status': 'login_required', 'login_url': '/login/'}, status=401)
        return redirect(f"/login/?next={request.META.get('HTTP_REFERER', '/')}")
    try:
        model_class = apps.get_model('bibliotheque', model_name)
    except LookupError:
        return JsonResponse({'status': 'error'}, status=400)

    content_type = ContentType.objects.get_for_model(model_class)
    obj = get_object_or_404(model_class, id=object_id)

    favori, created = Favori.objects.get_or_create(
        user=request.user,
        content_type=content_type,
        object_id=object_id
    )

    if not created:
        favori.delete()
        status = 'removed'
    else:
        status = 'added'

    if is_ajax:
        return JsonResponse({'status': status})

    return redirect(request.META.get('HTTP_REFERER', 'home'))

def lire_wird(request, slug):
    wird = get_object_or_404(Wird, slug=slug)

    # Vérifier l'accès Premium
    premium_block = _check_premium_access(request, wird)
    if premium_block:
        return premium_block

    etapes = wird.etapes.all().order_by('numero')
    
    progression = None
    if request.user.is_authenticated:
        progression, created = ProgressionWird.objects.get_or_create(
            user=request.user, 
            wird=wird
        )
    
    return render(request, 'bibliotheque/lire_wird.html', {
        'wird': wird,
        'etapes': etapes,
        'progression': progression,
    })

def save_wird_progress(request):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'ignored', 'message': 'Non connecté'}, status=200)
    if request.method == 'POST':
        data = json.loads(request.body)
        wird_id = data.get('wird_id')
        etape = data.get('etape')
        reps = data.get('reps')
        
        prog, _ = ProgressionWird.objects.get_or_create(
            user=request.user, 
            wird_id=wird_id
        )
        prog.etape_courante = etape
        prog.repetitions_faites = reps
        prog.save()
        
        return JsonResponse({'status': 'success'})

@login_required
def view_favoris(request):
    favoris = Favori.objects.filter(user=request.user)
    
    # Organize favorites by type
    favoris_by_type = {
        'Khassida': [],
        'Zikr': [],
        'Wird': [],
        'Coran': [],
        'Son': []
    }
    
    for favori in favoris:
        if favori.content_object is None:
            continue
        if favori.content_type.model == 'khassida':
            favoris_by_type['Khassida'].append(favori.content_object)
        elif favori.content_type.model == 'zikr':
            favoris_by_type['Zikr'].append(favori.content_object)
        elif favori.content_type.model == 'wird':
            favoris_by_type['Wird'].append(favori.content_object)
        elif favori.content_type.model == 'coran':
            favoris_by_type['Coran'].append(favori.content_object)
        elif favori.content_type.model == 'son':
            favoris_by_type['Son'].append(favori.content_object)
            
    context = {
        'favoris_by_type': favoris_by_type
    }
    
    return render(request, 'bibliotheque/favoris.html', context)


def view_telechargements(request):
    """
    Affiche les téléchargements hors-ligne disponibles dans l'application
    (Coffre-fort IndexedDB local + Synchronisation compte utilisateur).
    """
    telechargements_by_type = {
        'Khassida': [],
        'Coran': [],
        'Son': []
    }

    if request.user.is_authenticated:
        telechargements = Telechargement.objects.filter(user=request.user)
        for tc in telechargements:
            if tc.content_object is None:
                continue
            model_name = tc.content_type.model
            if model_name == 'khassida':
                telechargements_by_type['Khassida'].append(tc.content_object)
            elif model_name == 'coran':
                telechargements_by_type['Coran'].append(tc.content_object)
            elif model_name == 'son':
                telechargements_by_type['Son'].append(tc.content_object)

    audio_folders, _, _ = _build_audio_folders_and_profiles(Son.objects.all())
    context = {
        'telechargements_by_type': telechargements_by_type,
        'audio_folders': audio_folders,
    }

    return render(request, 'bibliotheque/telechargements.html', context)


def ajouter_telechargement(request, model_name, object_id):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'local_only'})
    from django.apps import apps
    resolved_model = 'dollirecueil' if str(model_name).lower() == 'dolli' else model_name
    try:
        model_class = apps.get_model('bibliotheque', resolved_model)
    except LookupError:
        return JsonResponse({'status': 'error', 'message': 'Modèle introuvable'})
        
    content_type = ContentType.objects.get_for_model(model_class)
    obj = get_object_or_404(model_class, id=object_id)
    
    telechargement, created = Telechargement.objects.get_or_create(
        user=request.user,
        content_type=content_type,
        object_id=object_id
    )
    
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.META.get('HTTP_ACCEPT') == 'application/json':
        return JsonResponse({'status': 'success', 'created': created})
        
    return redirect(request.META.get('HTTP_REFERER', 'home'))



# --- MOTEUR DE RECHERCHE & FILTRAGE RENFORCÉ (MULTI-SCRIPT, PHONÉTIQUE MOURIDE & PERTINENCE) ---

_RE_AR_TASHKEEL = re.compile(r'[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]')
_RE_SEPS = re.compile(r"[-_'\"`’·./\\()\[\]{}«»:,;!?|]+")
_RE_DUP_ALPHA = re.compile(r'([a-z])\1+')


def _sdm_search_norm_basic(s):
    if not s:
        return ''
    txt = str(s).lower()
    txt = ''.join(c for c in unicodedata.normalize('NFD', txt) if unicodedata.category(c) != 'Mn')
    txt = _RE_AR_TASHKEEL.sub('', txt)
    txt = txt.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ٱ', 'ا')
    txt = txt.replace('ة', 'ه').replace('ى', 'ي').replace('ؤ', 'و').replace('ئ', 'ي')
    txt = _RE_SEPS.sub(' ', txt)
    return re.sub(r'\s+', ' ', txt).strip()


def _sdm_search_norm_phonetic(basic):
    if not basic:
        return ''
    p = (
        basic.replace('kh', 'x')
        .replace('gh', 'g')
        .replace('ph', 'f')
        .replace('ou', 'u')
        .replace('oo', 'u')
        .replace('ee', 'i')
        .replace('ie', 'i')
        .replace('y', 'i')
        .replace('tch', 'j')
        .replace('dj', 'j')
        .replace('dy', 'j')
        .replace('ch', 's')
        .replace('sh', 's')
        .replace('th', 't')
        .replace('dh', 'd')
        .replace('q', 'k')
    )
    p = re.sub(r'c(?=[iey])', 's', p)
    return _RE_DUP_ALPHA.sub(r'\1', p)


def _sdm_search_norm_loose(phon):
    return phon.replace('z', 's').replace('v', 'w').replace('c', 'k') if phon else ''


def _sdm_damerau_within(a, b, max_dist=1):
    """Distance de Damerau-Levenshtein bornée (tolère fautes de frappe + inversions adjacentes)."""
    la, lb = len(a), len(b)
    if abs(la - lb) > max_dist:
        return False
    if a == b:
        return True
    if max_dist == 0:
        return False
    # Parcours DP léger pour petits mots
    d = [[i + j if i * j == 0 else 0 for j in range(lb + 1)] for i in range(la + 1)]
    for i in range(1, la + 1):
        row_min = max_dist + 1
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            val = min(
                d[i - 1][j] + 1,
                d[i][j - 1] + 1,
                d[i - 1][j - 1] + cost,
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                val = min(val, d[i - 2][j - 2] + 1)
            d[i][j] = val
            if val < row_min:
                row_min = val
        if row_min > max_dist and i + abs(la - lb) > la:
            pass
    return d[la][lb] <= max_dist


def _sdm_subseq_ratio(needle, haystack):
    """Sous-séquence ordonnée tolérante aux omissions (ex: 'mkhdmt' -> 'moukhadimatoul')."""
    if not needle or not haystack or len(needle) < 4:
        return 0.0
    ni = 0
    nl = len(needle)
    for ch in haystack:
        if ch == needle[ni]:
            ni += 1
            if ni == nl:
                return 1.0
    return ni / nl


def _sdm_token_fuzzy_match(tok, joined_l, words_l):
    if not tok:
        return True
    if tok in joined_l:
        return True
    max_d = 2 if len(tok) >= 6 else (1 if len(tok) >= 3 else 0)
    if max_d > 0:
        for w in words_l:
            if w.startswith(tok[:3]) and len(w) >= len(tok) and abs(len(w) - len(tok)) <= max_d + 2:
                if _sdm_damerau_within(tok, w[:len(tok)], 1):
                    return True
            if abs(len(w) - len(tok)) <= max_d and _sdm_damerau_within(tok, w, max_d):
                return True
    if len(tok) >= 5 and _sdm_subseq_ratio(tok, joined_l) >= 0.85:
        return True
    return False


def _sdm_search_score(query_raw, title_raw, extra_raw=''):
    qb = _sdm_search_norm_basic(query_raw)
    if not qb:
        return 1
    tb = _sdm_search_norm_basic(title_raw)
    eb = _sdm_search_norm_basic(extra_raw)
    all_b = f'{tb} {eb}'.strip() if eb else tb
    if not all_b:
        return 0

    if tb == qb:
        return 200
    if tb.startswith(qb):
        return 140
    if qb in tb:
        return 110
    if qb in all_b:
        return 90

    qp = _sdm_search_norm_phonetic(qb)
    tp = _sdm_search_norm_phonetic(tb)
    all_p = _sdm_search_norm_phonetic(all_b)
    if tp.startswith(qp):
        return 85
    if qp in all_p:
        return 75

    toks_b = [t for t in qb.split(' ') if t]
    if len(toks_b) > 1 and all(t in all_b for t in toks_b):
        return 65

    toks_p = [t for t in qp.split(' ') if t]
    if toks_p and all(t in all_p for t in toks_p):
        return 50

    ql = _sdm_search_norm_loose(qp)
    all_l = _sdm_search_norm_loose(all_p)
    joined_l = all_l.replace(' ', '')
    words_l = [w for w in all_l.split(' ') if len(w) >= 2]
    toks_l = [t for t in ql.split(' ') if t]
    if toks_l and all(_sdm_token_fuzzy_match(t, joined_l, words_l) for t in toks_l):
        return 35
    if len(ql.replace(' ', '')) >= 5 and _sdm_damerau_within(ql.replace(' ', ''), _sdm_search_norm_loose(tp).replace(' ', ''), 2):
        return 28
    return 0


def _sdm_search_rank_items(query_raw, items, key_fn):
    qb = _sdm_search_norm_basic(query_raw)
    if not qb:
        return list(items)
    scored = []
    for idx, item in enumerate(items):
        pair = key_fn(item)
        t_val = pair[0] if len(pair) > 0 else ''
        e_val = pair[1] if len(pair) > 1 else ''
        sc = _sdm_search_score(query_raw, t_val, e_val)
        if sc > 0:
            scored.append((-sc, idx, item))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in scored]


# --- RECHERCHE GLOBALE ---

def recherche_globale(request):
    """Recherche multi-critères, insensible aux accents/tachkîl et phonétiquement tolérante dans tout le catalogue."""
    query = request.GET.get('q', '').strip()
    active_type = (request.GET.get('type') or 'all').strip().lower()
    resultats = {}
    total = 0

    if query:
        kh_all = list(Khassida.objects.only('id', 'titre', 'auteur', 'fichier_pdf'))
        khassidas = _sdm_search_rank_items(query, kh_all, lambda k: (k.titre, k.auteur))[:80]

        sons_all = list(Son.objects.only('id', 'titre', 'auteur_voix', 'categorie'))
        sons = _sdm_search_rank_items(query, sons_all, lambda s: (s.titre, f"{s.auteur_voix or ''} {s.categorie or ''}"))[:80]

        corans_all = list(Coran.objects.only('id', 'titre', 'numero'))
        corans = _sdm_search_rank_items(query, corans_all, lambda c: (c.titre, f"Jukki {c.numero}" if c.numero else "Coran"))

        zikrs_all = list(Zikr.objects.all())
        zikrs = _sdm_search_rank_items(query, zikrs_all, lambda z: (z.titre, f"{z.transcription or ''} {z.texte_arabe or ''}"))

        wirds_all = list(Wird.objects.all())
        wirds = _sdm_search_rank_items(query, wirds_all, lambda w: (w.titre, getattr(w, 'description', '') or ''))

        xam_items = []
        try:
            from .masaalik_data import get_all_chapitres
            for ch in get_all_chapitres():
                xam_items.append({
                    'id': ch['numero'],
                    'titre': f"Masaalik · Ch.{ch['numero']} : {ch['titre']}",
                    'auteur': ch.get('porte_titre') or 'Masaalik-ul Jinaan',
                    'url': f"/masaalik/chapitre/{ch['numero']}/",
                    'extra': f"{ch.get('resume_simple', '')} {ch.get('titre_arabe', '')}",
                })
        except Exception:
            pass
        try:
            from .models import TazawwudLecon
            for le in TazawwudLecon.objects.filter(est_revision_finale=False).only('id', 'ordre', 'titre', 'grande_etape'):
                xam_items.append({
                    'id': le.id,
                    'titre': f"Tazawwud · Leçon {le.ordre} : {le.titre}",
                    'auteur': le.grande_etape or 'Tazawwudu-ç-Çighâr',
                    'url': f"/tazawwud/lecon/{le.id}/",
                    'extra': le.grande_etape or '',
                })
        except Exception:
            pass
        try:
            from .nahju_data import get_all_chapitres as get_nahju_chapitres
            for ch in get_nahju_chapitres():
                xam_items.append({
                    'id': ch['num'],
                    'titre': f"Nahju Qadâ'il Hâj · Ch.{ch['num']} : {ch['titre']}",
                    'auteur': ch.get('porte_titre') or "Nahju Qadâ'il Hâj",
                    'url': f"/nahju/chapitre/{ch['slug']}/",
                    'extra': f"{ch.get('resume', '')} {ch.get('versets', '')}",
                })
        except Exception:
            pass
        xam_matches = _sdm_search_rank_items(query, xam_items, lambda x: (x['titre'], f"{x['auteur']} {x['extra']}"))[:40]

        resultats = {
            'Khassida': {'key': 'khassida', 'items': khassidas, 'count': len(khassidas), 'icon': 'fa-book-open', 'url_name': 'lire_pdf', 'categorie': 'khassida'},
            'Son': {'key': 'son', 'items': sons, 'count': len(sons), 'icon': 'fa-music', 'url_name': 'liste_sons', 'categorie': 'son'},
            'Xam Xam': {'key': 'xamxam', 'items': xam_matches, 'count': len(xam_matches), 'icon': 'fa-graduation-cap', 'url_name': 'direct', 'categorie': 'xamxam'},
            'Coran': {'key': 'coran', 'items': corans, 'count': len(corans), 'icon': 'fa-book-quran', 'url_name': 'lire_pdf', 'categorie': 'coran'},
            'Zikr': {'key': 'zikr', 'items': zikrs, 'count': len(zikrs), 'icon': 'fa-hands-praying', 'url_name': 'zikr_compteur', 'categorie': 'zikr'},
            'Wird': {'key': 'wird', 'items': wirds, 'count': len(wirds), 'icon': 'fa-scroll', 'url_name': 'liste', 'categorie': 'wird'},
        }
        total = sum(r['count'] for r in resultats.values())

    return render(request, 'bibliotheque/recherche.html', {
        'query': query,
        'active_type': active_type,
        'resultats': resultats,
        'total': total,
    })


# --- KHASSIDA EN PDF INTEGRATION ---

def khassida_external(request):
    """Vue pour afficher les Khassidas depuis khassidaenpdf.net en iframe intégré."""
    return render(request, 'bibliotheque/khassida_external.html')


# --- TABLEAU DE BORD SPIRITUEL ---

@login_required
def dashboard(request):
    """Tableau de bord personnel avec statistiques spirituelles."""
    from datetime import timedelta, date
    from django.db.models import Sum, Count
    from django.db.models.functions import TruncDate

    user = request.user

    # ── Totaux globaux ──
    total_grains = HistoriqueZikr.objects.filter(user=user).aggregate(
        total=Sum('nombre_total'))['total'] or 0

    total_seances = HistoriqueZikr.objects.filter(user=user).count()

    total_lectures = ProgressionLecture.objects.filter(user=user).count()

    # ── Progression hebdomadaire (7 derniers jours) ──
    today = date.today()
    week_start = today - timedelta(days=6)
    week_data_qs = (
        HistoriqueZikr.objects
        .filter(user=user, date_seance__date__gte=week_start)
        .annotate(jour=TruncDate('date_seance'))
        .values('jour')
        .annotate(total=Sum('nombre_total'))
        .order_by('jour')
    )
    # Construire un dict jour → total pour les 7 derniers jours
    week_map = {entry['jour']: entry['total'] for entry in week_data_qs}
    week_labels = []
    week_values = []
    jours_fr = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
    for i in range(7):
        d = week_start + timedelta(days=i)
        week_labels.append(jours_fr[d.weekday()])
        week_values.append(week_map.get(d, 0))

    # ── Streak (jours consécutifs) ──
    streak = 0
    check_day = today
    while True:
        has_seance = HistoriqueZikr.objects.filter(
            user=user, date_seance__date=check_day).exists()
        if has_seance:
            streak += 1
            check_day -= timedelta(days=1)
        else:
            break

    # ── Top 3 Zikrs les plus récités ──
    top_zikrs = (
        HistoriqueZikr.objects
        .filter(user=user)
        .values('zikr__titre')
        .annotate(total=Sum('nombre_total'))
        .order_by('-total')[:3]
    )

    # ── Zikr d'aujourd'hui ──
    grains_today = HistoriqueZikr.objects.filter(
        user=user, date_seance__date=today
    ).aggregate(total=Sum('nombre_total'))['total'] or 0

    context = {
        'total_grains': total_grains,
        'total_seances': total_seances,
        'total_lectures': total_lectures,
        'streak': streak,
        'grains_today': grains_today,
        'week_labels': week_labels,
        'week_values': week_values,
        'week_max': max(week_values) if week_values else 1,
        'top_zikrs': top_zikrs,
    }
    return render(request, 'bibliotheque/dashboard.html', context)


# ── ZIKR COMMUNAUTAIRE ──

from django.db.models import Q

def zikr_communaute_list(request):
    # Toutes les sessions publiques actives (y compris avec formule de Zikr personnalisée)
    sessions = SessionZikrCommunautaire.objects.filter(
        est_actif=True,
        est_prive=False
    ).order_by('-date_debut')

    mes_sessions = []
    if request.user.is_authenticated:
        mes_sessions = SessionZikrCommunautaire.objects.filter(
            Q(createur=request.user) | Q(participations__utilisateur=request.user)
        ).distinct().order_by('-est_actif', '-date_debut')

    return render(request, 'bibliotheque/zikr_communaute_list.html', {
        'sessions': sessions,
        'mes_sessions': mes_sessions
    })

@login_required
def zikr_communaute_create(request):
    _ensure_default_zikrs()
    if request.method == 'POST':
        titre = (request.POST.get('titre') or '').strip()
        zikr_id = request.POST.get('zikr_id')
        zikr_personnalise = (request.POST.get('zikr_personnalise') or '').strip()
        try:
            objectif = max(1, int(request.POST.get('objectif_global', 1000)))
        except (ValueError, TypeError):
            objectif = 1000
        est_prive = request.POST.get('est_prive') == 'on'

        if titre and (zikr_id or zikr_personnalise):
            zikr = None
            if zikr_personnalise:
                # Créer ou récupérer aussi le Zikr dans la bibliothèque pour qu'il soit réutilisable
                zikr, _ = Zikr.objects.get_or_create(
                    titre=zikr_personnalise[:190],
                    defaults={'objectif_par_defaut': objectif}
                )
            elif zikr_id:
                zikr = get_object_or_404(Zikr, id=zikr_id)

            SessionZikrCommunautaire.objects.create(
                titre=titre,
                zikr=zikr,
                zikr_personnalise=zikr_personnalise,
                objectif_global=objectif,
                createur=request.user,
                est_prive=est_prive
            )
            return redirect('zikr_communaute_list')

    zikrs = Zikr.objects.all().order_by('id')
    return render(request, 'bibliotheque/zikr_communaute_create.html', {'zikrs': zikrs})

def zikr_communaute_detail(request, id):
    session = get_object_or_404(SessionZikrCommunautaire, id=id)
    
    if session.est_prive:
        code = request.GET.get('code')
        if code != session.code_partage and session.createur != request.user:
            has_participated = request.user.is_authenticated and session.participations.filter(utilisateur=request.user).exists()
            if not has_participated:
                return redirect('zikr_communaute_list')

    # Récupérer les top 50 participants
    classement = session.participations.all()[:50]
    
    ma_participation = None
    if request.user.is_authenticated:
        ma_participation, _ = ParticipationZikrCommunautaire.objects.get_or_create(
            session=session, 
            utilisateur=request.user
        )
        
    return render(request, 'bibliotheque/zikr_communaute_detail.html', {
        'session': session,
        'classement': classement,
        'ma_participation': ma_participation
    })

@login_required
def zikr_communaute_delete(request, id):
    session = get_object_or_404(SessionZikrCommunautaire, id=id)
    # Seul le créateur peut supprimer
    if session.createur == request.user:
        session.delete()
    return redirect('zikr_communaute_list')

@require_POST
def api_zikr_communaute_add(request):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Non connecté'}, status=403)
        
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        count_to_add = int(data.get('count', 1))
        
        session = SessionZikrCommunautaire.objects.get(id=session_id)
        if not session.est_actif:
            return JsonResponse({'status': 'error', 'message': 'Session terminée'})
            
        remaining = session.objectif_global - session.compteur_actuel
        if remaining <= 0:
            return JsonResponse({'status': 'error', 'message': 'Session terminée'})
            
        actual_count_to_add = min(count_to_add, remaining)
        
        # Mise à jour globale
        session.compteur_actuel += actual_count_to_add
        
        # Vérification si l'objectif est atteint
        if session.compteur_actuel >= session.objectif_global:
            session.est_actif = False
            
        session.save(update_fields=['compteur_actuel', 'est_actif'])
        
        # Mise à jour personnelle
        participation, _ = ParticipationZikrCommunautaire.objects.get_or_create(
            session=session,
            utilisateur=request.user
        )
        participation.contribution += actual_count_to_add
        participation.save(update_fields=['contribution', 'date_derniere_contribution'])
        
        return JsonResponse({
            'status': 'success',
            'global_count': session.compteur_actuel,
            'personal_count': participation.contribution,
            'is_completed': not session.est_actif
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

# ── KAAMIL BI (Khatm du Coran) ──

def kaamil_list(request):
    sessions = SessionKaamil.objects.filter(
        est_actif=True,
        est_prive=False
    ).order_by('-date_debut')

    mes_sessions = []
    if request.user.is_authenticated:
        mes_sessions = SessionKaamil.objects.filter(
            Q(createur=request.user) | Q(jukkis__utilisateur=request.user)
        ).distinct().order_by('-est_actif', '-date_debut')

    return render(request, 'bibliotheque/kaamil_list.html', {
        'sessions': sessions,
        'mes_sessions': mes_sessions
    })

@login_required
def kaamil_create(request):
    if request.method == 'POST':
        titre = request.POST.get('titre')
        est_prive = request.POST.get('est_prive') == 'on'
        
        if titre:
            SessionKaamil.objects.create(
                titre=titre,
                createur=request.user,
                est_prive=est_prive
            )
            return redirect('kaamil_list')
    
    return render(request, 'bibliotheque/kaamil_create.html')

def kaamil_detail(request, id):
    session = get_object_or_404(SessionKaamil, id=id)
    
    if session.est_prive:
        code = request.GET.get('code')
        if code != session.code_partage and session.createur != request.user:
            has_participated = request.user.is_authenticated and session.jukkis.filter(utilisateur=request.user).exists()
            if not has_participated:
                return redirect('kaamil_list')

    jukkis = session.jukkis.all().order_by('numero')
    
    # Calculs pour la barre de progression
    total_jukkis = 30
    jukkis_termines = jukkis.filter(est_termine=True).count()
    jukkis_pris = jukkis.filter(utilisateur__isnull=False).count()
    
    return render(request, 'bibliotheque/kaamil_detail.html', {
        'session': session,
        'jukkis': jukkis,
        'jukkis_termines': jukkis_termines,
        'jukkis_pris': jukkis_pris,
        'total_jukkis': total_jukkis
    })

@login_required
def kaamil_delete(request, id):
    session = get_object_or_404(SessionKaamil, id=id)
    if session.createur == request.user:
        session.delete()
    return redirect('kaamil_list')

@require_POST
def kaamil_prendre_jukki(request, jukki_id):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Non connecté'}, status=403)
        
    jukki = get_object_or_404(JukkiKaamil, id=jukki_id)
    
    if jukki.utilisateur is not None:
        return JsonResponse({'status': 'error', 'message': 'Ce Jukki est déjà pris'})
        
    jukki.utilisateur = request.user
    from django.utils import timezone
    jukki.date_prise = timezone.now()
    jukki.save()
    
    return JsonResponse({'status': 'success', 'message': f'Vous avez pris le Jukki {jukki.numero}'})

@require_POST
def kaamil_terminer_jukki(request, jukki_id):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Non connecté'}, status=403)
        
    jukki = get_object_or_404(JukkiKaamil, id=jukki_id)
    
    if jukki.utilisateur != request.user:
        return JsonResponse({'status': 'error', 'message': "Vous n'avez pas pris ce Jukki"})
        
    jukki.est_termine = True
    from django.utils import timezone
    jukki.date_fin = timezone.now()
    jukki.save()
    
    # Vérifier si toute la session est terminée
    if not jukki.session.jukkis.filter(est_termine=False).exists():
        jukki.session.est_actif = False
        jukki.session.save()
        
    return JsonResponse({'status': 'success', 'message': f'Jukki {jukki.numero} terminé !'})

@require_POST
def kaamil_liberer_jukki(request, jukki_id):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Non connecté'}, status=403)
        
    jukki = get_object_or_404(JukkiKaamil, id=jukki_id)
    
    if jukki.utilisateur != request.user and jukki.session.createur != request.user:
        return JsonResponse({'status': 'error', 'message': "Non autorisé"})
        
    jukki.utilisateur = None
    jukki.est_termine = False
    jukki.date_prise = None
    jukki.date_fin = None
    jukki.save()
    
    # Réactiver la session au cas où
    if not jukki.session.est_actif:
        jukki.session.est_actif = True
        jukki.session.save()
        
    return JsonResponse({'status': 'success'})

def kaamil_lire_jukki(request, jukki_id):
    jukki = get_object_or_404(JukkiKaamil, id=jukki_id)
    # The actual quran content fetching is done via JS in the template using the Al Quran Cloud API
    return render(request, 'bibliotheque/kaamil_lire.html', {
        'jukki': jukki
    })

# ── MODE HORS-LIGNE & NOTIFICATIONS INTELLIGENTES ──

def offline_view(request):
    """Page de secours hors-ligne intégrée au Service Worker PWA."""
    return render(request, 'bibliotheque/offline.html')


def notifications_list(request):
    """Centre de notifications & réglages horaires personnalisés (Prières, Verset, Citation, Khassidas, Coach Duolingo)."""
    notifications = []
    if request.user.is_authenticated:
        # Nettoyer les anciennes rafales "NOUVEAU" non lues au-delà des 5 plus récentes
        keep_ids = list(
            Notification.objects.filter(user=request.user, est_lue=False, type_notif='NOUVEAU')
            .order_by('-date_creation')
            .values_list('id', flat=True)[:5]
        )
        qs_stale = Notification.objects.filter(user=request.user, est_lue=False, type_notif='NOUVEAU')
        if keep_ids:
            qs_stale = qs_stale.exclude(id__in=keep_ids)
        qs_stale.update(est_lue=True)

        # Limiter l'historique non lu au maximum aux 15 plus récentes pour éviter tout compteur anormal
        recent_unread = list(
            Notification.objects.filter(user=request.user, est_lue=False)
            .order_by('-date_creation')
            .values_list('id', flat=True)[:15]
        )
        if recent_unread:
            Notification.objects.filter(user=request.user, est_lue=False).exclude(id__in=recent_unread).update(est_lue=True)
        cache.delete(f'sdm_ctx_user_v1_{request.user.id}')

        notifications = Notification.objects.filter(user=request.user).order_by('-date_creation')[:30]
    return render(request, 'bibliotheque/notifications.html', {
        'notifications': notifications
    })


def api_notifications_sync_feed(request):
    """Flux léger JSON pour les notifications locales programmées (nouveau Khassida, verset, citation, prières, streak Tazawwud)."""
    import datetime as dt
    feed_pub = cache.get('sdm_notif_pub_feed_v3')
    if feed_pub is None:
        latest_kh = Khassida.objects.only('id', 'titre').order_by('-id').first()
        latest_kh_data = {'id': latest_kh.id, 'titre': latest_kh.titre} if latest_kh else None

        latest_son = Son.objects.only('id', 'titre', 'auteur_voix').order_by('-id').first()
        latest_son_data = {
            'id': latest_son.id,
            'titre': latest_son.titre,
            'auteur': latest_son.auteur_voix or 'Kourel Mouride',
        } if latest_son else None

        wird_obj = Wird.objects.filter(titre__icontains='Mahuz').first() or Wird.objects.first()
        wird_url = f"/wird/{wird_obj.slug}/" if (wird_obj and wird_obj.slug) else "/collection/wird/"

        # Extraits Khassidas disponibles comme sons de notification / prière
        alert_sounds = [
            {
                'id': 'wajahtou_ht',
                'label': 'Wajahtou Wadjhiyaza · Hizbut Tarqiyyah',
                'url': 'https://res.cloudinary.com/dcajqzg2h/video/upload/v1795376309/media/audios/telegram/khassida/KURELSQACIDAS_8012_Wajahtou_Wadjhiyaza.mp3',
            },
        ]
        for s_item in Son.objects.filter(categorie__in=['KHASSIDA', 'ADHAN']).exclude(lien_audio_externe='').only('id', 'titre', 'auteur_voix', 'lien_audio_externe')[:8]:
            if s_item.lien_audio_externe and s_item.lien_audio_externe.startswith('http'):
                alert_sounds.append({
                    'id': f'son_{s_item.id}',
                    'label': f"{(s_item.titre or 'Khassida')[:38]} · {(s_item.auteur_voix or 'SDM')[:20]}",
                    'url': s_item.lien_audio_externe,
                })

        # Citation du jour (depuis nos citations vérifiées SDM & Masaalikul Jinaan)
        citation_data = {
            'id': 'mj_v1089',
            'texte': "La meilleure parure dont l'homme puisse se parer est la bonne conduite (al-adab) partout où il passe.",
            'source': "Masaalikul Jinaan · Cheikh Ahmadou Bamba (RTA)",
            'badge': "Masaalikul Jinaan"
        }
        rappels_path = os.path.join(settings.BASE_DIR, 'daily_rappels_sdm.json')
        if os.path.isfile(rappels_path):
            try:
                with open(rappels_path, 'r', encoding='utf-8') as rf:
                    cits = json.load(rf)
                if cits:
                    c = cits[dt.date.today().toordinal() % len(cits)]
                    oeuvre = c.get('oeuvre') or c.get('badge') or 'Masaalikul Jinaan'
                    auteur = c.get('auteur') or 'Cheikh Ahmadou Bamba (RTA)'
                    citation_data = {
                        'id': c.get('id') or 'mj_v1089',
                        'texte': (c.get('texte') or '')[:220],
                        'source': f"{oeuvre} · {auteur}",
                        'badge': c.get('badge') or 'Citation SDM',
                    }
            except Exception:
                pass

        # Verset du jour
        verset_data = {
            'ar': 'أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ',
            'fr': "N'est-ce point par l'évocation d'Allah que se tranquillisent les cœurs ?",
            'ref': "Sourate Ar-Ra'd (13:28)"
        }
        cnt_jour = ContenuDuJour.objects.order_by('id')
        if cnt_jour.exists():
            raw_c = cnt_jour[dt.date.today().timetuple().tm_yday % cnt_jour.count()]
            parts = (raw_c.verset_du_jour or '').split('\n— ')
            ref = parts[1] if len(parts) > 1 else 'Saint Coran'
            subs = parts[0].split('\n\n')
            verset_data = {
                'ar': subs[0] if len(subs) > 1 else '',
                'fr': subs[1] if len(subs) > 1 else subs[0],
                'ref': ref,
            }

        # Horaires de prière (ParametresPriere ou Dakar par défaut)
        prayers = [
            {'name': 'Fajr (Subh)', 'time': '05:45'},
            {'name': 'Tisbar (Dhuhr)', 'time': '13:15'},
            {'name': 'Takussan (Asr)', 'time': '16:35'},
            {'name': 'Timiss (Maghrib)', 'time': '18:55'},
            {'name': 'Guéwé (Isha)', 'time': '20:05'},
        ]
        cfg = ParametresPriere.objects.first()
        if cfg:
            def _fmt_t(val, fb):
                try:
                    return val.strftime('%H:%M') if val else fb
                except Exception:
                    return str(val)[:5] if val else fb
            prayers = [
                {'name': 'Fajr (Subh)', 'time': _fmt_t(getattr(cfg, 'fajr', None), '05:45')},
                {'name': 'Tisbar (Dhuhr)', 'time': _fmt_t(getattr(cfg, 'tisbar', None), '13:15')},
                {'name': 'Takussan (Asr)', 'time': _fmt_t(getattr(cfg, 'takussan', None), '16:35')},
                {'name': 'Timiss (Maghrib)', 'time': _fmt_t(getattr(cfg, 'timiss', None), '18:55')},
                {'name': 'Guéwé (Isha)', 'time': _fmt_t(getattr(cfg, 'guewe', None), '20:05')},
            ]

        feed_pub = {
            'latest_khassida': latest_kh_data,
            'latest_son': latest_son_data,
            'wird_url': wird_url,
            'alert_sounds': alert_sounds,
            'citation_du_jour': citation_data,
            'verset_du_jour': verset_data,
            'prayers': prayers,
        }
        cache.set('sdm_notif_pub_feed_v3', feed_pub, 180)

    # État Tazawwud "Mode Duolingo" personnel
    tazawwud_state = {'done_today': False, 'missed_yesterday': False, 'streak': 0, 'score_total': 0}
    if request.user.is_authenticated:
        try:
            from .models import TazawwudProgression, TazawwudReponseHistorique
            prog = TazawwudProgression.objects.filter(user=request.user).first()
            today_d = timezone.now().date()
            yest_d = today_d - datetime.timedelta(days=1)
            done_today = TazawwudReponseHistorique.objects.filter(user=request.user, date_tentative__date=today_d).exists()
            done_yest = TazawwudReponseHistorique.objects.filter(user=request.user, date_tentative__date=yest_d).exists()
            has_any = TazawwudReponseHistorique.objects.filter(user=request.user).exists()
            tazawwud_state = {
                'done_today': done_today,
                'missed_yesterday': (has_any and not done_yest and not done_today),
                'streak': prog.serie_jours if prog else 0,
                'score_total': prog.score_total if prog else 0,
            }
        except Exception:
            pass

    return JsonResponse({**feed_pub, 'tazawwud': tazawwud_state})

@login_required
@require_POST
def mark_notifications_read(request):
    """Marque toutes les notifications non lues comme lues et purge immédiatement le badge en cache."""
    Notification.objects.filter(user=request.user, est_lue=False).update(est_lue=True)
    cache.delete(f'sdm_ctx_user_v1_{request.user.id}')
    return JsonResponse({"status": "success"})

@login_required
@require_POST
def update_notif_pref(request):
    """Mise à jour des préférences de notification."""
    try:
        data = json.loads(request.body)
        pref = data.get('pref')
        value = data.get('value')
        
        if pref in ['notif_prieres', 'notif_wird', 'notif_nouveau_contenu']:
            setattr(request.user.profile, pref, value)
            request.user.profile.save()
            return JsonResponse({"status": "success"})
        return JsonResponse({"status": "error", "message": "Préférence invalide"}, status=400)
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=400)

@login_required
@require_POST
def update_location(request):
    """Mise à jour de la localisation de l'utilisateur pour l'Adhan."""
    try:
        data = json.loads(request.body)
        lat = data.get('latitude')
        lng = data.get('longitude')
        tz = data.get('timezone')
        if lat is not None and lng is not None:
            request.user.profile.latitude = float(lat)
            request.user.profile.longitude = float(lng)
            if tz:
                request.user.profile.fuseau_horaire = tz
            request.user.profile.save(update_fields=['latitude', 'longitude', 'fuseau_horaire'])
            return JsonResponse({'status': 'success'})
        return JsonResponse({'status': 'error', 'message': 'Données manquantes'}, status=400)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


# ── QUIZZ ISLAMIQUE (2 000+ QUESTIONS ALÉATOIRES & DÉFI MULTIJOUEUR LIVE) ──
from django.db.models import Sum
from django.urls import reverse
from .models import CategorieQuiz, NiveauQuiz, Question, Choix, ScoreJoueur, DefiMultijoueur, ParticipationDefi
from .quiz_bank import sample_quiz_questions, get_quiz_bank_stats, QUIZ_THEMES


def _get_player_identity(request):
    """Identifie le joueur (utilisateur connecté OU ami invité par prénom dans la salle de défi)."""
    if request.user.is_authenticated:
        return f"u:{request.user.id}", request.user.username
    guest = (request.session.get('sdm_guest_name') or '').strip()
    gid = request.session.get('sdm_guest_id')
    if not gid:
        import uuid
        gid = uuid.uuid4().hex[:8]
        request.session['sdm_guest_id'] = gid
    return f"g:{gid}", guest


def _remember_recent_defi(request, code):
    codes = list(request.session.get('sdm_recent_defi_codes') or [])
    c = (code or '').strip().upper()
    if c:
        codes = [c] + [x for x in codes if x != c]
        request.session['sdm_recent_defi_codes'] = codes[:6]


def _default_team_names(raw=None):
    src = raw if isinstance(raw, dict) else {}
    return {
        'A': str(src.get('A') or 'Équipe Émeraude 🦁').strip()[:28] or 'Équipe Émeraude 🦁',
        'B': str(src.get('B') or 'Équipe Or ⭐').strip()[:28] or 'Équipe Or ⭐',
    }


def _assign_default_team(lobby, preferred=None):
    if preferred in ('A', 'B'):
        return preferred
    players = lobby.get('players') or {}
    cnt_a = sum(1 for p in players.values() if p.get('team') == 'A')
    cnt_b = sum(1 for p in players.values() if p.get('team') == 'B')
    return 'A' if cnt_a <= cnt_b else 'B'


def _compute_team_scores_and_verdict(players_out, lobby, my_pid):
    game_mode = lobby.get('game_mode') if lobby.get('game_mode') in ('duel', 'equipe') else 'duel'
    team_names = _default_team_names(lobby.get('team_names'))
    team_stats = {
        'A': {'code': 'A', 'name': team_names['A'], 'score': 0, 'members': 0, 'first_hits': 0, 'finished': 0},
        'B': {'code': 'B', 'name': team_names['B'], 'score': 0, 'members': 0, 'first_hits': 0, 'finished': 0},
    }
    my_player = None
    for p in players_out:
        tm = p.get('team') if p.get('team') in ('A', 'B') else 'A'
        team_stats[tm]['score'] += int(p.get('score') or 0)
        team_stats[tm]['members'] += 1
        team_stats[tm]['first_hits'] += int(p.get('first_hits') or 0)
        if p.get('status') == 'TERMINE':
            team_stats[tm]['finished'] += 1
        if p.get('pid') == my_pid:
            my_player = p

    my_score = int(my_player.get('score') or 0) if my_player else 0
    my_team = my_player.get('team', 'A') if my_player else 'A'
    my_firsts = int(my_player.get('first_hits') or 0) if my_player else 0
    finished_players = [p for p in players_out if p.get('status') == 'TERMINE' or int(p.get('score') or 0) > 0]

    verdict = {
        'kind': 'points' if my_score > 0 else 'zero',
        'emoji': '💪🌱👏' if my_score > 0 else '📖🤲💡',
        'title': f'Bravo, {my_score} pts marqués !' if my_score > 0 else 'Manche d’apprentissage',
        'msg': (
            f"Vous avez déjà scoré {my_score} pts dans cette manche — continuez sur cette lancée !"
            if my_score > 0
            else "Tout champion commence par apprendre : essayez le mode S'entraîner puis revenez défier la salle !"
        ),
        'is_draw': False,
        'winning_team': None,
        'winners': [],
        'my_score': my_score,
        'my_firsts': my_firsts,
    }

    if game_mode == 'equipe':
        sa, sb = team_stats['A']['score'], team_stats['B']['score']
        if sa > 0 and sa == sb:
            verdict.update({
                'kind': 'draw',
                'emoji': '🤝⚖️🔥',
                'title': f'Match Nul Épique ({sa} - {sb}) !',
                'msg': "Les deux équipes sont à égalité parfaite ! Relancez une manche revanche pour vous départager !",
                'is_draw': True,
            })
        elif sa > 0 or sb > 0:
            win_code = 'A' if sa > sb else 'B'
            win_team = team_stats[win_code]
            verdict['winning_team'] = win_code
            if my_team == win_code:
                verdict.update({
                    'kind': 'win',
                    'emoji': '🏆👑🎉',
                    'title': f"Victoire de {win_team['name']} !",
                    'msg': f"Machâ'Allah ! Votre équipe l'emporte avec {win_team['score']} pts" + (f" dont {my_firsts} réponse(s) éclair ⚡ !" if my_firsts else " !"),
                })
            elif my_score > 0:
                verdict.update({
                    'kind': 'points',
                    'emoji': '💪🌱👏',
                    'title': f"{win_team['name']} gagne, mais vous marquez {my_score} pts !",
                    'msg': f"Belle combativité ! Vos {my_score} pts ont soutenu votre équipe — un peu plus de vitesse au buzzer et la victoire est à vous !",
                })
            else:
                verdict.update({
                    'kind': 'zero',
                    'emoji': '📖🤲💡',
                    'title': f"{win_team['name']} remporte la manche",
                    'msg': "Ne lâchez rien ! Entraînez-vous sans chrono et soutenez votre équipe au prochain duel.",
                })
    else:
        if players_out:
            top_score = max(int(p.get('score') or 0) for p in players_out)
            winners = [p['name'] for p in players_out if int(p.get('score') or 0) == top_score and top_score > 0]
            verdict['winners'] = winners
            if len(winners) >= 2 and top_score > 0:
                tied_with_me = (my_score == top_score)
                verdict.update({
                    'kind': 'draw',
                    'emoji': '🤝⚖️🔥',
                    'title': f'Match Nul à {top_score} pts !',
                    'msg': (
                        f"Égalité parfaite entre {', '.join(winners)} ! Cliquez sur « Nouvelle Manche » pour le duel décisif !"
                        if tied_with_me else
                        f"{' & '.join(winners)} se partagent la 1re place ({top_score} pts) !"
                    ),
                    'is_draw': True,
                })
            elif len(winners) == 1 and top_score > 0:
                if my_score == top_score:
                    verdict.update({
                        'kind': 'win',
                        'emoji': '🏆👑🎉',
                        'title': 'Victoire Royale !',
                        'msg': f"Machâ'Allah ! Vous terminez 1er avec {my_score} pts" + (f" et {my_firsts} réponse(s) éclair ⚡ !" if my_firsts else " !"),
                    })
                elif my_score >= 1:
                    verdict.update({
                        'kind': 'points',
                        'emoji': '💪🌱👏',
                        'title': f"Bravo ! Vous avez marqué {my_score} pts",
                        'msg': f"{winners[0]} l'emporte ({top_score} pts), mais vous repartez avec {my_score} pts ! Soyez le 1er au clic (+8 pts ⚡) pour prendre la tête !",
                    })
                elif finished_players:
                    verdict.update({
                        'kind': 'zero',
                        'emoji': '📖🤲💡',
                        'title': f"{winners[0]} prend la 1re place",
                        'msg': "Gardez le moral ! Faites une session S'entraîner pour scorer dès la prochaine manche.",
                    })

    return game_mode, team_names, team_stats, verdict


def _get_lobby_state(defi_or_code):
    """Lit l'état persistant du lobby directement depuis la base de données."""
    if isinstance(defi_or_code, DefiMultijoueur):
        defi = defi_or_code
    else:
        defi = DefiMultijoueur.objects.filter(code_partage__iexact=str(defi_or_code).strip()).first()
    if not defi:
        return 'sdm_defi_lobby_missing', {
            'players': {}, 'started_at': None, 'theme': 'mixte', 'round': 1,
            'nb_questions': 10, 'feed': [], 'game_mode': 'duel',
            'team_names': _default_team_names(), 'round_answers': {},
        }
    raw = dict(defi.lobby_state or {}) if isinstance(defi.lobby_state, dict) else {}
    raw.setdefault('players', {})
    raw.setdefault('feed', [])
    raw.setdefault('round_answers', {})
    raw['game_mode'] = 'equipe' if raw.get('game_mode') == 'equipe' else 'duel'
    raw['team_names'] = _default_team_names(raw.get('team_names'))
    raw['theme'] = defi.theme_slug or raw.get('theme') or 'mixte'
    raw['nb_questions'] = int(defi.nb_questions or raw.get('nb_questions') or 10)
    raw['round'] = int(defi.round_num or raw.get('round') or 1)
    raw['started_at'] = defi.started_at if defi.started_at is not None else raw.get('started_at')
    return f"sdm_defi_lobby_{defi.code_partage.upper()}", raw


def _save_lobby_state(defi, lobby):
    defi.theme_slug = (lobby.get('theme') or 'mixte')[:40]
    defi.nb_questions = max(5, min(20, int(lobby.get('nb_questions') or 10)))
    defi.round_num = max(1, int(lobby.get('round') or 1))
    defi.started_at = lobby.get('started_at')
    defi.lobby_state = lobby
    defi.save(update_fields=['theme_slug', 'nb_questions', 'round_num', 'started_at', 'lobby_state'])
    cache.set(f"sdm_defi_lobby_{defi.code_partage.upper()}", lobby, 3600)


def quiz_home(request):
    score = None
    defis_recents = []
    if request.user.is_authenticated:
        score, _ = ScoreJoueur.objects.get_or_create(utilisateur=request.user)
        score.verifier_niveau()
        defis_recents = list(ParticipationDefi.objects.filter(utilisateur=request.user).select_related('defi', 'defi__niveau_choisi').order_by('-date_participation')[:6])
        created_rooms = DefiMultijoueur.objects.filter(createur=request.user, est_actif=True).select_related('niveau_choisi').order_by('-date_creation')[:4]
        seen_codes = {p.defi.code_partage for p in defis_recents}
        for d in created_rooms:
            if d.code_partage not in seen_codes:
                defis_recents.append({'defi': d, 'score': ((d.lobby_state or {}).get('players') or {}).get(f'u:{request.user.id}', {}).get('score', 0)})
    else:
        class _GuestScore:
            points_totaux = int(request.session.get('sdm_guest_quiz_pts', 0))
            niveau_actuel = None
        score = _GuestScore()
        session_codes = list(request.session.get('sdm_recent_defi_codes') or [])
        if session_codes:
            pid, _ = _get_player_identity(request)
            rooms = {d.code_partage: d for d in DefiMultijoueur.objects.filter(code_partage__in=session_codes)}
            for sc in session_codes:
                if sc in rooms:
                    d = rooms[sc]
                    p_sc = ((d.lobby_state or {}).get('players') or {}).get(pid, {}).get('score', 0)
                    defis_recents.append({'defi': d, 'score': p_sc})

    niveaux = NiveauQuiz.objects.all().order_by('numero')
    total_bank_q, theme_counts = get_quiz_bank_stats()
    themes_cards = []
    for t in QUIZ_THEMES:
        cnt = total_bank_q if t['slug'] == 'mixte' else theme_counts.get(t['slug'], 0)
        themes_cards.append({**t, 'count': cnt})

    context = {
        'score': score,
        'niveaux': niveaux,
        'themes_cards': themes_cards,
        'total_bank_q': total_bank_q,
        'defis_recents': defis_recents,
    }
    return render(request, 'bibliotheque/quiz/quiz_home.html', context)


def quiz_play_random(request, theme_slug='mixte'):
    """Lance une manche aléatoire (Solo Chrono ou Entraînement sans chrono) de 5 à 20 questions."""
    diff_param = request.GET.get('diff')
    diff = int(diff_param) if diff_param in ('1', '2', '3') else None
    quiz_mode = 'entrainement' if request.GET.get('mode') == 'entrainement' else 'solo'
    try:
        q_count = max(5, min(20, int(request.GET.get('count', 10))))
    except Exception:
        q_count = 10

    seen = list(request.session.get('sdm_quiz_seen_ids', []) or [])
    if len(seen) > 400:
        seen = seen[-150:]

    questions_data = sample_quiz_questions(theme_slug=theme_slug, difficulty=diff, count=q_count, exclude_ids=seen)
    if len(questions_data) < q_count:
        questions_data = sample_quiz_questions(theme_slug=theme_slug, difficulty=diff, count=q_count, exclude_ids=[])
        seen = []
    seen.extend([q['id'] for q in questions_data])
    request.session['sdm_quiz_seen_ids'] = seen

    theme_meta = next((t for t in QUIZ_THEMES if t['slug'] == theme_slug), QUIZ_THEMES[0])
    total_bank_q, _ = get_quiz_bank_stats()
    return render(request, 'bibliotheque/quiz/quiz_play.html', {
        'theme': {'nom': theme_meta['nom'], 'slug': theme_slug},
        'quiz_mode': quiz_mode,
        'total_bank_q': total_bank_q,
        'questions_json': json.dumps(questions_data, ensure_ascii=False).replace('</', '<\\/'),
        'replay_url': request.get_full_path(),
    })


def quiz_play(request, niveau_id):
    niveau = get_object_or_404(NiveauQuiz, id=niveau_id)
    if request.user.is_authenticated:
        score, _ = ScoreJoueur.objects.get_or_create(utilisateur=request.user)
        if score.points_totaux < niveau.points_requis:
            messages.error(request, "Vous n'avez pas assez de points pour débloquer ce niveau.")
            return redirect('quiz_home')
    elif int(request.session.get('sdm_guest_quiz_pts', 0)) < niveau.points_requis:
        messages.error(request, "Cumulez davantage de points pour débloquer ce niveau.")
        return redirect('quiz_home')

    diff = min(3, max(1, int(getattr(niveau, 'numero', 1) or 1)))
    seen = list(request.session.get('sdm_quiz_seen_ids', []) or [])
    questions_data = sample_quiz_questions(theme_slug='mixte', difficulty=diff, count=10, exclude_ids=seen)
    if len(questions_data) < 10:
        questions_data = sample_quiz_questions(theme_slug='mixte', difficulty=diff, count=10, exclude_ids=[])
        seen = []
    seen.extend([q['id'] for q in questions_data])
    request.session['sdm_quiz_seen_ids'] = seen[-400:]

    total_bank_q, _ = get_quiz_bank_stats()
    return render(request, 'bibliotheque/quiz/quiz_play.html', {
        'niveau': niveau,
        'quiz_mode': 'solo',
        'total_bank_q': total_bank_q,
        'questions_json': json.dumps(questions_data, ensure_ascii=False).replace('</', '<\\/'),
        'replay_url': request.get_full_path(),
    })


def quiz_play_theme(request, categorie_id):
    categorie = get_object_or_404(CategorieQuiz, id=categorie_id)
    cn = (categorie.nom or '').lower()
    slug = 'mouridisme' if 'mourid' in cn else ('coran' if 'coran' in cn else ('prophetes' if 'proph' in cn else 'fiqh'))
    return redirect('quiz_play_random', theme_slug=slug)


@csrf_exempt
def api_quiz_save_score(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            points_gagnes = int(data.get('score', 0))
            if request.user.is_authenticated:
                score, _ = ScoreJoueur.objects.get_or_create(utilisateur=request.user)
                score.points_totaux += points_gagnes
                score.verifier_niveau()
                return JsonResponse({'status': 'success', 'nouveau_total': score.points_totaux})
            cur = int(request.session.get('sdm_guest_quiz_pts', 0)) + points_gagnes
            request.session['sdm_guest_quiz_pts'] = cur
            return JsonResponse({'status': 'success', 'nouveau_total': cur})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error'}, status=400)


def quiz_result(request, score, total):
    quiz_mode = 'entrainement' if request.GET.get('mode') == 'entrainement' else 'solo'
    theme_slug = (request.GET.get('theme') or 'mixte').strip()
    if not any(t['slug'] == theme_slug for t in QUIZ_THEMES):
        theme_slug = 'mixte'
    safe_total = max(1, int(total))
    pct = min(100, int(round((int(score) / safe_total) * 100)))

    if score <= 0:
        verdict_kind = 'zero'
        verdict_emoji = '📖🤲💡'
        verdict_title = "Session d'apprentissage"
        verdict_msg = "Pas de découragement ! Essayez le mode S'entraîner sans chrono pour progresser sereinement."
    elif pct >= 70:
        verdict_kind = 'win'
        verdict_emoji = '🏆👑🎉'
        verdict_title = 'Victoire Éclatante !' if quiz_mode == 'solo' else 'Entraînement Maîtrisé !'
        verdict_msg = f"Machâ'Allah ! {pct}% de maîtrise — vous êtes prêt(e) à défier vos camarades !"
    elif pct >= 45:
        verdict_kind = 'draw'
        verdict_emoji = '🤝⚖️🔥'
        verdict_title = 'Beau Parcours Solide !'
        verdict_msg = f"Équilibre honorable ({pct}%) ! Encore quelques bonnes réponses pour décrocher l'or !"
    else:
        verdict_kind = 'points'
        verdict_emoji = '💪🌱👏'
        verdict_title = f'Bravo ! {score} pts gagnés'
        verdict_msg = f"Vous avez déjà marqué {score} pts ! Chaque question retenue élève votre savoir."

    replay_url = reverse('quiz_play_random', args=[theme_slug]) + ('?mode=entrainement' if quiz_mode == 'entrainement' else '')
    return render(request, 'bibliotheque/quiz/quiz_result.html', {
        'score': score,
        'total': total,
        'pct': pct,
        'quiz_mode': quiz_mode,
        'theme_slug': theme_slug,
        'replay_url': replay_url,
        'verdict_kind': verdict_kind,
        'verdict_emoji': verdict_emoji,
        'verdict_title': verdict_title,
        'verdict_msg': verdict_msg,
    })


def defi_create(request):
    """Crée une salle de Défi Multijoueur (Duel ou Équipes) persistée en DB pour camarades & amis."""
    niveaux = NiveauQuiz.objects.all().order_by('numero')
    default_mode = 'equipe' if request.GET.get('mode') == 'equipe' else 'duel'
    if request.method == 'POST':
        niveau_id = request.POST.get('niveau_id')
        theme_slug = (request.POST.get('theme_slug') or 'mixte').strip()
        game_mode = 'equipe' if request.POST.get('game_mode') == 'equipe' else 'duel'
        team_names = _default_team_names({
            'A': request.POST.get('team_a_name'),
            'B': request.POST.get('team_b_name'),
        })
        try:
            nb_q = max(5, min(20, int(request.POST.get('nb_questions', 10))))
        except Exception:
            nb_q = 10
        guest_name = (request.POST.get('guest_name') or '').strip()
        if not request.user.is_authenticated:
            if guest_name:
                request.session['sdm_guest_name'] = guest_name[:28]
            elif not request.session.get('sdm_guest_name'):
                request.session['sdm_guest_name'] = 'Joueur SDM'
        niveau = NiveauQuiz.objects.filter(id=niveau_id).first() or niveaux.first()
        if not niveau:
            niveau, _ = NiveauQuiz.objects.get_or_create(numero=1, defaults={'nom': 'Débutant', 'points_requis': 0})

        from django.contrib.auth.models import User as AuthUser
        creator = request.user if request.user.is_authenticated else (AuthUser.objects.filter(is_superuser=True).first() or AuthUser.objects.first())
        pid, pname = _get_player_identity(request)
        now_ts = timezone.now().timestamp()
        mode_label = "Match par Équipes 👥" if game_mode == 'equipe' else "Duel Rapide ⚡"
        init_lobby = {
            'theme': theme_slug,
            'nb_questions': nb_q,
            'game_mode': game_mode,
            'team_names': team_names,
            'round': 1,
            'started_at': None,
            'host_pid': pid,
            'round_answers': {},
            'feed': [{'by': pname or 'Hôte', 'msg': f'Salle {mode_label} ouverte ! En attente des joueurs.', 'ts': now_ts}],
            'players': {
                pid: {
                    'name': pname or 'Créateur',
                    'status': 'PRET',
                    'ready': True,
                    'score': 0,
                    'q_num': 0,
                    'team': 'A',
                    'first_hits': 0,
                    'answers_count': 0,
                    'seen_at': now_ts,
                }
            },
        }
        defi = DefiMultijoueur.objects.create(
            createur=creator,
            niveau_choisi=niveau,
            theme_slug=theme_slug[:40],
            nb_questions=nb_q,
            round_num=1,
            lobby_state=init_lobby,
        )
        _save_lobby_state(defi, init_lobby)
        _remember_recent_defi(request, defi.code_partage)
        return redirect('defi_detail', code=defi.code_partage)

    return render(request, 'bibliotheque/quiz/defi_create.html', {
        'niveaux': niveaux,
        'themes_cards': QUIZ_THEMES,
        'default_mode': default_mode,
    })


def defi_join_by_code(request):
    """Permet à un ami de rejoindre directement une salle via code OU lien complet."""
    raw = (request.POST.get('code') or request.GET.get('code') or '').strip()
    m = re.search(r'([A-Za-z0-9]{4,10})(?:/)?(?:\?.*)?$', raw)
    code = (m.group(1) if m else raw).upper()
    if not code:
        messages.error(request, "Veuillez saisir le code du défi de votre ami.")
        return redirect('quiz_home')
    defi = DefiMultijoueur.objects.filter(code_partage__iexact=code).first()
    if not defi:
        messages.error(request, f"Aucun défi trouvé avec le code « {code} ». Vérifiez le code envoyé par votre ami.")
        return redirect('quiz_home')
    return redirect('defi_detail', code=defi.code_partage)


def defi_detail(request, code):
    """Salle d'attente & classement EN DIRECT persistée en base (cross-appareils & multi-workers)."""
    defi = get_object_or_404(DefiMultijoueur, code_partage__iexact=code)

    if request.method == 'POST' and request.POST.get('guest_name'):
        request.session['sdm_guest_name'] = request.POST.get('guest_name').strip()[:28]
        return redirect('defi_detail', code=defi.code_partage)

    pid, pname = _get_player_identity(request)
    needs_name = (not request.user.is_authenticated and not pname)

    _, lobby = _get_lobby_state(defi)
    if not needs_name:
        _remember_recent_defi(request, defi.code_partage)
        existing = lobby['players'].get(pid, {})
        now_ts = timezone.now().timestamp()
        joined_before = pid in lobby['players']
        req_team = request.GET.get('team')
        assigned_team = existing.get('team') or _assign_default_team(lobby, req_team if req_team in ('A', 'B') else None)
        lobby['players'][pid] = {
            'name': pname,
            'status': existing.get('status') or 'PRET',
            'ready': existing.get('ready', True),
            'score': existing.get('score', 0),
            'q_num': existing.get('q_num', 0),
            'team': assigned_team,
            'first_hits': int(existing.get('first_hits') or 0),
            'answers_count': int(existing.get('answers_count') or 0),
            'seen_at': now_ts,
        }
        if not joined_before:
            feed = list(lobby.get('feed') or [])
            feed.append({'by': pname, 'msg': f"a rejoint {lobby['team_names'][assigned_team] if lobby.get('game_mode') == 'equipe' else 'la salle'} 👋", 'ts': now_ts})
            lobby['feed'] = feed[-12:]
        _save_lobby_state(defi, lobby)

    participations = defi.participations.select_related('utilisateur').all().order_by('-score')
    a_deja_joue = (request.user.is_authenticated and participations.filter(utilisateur=request.user).exists()) or (
        lobby['players'].get(pid, {}).get('status') == 'TERMINE'
    )
    est_hote = (lobby.get('host_pid') == pid) or (request.user.is_authenticated and defi.createur_id == request.user.id)

    players_init = [
        {
            'pid': p_id,
            'name': info.get('name', 'Joueur'),
            'status': info.get('status', 'PRET'),
            'ready': bool(info.get('ready', True)),
            'score': int(info.get('score', 0)),
            'q_num': int(info.get('q_num', 0)),
            'team': info.get('team', 'A'),
            'first_hits': int(info.get('first_hits', 0)),
            'online': True,
            'is_me': (p_id == pid),
        }
        for p_id, info in lobby['players'].items()
    ]
    game_mode, team_names, team_scores, verdict = _compute_team_scores_and_verdict(players_init, lobby, pid)
    my_team = lobby['players'].get(pid, {}).get('team', 'A')
    show_verdict = (request.GET.get('verdict') == '1') or a_deja_joue

    share_url = request.build_absolute_uri(reverse('defi_detail', args=[defi.code_partage]))
    whatsapp_text = f"⚡ Je te défie au Quizz Islamique SDM ({'Équipes' if game_mode == 'equipe' else 'Duel'}) ! Rejoins ma salle (Code : {defi.code_partage}) ici : {share_url}"
    theme_meta = next((t for t in QUIZ_THEMES if t['slug'] == lobby.get('theme', 'mixte')), QUIZ_THEMES[0])

    return render(request, 'bibliotheque/quiz/defi_detail.html', {
        'defi': defi,
        'participations': participations,
        'a_deja_joue': a_deja_joue,
        'show_verdict': show_verdict,
        'verdict': verdict,
        'est_hote': est_hote,
        'needs_name': needs_name,
        'player_name': pname,
        'player_pid': pid,
        'my_team': my_team,
        'game_mode': game_mode,
        'team_names': team_names,
        'team_scores': team_scores,
        'share_url': share_url,
        'whatsapp_text': whatsapp_text,
        'theme_nom': theme_meta['nom'],
        'theme_slug': lobby.get('theme', 'mixte'),
        'nb_questions': lobby.get('nb_questions', 10),
        'themes_cards': QUIZ_THEMES,
    })


@csrf_exempt
def api_defi_lobby(request, code):
    """Synchronisation temps réel de la salle (présence, équipes, prêt, réactions, lancement & scores live)."""
    defi = get_object_or_404(DefiMultijoueur, code_partage__iexact=code)
    pid, pname = _get_player_identity(request)
    _, lobby = _get_lobby_state(defi)
    now_ts = timezone.now().timestamp()
    dirty = False

    if request.method == 'POST':
        try:
            body = json.loads(request.body or '{}')
        except Exception:
            body = {}
        action = body.get('action', 'ping')
        if pname:
            cur = lobby['players'].get(pid, {
                'name': pname, 'status': 'PRET', 'ready': True, 'score': 0, 'q_num': 0,
                'team': _assign_default_team(lobby), 'first_hits': 0, 'answers_count': 0,
            })
            cur['name'] = pname
            cur['seen_at'] = now_ts
            cur.setdefault('team', _assign_default_team(lobby))
            cur.setdefault('first_hits', 0)
            cur.setdefault('answers_count', 0)
            if action == 'progress':
                cur['status'] = 'EN_COURS'
                srv_cnt = int(cur.get('answers_count') or 0)
                if srv_cnt == 0:
                    cur['score'] = int(body.get('score', cur.get('score', 0)))
                cur['q_num'] = int(body.get('q_num', cur.get('q_num', 0)))
                dirty = True
            elif action == 'finish':
                cur['status'] = 'TERMINE'
                srv_cnt = int(cur.get('answers_count') or 0)
                if srv_cnt == 0:
                    cur['score'] = int(body.get('score', cur.get('score', 0)))
                else:
                    cur['score'] = max(int(cur.get('score') or 0), int(body.get('score') or 0))
                cur['q_num'] = int(lobby.get('nb_questions', 10))
                dirty = True
            elif action == 'set_team':
                req_team = str(body.get('team') or '').upper()
                if req_team in ('A', 'B'):
                    cur['team'] = req_team
                    feed = list(lobby.get('feed') or [])
                    feed.append({'by': pname, 'msg': f"rejoint {lobby['team_names'][req_team]}", 'ts': now_ts})
                    lobby['feed'] = feed[-12:]
                    dirty = True
            elif action == 'toggle_ready':
                new_ready = not bool(cur.get('ready', True))
                cur['ready'] = new_ready
                cur['status'] = 'PRET' if new_ready else 'ATTENTE'
                dirty = True
            elif action == 'cheer':
                msg_txt = str(body.get('message') or 'Salam la famille !').strip()[:60]
                feed = list(lobby.get('feed') or [])
                feed.append({'by': pname, 'msg': msg_txt, 'ts': now_ts})
                lobby['feed'] = feed[-12:]
                dirty = True
            elif action == 'update_config':
                new_theme = str(body.get('theme') or '').strip()
                if any(t['slug'] == new_theme for t in QUIZ_THEMES):
                    lobby['theme'] = new_theme
                if body.get('nb_questions'):
                    lobby['nb_questions'] = max(5, min(20, int(body.get('nb_questions'))))
                if body.get('game_mode') in ('duel', 'equipe'):
                    lobby['game_mode'] = body.get('game_mode')
                if body.get('team_a_name') or body.get('team_b_name'):
                    lobby['team_names'] = _default_team_names({
                        'A': body.get('team_a_name') or lobby['team_names']['A'],
                        'B': body.get('team_b_name') or lobby['team_names']['B'],
                    })
                feed = list(lobby.get('feed') or [])
                feed.append({'by': pname, 'msg': f"Paramètres mis à jour ({lobby['nb_questions']} Q · {'Équipes' if lobby['game_mode'] == 'equipe' else 'Duel'})", 'ts': now_ts})
                lobby['feed'] = feed[-12:]
                dirty = True
            elif action == 'start_all':
                lobby['started_at'] = now_ts
                cur['status'] = 'EN_COURS'
                feed = list(lobby.get('feed') or [])
                feed.append({'by': pname, 'msg': 'a lancé la partie ! 🚀', 'ts': now_ts})
                lobby['feed'] = feed[-12:]
                dirty = True
            elif action == 'new_round':
                lobby['round'] = int(lobby.get('round', 1)) + 1
                lobby['started_at'] = now_ts
                lobby['round_answers'] = {}
                for p in lobby['players'].values():
                    p['status'] = 'PRET'
                    p['ready'] = True
                    p['score'] = 0
                    p['q_num'] = 0
                    p['first_hits'] = 0
                    p['answers_count'] = 0
                feed = list(lobby.get('feed') or [])
                feed.append({'by': pname, 'msg': f"Manche {lobby['round']} lancée ! 🔥", 'ts': now_ts})
                lobby['feed'] = feed[-12:]
                dirty = True
            else:
                dirty = True
            lobby['players'][pid] = cur
            if dirty:
                _save_lobby_state(defi, lobby)

    players_out = []
    seen_names = set()
    nb_q = int(lobby.get('nb_questions', 10))
    for p_id, info in lobby['players'].items():
        online = (now_ts - info.get('seen_at', 0)) < 25
        players_out.append({
            'pid': p_id,
            'name': info.get('name', 'Joueur'),
            'status': info.get('status', 'PRET'),
            'ready': bool(info.get('ready', True)),
            'score': int(info.get('score', 0)),
            'q_num': int(info.get('q_num', 0)),
            'team': info.get('team', 'A'),
            'first_hits': int(info.get('first_hits', 0)),
            'online': online,
            'is_me': (p_id == pid),
        })
        seen_names.add(info.get('name', '').lower())

    for part in defi.participations.select_related('utilisateur').all().order_by('-score'):
        uname = part.utilisateur.username
        if uname.lower() not in seen_names:
            players_out.append({
                'pid': f'u:{part.utilisateur_id}',
                'name': uname,
                'status': 'TERMINE',
                'ready': True,
                'score': part.score,
                'q_num': nb_q,
                'team': 'A',
                'first_hits': 0,
                'online': False,
                'is_me': (request.user.is_authenticated and part.utilisateur_id == request.user.id),
            })

    players_out.sort(key=lambda x: (-x['score'], -x['first_hits'], not x['online'], x['name'].lower()))
    game_mode, team_names, team_scores, verdict = _compute_team_scores_and_verdict(players_out, lobby, pid)
    theme_meta = next((t for t in QUIZ_THEMES if t['slug'] == lobby.get('theme', 'mixte')), QUIZ_THEMES[0])
    return JsonResponse({
        'code': defi.code_partage,
        'started_at': lobby.get('started_at'),
        'round': lobby.get('round', 1),
        'theme': lobby.get('theme', 'mixte'),
        'theme_nom': theme_meta['nom'],
        'nb_questions': nb_q,
        'game_mode': game_mode,
        'team_names': team_names,
        'team_scores': team_scores,
        'verdict': verdict,
        'my_team': lobby['players'].get(pid, {}).get('team', 'A'),
        'players': players_out,
        'feed': (lobby.get('feed') or [])[-8:],
        'online_count': sum(1 for p in players_out if p['online']),
        'ready_count': sum(1 for p in players_out if p['online'] and p['ready']),
    })


@csrf_exempt
def api_defi_answer(request, code):
    """Enregistre la réponse atomiquement et attribue un bonus vitesse supérieur au 1er à trouver."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST requis'}, status=405)
    try:
        body = json.loads(request.body or '{}')
    except Exception:
        body = {}

    q_idx = max(0, int(body.get('q_idx', 0)))
    is_correct = bool(body.get('is_correct'))
    elapsed_ms = max(0, min(60000, int(body.get('elapsed_ms', 8000))))
    streak = max(0, int(body.get('streak', 0)))
    pid, pname = _get_player_identity(request)
    if not pname:
        pname = 'Joueur SDM'

    with transaction.atomic():
        defi = get_object_or_404(DefiMultijoueur.objects.select_for_update(), code_partage__iexact=code)
        _, lobby = _get_lobby_state(defi)
        now_ts = timezone.now().timestamp()
        round_key = str(int(lobby.get('round', 1)))
        q_key = str(q_idx)

        cur = lobby['players'].get(pid, {
            'name': pname, 'status': 'EN_COURS', 'ready': True, 'score': 0,
            'q_num': q_idx + 1, 'team': _assign_default_team(lobby),
            'first_hits': 0, 'answers_count': 0,
        })
        cur['name'] = pname
        cur['status'] = 'EN_COURS'
        cur['q_num'] = max(int(cur.get('q_num') or 0), q_idx + 1)
        cur['seen_at'] = now_ts
        cur.setdefault('team', _assign_default_team(lobby))
        cur.setdefault('first_hits', 0)
        cur.setdefault('answers_count', 0)

        r_answers = lobby.setdefault('round_answers', {})
        q_map = r_answers.setdefault(round_key, {}).setdefault(q_key, {'correct_order': [], 'answered': {}})
        answered_map = q_map.setdefault('answered', {})
        correct_order = q_map.setdefault('correct_order', [])

        if pid in answered_map:
            prev = answered_map[pid]
            first_finder = correct_order[0]['name'] if correct_order else None
            return JsonResponse({
                'status': 'ok',
                'duplicate': True,
                'earned': prev.get('pts', 0),
                'speed_rank': prev.get('speed_rank', 0),
                'is_first': prev.get('is_first', False),
                'first_finder_name': first_finder,
                'total_score': int(cur.get('score') or 0),
                'first_hits': int(cur.get('first_hits') or 0),
            })

        earned = 0
        speed_rank = 0
        is_first = False
        race_bonus = 0
        if is_correct:
            speed_rank = len(correct_order) + 1
            is_first = (speed_rank == 1)
            race_bonus = 8 if speed_rank == 1 else (4 if speed_rank == 2 else 1)
            time_bonus = max(0, min(5, int((15000 - min(15000, elapsed_ms)) / 3000)))
            streak_bonus = min(4, max(0, streak - 1) * 2)
            earned = 10 + race_bonus + time_bonus + streak_bonus
            correct_order.append({
                'pid': pid, 'name': pname, 'team': cur['team'],
                'ms': elapsed_ms, 'pts': earned, 'ts': now_ts,
            })
            if is_first:
                cur['first_hits'] = int(cur.get('first_hits') or 0) + 1
                feed = list(lobby.get('feed') or [])
                feed.append({'by': pname, 'msg': f"⚡ 1er sur Q{q_idx + 1} (+{earned} pts)", 'ts': now_ts})
                lobby['feed'] = feed[-12:]
        cur['score'] = int(cur.get('score') or 0) + earned
        cur['answers_count'] = int(cur.get('answers_count') or 0) + 1
        answered_map[pid] = {'pts': earned, 'speed_rank': speed_rank, 'is_first': is_first, 'correct': is_correct}
        lobby['players'][pid] = cur
        _save_lobby_state(defi, lobby)

    first_finder = correct_order[0]['name'] if correct_order else None
    players_out = [
        {
            'pid': p_id, 'name': info.get('name', 'Joueur'), 'status': info.get('status', 'EN_COURS'),
            'ready': bool(info.get('ready', True)), 'score': int(info.get('score', 0)),
            'q_num': int(info.get('q_num', 0)), 'team': info.get('team', 'A'),
            'first_hits': int(info.get('first_hits', 0)), 'online': True, 'is_me': (p_id == pid),
        }
        for p_id, info in lobby['players'].items()
    ]
    game_mode, team_names, team_scores, _ = _compute_team_scores_and_verdict(players_out, lobby, pid)
    return JsonResponse({
        'status': 'ok',
        'earned': earned,
        'race_bonus': race_bonus,
        'speed_rank': speed_rank,
        'is_first': is_first,
        'first_finder_name': first_finder,
        'total_score': int(cur['score']),
        'first_hits': int(cur['first_hits']),
        'game_mode': game_mode,
        'team_names': team_names,
        'team_scores': team_scores,
        'players': sorted(players_out, key=lambda x: (-x['score'], -x['first_hits'], x['name'].lower())),
    })


def defi_play(request, code):
    """Lance exactement les MÊMES questions aléatoires pour tous les camarades de la salle."""
    defi = get_object_or_404(DefiMultijoueur, code_partage__iexact=code)
    pid, pname = _get_player_identity(request)
    if not pname:
        return redirect('defi_detail', code=defi.code_partage)

    _, lobby = _get_lobby_state(defi)
    theme_slug = lobby.get('theme', 'mixte')
    nb_q = max(5, min(20, int(lobby.get('nb_questions', 10))))
    round_num = int(lobby.get('round', 1))
    diff = min(3, max(1, int(getattr(defi.niveau_choisi, 'numero', 1) or 1))) if defi.niveau_choisi else None

    questions_data = sample_quiz_questions(
        theme_slug=theme_slug,
        difficulty=diff,
        count=nb_q,
        seed=f"sdm_defi_{defi.code_partage}_r{round_num}",
    )

    existing = lobby['players'].get(pid, {})
    my_team = existing.get('team') or _assign_default_team(lobby)
    lobby['players'][pid] = {
        'name': pname,
        'status': 'EN_COURS',
        'ready': True,
        'score': 0,
        'q_num': 1,
        'team': my_team,
        'first_hits': 0,
        'answers_count': 0,
        'seen_at': timezone.now().timestamp(),
    }
    _save_lobby_state(defi, lobby)

    return render(request, 'bibliotheque/quiz/defi_play.html', {
        'defi': defi,
        'player_name': pname,
        'round_num': round_num,
        'nb_questions': len(questions_data),
        'game_mode': lobby.get('game_mode', 'duel'),
        'team_names': _default_team_names(lobby.get('team_names')),
        'my_team': my_team,
        'questions_json': json.dumps(questions_data, ensure_ascii=False).replace('</', '<\\/'),
    })


@csrf_exempt
def api_defi_save_score(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            points_client = int(data.get('score', 0))
            code = (data.get('code') or '').strip().upper()
            defi = get_object_or_404(DefiMultijoueur, code_partage__iexact=code)
            pid, pname = _get_player_identity(request)

            _, lobby = _get_lobby_state(defi)
            nb_q = int(lobby.get('nb_questions', 10))
            existing = lobby['players'].get(pid, {})
            srv_cnt = int(existing.get('answers_count') or 0)
            final_score = int(existing.get('score') or 0) if srv_cnt > 0 else points_client
            if srv_cnt > 0:
                final_score = max(final_score, points_client)

            lobby['players'][pid] = {
                'name': pname or 'Joueur SDM',
                'status': 'TERMINE',
                'ready': True,
                'score': final_score,
                'q_num': nb_q,
                'team': existing.get('team') or _assign_default_team(lobby),
                'first_hits': int(existing.get('first_hits') or 0),
                'answers_count': srv_cnt,
                'seen_at': timezone.now().timestamp(),
            }
            _save_lobby_state(defi, lobby)

            if request.user.is_authenticated:
                part, created = ParticipationDefi.objects.get_or_create(
                    defi=defi, utilisateur=request.user, defaults={'score': final_score}
                )
                if not created and final_score > part.score:
                    part.score = final_score
                    part.save(update_fields=['score'])

                score_joueur, _ = ScoreJoueur.objects.get_or_create(utilisateur=request.user)
                score_joueur.points_totaux += final_score
                score_joueur.verifier_niveau()
            else:
                request.session['sdm_guest_quiz_pts'] = int(request.session.get('sdm_guest_quiz_pts', 0)) + final_score

            return JsonResponse({'status': 'success', 'final_score': final_score})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error'}, status=400)


# ── WEB PUSH (VAPID) : NOTIFICATIONS BARRE OS MÊME EN DEHORS DE L'APPLICATION ──
def api_push_vapid_key(request):
    """Retourne la clé publique VAPID pour abonner le Service Worker aux notifications push arrière-plan."""
    try:
        from .webpush_utils import get_or_create_vapid_keys
        pub_key, _ = get_or_create_vapid_keys()
        return JsonResponse({'status': 'ok', 'publicKey': pub_key})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


@csrf_exempt
def api_push_subscribe(request):
    """Enregistre ou met à jour l'abonnement Web Push d'un appareil (invité ou connecté) + préférences & horaires."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST requis'}, status=405)
    try:
        from .models import WebPushSubscription
        data = json.loads(request.body.decode('utf-8') or '{}')
        sub_obj = data.get('subscription') or data
        endpoint = (sub_obj.get('endpoint') or '').strip()
        keys = sub_obj.get('keys') or {}
        p256dh = (keys.get('p256dh') or data.get('p256dh') or '').strip()
        auth_key = (keys.get('auth') or data.get('auth') or '').strip()
        if not endpoint or not p256dh or not auth_key:
            return JsonResponse({'status': 'error', 'message': 'Abonnement push incomplet'}, status=400)

        prefs = data.get('prefs') if isinstance(data.get('prefs'), dict) else {}
        prayers = data.get('prayers') if isinstance(data.get('prayers'), list) else []
        tz_offset = int(data.get('tzOffsetMin', 0) or 0)

        latest_son = Son.objects.order_by('-id').values_list('id', flat=True).first() or 0
        latest_kh = Khassida.objects.order_by('-id').values_list('id', flat=True).first() or 0

        sub, created = WebPushSubscription.objects.get_or_create(
            endpoint=endpoint,
            defaults={
                'user': request.user if request.user.is_authenticated else None,
                'p256dh': p256dh,
                'auth': auth_key,
                'tz_offset_min': tz_offset,
                'prefs_json': prefs,
                'prayers_json': prayers,
                'last_seen_son_id': latest_son,
                'last_seen_khassida_id': latest_kh,
                'is_active': True,
            }
        )
        if not created:
            if request.user.is_authenticated:
                sub.user = request.user
            sub.p256dh = p256dh
            sub.auth = auth_key
            sub.tz_offset_min = tz_offset
            if prefs:
                sub.prefs_json = prefs
            if prayers:
                sub.prayers_json = prayers
            sub.is_active = True
            sub.save()

        return JsonResponse({'status': 'ok', 'created': created, 'id': sub.id})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@csrf_exempt
def api_push_test(request):
    """Envoie un VRAI Web Push serveur (immédiat ou différé de 5s pour tester hors de l'application !)."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'POST requis'}, status=405)
    try:
        import threading
        import time as _time
        from django.db import close_old_connections
        from .models import WebPushSubscription
        from .webpush_utils import send_webpush

        data = json.loads(request.body.decode('utf-8') or '{}')
        endpoint = (data.get('endpoint') or '').strip()
        kind = (data.get('kind') or 'citation').strip()
        delay_sec = max(0, min(20, int(data.get('delaySec', 0) or 0)))

        sub = None
        if endpoint:
            sub = WebPushSubscription.objects.filter(endpoint=endpoint, is_active=True).first()
        if not sub and request.user.is_authenticated:
            sub = WebPushSubscription.objects.filter(user=request.user, is_active=True).first()
        if not sub:
            return JsonResponse({'status': 'no_subscription', 'message': 'Activez d\'abord les notifications push.'}, status=400)

        prefs = sub.prefs_json or {}
        if kind == 'prayer':
            title = '🕌 Heure de la Prière : Takussan (Asr)'
            body = 'Notification push arrière-plan SDM : il est l\'heure de la prière de Takussan.'
            url = '/'
            silent = (prefs.get('prayerSoundMode') == 'silent')
            sound_url = prefs.get('prayerSoundUrl', '')
        elif kind == 'wird':
            title = '📿 Rappel Wird Mahuz (06h30 / 17h00)'
            body = 'Touchez pour ouvrir le compteur sacré du Wird Mahuz et valider votre journée.'
            url = '/wird/mahuz-al-khafif/'
            silent = (prefs.get('soundMode') == 'silent')
            sound_url = prefs.get('reminderSoundUrl', '')
        elif kind == 'son':
            title = '🎧 Nouveau Son disponible sur SDM Mouride'
            body = 'Touchez pour écouter les Khassidas, Coran, Xam-Xam et Wakhtane.'
            url = '/collection/son/'
            silent = (prefs.get('soundMode') == 'silent')
            sound_url = prefs.get('reminderSoundUrl', '')
        else:
            title = '۞ Rappel SDM Mouride (hors application ✓)'
            body = '« La meilleure parure dont l\'homme puisse se parer est la bonne conduite (al-adab). » — Masaalik-ul Jinaan'
            url = '/?tab=spirit&cid=mj_v1089'
            silent = (prefs.get('soundMode') == 'silent')
            sound_url = prefs.get('reminderSoundUrl', '')

        tag = f"sdm-push-test-{kind}-{int(_time.time())}"

        if delay_sec > 0:
            sub_id = sub.id
            def _delayed():
                _time.sleep(delay_sec)
                try:
                    close_old_connections()
                    s_fresh = WebPushSubscription.objects.filter(id=sub_id, is_active=True).first()
                    if s_fresh:
                        send_webpush(s_fresh, title, body, url=url, tag=tag, silent=silent, kind=kind, sound_url=sound_url)
                    close_old_connections()
                except Exception:
                    pass
            threading.Thread(target=_delayed, daemon=True).start()
            return JsonResponse({'status': 'scheduled', 'delaySec': delay_sec})

        ok, detail = send_webpush(sub, title, body, url=url, tag=tag, silent=silent, kind=kind, sound_url=sound_url)
        return JsonResponse({'status': 'sent' if ok else 'failed', 'detail': detail}, status=200 if ok else 502)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)


@csrf_exempt
def api_push_tick(request):
    """Déclenche une vérification immédiate de tous les Web Push programmés (compatible cron externe)."""
    try:
        from .webpush_utils import process_due_webpushes
        res = process_due_webpushes()
        return JsonResponse({'status': 'ok', **res})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


def robots_txt(request):
    """robots.txt pour Google Search Console et l'indexation SEO propre de SDM Mouride."""
    base_url = f"{request.scheme}://{request.get_host()}"
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /api/",
        "Disallow: /proxy-pdf/",
        "Disallow: /proxy-audio/",
        "Disallow: /thumb-pdf/",
        f"Sitemap: {base_url}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


def sitemap_xml(request):
    """sitemap.xml dynamique couvrant toutes les sections publiques de SDM Mouride."""
    from xml.sax.saxutils import escape as xml_escape
    base_url = f"{request.scheme}://{request.get_host()}"
    public_paths = [
        ("/", "1.0", "daily"),
        ("/apprentissage/", "0.9", "daily"),
        ("/masaalik/", "0.9", "weekly"),
        ("/tazawwud/", "0.9", "weekly"),
        ("/nahju/", "0.9", "weekly"),
        ("/nahju/livre/", "0.8", "weekly"),
        ("/collection/khassida/", "0.9", "daily"),
        ("/collection/son/", "0.9", "daily"),
        ("/coran/", "0.9", "weekly"),
        ("/quiz/", "0.8", "weekly"),
        ("/zikr-compteur/", "0.8", "weekly"),
        ("/dolli/", "0.8", "weekly"),
    ]
    urls_xml = []
    for p, prio, freq in public_paths:
        loc = xml_escape(f"{base_url}{p}")
        urls_xml.append(
            f"  <url><loc>{loc}</loc><changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
        )
    for kh_id in Khassida.objects.order_by('-id').values_list('id', flat=True)[:120]:
        loc = xml_escape(f"{base_url}/lire/khassida/{kh_id}/")
        urls_xml.append(
            f"  <url><loc>{loc}</loc><changefreq>monthly</changefreq><priority>0.6</priority></url>"
        )
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls_xml)
        + "\n</urlset>\n"
    )
    return HttpResponse(body, content_type="application/xml; charset=utf-8")


def google_site_verification_file(request, token):
    """Sert automatiquement le fichier HTML de validation Google Search Console."""
    expected = (os.environ.get('GOOGLE_SITE_VERIFICATION_FILE') or '').strip()
    meta_code = (os.environ.get('GOOGLE_SITE_VERIFICATION') or '').strip()
    builtin_tokens = {'21ec32c689efd725'}
    fname = f"google{token}.html"
    if (token in builtin_tokens) or (expected and expected in (fname, token)) or (meta_code and meta_code == token):
        return HttpResponse(f"google-site-verification: {fname}", content_type="text/html; charset=utf-8")
    return HttpResponse("Not configured", status=404)


def api_khassidas_ambient(request):
    """Retourne la liste des Khassidas (favoris en tête) pour les cartes animées d'arrière-plan."""
    fallback_covers = [
        '/static/images/khassida.png',
        '/static/images/audio_thumbs/khassida.jpg',
        '/static/images/sdm_rappels/sdm_parchemin_royal.jpg',
        '/static/images/audio_thumbs/parchemin.jpg',
        '/static/images/mouride.jpg',
    ]
    fav_ids = set()
    if request.user.is_authenticated:
        try:
            kh_ct = ContentType.objects.get_for_model(Khassida)
            fav_ids = set(
                Favori.objects.filter(user=request.user, content_type=kh_ct)
                .values_list('object_id', flat=True)
            )
        except Exception:
            fav_ids = set()

    items = []
    try:
        qs = list(Khassida.objects.order_by('-id')[:120])
        for idx, kh in enumerate(qs):
            cover_url = ''
            try:
                if kh.image_couverture and getattr(kh.image_couverture, 'name', ''):
                    cover_url = kh.image_couverture.url
            except Exception:
                cover_url = ''
            if not cover_url or '/raw/upload/' in cover_url:
                cover_url = fallback_covers[idx % len(fallback_covers)]
            items.append({
                'id': kh.id,
                'titre': kh.clean_titre_display(),
                'auteur': (kh.auteur or 'Cheikh Ahmadou Bamba').strip(),
                'cover_url': cover_url,
                'is_fav': kh.id in fav_ids,
            })
        items.sort(key=lambda x: (0 if x['is_fav'] else 1, -x['id']))
    except Exception:
        items = []

    return JsonResponse({
        'items': items,
        'favorite_ids': sorted(fav_ids),
    })


def assetlinks_json(request):
    """Fichier Digital Asset Links (/.well-known/assetlinks.json) pour Google Play Store (TWA)."""
    pkg = (os.environ.get('ANDROID_TWA_PACKAGE') or 'com.sdmmouride.app').strip()
    raw_sha = (os.environ.get('ANDROID_TWA_SHA256') or '').strip()
    fps = [x.strip() for x in raw_sha.split(',') if x.strip()]
    payload = [{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {
            "namespace": "android_app",
            "package_name": pkg,
            "sha256_cert_fingerprints": fps,
        }
    }]
    return JsonResponse(payload, safe=False)


def _hijri_to_gregorian(h_year, h_month, h_day):
    """Conversion arithmétique standard Hégirien (tabular) -> Grégorien."""
    import datetime
    jd = int((11 * h_year + 3) / 30) + 354 * h_year + 30 * h_month - int((h_month - 1) / 2) + h_day + 1948440 - 385
    l = jd + 68569
    n = int((4 * l) / 146097)
    l = l - int((146097 * n + 3) / 4)
    i = int((4000 * (l + 1)) / 1461001)
    l = l - int((1461 * i) / 4) + 31
    j = int((80 * l) / 2447)
    day = l - int((2447 * j) / 80)
    l = int(j / 11)
    month = j + 2 - 12 * l
    year = 100 * (n - 49) + i + l
    return datetime.date(year, month, day)


def _approx_hijri_year(today):
    return int((today.year - 622) * 33 / 32) + 1


def _next_hijri_occurrence(h_month, h_day):
    import datetime
    today = datetime.date.today()
    hy = _approx_hijri_year(today)
    candidates = []
    for y in (hy - 1, hy, hy + 1, hy + 2):
        try:
            d = _hijri_to_gregorian(y, h_month, h_day)
            if d >= today:
                candidates.append((d, y))
        except Exception:
            pass
    if candidates:
        return min(candidates, key=lambda x: x[0])
    return _hijri_to_gregorian(hy, h_month, h_day), hy


def calendrier_mouride(request):
    """Calendrier Musulman & Programmes Mourides (Agenda réel par mois hégirien)."""
    import datetime
    import json
    today = datetime.date.today()
    months_fr = ('', 'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin',
                 'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre')

    # Dates hégiriennes vérifiées (mois 1..12, jour 1..30)
    specs = [
        ('nouvel-an-hegirien', 'islam', 'Nouvel An Hégirien (1er Muharram)', 1, 1, '1er Muharram',
         'Premier jour de l’année hégirienne.',
         '/static/images/sdm_rappels/sdm_touba_emerald.jpg', 'Jour Islamique', '#10B981'),
        ('tamkharit-achoura', 'islam', 'Tamkharit (Achoura)', 1, 10, '10 Muharram',
         'Jour béni d’Achoura : jeûne recommandé, prières et partage.',
         '/static/images/sdm_rappels/sdm_kaaba_or.jpg', 'Jour Islamique', '#10B981'),
        ('magal-darou-khoudoss', 'mouride', 'Magal de Darou Khoudoss (Serigne Modou Moustapha Mbacké)', 1, 20, '19–20 Muharram',
         'Commémoration du rappel à Dieu de Cheikh Ahmadou Bamba, instaurée par Serigne Modou Moustapha Mbacké.',
         '/static/images/serignes/serigne_modou_moustapha.jpg', 'Programme Mouride', '#D4AF37'),
        ('magal-touba', 'mouride', 'Grand Magal de Touba', 2, 18, '18 Safar',
         'Commémoration du départ en exil de Cheikh Ahmadou Bamba (Serigne Touba).',
         '/static/images/serigne_touba_splash.jpg', 'Programme Mouride', '#D4AF37'),
        ('gamou-mawlid', 'islam', 'Gamou (Mawlid al-Nabi ﷺ)', 3, 12, '12 Rabi’ al-Awwal',
         'Célébration de la naissance du Prophète Muhammad ﷺ.',
         '/static/images/sdm_rappels/sdm_nuit_medine.jpg', 'Jour Islamique', '#10B981'),
        ('magal-porokhane', 'mouride', 'Magal de Porokhane (Sokhna Mame Diarra Bousso)', 7, 18, '18 Rajab',
         'Hommage annuel à Sokhna Mame Diarra Bousso à Porokhane.',
         '/static/images/mosque_touba.png', 'Programme Mouride', '#D4AF37'),
        ('kazu-rajab', 'mouride', 'Kazu Rajab · Magal de Serigne Fallou Mbacké', 7, 27, '27 Rajab',
         'Magal de Serigne Fallou Mbacké (et nuit d’Al-Isrâ wal-Mi’râj).',
         '/static/images/serignes/serigne_fallou.jpg', 'Programme Mouride', '#D4AF37'),
        ('debut-ramadan', 'islam', 'Début du Ramadan', 9, 1, '1 Ramadan',
         'Entrée dans le mois sacré du jeûne et du Coran.',
         '/static/images/sdm_rappels/sdm_nuit_medine.jpg', 'Jour Islamique', '#10B981'),
        ('laylatul-qadr', 'islam', 'Laylatul Qadr (Nuit du Destin)', 9, 27, '27 Ramadan',
         'Nuit meilleure que mille mois — veillée de Coran, Khassidas et invocations.',
         '/static/images/sdm_rappels/sdm_touba_emerald.jpg', 'Jour Islamique', '#10B981'),
        ('korite-aid-fitr', 'islam', 'Korité (Aïd al-Fitr)', 10, 1, '1 Chawwâl',
         'Fête de la rupture du jeûne du Ramadan.',
         '/static/images/sdm_rappels/sdm_firdaws_jade.jpg', 'Jour Islamique', '#10B981'),
        ('tabaski-aid-adha', 'islam', 'Tabaski (Aïd al-Adha)', 12, 10, '10 Dhoul Hijja',
         'Grande fête du sacrifice et prière de l’Aïd.',
         '/static/images/sdm_rappels/sdm_kaaba_or.jpg', 'Jour Islamique', '#10B981'),
    ]

    events = []
    for slug, cat, titre, hm, hd, hijri_lbl, desc, img, badge, color in specs:
        gdate, hy = _next_hijri_occurrence(hm, hd)
        days_left = (gdate - today).days
        if days_left == 0:
            cd_lbl = "Aujourd'hui !"
        elif days_left == 1:
            cd_lbl = "Demain (J-1)"
        else:
            cd_lbl = f"Dans {days_left} jours (J-{days_left})"
        events.append({
            'slug': slug,
            'categorie': cat,
            'titre': titre,
            'h_month': hm,
            'h_day': hd,
            'date_hijri': f"{hijri_lbl} {hy} H",
            'date_greg': f"~{gdate.day} {months_fr[gdate.month]} {gdate.year}",
            'days_left': days_left,
            'countdown_label': cd_lbl,
            'description': desc,
            'image': img,
            'badge': badge,
            'color': color,
        })

    events.sort(key=lambda e: e['days_left'])
    return render(request, 'bibliotheque/calendrier.html', {
        'events': events,
        'events_json': json.dumps(events, ensure_ascii=False),
    })


# ── TAZAWWUDU-Ç-ÇIGHÂR VIEWS (importé de tazawwud_views) ──
from .tazawwud_views import (
    tazawwud_home, tazawwud_dashboard, tazawwud_module, tazawwud_lecon,
    tazawwud_quiz, tazawwud_revision, tazawwud_entrainement,
    tazawwud_recharger_vies, api_tazawwud_reponse, api_tazawwud_save_score,
    tazawwud_initier_paiement, tazawwud_paiement_callback, tazawwud_paiement_webhook,
    tazawwud_paiement_simulation, tazawwud_compagnons, api_tazawwud_ajouter_compagnon,
    api_tazawwud_repondre_compagnon, tazawwud_toggle_visibilite, tazawwud_classement_hebdo,
    tazawwud_creer_defi, tazawwud_jouer_defi
)
