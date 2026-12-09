from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
import re
import tempfile
import unicodedata
import fitz  # PyMuPDF

from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import DolliRecueil, Favori, Khassida, Son
from .views import _get_pdf_bytes_cached, _user_is_premium

MAX_DOLLI_ITEMS = 30
MAX_REPS_PER_ITEM = 100
MAX_TOTAL_PAGES = 1800
VALID_DIVIDER_MODES = {'section', 'each', 'none'}
VALID_OUTPUT_MODES = {'download', 'inline'}

DEFAULT_AUTHOR_LABEL = 'Cheikh Ahmadou Bamba (KLM)'


def _get_khassida_catalog_compact():
    """Retourne le catalogue compact [id, titre, auteur, est_premium, cover] en réutilisant le cache existant."""
    from .models import clean_khassida_title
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
            clean_t = clean_khassida_title(kh.titre, getattr(kh.fichier_pdf, 'name', ''), kh.id)
            compact_kh.append([
                kh.id,
                clean_t,
                kh.auteur or DEFAULT_AUTHOR_LABEL,
                1 if getattr(kh, 'est_premium', False) else 0,
                cover,
            ])
        cache.set('sdm_khassidas_list_v2', compact_kh, 300)
    return compact_kh


def _safe_pdf_text(text):
    """Normalise une chaîne pour le rendu propre avec les polices PDF Base-14 (WinAnsi)."""
    if text is None:
        return ''
    s = str(text)
    replacements = {
        '\u2018': "'",
        '\u2019': "'",
        '\u201c': '"',
        '\u201d': '"',
        '\u2013': '-',
        '\u2014': '-',
        '\u2026': '...',
        '\u2192': '->',
        '\u2022': '-',
        '\u00a0': ' ',
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    s = re.sub(r'\s+', ' ', s).strip()
    return s.encode('cp1252', 'replace').decode('cp1252')


def _safe_filename(title):
    """Produit un nom de fichier PDF propre sans caractères invalides."""
    normalized = unicodedata.normalize('NFKD', title or 'Dolli_Khassidas')
    ascii_only = normalized.encode('ascii', 'ignore').decode('ascii')
    cleaned = re.sub(r'[^A-Za-z0-9_-]+', '_', ascii_only).strip('_')
    return (cleaned[:60] or 'Dolli_Khassidas') + '.pdf'


def _draw_page_frame(page):
    """Dessine le cadre parchemin / émeraude / or sur une page A4 générée."""
    w, h = page.rect.width, page.rect.height
    emerald = (0.025, 0.16, 0.10)
    gold = (0.83, 0.68, 0.21)
    parchment = (0.985, 0.968, 0.93)

    page.draw_rect(fitz.Rect(0, 0, w, h), color=parchment, fill=parchment)
    page.draw_rect(fitz.Rect(22, 22, w - 22, h - 22), color=gold, width=1.4)
    page.draw_rect(fitz.Rect(28, 28, w - 28, h - 28), color=emerald, width=0.6)


def _draw_cover_pages(out_doc, title, plan_rows, total_pdf_pages):
    """Génère la page de garde Dolli et le sommaire détaillé (multi-pages si nécessaire)."""
    emerald = (0.025, 0.16, 0.10)
    emerald_mid = (0.06, 0.34, 0.22)
    gold = (0.83, 0.68, 0.21)
    ink = (0.10, 0.12, 0.11)
    muted = (0.36, 0.38, 0.36)
    row_alt = (0.94, 0.91, 0.85)
    white = (1.0, 1.0, 1.0)

    total_reps = sum(r['reps'] for r in plan_rows)
    first_page_capacity = 14
    extra_page_capacity = 22

    chunks = [plan_rows[:first_page_capacity]]
    idx = first_page_capacity
    while idx < len(plan_rows):
        chunks.append(plan_rows[idx:idx + extra_page_capacity])
        idx += extra_page_capacity

    created = 0
    for chunk_idx, chunk in enumerate(chunks):
        page = out_doc.new_page(width=595, height=842)
        created += 1
        _draw_page_frame(page)

        if chunk_idx == 0:
            header_rect = fitz.Rect(28, 28, 567, 206)
            page.draw_rect(header_rect, color=emerald, fill=emerald)
            page.draw_line(fitz.Point(28, 206), fitz.Point(567, 206), color=gold, width=2.2)

            page.insert_text(
                fitz.Point(48, 62),
                'SDM MOURIDE  -  DOLLI (FUSION & REPETITIONS)',
                fontsize=9.5,
                fontname='hebo',
                color=gold,
            )
            page.insert_textbox(
                fitz.Rect(48, 76, 547, 144),
                _safe_pdf_text(title),
                fontsize=22,
                fontname='hebo',
                color=white,
                align=fitz.TEXT_ALIGN_LEFT,
            )
            page.insert_text(
                fitz.Point(48, 166),
                _safe_pdf_text(DEFAULT_AUTHOR_LABEL + "  -  Recueil d'apprentissage personnalise"),
                fontsize=10.5,
                fontname='helv',
                color=(0.86, 0.94, 0.90),
            )

            stats = [
                ('KHASSIDAS', str(len(plan_rows))),
                ('REPETITIONS TOTALES', f'{total_reps}x'),
                ('TOTAL PAGES', str(total_pdf_pages)),
            ]
            box_w = 160
            gap = 15
            start_x = 42
            for s_i, (s_lbl, s_val) in enumerate(stats):
                bx0 = start_x + s_i * (box_w + gap)
                rect = fitz.Rect(bx0, 224, bx0 + box_w, 278)
                page.draw_rect(rect, color=gold, fill=white, width=0.9)
                page.insert_text(fitz.Point(bx0 + 12, 243), s_lbl, fontsize=7.5, fontname='hebo', color=muted)
                page.insert_text(fitz.Point(bx0 + 12, 267), s_val, fontsize=16, fontname='hebo', color=emerald_mid)

            y = 302
            page.insert_text(fitz.Point(42, y), 'SOMMAIRE DU RECUEIL DOLLI', fontsize=11, fontname='hebo', color=emerald)
            y += 14
        else:
            page.insert_text(
                fitz.Point(42, 58),
                _safe_pdf_text(f'{title}  -  Sommaire (suite)'),
                fontsize=12,
                fontname='hebo',
                color=emerald,
            )
            y = 76

        th = fitz.Rect(42, y, 553, y + 24)
        page.draw_rect(th, color=emerald_mid, fill=emerald_mid)
        page.insert_text(fitz.Point(50, y + 15), '#', fontsize=8.5, fontname='hebo', color=gold)
        page.insert_text(fitz.Point(76, y + 15), 'KHASSIDA', fontsize=8.5, fontname='hebo', color=white)
        page.insert_text(fitz.Point(378, y + 15), 'REPET.', fontsize=8.5, fontname='hebo', color=white)
        page.insert_text(fitz.Point(442, y + 15), 'PAGES/EX.', fontsize=8.5, fontname='hebo', color=white)
        page.insert_text(fitz.Point(505, y + 15), 'TOTAL', fontsize=8.5, fontname='hebo', color=gold)
        y += 26

        row_h = 28
        for item in chunk:
            if item['order'] % 2 == 0:
                page.draw_rect(fitz.Rect(42, y, 553, y + row_h), color=row_alt, fill=row_alt)
            page.draw_line(fitz.Point(42, y + row_h), fitz.Point(553, y + row_h), color=(0.82, 0.78, 0.70), width=0.5)

            short_title = _safe_pdf_text(item['titre'])
            if len(short_title) > 48:
                short_title = short_title[:45] + '...'

            page.insert_text(fitz.Point(50, y + 18), str(item['order']), fontsize=9.5, fontname='hebo', color=emerald_mid)
            page.insert_text(fitz.Point(76, y + 18), short_title, fontsize=9.5, fontname='helv', color=ink)
            page.insert_text(fitz.Point(382, y + 18), f"{item['reps']}x", fontsize=9.5, fontname='hebo', color=emerald)
            page.insert_text(fitz.Point(452, y + 18), str(item['src_pages']), fontsize=9, fontname='helv', color=muted)
            page.insert_text(fitz.Point(508, y + 18), str(item['src_pages'] * item['reps']), fontsize=9.5, fontname='hebo', color=ink)
            y += row_h

        page.insert_text(
            fitz.Point(42, 804),
            _safe_pdf_text('Application SDM Mouride - Outil Dolli de memorisation et revision des Khassidas'),
            fontsize=8,
            fontname='helv',
            color=muted,
        )

    return created


def _draw_divider_page(out_doc, order_num, total_items, titre, auteur, rep_num, rep_total, divider_mode):
    """Insère une page intercalaire élégante indiquant le Khassida et la répétition en cours."""
    emerald = (0.025, 0.16, 0.10)
    emerald_mid = (0.06, 0.34, 0.22)
    gold = (0.83, 0.68, 0.21)
    ink = (0.10, 0.12, 0.11)
    muted = (0.36, 0.38, 0.36)
    white = (1.0, 1.0, 1.0)

    page = out_doc.new_page(width=595, height=842)
    _draw_page_frame(page)

    badge_rect = fitz.Rect(157, 175, 438, 206)
    page.draw_rect(badge_rect, color=emerald, fill=emerald)
    page.insert_textbox(
        fitz.Rect(157, 183, 438, 205),
        f'DOLLI  -  KHASSIDA {order_num} / {total_items}',
        fontsize=10.5,
        fontname='hebo',
        color=gold,
        align=fitz.TEXT_ALIGN_CENTER,
    )

    page.insert_textbox(
        fitz.Rect(58, 248, 537, 390),
        _safe_pdf_text(titre),
        fontsize=25,
        fontname='hebo',
        color=ink,
        align=fitz.TEXT_ALIGN_CENTER,
    )

    page.insert_textbox(
        fitz.Rect(70, 398, 525, 432),
        _safe_pdf_text(auteur or DEFAULT_AUTHOR_LABEL),
        fontsize=12.5,
        fontname='helv',
        color=emerald_mid,
        align=fitz.TEXT_ALIGN_CENTER,
    )

    card_rect = fitz.Rect(118, 466, 477, 578)
    page.draw_rect(card_rect, color=gold, fill=white, width=1.4)

    if divider_mode == 'each':
        rep_title = f'REPETITION {rep_num} SUR {rep_total}'
        rep_sub = 'Lecture consecutive pour memorisation'
    else:
        rep_title = f'{rep_total} REPETITION(S) CONSECUTIVE(S)' if rep_total > 1 else 'LECTURE SIMPLE (1x)'
        rep_sub = 'Toutes les repetitions suivent ci-apres dans ce chapitre'

    page.insert_textbox(
        fitz.Rect(130, 488, 465, 522),
        rep_title,
        fontsize=16,
        fontname='hebo',
        color=emerald,
        align=fitz.TEXT_ALIGN_CENTER,
    )
    page.insert_textbox(
        fitz.Rect(130, 524, 465, 550),
        rep_sub,
        fontsize=9.5,
        fontname='helv',
        color=muted,
        align=fitz.TEXT_ALIGN_CENTER,
    )

    if divider_mode == 'each' and rep_total > 0:
        bar_bg = fitz.Rect(156, 554, 439, 563)
        page.draw_rect(bar_bg, color=(0.88, 0.85, 0.78), fill=(0.88, 0.85, 0.78))
        ratio = max(0.04, min(1.0, float(rep_num) / float(rep_total)))
        bar_fg = fitz.Rect(156, 554, 156 + (283 * ratio), 563)
        page.draw_rect(bar_fg, color=emerald_mid, fill=emerald_mid)


def _validate_items_and_options(raw_data):
    """Valide une configuration de recueil Dolli (items, titre, include_cover, divider_mode, output_mode)."""
    if not isinstance(raw_data, dict):
        raise ValueError('Requête invalide.')

    raw_items = raw_data.get('items')
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError('Sélectionnez au moins un Khassida dans votre Dolli.')
    if len(raw_items) > MAX_DOLLI_ITEMS:
        raise ValueError(f'Maximum {MAX_DOLLI_ITEMS} Khassidas par recueil Dolli.')

    cleaned_items = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            raise ValueError('Format de sélection invalide.')
        try:
            kh_id = int(entry.get('id'))
            reps = int(entry.get('reps', 1))
        except (TypeError, ValueError):
            raise ValueError('Identifiant ou nombre de répétitions invalide.')
        if kh_id <= 0:
            raise ValueError('Identifiant de Khassida invalide.')
        if reps < 1 or reps > MAX_REPS_PER_ITEM:
            raise ValueError(f'Le nombre de répétitions doit être compris entre 1 et {MAX_REPS_PER_ITEM}.')
        cleaned_items.append({'id': kh_id, 'reps': reps})

    title = str(raw_data.get('title') or raw_data.get('titre') or 'Mon Programme Dolli').strip()[:90] or 'Mon Programme Dolli'
    include_cover = bool(raw_data.get('include_cover', True))

    divider_mode = str(raw_data.get('divider_mode') or 'section').strip().lower()
    if divider_mode not in VALID_DIVIDER_MODES:
        divider_mode = 'section'

    output_mode = str(raw_data.get('output_mode') or 'download').strip().lower()
    if output_mode not in VALID_OUTPUT_MODES:
        output_mode = 'download'

    return {
        'title': title,
        'include_cover': include_cover,
        'divider_mode': divider_mode,
        'output_mode': output_mode,
        'items': cleaned_items,
    }


def _assemble_dolli_pdf(user, cfg):
    """Assemble le PDF Dolli complet en mémoire. Retourne (pdf_bytes, total_pages, error_tuple_or_None)."""
    unique_ids = list(dict.fromkeys(item['id'] for item in cfg['items']))
    kh_map = {kh.id: kh for kh in Khassida.objects.filter(id__in=unique_ids)}

    missing_ids = [kid for kid in unique_ids if kid not in kh_map]
    if missing_ids:
        return None, 0, (404, {'ok': False, 'error': f'Khassida introuvable (ID {missing_ids[0]}).'})

    is_premium = _user_is_premium(user)
    for kid in unique_ids:
        kh = kh_map[kid]
        if getattr(kh, 'est_premium', False) and not is_premium:
            return None, 0, (403, {
                'ok': False,
                'requires_premium': True,
                'error': f'Le Khassida « {kh.titre} » est réservé aux membres SDM Premium.',
            })

    src_docs = {}
    out_doc = None
    try:
        raw_pdf_map = {}
        if len(unique_ids) > 1:
            with ThreadPoolExecutor(max_workers=min(6, len(unique_ids))) as pool:
                future_to_kid = {
                    pool.submit(_get_pdf_bytes_cached, 'khassida', kh_map[kid]): kid
                    for kid in unique_ids
                }
                for fut, kid in future_to_kid.items():
                    raw_pdf_map[kid] = fut.result()
        elif unique_ids:
            kid0 = unique_ids[0]
            raw_pdf_map[kid0] = _get_pdf_bytes_cached('khassida', kh_map[kid0])

        for kid in unique_ids:
            kh = kh_map[kid]
            raw_pdf = raw_pdf_map.get(kid)
            if not raw_pdf:
                return None, 0, (502, {
                    'ok': False,
                    'error': f'Impossible de récupérer le fichier PDF de « {kh.titre} ». Veuillez réessayer.',
                })
            try:
                doc = fitz.open(stream=raw_pdf, filetype='pdf')
            except Exception:
                return None, 0, (422, {
                    'ok': False,
                    'error': f'Le fichier PDF de « {kh.titre} » semble corrompu ou illisible.',
                })
            if doc.page_count <= 0:
                doc.close()
                return None, 0, (422, {
                    'ok': False,
                    'error': f'Le fichier PDF de « {kh.titre} » ne contient aucune page.',
                })
            src_docs[kid] = doc

        plan_rows = []
        content_pages = 0
        divider_pages = 0
        for idx, entry in enumerate(cfg['items'], start=1):
            kh = kh_map[entry['id']]
            src_pages = src_docs[entry['id']].page_count
            reps = entry['reps']
            content_pages += src_pages * reps
            if cfg['divider_mode'] == 'section':
                divider_pages += 1
            elif cfg['divider_mode'] == 'each':
                divider_pages += reps
            plan_rows.append({
                'order': idx,
                'id': kh.id,
                'titre': kh.titre or 'Khassida',
                'auteur': kh.auteur or DEFAULT_AUTHOR_LABEL,
                'reps': reps,
                'src_pages': src_pages,
            })

        cover_pages = 0
        if cfg['include_cover']:
            cover_pages = 1 if len(plan_rows) <= 14 else (1 + math.ceil((len(plan_rows) - 14) / 22))

        estimated_total_pages = cover_pages + divider_pages + content_pages
        if estimated_total_pages > MAX_TOTAL_PAGES:
            return None, 0, (400, {
                'ok': False,
                'error': (
                    f'Le PDF demandé ferait {estimated_total_pages} pages (limite {MAX_TOTAL_PAGES} pages pour garder une lecture fluide). '
                    f'Réduisez le nombre de répétitions ou scindez en 2 recueils Dolli.'
                ),
            })

        out_doc = fitz.open()
        toc = []

        if cfg['include_cover']:
            _draw_cover_pages(out_doc, cfg['title'], plan_rows, estimated_total_pages)
            toc.append([1, _safe_pdf_text(f"Sommaire - {cfg['title']}"), 1])

        total_items = len(plan_rows)
        for row in plan_rows:
            src_doc = src_docs[row['id']]
            reps = row['reps']
            has_section_parent = False

            if cfg['divider_mode'] == 'section':
                _draw_divider_page(
                    out_doc,
                    order_num=row['order'],
                    total_items=total_items,
                    titre=row['titre'],
                    auteur=row['auteur'],
                    rep_num=1,
                    rep_total=reps,
                    divider_mode='section',
                )
                toc.append([1, _safe_pdf_text(f"{row['order']}. {row['titre']} ({reps}x)"), out_doc.page_count])
                has_section_parent = True

            for rep_idx in range(1, reps + 1):
                if cfg['divider_mode'] == 'each':
                    _draw_divider_page(
                        out_doc,
                        order_num=row['order'],
                        total_items=total_items,
                        titre=row['titre'],
                        auteur=row['auteur'],
                        rep_num=rep_idx,
                        rep_total=reps,
                        divider_mode='each',
                    )
                    toc.append([1, _safe_pdf_text(f"{row['order']}. {row['titre']} - Rep. {rep_idx}/{reps}"), out_doc.page_count])
                else:
                    lvl = 2 if has_section_parent else 1
                    label = (
                        f"Repetition {rep_idx}/{reps}"
                        if has_section_parent
                        else f"{row['order']}. {row['titre']} ({rep_idx}/{reps})"
                    )
                    toc.append([lvl, _safe_pdf_text(label), out_doc.page_count + 1])

                out_doc.insert_pdf(src_doc)

        if toc:
            try:
                out_doc.set_toc(toc)
            except Exception:
                pass

        out_doc.set_metadata({
            'title': _safe_pdf_text(cfg['title']),
            'author': DEFAULT_AUTHOR_LABEL,
            'subject': 'Recueil Dolli SDM Mouride',
            'creator': 'SDM Mouride - Dolli',
        })
        pdf_bytes = out_doc.tobytes(garbage=4, deflate=True)
        total_out_pages = out_doc.page_count
        return pdf_bytes, total_out_pages, None
    finally:
        if out_doc is not None:
            try:
                out_doc.close()
            except Exception:
                pass
        for d in src_docs.values():
            try:
                d.close()
            except Exception:
                pass


def _serialize_recueil(recueil):
    """Sérialise un DolliRecueil DB pour le frontend."""
    items = []
    total_reps = 0
    for it in (recueil.items_json or []):
        if isinstance(it, dict) and it.get('id'):
            reps = max(1, min(MAX_REPS_PER_ITEM, int(it.get('reps') or 1)))
            total_reps += reps
            items.append({
                'id': int(it['id']),
                'titre': str(it.get('titre') or 'Khassida'),
                'reps': reps,
                'proxyUrl': reverse('proxy_pdf', args=['khassida', int(it['id'])]),
            })
    return {
        'dbId': recueil.id,
        'title': recueil.titre,
        'includeCover': bool(recueil.include_cover),
        'dividerMode': recueil.divider_mode,
        'lastPage': int(recueil.derniere_page or 1),
        'totalReps': total_reps,
        'items': items,
        'readUrl': reverse('dolli_lecteur', args=[recueil.id]),
        'pdfUrl': reverse('api_dolli_recueil_pdf', args=[recueil.id]),
        'updatedAt': recueil.date_modification.isoformat() if recueil.date_modification else '',
    }


def _dolli_cache_path(recueil):
    sig_src = json.dumps({
        't': recueil.titre,
        'i': recueil.items_json,
        'c': recueil.include_cover,
        'd': recueil.divider_mode,
    }, sort_keys=True, ensure_ascii=False)
    sig = hashlib.sha1(sig_src.encode('utf-8')).hexdigest()[:12]
    cdir = os.path.join(tempfile.gettempdir(), 'sdm_dolli_cache')
    os.makedirs(cdir, exist_ok=True)
    return os.path.join(cdir, f"recueil_{recueil.id}_{sig}.pdf")


def dolli_home(request):
    """Catégorie Dolli : composer, enregistrer dans Mes Dollis, lire en continu ou télécharger en PDF."""
    compact_kh = _get_khassida_catalog_compact()

    favoris_ids = []
    db_recueils = []
    if request.user.is_authenticated:
        try:
            kh_ct = ContentType.objects.get_for_model(Khassida)
            favoris_ids = list(
                Favori.objects.filter(user=request.user, content_type=kh_ct).values_list('object_id', flat=True)
            )
        except Exception:
            favoris_ids = []
        try:
            db_recueils = [
                _serialize_recueil(r)
                for r in DolliRecueil.objects.filter(user=request.user)[:30]
            ]
        except Exception:
            db_recueils = []

    preselect_id = None
    raw_add = request.GET.get('add', '').strip()
    if raw_add.isdigit():
        preselect_id = int(raw_add)

    load_id = None
    raw_edit = request.GET.get('edit', '').strip()
    if raw_edit.isdigit():
        load_id = int(raw_edit)

    return render(request, 'bibliotheque/dolli/home.html', {
        'khassidas_json': json.dumps(compact_kh, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'),
        'db_recueils_json': json.dumps(db_recueils, ensure_ascii=False).replace('</', '<\\/'),
        'total_khassidas': len(compact_kh),
        'favoris_ids_json': json.dumps(favoris_ids),
        'user_is_premium': _user_is_premium(request.user),
        'preselect_id': preselect_id,
        'load_recueil_id': load_id,
        'max_dolli_items': MAX_DOLLI_ITEMS,
        'max_reps_per_item': MAX_REPS_PER_ITEM,
        'max_total_pages': MAX_TOTAL_PAGES,
    })


@csrf_exempt
def api_dolli_recueils(request):
    """Liste (GET) ou crée/met à jour (POST) les recueils Dolli en base de données."""
    if not request.user.is_authenticated:
        return JsonResponse({
            'ok': False,
            'auth_required': True,
            'error': 'Connectez-vous pour synchroniser Mes Dollis sur tous vos appareils.',
            'recueils': [],
        }, status=200 if request.method == 'GET' else 401)

    if request.method == 'GET':
        rows = [_serialize_recueil(r) for r in DolliRecueil.objects.filter(user=request.user)[:30]]
        return JsonResponse({'ok': True, 'recueils': rows})

    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'Méthode non autorisée.'}, status=405)

    try:
        raw_data = json.loads((request.body or b'').decode('utf-8') or '{}')
        cfg = _validate_items_and_options(raw_data)
    except (ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({'ok': False, 'error': str(exc)}, status=400)

    kh_ids = [it['id'] for it in cfg['items']]
    titres_map = dict(Khassida.objects.filter(id__in=kh_ids).values_list('id', 'titre'))
    missing = [kid for kid in kh_ids if kid not in titres_map]
    if missing:
        return JsonResponse({'ok': False, 'error': f'Khassida introuvable (ID {missing[0]}).'}, status=404)

    enriched_items = [
        {'id': it['id'], 'titre': titres_map[it['id']], 'reps': it['reps']}
        for it in cfg['items']
    ]

    db_id = raw_data.get('dbId') or raw_data.get('id')
    recueil = None
    if db_id:
        try:
            recueil = DolliRecueil.objects.filter(id=int(db_id), user=request.user).first()
        except (TypeError, ValueError):
            recueil = None
    if not recueil:
        recueil = DolliRecueil.objects.filter(user=request.user, titre__iexact=cfg['title']).first()

    if recueil:
        recueil.titre = cfg['title']
        recueil.items_json = enriched_items
        recueil.include_cover = cfg['include_cover']
        recueil.divider_mode = cfg['divider_mode']
        recueil.save()
    else:
        recueil = DolliRecueil.objects.create(
            user=request.user,
            titre=cfg['title'],
            items_json=enriched_items,
            include_cover=cfg['include_cover'],
            divider_mode=cfg['divider_mode'],
        )

    return JsonResponse({'ok': True, 'recueil': _serialize_recueil(recueil)})


@csrf_exempt
@require_POST
def api_dolli_delete_recueil(request, recueil_id):
    """Supprime un recueil Dolli appartenant à l'utilisateur."""
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'error': 'Connexion requise.'}, status=401)
    recueil = get_object_or_404(DolliRecueil, id=recueil_id, user=request.user)
    cpath = _dolli_cache_path(recueil)
    recueil.delete()
    if os.path.exists(cpath):
        try:
            os.remove(cpath)
        except Exception:
            pass
    return JsonResponse({'ok': True})


@csrf_exempt
@require_POST
def api_dolli_save_progress(request, recueil_id):
    """Enregistre la dernière page lue dans le lecteur continu Dolli."""
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False}, status=401)
    recueil = get_object_or_404(DolliRecueil, id=recueil_id, user=request.user)
    try:
        data = json.loads((request.body or b'').decode('utf-8') or '{}')
        page = max(1, int(data.get('page') or 1))
        recueil.derniere_page = page
        recueil.save(update_fields=['derniere_page', 'date_modification'])
        return JsonResponse({'ok': True, 'page': page})
    except Exception:
        return JsonResponse({'ok': False}, status=400)


@login_required(login_url='/login/')
def dolli_lecteur(request, recueil_id):
    """Lecteur continu intégré (PDF.js) pour lire son recueil Dolli directement dans l'application."""
    if request.user.is_superuser:
        recueil = get_object_or_404(DolliRecueil, id=recueil_id)
    else:
        recueil = get_object_or_404(DolliRecueil, id=recueil_id, user=request.user)

    sons = Son.objects.only('id', 'titre', 'auteur_voix', 'categorie', 'lien_audio_externe', 'fichier_audio').order_by('-date_ajout')[:60]
    ser = _serialize_recueil(recueil)

    kh_ids = [it['id'] for it in ser['items']]
    kh_info = {
        k.id: {
            'auteur': k.auteur or DEFAULT_AUTHOR_LABEL,
            'estPremium': bool(getattr(k, 'est_premium', False)),
        }
        for k in Khassida.objects.filter(id__in=kh_ids).only('id', 'auteur', 'est_premium')
    }
    user_is_premium = _user_is_premium(request.user)
    premium_blocked = any(
        (kh_info.get(it['id']) or {}).get('estPremium') and not user_is_premium
        for it in ser['items']
    )
    if premium_blocked:
        return render(request, 'bibliotheque/premium_required.html', {'contenu_titre': recueil.titre}, status=403)

    for it in ser['items']:
        info = kh_info.get(it['id']) or {}
        it['auteur'] = info.get('auteur', DEFAULT_AUTHOR_LABEL)
        it['estPremium'] = bool(info.get('estPremium', False))

    return render(request, 'bibliotheque/dolli/lecteur.html', {
        'recueil': recueil,
        'recueil_json': json.dumps(ser, ensure_ascii=False).replace('</', '<\\/'),
        'pdf_url': reverse('api_dolli_recueil_pdf', args=[recueil.id]),
        'download_url': reverse('api_dolli_recueil_pdf', args=[recueil.id]) + '?download=1',
        'save_progress_url': reverse('api_dolli_save_progress', args=[recueil.id]),
        'page_reprise': max(1, int(recueil.derniere_page or 1)),
        'total_reps': ser['totalReps'],
        'items_count': len(ser['items']),
        'sons': sons,
    })


@login_required(login_url='/login/')
def api_dolli_recueil_pdf(request, recueil_id):
    """Sert le PDF fusionné d'un DolliRecueil enregistré (avec mise en cache disque)."""
    if request.user.is_superuser:
        recueil = get_object_or_404(DolliRecueil, id=recueil_id)
    else:
        recueil = get_object_or_404(DolliRecueil, id=recueil_id, user=request.user)

    cpath = _dolli_cache_path(recueil)
    pdf_bytes = None
    if os.path.exists(cpath) and os.path.getsize(cpath) > 500:
        try:
            with open(cpath, 'rb') as f:
                pdf_bytes = f.read()
        except Exception:
            pdf_bytes = None

    total_pages = ''
    if pdf_bytes is None:
        try:
            cfg = _validate_items_and_options({
                'title': recueil.titre,
                'include_cover': recueil.include_cover,
                'divider_mode': recueil.divider_mode,
                'items': recueil.items_json,
            })
        except ValueError as exc:
            return JsonResponse({'ok': False, 'error': str(exc)}, status=400)

        pdf_bytes, n_pages, err = _assemble_dolli_pdf(request.user, cfg)
        if err:
            status_code, err_payload = err
            return JsonResponse(err_payload, status=status_code)
        total_pages = str(n_pages)
        try:
            with open(cpath, 'wb') as f:
                f.write(pdf_bytes)
        except Exception:
            pass

    filename = _safe_filename(recueil.titre)
    is_dl = request.GET.get('download') == '1'
    disposition = f'attachment; filename="{filename}"' if is_dl else f'inline; filename="{filename}"'

    resp = HttpResponse(pdf_bytes, content_type='application/pdf')
    resp['Content-Disposition'] = disposition
    resp['Content-Length'] = str(len(pdf_bytes))
    if total_pages:
        resp['X-Dolli-Total-Pages'] = total_pages
    resp['Cache-Control'] = 'private, max-age=3600'
    return resp


@csrf_exempt
@require_POST
def api_dolli_merge_pdf(request):
    """Fusionne les Khassidas sélectionnés à la volée (téléchargement ou lecture directe PDF.js)."""
    try:
        if request.POST.get('payload'):
            raw_data = json.loads(request.POST.get('payload'))
        else:
            body_text = (request.body or b'').decode('utf-8').strip()
            raw_data = json.loads(body_text) if body_text else None
        cfg = _validate_items_and_options(raw_data)
    except (ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({'ok': False, 'error': str(exc)}, status=400)

    pdf_bytes, total_out_pages, err = _assemble_dolli_pdf(request.user, cfg)
    if err:
        status_code, err_payload = err
        return JsonResponse(err_payload, status=status_code)

    filename = _safe_filename(cfg['title'])
    disposition = 'inline' if cfg['output_mode'] == 'inline' else 'attachment'

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'{disposition}; filename="{filename}"'
    response['Content-Length'] = str(len(pdf_bytes))
    response['X-Dolli-Total-Pages'] = str(total_out_pages)
    response['Cache-Control'] = 'no-store'
    return response
