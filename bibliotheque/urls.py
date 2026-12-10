from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from bibliotheque import views, firebase_auth_view, tazawwud_views, masaalik_views, nahju_views, dolli_views

urlpatterns = [
    # Accueil et Authentification
    path('', views.home, name='home'),
    path('offline/', views.offline_view, name='offline'),
    path('admin/run-import-xamxam/', views.run_import_xamxam, name='run_import_xamxam'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('mot-de-passe-oublie/', views.password_reset_simple, name='password_reset_simple'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('firebase-login/', firebase_auth_view.firebase_login, name='firebase_login'),

    # Profil et Abonnement
    path('profile/', views.profil_view, name='profile'),
    path('abonnement/', views.page_abonnement, name='abonnement'),
    path('abonnement/paiement/initier/', views.abonnement_initier_paiement, name='abonnement_initier_paiement'),
    path('abonnement/paiement/callback/', views.abonnement_paiement_callback, name='abonnement_paiement_callback'),
    path('abonnement/paiement/webhook/', views.abonnement_paiement_webhook, name='abonnement_paiement_webhook'),
    path('paiement-confirmation/', views.paiement_reussi, name='paiement_reussi'),
    path('wird/<slug:slug>/', views.lire_wird, name='lire_wird'),
    path('api/wird/save-progress/', views.save_wird_progress, name='save_wird_progress'),
    path('favoris/', views.view_favoris, name='favoris'),
    path('favoris/toggle/<str:model_name>/<int:object_id>/', views.toggle_favori, name='toggle_favori'),
    path('telechargements/', views.view_telechargements, name='telechargements'),
    path('telechargements/ajouter/<str:model_name>/<int:object_id>/', views.ajouter_telechargement, name='ajouter_telechargement'),

    # Contenu (Sons, Coran, etc.)
    path('coran/', views.liste_dynamique, {'categorie': 'coran'}, name='coran_interactif'),
    path('collection/son/', views.liste_sons, name='liste_sons'),
    path('sons-api/ajouter/', views.api_ajouter_son, name='api_ajouter_son'),
    path('sons-api/supprimer/<int:son_id>/', views.api_supprimer_son, name='api_supprimer_son'),
    path('sons-api/modifier/<int:son_id>/', views.api_modifier_son, name='api_modifier_son'),
    path('sons-api/liste/', views.api_liste_sons_json, name='api_liste_sons_json'),
    path('collection/<str:categorie>/', views.liste_dynamique, name='liste'),
    path('lire/<str:categorie>/<int:id>/', views.lire_pdf, name='lire_pdf'),
    path('zikr-compteur/', views.zikr_compteur, name='zikr_compteur_default'),
    path('zikr-compteur/<int:id>/', views.zikr_compteur, name='zikr_compteur'),
    path('api/zikr/creer/', views.api_creer_zikr, name='api_creer_zikr'),
    path('api/zikr/objectif/', views.api_modifier_objectif_zikr, name='api_modifier_objectif_zikr'),
    path('api/zikr/supprimer/<int:zikr_id>/', views.api_supprimer_zikr, name='api_supprimer_zikr'),
    path('voir-historique/', views.voir_historique, name='voir_historique'),
    path('historique/zikr/', views.voir_historique_zikr, name='voir_historique_zikr'),
    path('historique/general/', views.voir_historique_general, name='voir_historique_general'),
    path('details/<int:id>/', views.details_contenu, name='details_contenu'),
    path('api/enregistrer-seance/', views.enregistrer_seance, name='enregistrer_seance'),
    path('api/ecoute-son/<int:id>/', views.enregistrer_ecoute_son, name='enregistrer_ecoute_son'),
    path('api/progression-pdf/', views.sauvegarder_progression_pdf, name='sauvegarder_progression_pdf'),

    # Proxy PDF & Audio pour contourner les problèmes CORS (Hors-Ligne IndexedDB)
    path('proxy-pdf/<str:categorie>/<int:id>/', views.proxy_pdf, name='proxy_pdf'),
    path('proxy-audio/<int:son_id>/', views.proxy_audio, name='proxy_audio'),
    path('thumb-pdf/<str:categorie>/<int:id>/', views.thumb_pdf, name='thumb_pdf'),
    path('api/auth/restore-session/', views.api_restore_session, name='api_restore_session'),

    # Khassida externe & Cartes animées
    path('khassida-externe/', views.khassida_external, name='khassida_external'),
    path('ambient-khassidas-api/', views.api_khassidas_ambient, name='api_khassidas_ambient'),
    
    # Recherche globale
    path('recherche/', views.recherche_globale, name='recherche_globale'),

    # Tableau de bord personnel
    path('dashboard/', views.dashboard, name='dashboard'),
    # Zikr Communautaire
    path('communaute/zikr/', views.zikr_communaute_list, name='zikr_communaute_list'),
    path('communaute/zikr/creer/', views.zikr_communaute_create, name='zikr_communaute_create'),
    path('communaute/zikr/<int:id>/', views.zikr_communaute_detail, name='zikr_communaute_detail'),
    path('communaute/zikr/<int:id>/supprimer/', views.zikr_communaute_delete, name='zikr_communaute_delete'),
    path('api/communaute/zikr/add/', views.api_zikr_communaute_add, name='api_zikr_communaute_add'),
    
    # KAAMIL BI (Khatm du Coran)
    path('kaamil/', views.kaamil_list, name='kaamil_list'),
    path('kaamil/creer/', views.kaamil_create, name='kaamil_create'),
    path('kaamil/<int:id>/', views.kaamil_detail, name='kaamil_detail'),
    path('kaamil/<int:id>/supprimer/', views.kaamil_delete, name='kaamil_delete'),
    path('kaamil/jukki/<int:jukki_id>/prendre/', views.kaamil_prendre_jukki, name='kaamil_prendre_jukki'),
    path('kaamil/jukki/<int:jukki_id>/terminer/', views.kaamil_terminer_jukki, name='kaamil_terminer_jukki'),
    path('kaamil/jukki/<int:jukki_id>/liberer/', views.kaamil_liberer_jukki, name='kaamil_liberer_jukki'),
    path('kaamil/lire/<int:jukki_id>/', views.kaamil_lire_jukki, name='kaamil_lire_jukki'),
    
    # QUIZZ ISLAMIQUE (2000+ Questions Aléatoires & Défi Multijoueur Live)
    path('quiz/', views.quiz_home, name='quiz_home'),
    path('quiz/aleatoire/<str:theme_slug>/', views.quiz_play_random, name='quiz_play_random'),
    path('quiz/jouer/<int:niveau_id>/', views.quiz_play, name='quiz_play'),
    path('quiz/jouer/theme/<int:categorie_id>/', views.quiz_play_theme, name='quiz_play_theme'),
    path('quiz/resultat/<int:score>/<int:total>/', views.quiz_result, name='quiz_result'),
    path('api/quiz/save-score/', views.api_quiz_save_score, name='api_quiz_save_score'),
    path('quiz/defi/creer/', views.defi_create, name='defi_create'),
    path('quiz/defi/rejoindre/', views.defi_join_by_code, name='defi_join_by_code'),
    path('quiz/defi/<str:code>/', views.defi_detail, name='defi_detail'),
    path('quiz/defi/<str:code>/jouer/', views.defi_play, name='defi_play'),
    path('api/defi/<str:code>/lobby/', views.api_defi_lobby, name='api_defi_lobby'),
    path('api/defi/<str:code>/reponse/', views.api_defi_answer, name='api_defi_answer'),
    path('api/defi/save-score/', views.api_defi_save_score, name='api_defi_save_score'),
    
    # Tâches quotidiennes (Cron Gratuit)
    path('api/trigger-daily-tasks/', views.trigger_daily_tasks, name='trigger_daily_tasks'),
    
    # Notifications & Flux intelligent + Web Push Arrière-Plan (VAPID)
    path('notifications/', views.notifications_list, name='notifications'),
    path('api/notifications/sync-feed/', views.api_notifications_sync_feed, name='api_notifications_sync_feed'),
    path('api/notifications/read/', views.mark_notifications_read, name='mark_notifications_read'),
    path('api/push/vapid-public-key/', views.api_push_vapid_key, name='api_push_vapid_key'),
    path('api/push/subscribe/', views.api_push_subscribe, name='api_push_subscribe'),
    path('api/push/test/', views.api_push_test, name='api_push_test'),
    path('api/push/tick/', views.api_push_tick, name='api_push_tick'),
    path('api/profil/update-notif-pref/', views.update_notif_pref, name='update_notif_pref'),
    path('api/profil/update-location/', views.update_location, name='update_location'),

    # ── GRAND PÔLE APPRENTISSAGE & MASAALIK-UL JINAAN (4 PORTES · 32 CHAPITRES · AR/FR) ──
    path('apprentissage/', masaalik_views.apprentissage_home, name='apprentissage_home'),
    path('masaalik/', masaalik_views.masaalik_home, name='masaalik_home'),
    path('masaalik/audio/', masaalik_views.masaalik_audio_home, name='masaalik_audio_home'),
    path('masaalik/audio/partie/<int:step_num>/', masaalik_views.masaalik_audio_partie, name='masaalik_audio_partie'),
    path('api/masaalik/audio/lessons/', masaalik_views.api_masaalik_audio_lessons, name='api_masaalik_audio_lessons'),
    path('masaalik/livre/', masaalik_views.masaalik_livre, name='masaalik_livre'),
    path('masaalik/chapitre/<slug:slug>/', masaalik_views.masaalik_chapitre, name='masaalik_chapitre'),
    path('masaalik/examen/<slug:exam_slug>/', masaalik_views.masaalik_examen, name='masaalik_examen'),
    path('api/masaalik/versets/', masaalik_views.api_masaalik_versets, name='api_masaalik_versets'),
    path('api/masaalik/save-progress/', masaalik_views.masaalik_save_progress, name='masaalik_save_progress'),
    path('masaalik/debloquer/', masaalik_views.masaalik_debloquer, name='masaalik_debloquer'),
    path('masaalik/paiement/initier/', masaalik_views.masaalik_initier_paiement, name='masaalik_initier_paiement'),
    path('masaalik/paiement/callback/', masaalik_views.masaalik_paiement_callback, name='masaalik_paiement_callback'),
    path('masaalik/paiement/verifier/<str:reference>/', masaalik_views.masaalik_verifier_paiement, name='masaalik_verifier_paiement'),
    path('masaalik/paiement/statut/<int:achat_id>/', masaalik_views.masaalik_verifier_paiement_id, name='masaalik_verifier_paiement_id'),
    path('masaalik/paiement/wave/<int:achat_id>/', masaalik_views.masaalik_declarer_wave, name='masaalik_declarer_wave'),
    path('masaalik/paiement/webhook/', masaalik_views.masaalik_paiement_webhook, name='masaalik_paiement_webhook'),
    path('masaalik/paiement/simulation/<str:reference>/', masaalik_views.masaalik_paiement_simulation, name='masaalik_paiement_simulation'),

    # ── NAHJU QADÂ'IL HÂJ (4 PORTES · 12 CHAPITRES · 244 VERSETS AR/FR · EXAMEN FINAL 500 FCFA) ──
    path('nahju/', nahju_views.nahju_home, name='nahju_home'),
    path('nahju/livre/', nahju_views.nahju_livre, name='nahju_livre'),
    path('nahju/chapitre/<slug:slug>/', nahju_views.nahju_chapitre, name='nahju_chapitre'),
    path('nahju/examen/<slug:exam_slug>/', nahju_views.nahju_examen, name='nahju_examen'),
    path('api/nahju/versets/', nahju_views.api_nahju_versets, name='api_nahju_versets'),
    path('api/nahju/save-progress/', nahju_views.nahju_save_progress, name='nahju_save_progress'),
    path('nahju/debloquer/', nahju_views.nahju_debloquer, name='nahju_debloquer'),
    path('nahju/paiement/initier/', nahju_views.nahju_initier_paiement, name='nahju_initier_paiement'),
    path('nahju/paiement/callback/', nahju_views.nahju_paiement_callback, name='nahju_paiement_callback'),
    path('nahju/paiement/verifier/<str:reference>/', nahju_views.nahju_verifier_paiement, name='nahju_verifier_paiement'),
    path('nahju/paiement/statut/<int:achat_id>/', nahju_views.nahju_verifier_paiement_id, name='nahju_verifier_paiement_id'),
    path('nahju/paiement/wave/<int:achat_id>/', nahju_views.nahju_declarer_wave, name='nahju_declarer_wave'),
    path('nahju/paiement/webhook/', nahju_views.nahju_paiement_webhook, name='nahju_paiement_webhook'),
    path('nahju/paiement/simulation/<str:reference>/', nahju_views.nahju_paiement_simulation, name='nahju_paiement_simulation'),

    # ── TAZAWWUDU-Ç-ÇIGHÂR ──
    path('tazawwud/', tazawwud_views.tazawwud_home, name='tazawwud_home'),
    path('tazawwud/livre/', tazawwud_views.tazawwud_livre, name='tazawwud_livre'),
    path('api/tazawwud/versets/', tazawwud_views.api_tazawwud_versets, name='api_tazawwud_versets'),
    path('tazawwud/dashboard/', tazawwud_views.tazawwud_dashboard, name='tazawwud_dashboard'),
    path('tazawwud/module/<int:module_id>/', tazawwud_views.tazawwud_module, name='tazawwud_module'),
    path('tazawwud/lecon/<int:lecon_id>/', tazawwud_views.tazawwud_lecon, name='tazawwud_lecon'),
    path('tazawwud/quiz/<int:lecon_id>/', tazawwud_views.tazawwud_quiz, name='tazawwud_quiz'),
    path('tazawwud/revision/<int:lecon_id>/', tazawwud_views.tazawwud_revision, name='tazawwud_revision'),
    path('tazawwud/entrainement/', tazawwud_views.tazawwud_entrainement, name='tazawwud_entrainement'),
    path('tazawwud/compagnons/', tazawwud_views.tazawwud_compagnons, name='tazawwud_compagnons'),
    path('tazawwud/classement/', tazawwud_views.tazawwud_classement_hebdo, name='tazawwud_classement_hebdo'),
    path('tazawwud/defi/creer/', tazawwud_views.tazawwud_creer_defi, name='tazawwud_creer_defi'),
    path('tazawwud/defi/<str:code>/', tazawwud_views.tazawwud_jouer_defi, name='tazawwud_jouer_defi'),
    
    # Paiements FedaPay
    path('tazawwud/paiement/initier/', tazawwud_views.tazawwud_initier_paiement, name='tazawwud_initier_paiement'),
    path('tazawwud/paiement/callback/', tazawwud_views.tazawwud_paiement_callback, name='tazawwud_paiement_callback'),
    path('tazawwud/paiement/statut/<int:achat_id>/', tazawwud_views.tazawwud_verifier_paiement, name='tazawwud_verifier_paiement'),
    path('tazawwud/paiement/wave/<int:achat_id>/', tazawwud_views.tazawwud_declarer_wave, name='tazawwud_declarer_wave'),
    path('tazawwud/paiement/webhook/', tazawwud_views.tazawwud_paiement_webhook, name='tazawwud_paiement_webhook'),
    path('tazawwud/paiement/simulation/<str:reference>/', tazawwud_views.tazawwud_paiement_simulation, name='tazawwud_paiement_simulation'),

    # APIs Tazawwud
    path('api/tazawwud/reponse/', tazawwud_views.api_tazawwud_reponse, name='api_tazawwud_reponse'),
    path('api/tazawwud/save_score/', tazawwud_views.api_tazawwud_save_score, name='api_tazawwud_save_score'),
    path('api/tazawwud/recharger-vies/', tazawwud_views.tazawwud_recharger_vies, name='api_tazawwud_recharger_vies'),
    path('api/tazawwud/compagnon/ajouter/', tazawwud_views.api_tazawwud_ajouter_compagnon, name='api_tazawwud_ajouter_compagnon'),
    path('api/tazawwud/compagnon/repondre/', tazawwud_views.api_tazawwud_repondre_compagnon, name='api_tazawwud_repondre_compagnon'),
    path('api/tazawwud/visibilite/toggle/', tazawwud_views.tazawwud_toggle_visibilite, name='api_tazawwud_toggle_visibilite'),

    # ── DOLLI (FUSION DE KHASSIDAS EN 1 PDF, MES DOLLIS & LECTEUR CONTINU) ──
    path('dolli/', dolli_views.dolli_home, name='dolli_home'),
    path('dolli/lire/<int:recueil_id>/', dolli_views.dolli_lecteur, name='dolli_lecteur'),
    path('api/dolli/recueils/', dolli_views.api_dolli_recueils, name='api_dolli_recueils'),
    path('api/dolli/recueils/<int:recueil_id>/delete/', dolli_views.api_dolli_delete_recueil, name='api_dolli_delete_recueil'),
    path('api/dolli/recueils/<int:recueil_id>/progress/', dolli_views.api_dolli_save_progress, name='api_dolli_save_progress'),
    path('api/dolli/recueil/<int:recueil_id>/pdf/', dolli_views.api_dolli_recueil_pdf, name='api_dolli_recueil_pdf'),
    path('api/dolli/merge-pdf/', dolli_views.api_dolli_merge_pdf, name='api_dolli_merge_pdf'),
    path('calendrier/', views.calendrier_mouride, name='calendrier_mouride'),
]


# Gestion des fichiers média et statiques en développement
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)