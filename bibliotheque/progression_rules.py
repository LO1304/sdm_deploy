"""
Règles partagées de progression séquentielle pour l'Espace Apprentissage (Xam Xam).

Règle métier uniforme sur Masaalikul Jinaan, Nahju Qadâ'il Hâj et Tazawwudu-ç-Çighâr :
- Note minimale de validation d'un chapitre / d'une leçon : 12 / 20 (>= 60 %).
- Un chapitre ou une leçon suivante reste verrouillé tant que tous les précédents
  n'ont pas été validés avec au moins 12 / 20.
- Les petits tests (Tests de Porte I..IV, Révisions de chapitre Al-Murâja'ah) restent
  verrouillés tant que tous les chapitres correspondants ne sont pas validés à >= 12 / 20.
"""

import datetime
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse


PASS_NOTE_20 = 12.0


def is_staff_preview(request):
    """Retourne True uniquement si un membre du staff demande explicitement ?apercu=1."""
    user = getattr(request, "user", None)
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))
        and request.GET.get("apercu") == "1"
    )


def parse_note_20(entry):
    """Extrait proprement une note /20 numérique depuis un dict de progression."""
    if not isinstance(entry, dict):
        return 0.0
    try:
        return round(float(entry.get("note_20", 0) or 0), 1)
    except (TypeError, ValueError):
        return 0.0


def is_entry_passed(entry):
    """Vérifie qu'une entrée de progression atteint au moins la moyenne requise (12/20)."""
    return parse_note_20(entry) >= PASS_NOTE_20


def build_sequential_curriculum_state(portes, prog, staff_preview=False):
    """
    Calcule l'état séquentiel de verrouillage et de maîtrise pour un parcours structuré
    en Portes -> Chapitres (Masaalikul Jinaan, Nahju Qadâ'il Hâj).
    """
    chapters_prog = (prog or {}).get("chapters") or {}
    exams_prog = (prog or {}).get("exams") or {}

    portes_view = []
    chapters_state = {}
    exams_state = {}
    first_blocking_ch = None
    all_prev_passed = True
    passed_count = 0
    total_chapters = 0
    notes_list = []
    next_unlocked_ch = None

    for p in portes:
        p_copy = dict(p)
        ch_list = []
        p_first_ch_unlocked = False
        p_all_ch_passed = True
        p_done_count = 0

        for idx_in_p, ch in enumerate(p.get("chapitres", [])):
            total_chapters += 1
            c_copy = dict(ch)
            slug = ch["slug"]
            c_prog = chapters_prog.get(slug) if isinstance(chapters_prog, dict) else None
            c_prog = c_prog if isinstance(c_prog, dict) else {}

            best_note = parse_note_20(c_prog)
            last_note = best_note
            if "last_note_20" in c_prog:
                try:
                    last_note = round(float(c_prog.get("last_note_20") or 0), 1)
                except (TypeError, ValueError):
                    last_note = best_note

            attempts = int(c_prog.get("attempts", 0) or 0) if c_prog else 0
            ch_passed = best_note >= PASS_NOTE_20
            ch_unlocked = bool(staff_preview or all_prev_passed)

            if idx_in_p == 0:
                p_first_ch_unlocked = ch_unlocked

            blocking_ref = None if ch_unlocked else first_blocking_ch
            if not ch_passed:
                p_all_ch_passed = False
                if first_blocking_ch is None:
                    first_blocking_ch = {
                        "num": ch["num"],
                        "slug": slug,
                        "titre": ch["titre"],
                        "note_20": best_note,
                        "attempts": attempts,
                        "porte_id": p.get("id"),
                    }
                all_prev_passed = False
            else:
                passed_count += 1
                notes_list.append(best_note)

            if ch_unlocked and not ch_passed and next_unlocked_ch is None:
                next_unlocked_ch = c_copy

            c_copy["is_unlocked"] = ch_unlocked
            c_copy["is_passed"] = ch_passed
            c_copy["best_note_20"] = best_note
            c_copy["last_note_20"] = last_note
            c_copy["attempts"] = attempts
            c_copy["needs_retake"] = bool(attempts > 0 and not ch_passed)
            c_copy["blocking_ch"] = blocking_ref
            ch_list.append(c_copy)

            chapters_state[slug] = {
                "num": ch["num"],
                "slug": slug,
                "titre": ch["titre"],
                "is_unlocked": ch_unlocked,
                "is_passed": ch_passed,
                "best_note_20": best_note,
                "attempts": attempts,
                "blocking_ch": blocking_ref,
            }

        exam_code = p["code"]
        exam_prog_key = f"exam_{exam_code}"
        ex_entry = exams_prog.get(exam_prog_key) if isinstance(exams_prog, dict) else {}
        ex_note = parse_note_20(ex_entry)
        ex_passed = ex_note >= PASS_NOTE_20
        exam_unlocked = bool(staff_preview or (all_prev_passed and p_all_ch_passed))
        exam_blocking = None if exam_unlocked else first_blocking_ch

        p_copy["chapitres"] = ch_list
        p_copy["door_unlocked"] = bool(staff_preview or p_first_ch_unlocked)
        p_copy["exam_unlocked"] = exam_unlocked
        p_copy["exam_passed"] = ex_passed
        p_copy["exam_note_20"] = ex_note
        p_copy["exam_blocking_ch"] = exam_blocking
        p_copy["done_count"] = p_done_count = sum(1 for c in ch_list if c["is_passed"])
        p_copy["total_count"] = len(ch_list)
        portes_view.append(p_copy)

        exams_state[exam_code] = {
            "unlocked": exam_unlocked,
            "passed": ex_passed,
            "note_20": ex_note,
            "done_count": p_done_count,
            "total_count": len(ch_list),
            "blocking_ch": exam_blocking,
        }

    if next_unlocked_ch is None and portes_view and portes_view[0]["chapitres"]:
        next_unlocked_ch = portes_view[0]["chapitres"][0]

    return {
        "portes_view": portes_view,
        "chapters_state": chapters_state,
        "exams_state": exams_state,
        "passed_count": passed_count,
        "total_chapters": total_chapters,
        "avg_note": round(sum(notes_list) / len(notes_list), 1) if notes_list else 0.0,
        "first_blocking_ch": first_blocking_ch,
        "next_unlocked_ch": next_unlocked_ch,
    }


def render_locked_step_response(
    request,
    *,
    course_title,
    target_label,
    prereq_label,
    prereq_url,
    back_url,
    prereq_note_20=0.0,
    prereq_attempts=0,
    staff_preview_url=None,
    is_small_test=False,
):
    """Affiche l'écran uniforme de verrouillage pédagogique (moyenne >= 12/20 requise)."""
    user = getattr(request, "user", None)
    can_staff_preview = bool(
        staff_preview_url
        and user is not None
        and getattr(user, "is_authenticated", False)
        and (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))
    )
    context = {
        "course_title": course_title,
        "target_label": target_label,
        "prereq_label": prereq_label,
        "prereq_url": prereq_url,
        "back_url": back_url,
        "prereq_note_20": prereq_note_20,
        "prereq_attempts": prereq_attempts,
        "min_note_20": int(PASS_NOTE_20),
        "is_small_test": is_small_test,
        "staff_preview_url": staff_preview_url if can_staff_preview else None,
    }
    return render(request, "bibliotheque/apprentissage/etape_verrouillee.html", context)


def guard_curriculum_step(
    request,
    *,
    course_title,
    target_label,
    seq_state,
    step_kind,
    step_key,
    chapter_url_name,
    home_url_name,
):
    """
    Retourne une HttpResponse de verrouillage si le chapitre ou le petit test demandé
    n'est pas encore accessible (note >= 12/20 requise sur les chapitres précédents),
    ou None si l'accès est autorisé.
    """
    if step_kind == "chapter":
        entry = (seq_state.get("chapters_state") or {}).get(step_key) or {}
        unlocked = bool(entry.get("is_unlocked"))
        blk = entry.get("blocking_ch") or {}
        is_small_test = False
    else:
        exams_state = seq_state.get("exams_state") or {}
        if step_key not in exams_state:
            return None
        entry = exams_state[step_key]
        unlocked = bool(entry.get("unlocked"))
        blk = entry.get("blocking_ch") or {}
        is_small_test = True

    if unlocked:
        return None

    prereq_slug = blk.get("slug")
    prereq_label = (
        f"Chapitre {blk['num']} · {blk['titre']}"
        if blk.get("num")
        else "Chapitre précédent"
    )
    return render_locked_step_response(
        request,
        course_title=course_title,
        target_label=target_label,
        prereq_label=prereq_label,
        prereq_url=(
            reverse(chapter_url_name, kwargs={"slug": prereq_slug})
            if prereq_slug
            else reverse(home_url_name)
        ),
        back_url=reverse(home_url_name),
        prereq_note_20=blk.get("note_20", 0),
        prereq_attempts=blk.get("attempts", 0),
        staff_preview_url=f"{request.path}?apercu=1",
        is_small_test=is_small_test,
    )


def compute_streak(active_days):
    """Calcule la série de jours actifs consécutifs jusqu'à aujourd'hui ou hier."""
    days = sorted({str(d) for d in (active_days or []) if d})
    if not days:
        return 0
    today = datetime.date.today()
    s = set(days)
    streak = 0
    cursor = today if today.isoformat() in s else (today - datetime.timedelta(days=1))
    while cursor.isoformat() in s:
        streak += 1
        cursor -= datetime.timedelta(days=1)
    return streak


def _sanitize_wrong_item(item, slug):
    """Normalise une question à revoir pour Masaalikul Jinaan ou Nahju Qadâ'il Hâj."""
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
    return entry


def save_curriculum_progress(
    request,
    *,
    prog,
    session_key,
    portes,
    payload,
    valid_slugs,
    merci_builder_fn,
):
    """
    Valide et enregistre la progression d'un chapitre ou d'un test (Masaalik / Nahju).
    Un chapitre ou test n'est marqué complété/validé que si la note atteint >= 12/20,
    et une tentative POST sur une étape encore verrouillée est refusée (403).
    """
    slug = str(payload.get("slug") or "").strip()
    correct = max(0, int(payload.get("correct") or 0))
    total = max(1, int(payload.get("total") or 1))
    is_review_only = bool(payload.get("is_review_only", False))
    wrong_items = payload.get("wrong_items") or []
    fixed_keys = payload.get("fixed_keys") or []

    note_20 = round((correct / total) * 20.0, 1)
    if note_20.is_integer():
        note_20 = int(note_20)
    attempt_passed = float(note_20) >= PASS_NOTE_20
    stars = 3 if note_20 >= 16 else (2 if note_20 >= 12 else (1 if note_20 >= 8 else 0))
    xp_earned = (
        (15 if is_review_only else 25)
        + correct * 10
        + (20 if (note_20 == 20 and not is_review_only) else 0)
    )

    state = build_sequential_curriculum_state(
        portes, prog, staff_preview=is_staff_preview(request)
    )

    if not is_review_only and slug and slug != "exam_mes-erreurs":
        if slug.startswith("exam_"):
            ex_code = slug[len("exam_") :]
            if ex_code in state["exams_state"] and not state["exams_state"][ex_code]["unlocked"]:
                return JsonResponse(
                    {
                        "ok": False,
                        "locked": True,
                        "error": f"Terminez d'abord les chapitres précédents avec au moins {int(PASS_NOTE_20)}/20 pour débloquer ce test.",
                    },
                    status=403,
                )
        elif slug in state["chapters_state"] and not state["chapters_state"][slug]["is_unlocked"]:
            blk = state["chapters_state"][slug].get("blocking_ch") or {}
            blk_txt = f" le Chapitre {blk.get('num')}" if blk.get("num") else " le chapitre précédent"
            return JsonResponse(
                {
                    "ok": False,
                    "locked": True,
                    "error": f"Validez d'abord{blk_txt} avec au moins {int(PASS_NOTE_20)}/20.",
                },
                status=403,
            )

    chapters = prog.setdefault("chapters", {})
    exams = prog.setdefault("exams", {})
    today_iso = datetime.date.today().isoformat()

    best_note = note_20
    is_now_passed = attempt_passed

    if slug and not is_review_only and slug != "exam_mes-erreurs":
        if slug.startswith("exam_"):
            prev = exams.get(slug) if isinstance(exams.get(slug), dict) else {}
            prev_best = parse_note_20(prev)
            best_note = max(prev_best, float(note_20))
            if float(best_note).is_integer():
                best_note = int(best_note)
            is_now_passed = float(best_note) >= PASS_NOTE_20
            exams[slug] = {
                "note_20": best_note,
                "last_note_20": note_20,
                "stars": max(int(prev.get("stars", 0) or 0), stars),
                "attempts": int(prev.get("attempts", 0) or 0) + 1,
                "completed": bool(is_now_passed),
                "updated_at": today_iso,
            }
        elif slug in valid_slugs:
            prev = chapters.get(slug) if isinstance(chapters.get(slug), dict) else {}
            prev_best = parse_note_20(prev)
            best_note = max(prev_best, float(note_20))
            if float(best_note).is_integer():
                best_note = int(best_note)
            is_now_passed = float(best_note) >= PASS_NOTE_20
            chapters[slug] = {
                "note_20": best_note,
                "last_note_20": note_20,
                "stars": max(int(prev.get("stars", 0) or 0), stars),
                "attempts": int(prev.get("attempts", 0) or 0) + 1,
                "completed": bool(is_now_passed),
                "updated_at": today_iso,
            }

    wq = prog.setdefault("wrong_questions", {})
    for k in (fixed_keys or [])[:100]:
        wq.pop(str(k), None)
    for item in (wrong_items or [])[:60]:
        if isinstance(item, dict) and item.get("key") and item.get("question"):
            wq[str(item["key"])] = _sanitize_wrong_item(item, slug)
    if len(wq) > 80:
        keys_keep = list(wq.keys())[-80:]
        prog["wrong_questions"] = {k: wq[k] for k in keys_keep}

    active_days = list(prog.get("active_days") or [])
    if today_iso not in active_days:
        active_days.append(today_iso)
    prog["active_days"] = active_days[-60:]
    prog["xp"] = int(prog.get("xp") or 0) + xp_earned
    prog["streak"] = compute_streak(prog["active_days"])

    request.session[session_key] = prog
    request.session.modified = True

    updated_state = build_sequential_curriculum_state(
        portes, prog, staff_preview=is_staff_preview(request)
    )
    merci_msg = merci_builder_fn(
        note_20=note_20,
        attempt_passed=attempt_passed,
        already_passed=is_now_passed,
        is_review_only=is_review_only,
    )

    return JsonResponse(
        {
            "ok": True,
            "note_20": note_20,
            "best_note_20": best_note,
            "stars": stars,
            "xp_earned": xp_earned,
            "total_xp": prog["xp"],
            "streak": prog["streak"],
            "passed": bool(is_now_passed),
            "attempt_passed": bool(attempt_passed),
            "min_pass_note": int(PASS_NOTE_20),
            "completed": bool(is_now_passed),
            "wrong_count": len(wq),
            "merci_msg": merci_msg,
            "next_unlocked_slug": (updated_state.get("next_unlocked_ch") or {}).get("slug"),
            "progress": prog,
        }
    )


def build_tazawwud_progression_state(user, session=None, staff_preview=False):
    """
    Calcule le verrouillage séquentiel réel des leçons ordinaires et révisions
    de module (Al-Murâja'ah) pour Tazawwudu-ç-Çighâr.
    - Une leçon ordinaire n'est débloquée que si toutes les leçons ordinaires
      précédentes ont été validées (>= 12/20).
    - Une révision de module (non-99) n'est débloquée que lorsque toutes les
      leçons ordinaires du module (et des modules précédents) sont validées.
    """
    from .models import TazawwudLecon, TazawwudProgression

    grades = {}
    if isinstance(session, dict):
        raw_g = session.get("tazawwud_grades")
        if isinstance(raw_g, dict):
            grades = raw_g

    passed_ids = set()
    if user is not None and getattr(user, "is_authenticated", False):
        passed_ids = set(
            TazawwudProgression.objects.filter(user=user)
            .exclude(lecons_terminees__isnull=True)
            .values_list("lecons_terminees__id", flat=True)
        )

    ord_lecons = list(
        TazawwudLecon.objects.filter(est_revision_finale=False)
        .select_related("module")
        .order_by("module__numero", "numero", "id")
    )

    all_prev_passed = True
    first_blocking = None
    lecon_states = {}
    module_ord_passed = {}
    module_ord_total = {}
    module_rev_unlocked = {}
    module_blocking = {}

    for lec in ord_lecons:
        mod_id = lec.module_id
        module_ord_total[mod_id] = module_ord_total.get(mod_id, 0) + 1

        g_entry = grades.get(str(lec.id)) if isinstance(grades.get(str(lec.id)), dict) else {}
        best_note = parse_note_20(g_entry)
        attempts = int(g_entry.get("attempts", 0) or 0) if g_entry else 0

        is_passed = (lec.id in passed_ids) or (best_note >= PASS_NOTE_20)
        if is_passed and best_note < PASS_NOTE_20:
            # Validé antérieurement en base sans détail de note en session
            best_note = max(best_note, PASS_NOTE_20)

        is_unlocked = bool(staff_preview or all_prev_passed)
        blocking_ref = None if is_unlocked else first_blocking

        if not is_passed:
            if mod_id not in module_blocking:
                module_blocking[mod_id] = first_blocking or {
                    "id": lec.id,
                    "numero": lec.numero,
                    "titre": lec.titre,
                    "module_numero": lec.module.numero if lec.module else 0,
                    "note_20": best_note,
                    "attempts": attempts,
                }
            if first_blocking is None:
                first_blocking = {
                    "id": lec.id,
                    "numero": lec.numero,
                    "titre": lec.titre,
                    "module_numero": lec.module.numero if lec.module else 0,
                    "note_20": best_note,
                    "attempts": attempts,
                }
            all_prev_passed = False
        else:
            module_ord_passed[mod_id] = module_ord_passed.get(mod_id, 0) + 1

        lecon_states[lec.id] = {
            "id": lec.id,
            "is_unlocked": is_unlocked,
            "is_passed": is_passed,
            "best_note_20": best_note,
            "attempts": attempts,
            "needs_retake": bool(attempts > 0 and not is_passed),
            "blocking_lecon": blocking_ref,
        }

    # État des révisions par module (est_revision_finale=True, hors 99)
    rev_lecons = list(
        TazawwudLecon.objects.filter(est_revision_finale=True)
        .select_related("module")
        .order_by("module__numero", "numero", "id")
    )
    for rev in rev_lecons:
        if rev.numero == 99 or "finale" in (rev.titre or "").lower():
            continue
        mod_id = rev.module_id
        total_m = module_ord_total.get(mod_id, 0)
        done_m = module_ord_passed.get(mod_id, 0)
        # Vérifier qu'aucune leçon précédente d'un module antérieur ou courant ne bloque
        prior_blocking = None
        for lec in ord_lecons:
            if (
                rev.module
                and lec.module
                and lec.module.numero <= rev.module.numero
                and not lecon_states[lec.id]["is_passed"]
            ):
                prior_blocking = {
                    "id": lec.id,
                    "numero": lec.numero,
                    "titre": lec.titre,
                    "module_numero": lec.module.numero,
                    "note_20": lecon_states[lec.id]["best_note_20"],
                    "attempts": lecon_states[lec.id]["attempts"],
                }
                break

        rev_unlocked = bool(staff_preview or (prior_blocking is None and (total_m == 0 or done_m >= total_m)))
        rev_grade = grades.get(str(rev.id)) if isinstance(grades.get(str(rev.id)), dict) else {}
        rev_passed = (rev.id in passed_ids) or (parse_note_20(rev_grade) >= PASS_NOTE_20)
        lecon_states[rev.id] = {
            "id": rev.id,
            "is_unlocked": rev_unlocked,
            "is_passed": rev_passed,
            "best_note_20": parse_note_20(rev_grade),
            "attempts": int(rev_grade.get("attempts", 0) or 0) if rev_grade else 0,
            "blocking_lecon": None if rev_unlocked else prior_blocking,
        }
        module_rev_unlocked[mod_id] = rev_unlocked

    return {
        "lecon_states": lecon_states,
        "module_rev_unlocked": module_rev_unlocked,
        "module_ord_passed": module_ord_passed,
        "module_ord_total": module_ord_total,
        "first_blocking": first_blocking,
    }


def guard_tazawwud_lecon(request, lecon, tz_state=None):
    """
    Bloque l'accès à une leçon, quiz ou révision de module Tazawwud tant que toutes les
    leçons précédentes n'ont pas été validées avec >= 12/20.
    """
    is_finale = lecon.numero == 99 or "finale" in (lecon.titre or "").lower()
    if is_finale:
        return None

    if tz_state is None:
        tz_state = build_tazawwud_progression_state(
            request.user,
            getattr(request, "session", None),
            staff_preview=is_staff_preview(request),
        )

    st = (tz_state.get("lecon_states") or {}).get(lecon.id)
    if not st or st.get("is_unlocked"):
        return None

    blk = st.get("blocking_lecon") or tz_state.get("first_blocking") or {}
    blk_id = blk.get("id")
    prereq_label = (
        f"Dars {blk['numero']} · {blk['titre']}"
        if blk.get("numero") and blk.get("titre")
        else "Leçon précédente"
    )
    return render_locked_step_response(
        request,
        course_title="Tazawwudu-ç-Çighâr",
        target_label=f"{'Révision · ' if lecon.est_revision_finale else f'Dars {lecon.numero} · '}{lecon.titre}",
        prereq_label=prereq_label,
        prereq_url=(
            reverse("tazawwud_lecon", kwargs={"lecon_id": blk_id})
            if blk_id
            else reverse("tazawwud_home")
        ),
        back_url=reverse("tazawwud_module", kwargs={"module_id": lecon.module_id})
        if lecon.module_id
        else reverse("tazawwud_home"),
        prereq_note_20=blk.get("note_20", 0),
        prereq_attempts=blk.get("attempts", 0),
        staff_preview_url=f"{request.path}?apercu=1",
        is_small_test=bool(lecon.est_revision_finale),
    )
