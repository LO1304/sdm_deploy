from datetime import timedelta
from django.utils import timezone
from django.contrib import admin, messages
from .models import (
    Khassida, Coran, Zikr, Wird, ContenuDuJour, ParametresPriere,
    HistoriqueZikr, Son, Profile, MasaalikAchat, NahjuAchat, TazawwudAchat, AbonnementAchat
)
from .fedapay_service import valider_achat_et_notifier


class KhassidaAdmin(admin.ModelAdmin):
    list_display = ('titre', 'auteur', 'est_premium')
    list_filter = ('est_premium',)
    list_editable = ('est_premium',)
    search_fields = ['titre', 'auteur']


class CoranAdmin(admin.ModelAdmin):
    list_display = ('titre', 'numero', 'est_premium')
    list_filter = ('est_premium',)
    list_editable = ('est_premium',)
    search_fields = ['titre']


class ZikrAdmin(admin.ModelAdmin):
    list_display = ('titre', 'objectif_par_defaut', 'est_premium')
    list_filter = ('est_premium',)
    list_editable = ('est_premium',)
    search_fields = ['titre']


class WirdAdmin(admin.ModelAdmin):
    list_display = ('titre', 'auteur', 'est_premium')
    list_filter = ('est_premium',)
    list_editable = ('est_premium',)
    search_fields = ['titre']


class SonAdmin(admin.ModelAdmin):
    list_display = ('titre', 'categorie', 'date_ajout', 'est_premium')
    list_filter = ('categorie', 'est_premium')
    list_editable = ('est_premium',)
    search_fields = ('titre',)


class ContenuDuJourAdmin(admin.ModelAdmin):
    list_display = ('date', 'apercu_verset', 'apercu_rappel')
    search_fields = ('verset_du_jour', 'rappel_dujour')
    ordering = ('-date',)

    def apercu_verset(self, obj):
        return obj.verset_du_jour[:50] + '...' if obj.verset_du_jour and len(obj.verset_du_jour) > 50 else obj.verset_du_jour
    apercu_verset.short_description = "Verset"

    def apercu_rappel(self, obj):
        return obj.rappel_dujour[:50] + '...' if obj.rappel_dujour and len(obj.rappel_dujour) > 50 else obj.rappel_dujour
    apercu_rappel.short_description = "Rappel"


class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'est_premium', 'type_soutien', 'date_expiration')
    list_filter = ('est_premium', 'type_soutien')
    list_editable = ('est_premium',)
    search_fields = ('user__username',)


# Register your models here.
admin.site.register(Khassida, KhassidaAdmin)
admin.site.register(Coran, CoranAdmin)
admin.site.register(Zikr, ZikrAdmin)
admin.site.register(Wird, WirdAdmin)
admin.site.register(ContenuDuJour, ContenuDuJourAdmin)
admin.site.register(ParametresPriere)
admin.site.register(HistoriqueZikr)
admin.site.register(Profile, ProfileAdmin)
admin.site.register(Son, SonAdmin)


class BaseWaveAchatAdmin(admin.ModelAdmin):
    list_filter = ('statut', 'type_achat', 'date_creation')
    search_fields = ('user__username', 'reference', 'metadata_json')
    ordering = ('-date_creation',)
    actions = ['valider_paiements_wave', 'refuser_paiements_wave']

    def numero_wave(self, obj):
        return (obj.metadata_json or {}).get('wave_phone') or '—'
    numero_wave.short_description = "Numéro Wave"

    def info_transfert(self, obj):
        return (obj.metadata_json or {}).get('wave_info') or '—'
    info_transfert.short_description = "Info / Code Wave"

    @admin.action(description="✅ Valider le transfert Wave et débloquer l'accès")
    def valider_paiements_wave(self, request, queryset):
        count = 0
        for achat in queryset.select_related('user'):
            label, url = self._unlock_target_info(achat)
            valider_achat_et_notifier(achat, product_label=label, unlock_url=url, source=f"admin:{request.user.username}")
            count += 1
        self.message_user(request, f"{count} paiement(s) Wave validé(s) et débloqué(s).", messages.SUCCESS)

    @admin.action(description="❌ Refuser le paiement Wave")
    def refuser_paiements_wave(self, request, queryset):
        updated = queryset.exclude(statut='APPROVED').update(statut='DECLINED')
        self.message_user(request, f"{updated} demande(s) marquée(s) comme refusée(s).", messages.WARNING)

    def save_model(self, request, obj, form, change):
        was_approved = False
        if change and obj.pk:
            was_approved = (type(obj).objects.filter(pk=obj.pk).values_list('statut', flat=True).first() == 'APPROVED')
        super().save_model(request, obj, form, change)
        if obj.statut == 'APPROVED' and not was_approved:
            label, url = self._unlock_target_info(obj)
            valider_achat_et_notifier(obj, product_label=label, unlock_url=url, source=f"admin:{request.user.username}")


@admin.register(MasaalikAchat)
class MasaalikAchatAdmin(BaseWaveAchatAdmin):
    list_display = ('user', 'target_slug', 'montant', 'statut', 'numero_wave', 'info_transfert', 'date_creation')

    def _unlock_target_info(self, achat):
        return ("Grand Examen Final · Masaalikul Jinaan", "/masaalik/examen/examen-final/")


@admin.register(NahjuAchat)
class NahjuAchatAdmin(BaseWaveAchatAdmin):
    list_display = ('user', 'target_slug', 'montant', 'statut', 'numero_wave', 'info_transfert', 'date_creation')

    def _unlock_target_info(self, achat):
        return ("Grand Examen Final · Nahju Qadâ'il Hâj", "/nahju/examen/examen-final/")


@admin.register(TazawwudAchat)
class TazawwudAchatAdmin(BaseWaveAchatAdmin):
    list_display = ('user', 'type_achat', 'module', 'montant', 'statut', 'numero_wave', 'info_transfert', 'date_creation')

    def _unlock_target_info(self, achat):
        if achat.module_id:
            return (f"Tazawwudu-ç-Çighâr · {achat.module.titre}", f"/tazawwud/module/{achat.module_id}/")
        return ("Grand Examen Final · Tazawwudu-ç-Çighâr", "/tazawwud/")


@admin.register(AbonnementAchat)
class AbonnementAchatAdmin(BaseWaveAchatAdmin):
    list_display = ('user', 'montant', 'statut', 'numero_wave', 'info_transfert', 'date_creation')

    def _unlock_target_info(self, achat):
        return ("Abonnement SDM Premium (1 mois)", "/")

    def _enable_premium(self, achat):
        prof, _ = Profile.objects.get_or_create(user=achat.user)
        prof.est_premium = True
        prof.type_soutien = 'ABO'
        prof.date_expiration = (timezone.now() + timedelta(days=30)).date()
        prof.save()

    @admin.action(description="✅ Valider le transfert Wave et activer Premium")
    def valider_paiements_wave(self, request, queryset):
        count = 0
        for achat in queryset.select_related('user'):
            self._enable_premium(achat)
            valider_achat_et_notifier(achat, product_label="Abonnement SDM Premium", unlock_url="/", source=f"admin:{request.user.username}")
            count += 1
        self.message_user(request, f"{count} abonnement(s) Wave validé(s) et activé(s).", messages.SUCCESS)

    def save_model(self, request, obj, form, change):
        was_approved = False
        if change and obj.pk:
            was_approved = (AbonnementAchat.objects.filter(pk=obj.pk).values_list('statut', flat=True).first() == 'APPROVED')
        super().save_model(request, obj, form, change)
        if obj.statut == 'APPROVED' and not was_approved:
            self._enable_premium(obj)
            valider_achat_et_notifier(obj, product_label="Abonnement SDM Premium", unlock_url="/", source=f"admin:{request.user.username}")
