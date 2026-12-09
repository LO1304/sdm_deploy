from django.db import migrations


def clean_existing_titles_and_corans(apps, schema_editor):
    from bibliotheque.models import clean_khassida_title, infer_coran_jukki_num

    Khassida = apps.get_model('bibliotheque', 'Khassida')
    Coran = apps.get_model('bibliotheque', 'Coran')

    for kh in Khassida.objects.all().iterator():
        f_name = getattr(kh.fichier_pdf, 'name', '') or ''
        cleaned = clean_khassida_title(kh.titre, f_name, kh.id)
        updates = []
        if cleaned and cleaned != kh.titre:
            kh.titre = cleaned
            updates.append('titre')
        if not (kh.auteur or '').strip():
            kh.auteur = 'Cheikh Ahmadou Bamba'
            updates.append('auteur')
        if updates:
            kh.save(update_fields=updates)

    seen_nums = set(Coran.objects.exclude(numero__isnull=True).values_list('numero', flat=True))
    for co in Coran.objects.filter(numero__isnull=True).order_by('id'):
        f_name = getattr(co.fichier_pdf, 'name', '') or ''
        num = infer_coran_jukki_num(co.titre, f_name)
        if num and num not in seen_nums:
            co.numero = num
            co.save(update_fields=['numero'])
            seen_nums.add(num)


class Migration(migrations.Migration):

    dependencies = [
        ('bibliotheque', '0034_defimultijoueur_lobby_state_and_more'),
    ]

    operations = [
        migrations.RunPython(clean_existing_titles_and_corans, migrations.RunPython.noop),
    ]
