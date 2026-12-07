"""
Synchronise de façon idempotente le catalogue complet de https://khassidaenpdf.net/
dans la table Khassida (réparation des fiches sans PDF + ajout des éditions manquantes).
"""

import json
import os
import re
from urllib.parse import unquote

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sdm_config.settings")
django.setup()

from django.core.cache import cache
from bibliotheque.models import Khassida


def _slugkey(raw_path):
    fn = unquote(str(raw_path or "").split("/")[-1]).lower()
    fn = re.sub(r"_[a-z0-9]{6}\.pdf$", ".pdf", fn)
    fn = re.sub(r"\.pdf$", "", fn)
    return re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", fn)


def run():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    catalog_path = os.path.join(base_dir, "bibliotheque", "khassidaenpdf_catalog.json")
    if not os.path.isfile(catalog_path):
        print("[sync_khassidaenpdf] Catalogue introuvable:", catalog_path)
        return

    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    repairs = catalog.get("repairs") or []
    adds = catalog.get("adds") or []

    repaired = 0
    for item in repairs:
        kh = Khassida.objects.filter(id=item.get("id")).first()
        if not kh:
            continue
        cur = str(kh.fichier_pdf or "").strip()
        if not cur:
            kh.fichier_pdf.name = item["url"]
            kh.save(update_fields=["fichier_pdf"])
            repaired += 1

    existing_urls = set()
    existing_sks = set()
    for fn in Khassida.objects.values_list("fichier_pdf", flat=True):
        s = str(fn or "").strip()
        if s:
            existing_urls.add(s)
            sk = _slugkey(s)
            if sk:
                existing_sks.add(sk)

    to_create = []
    for item in adds:
        url = (item.get("url") or "").strip()
        if not url or url in existing_urls:
            continue
        sk = _slugkey(url)
        if sk and sk in existing_sks:
            continue
        existing_urls.add(url)
        if sk:
            existing_sks.add(sk)
        to_create.append(
            Khassida(
                titre=(item.get("titre") or "Khassida")[:255],
                auteur=(item.get("auteur") or "Cheikh Ahmadou Bamba (KLM)")[:255],
                fichier_pdf=url,
                est_premium=False,
            )
        )

    created = 0
    if to_create:
        Khassida.objects.bulk_create(to_create, batch_size=100)
        created = len(to_create)

    if repaired or created:
        cache.delete("sdm_khassidas_list_v1")

    print(
        f"[sync_khassidaenpdf] Réparés: {repaired} | Ajoutés: {created} | Total Khassida DB: {Khassida.objects.count()}"
    )


if __name__ == "__main__":
    run()
