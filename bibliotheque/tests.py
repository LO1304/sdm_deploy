import json
import os
import tempfile
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from .models import (
    Coran,
    DefiMultijoueur,
    DolliRecueil,
    Khassida,
    NiveauQuiz,
    Son,
    Telechargement,
    clean_khassida_title,
    infer_coran_jukki_num,
)
from .views import _sdm_search_score


class SdmFeatureRegressionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='talibe_test', password='secret123')
        self.niveau = NiveauQuiz.objects.create(numero=1, nom='Débutant', points_requis=0)

    def test_clean_khassida_title_sanitizes_bad_and_preserves_valid(self):
        self.assertEqual(clean_khassida_title('4 5976669716503071529', 'media/khassidas/tg_kourel_123_Mawahibou.pdf', 7), 'Mawahibou')
        self.assertEqual(clean_khassida_title('Diiwane_Inna ma amraho', '', 546), 'Diiwane Inna ma amraho')
        self.assertEqual(clean_khassida_title('', '', 99), 'Khassida N°99')
        self.assertEqual(clean_khassida_title('مواهب النّافع', 'media/khassidas/tg_17123.pdf', 5), 'مواهب النّافع')

        kh = Khassida.objects.create(titre='4 5872871730032150606', fichier_pdf='media/khassidas/tg_khassida_monde_222_4_5872871730032150606.pdf')
        self.assertTrue(kh.titre.startswith('Khassida N°'))

    def test_coran_jukki_inference_and_page_links(self):
        c1 = Coran.objects.create(titre='Jukki 1', numero=None, fichier_pdf='media/coran_pdf/01-quran1-ar_uzg27v.pdf')
        c12 = Coran.objects.create(titre='Juz 12', numero=None, fichier_pdf='media/coran_pdf/12-quran12-ar_etmq4h.pdf')
        c_mushaf = Coran.objects.create(titre='Kamil Darou Minane', numero=None, fichier_pdf='pdfs/coran/darou.pdf')

        self.assertEqual(infer_coran_jukki_num(c1.titre, str(c1.fichier_pdf)), 1)
        self.assertEqual(infer_coran_jukki_num(c12.titre, str(c12.fichier_pdf)), 12)
        self.assertIsNone(infer_coran_jukki_num(c_mushaf.titre, str(c_mushaf.fichier_pdf)))

        resp = self.client.get('/coran/')
        self.assertEqual(resp.status_code, 200)
        jukkis = {j['numero']: j['pdf_id'] for j in resp.context['jukkis_list']}
        self.assertEqual(jukkis[1], c1.id)
        self.assertEqual(jukkis[12], c12.id)
        mushaf_ids = [m.id for m in resp.context['mushafs_pdfs']]
        self.assertIn(c_mushaf.id, mushaf_ids)
        self.assertNotIn(c1.id, mushaf_ids)

    def test_search_typo_and_phonetic_tolerance(self):
        self.assertGreater(_sdm_search_score('moukhadimatul', 'Moukhadimatoul Amdah'), 0)
        self.assertGreater(_sdm_search_score('mkhadimat', 'Moukhadimatoul Amdah'), 0)
        self.assertGreater(_sdm_search_score('sindiidi', 'Sindidi'), 0)
        self.assertGreater(_sdm_search_score('touhfatoul', 'Tuhfatul Awwaah'), 0)
        self.assertGreater(_sdm_search_score('xamxam', 'Xam Xam Dounya'), 0)
        self.assertEqual(_sdm_search_score('zzzzzqqq', 'Allaahu'), 0)

    def test_quiz_solo_works_without_login_and_saves_guest_score(self):
        r_home = self.client.get('/quiz/')
        self.assertEqual(r_home.status_code, 200)

        r_solo = self.client.get('/quiz/aleatoire/mixte/?count=5')
        self.assertEqual(r_solo.status_code, 200)
        self.assertContains(r_solo, 'id="sdm-quiz-questions"')
        self.assertContains(r_solo, 'id="sdm-pjax-scripts"')

        r_save = self.client.post(
            '/api/quiz/save-score/',
            data=json.dumps({'score': 30}),
            content_type='application/json',
        )
        self.assertEqual(r_save.status_code, 200)
        self.assertEqual(r_save.json()['nouveau_total'], 30)

    def test_multiplayer_db_persisted_lobby_and_cross_client_sync(self):
        host = Client()
        host.force_login(self.user)
        r_create = host.post('/quiz/defi/creer/', {
            'theme_slug': 'coran',
            'niveau_id': self.niveau.id,
            'nb_questions': '5',
        })
        self.assertEqual(r_create.status_code, 302)
        defi = DefiMultijoueur.objects.first()
        self.assertIsNotNone(defi)
        self.assertEqual(defi.theme_slug, 'coran')
        self.assertEqual(defi.nb_questions, 5)

        friend = Client()
        r_join = friend.post('/quiz/defi/rejoindre/', {'code': f'https://sdm-mourit.onrender.com/quiz/defi/{defi.code_partage}/'})
        self.assertEqual(r_join.status_code, 302)
        r_name = friend.post(f'/quiz/defi/{defi.code_partage}/', {'guest_name': 'ModouCamarade'})
        self.assertEqual(r_name.status_code, 302)

        r_toggle = friend.post(
            f'/api/defi/{defi.code_partage}/lobby/',
            data=json.dumps({'action': 'toggle_ready'}),
            content_type='application/json',
        )
        self.assertEqual(r_toggle.status_code, 200)
        r_cheer = friend.post(
            f'/api/defi/{defi.code_partage}/lobby/',
            data=json.dumps({'action': 'cheer', 'message': 'On lance !'}),
            content_type='application/json',
        )
        self.assertEqual(r_cheer.status_code, 200)

        r_start = host.post(
            f'/api/defi/{defi.code_partage}/lobby/',
            data=json.dumps({'action': 'start_all'}),
            content_type='application/json',
        )
        self.assertEqual(r_start.status_code, 200)
        payload = r_start.json()
        self.assertIsNotNone(payload['started_at'])
        names = {p['name'] for p in payload['players']}
        self.assertIn('talibe_test', names)
        self.assertIn('ModouCamarade', names)

        r_play = friend.get(f'/quiz/defi/{defi.code_partage}/jouer/')
        self.assertEqual(r_play.status_code, 200)
        self.assertEqual(r_play.context['nb_questions'], 5)

        r_finish = friend.post(
            '/api/defi/save-score/',
            data=json.dumps({'score': 45, 'code': defi.code_partage}),
            content_type='application/json',
        )
        self.assertEqual(r_finish.status_code, 200)
        defi.refresh_from_db()
        lobby_players = defi.lobby_state.get('players', {})
        self.assertTrue(any(p.get('score') == 45 and p.get('status') == 'TERMINE' for p in lobby_players.values()))

    def test_proxy_audio_range_206_support(self):
        rel_audio_dir = os.path.join(settings.BASE_DIR, 'static', 'audios_locaux')
        os.makedirs(rel_audio_dir, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=rel_audio_dir, suffix='.mp3', delete=False) as tf:
            tf.write(b'ID3-SDM-TEST-AUDIO-BYTES-0123456789')
            fname = os.path.basename(tf.name)
        try:
            son = Son.objects.create(titre='Test Audio', categorie='KHASSIDA', lien_audio_externe=f'/static/audios_locaux/{fname}')
            r = self.client.get(f'/proxy-audio/{son.id}/', HTTP_RANGE='bytes=0-9')
            self.assertEqual(r.status_code, 206)
            self.assertEqual(r['Accept-Ranges'], 'bytes')
            self.assertTrue(r['Content-Range'].startswith('bytes 0-9/'))
            content = b''.join(r.streaming_content)
            self.assertEqual(content, b'ID3-SDM-TE')
        finally:
            try:
                os.remove(os.path.join(rel_audio_dir, fname))
            except OSError:
                pass

    def test_dolli_and_telechargements_views(self):
        self.client.force_login(self.user)
        kh = Khassida.objects.create(titre='Mawahibou', fichier_pdf='media/khassidas/mawahibou.pdf')
        rec = DolliRecueil.objects.create(user=self.user, titre='Mon Dolli Test', items_json=[{'id': kh.id, 'reps': 3}])
        self.assertEqual(self.client.get('/dolli/').status_code, 200)
        r_lect = self.client.get(f'/dolli/lire/{rec.id}/')
        self.assertEqual(r_lect.status_code, 200)
        lect_html = r_lect.content.decode('utf-8')
        self.assertIn('sdm_dolli_stream.js', lect_html)
        self.assertIn(f'/proxy-pdf/khassida/{kh.id}/', lect_html)
        self.assertEqual(self.client.get('/telechargements/').status_code, 200)

        r_add = self.client.get(f'/telechargements/ajouter/dolli/{rec.id}/', HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(r_add.status_code, 200)
        self.assertEqual(r_add.json().get('status'), 'success')
        self.assertEqual(Telechargement.objects.filter(user=self.user).count(), 1)

    def test_cloudinary_pdf_proxy_skips_401_raw_and_uses_zip(self):
        import io
        import zipfile
        from .views import _get_pdf_bytes_cached

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as zf:
            zf.writestr('Allaahu.pdf', b'%PDF-1.4\n' + (b'0' * 600))
        zip_bytes = buf.getvalue()

        kh = Khassida.objects.create(titre='Allaahu Proxy Test', fichier_pdf='media/khassidas/Allaahu_test_unique.pdf')
        cache_file = os.path.join(tempfile.gettempdir(), 'sdm_pdf_cache', f'khassida_{kh.id}.pdf')
        if os.path.exists(cache_file):
            os.remove(cache_file)
        called_urls = []

        class _FakeResp:
            def __init__(self, status_code, content):
                self.status_code = status_code
                self.content = content

        def _fake_get(url, *args, **kwargs):
            called_urls.append(url)
            if 'download_tag' in url or 'zip' in url:
                return _FakeResp(200, zip_bytes)
            raise AssertionError(f"Ne doit pas appeler l'URL directe Cloudinary 401 : {url}")

        try:
            with patch('bibliotheque.views._resolve_pdf_url', return_value='https://res.cloudinary.com/dcajqzg2h/raw/upload/v1/media/khassidas/Allaahu_test_unique.pdf'), \
                 patch('cloudinary.utils.download_zip_url', return_value='https://api.cloudinary.com/v1_1/dcajqzg2h/raw/generate_archive?zip=1'), \
                 patch('bibliotheque.views.requests.get', side_effect=_fake_get):
                data = _get_pdf_bytes_cached('khassida', kh)

            self.assertIsNotNone(data)
            self.assertTrue(data.startswith(b'%PDF-1.4'))
            self.assertEqual(len(called_urls), 1)
        finally:
            if os.path.exists(cache_file):
                os.remove(cache_file)

    def test_core_pages_render_without_error(self):
        Khassida.objects.create(titre='Mawahibul Nafi', fichier_pdf='media/khassidas/mawahibul.pdf')
        for url in ['/', '/collection/khassida/', '/collection/son/', '/recherche/?q=mawahib']:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Unexpected status on {url}")
            if url == '/':
                body = resp.content.decode('utf-8')
                self.assertIn('id="sdm-ambient-stage"', body)
                self.assertIn('mosque_touba.png', body)
                self.assertIn('sdm-bg-khassida', body)

    def test_quiz_training_and_result_verdicts(self):
        r_train = self.client.get('/quiz/aleatoire/mixte/?mode=entrainement')
        self.assertEqual(r_train.status_code, 200)
        self.assertIn('Sans Chrono', r_train.content.decode('utf-8'))

        for score, total, expected_kind in [
            (90, 100, "window.sdmLaunchConfetti(kind)"),
            (55, 100, "Beau Parcours Solide"),
            (10, 100, "10 pts gagnés"),
            (0, 100, "Session d&#x27;apprentissage"),
        ]:
            rv = self.client.get(f'/quiz/resultat/{score}/{total}/')
            self.assertEqual(rv.status_code, 200)
            self.assertIn(expected_kind, rv.content.decode('utf-8'))

    def test_multiplayer_teams_and_speed_first_race_scoring(self):
        c1 = Client()
        c2 = Client()
        r_create = c1.post('/quiz/defi/creer/', {
            'guest_name': 'Cheikh',
            'theme_slug': 'mixte',
            'nb_questions': '5',
            'game_mode': 'equipe',
            'team_a_name': 'Lions A',
            'team_b_name': 'Etoiles B',
        })
        self.assertEqual(r_create.status_code, 302)
        code = r_create.url.strip('/').split('/')[-1]

        self.assertEqual(c2.get(f'/quiz/defi/{code}/').status_code, 200)
        self.assertEqual(c2.post(f'/quiz/defi/{code}/', {'guest_name': 'Saliou'}).status_code, 302)
        self.assertEqual(c2.get(f'/quiz/defi/{code}/').status_code, 200)

        # Placer Saliou dans l'équipe B pour affronter Cheikh (Équipe A)
        r_team = c2.post(f'/api/defi/{code}/lobby/', json.dumps({'action': 'set_team', 'team': 'B'}), content_type='application/json')
        self.assertEqual(r_team.status_code, 200)
        self.assertEqual(r_team.json()['game_mode'], 'equipe')

        # Cheikh répond juste EN PREMIER, Saliou répond juste EN SECOND (même temps écoulé)
        r_a1 = c1.post(f'/api/defi/{code}/reponse/', json.dumps({'q_idx': 0, 'is_correct': True, 'elapsed_ms': 4000, 'streak': 1}), content_type='application/json')
        r_a2 = c2.post(f'/api/defi/{code}/reponse/', json.dumps({'q_idx': 0, 'is_correct': True, 'elapsed_ms': 4000, 'streak': 1}), content_type='application/json')
        d1, d2 = r_a1.json(), r_a2.json()
        self.assertTrue(d1['is_first'])
        self.assertFalse(d2['is_first'])
        self.assertEqual(d1['speed_rank'], 1)
        self.assertEqual(d2['speed_rank'], 2)
        self.assertGreater(d1['earned'], d2['earned'])
        self.assertEqual(d2['first_finder_name'], 'Cheikh')

        r_lobby = c1.get(f'/api/defi/{code}/lobby/').json()
        self.assertGreater(r_lobby['team_scores']['A']['score'], r_lobby['team_scores']['B']['score'])
        self.assertEqual(r_lobby['verdict']['kind'], 'win')
        self.assertEqual(r_lobby['verdict']['winning_team'], 'A')

        # Vérifie qu'un joueur derrière avec > 0 pts reçoit un verdict encourageant 'points'
        r_lobby2 = c2.get(f'/api/defi/{code}/lobby/').json()
        self.assertEqual(r_lobby2['verdict']['kind'], 'points')

    def test_prayer_serigne_mountakha_restored_and_no_cron_debug_in_notifications(self):
        from .models import Notification
        self.client.force_login(self.user)

        home_html = self.client.get('/').content.decode('utf-8')
        self.assertIn('89764721-63418109.jpg', home_html)
        self.assertIn('id="sdm-ambient-stage"', home_html)

        # Simuler une rafale de 40 notifications NOUVEAU non lues
        Notification.objects.bulk_create([
            Notification(user=self.user, titre=f'Son {i}', message='test', type_notif='NOUVEAU', est_lue=False)
            for i in range(40)
        ])
        notif_html = self.client.get('/notifications/').content.decode('utf-8')
        self.assertNotIn('Diagnostic Push', notif_html)
        self.assertNotIn('cron-job.org', notif_html)
        self.assertNotIn('Copier URL Cron', notif_html)
        self.assertLessEqual(Notification.objects.filter(user=self.user, est_lue=False).count(), 5)

    def test_final_exams_and_pricing(self):
        from .masaalik_data import get_masaalik_exam
        from .models import MasaalikAchat, TazawwudModule, TazawwudLecon, TazawwudQuestion, TazawwudChoix

        ex = get_masaalik_exam('examen-final')
        self.assertEqual(len(ex['questions']), 250)
        qtypes = {q.get('type') for q in ex['questions']}
        self.assertTrue({'qcm', 'quiz', 'completer', 'associer', 'vrai_faux'}.issubset(qtypes))
        self.assertEqual(MasaalikAchat.FINAL_EXAM_PRICE, 2500)

        self.client.force_login(self.user)
        ab_html = self.client.get('/abonnement/').content.decode('utf-8')
        self.assertIn('1 000', ab_html)
        self.assertIn('Payer 1 000 FCFA', ab_html)
        self.assertIn('Orange Money', ab_html)

        # Sécurité Abonnement : un GET sur /paiement-confirmation/ ne doit JAMAIS activer Premium gratuitement
        self.client.get('/paiement-confirmation/')
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.est_premium)

        mod = TazawwudModule.objects.create(numero=1, titre='Mod Test', description='Desc')
        # Vérifie que la révision du chapitre individuel est gratuite même sans achat, alors que l'Examen Final est à 1 000 FCFA
        mod_rev = TazawwudLecon.objects.create(module=mod, numero=90, titre='Révision Chapitre 1', texte_source='A', explication='F', est_revision_finale=True)
        q_mod = TazawwudQuestion.objects.create(lecon=mod_rev, texte='Q mod 1', type_question='qcm', explication_reponse='Ex')
        TazawwudChoix.objects.create(question=q_mod, texte='Oui', est_correct=True)
        mod_resp = self.client.get(f'/tazawwud/revision/{mod_rev.id}/')
        self.assertEqual(mod_resp.status_code, 200)
        self.assertIn('sdm-tz-quiz-data', mod_resp.content.decode('utf-8'))

        fin_l = TazawwudLecon.objects.create(module=mod, numero=99, titre='Révision Finale', texte_source='A', explication='F', est_revision_finale=True)
        for i in range(105):
            q = TazawwudQuestion.objects.create(lecon=fin_l, texte=f'Q test {i}', type_question='qcm', explication_reponse='Ex')
            TazawwudChoix.objects.create(question=q, texte='Oui', est_correct=True)
        verr = self.client.get(f'/tazawwud/revision/{fin_l.id}/').content.decode('utf-8')
        self.assertIn('1 000 FCFA', verr)
        self.assertIn('100 Questions', verr)

        # Un utilisateur ayant payé OU un staff avec ?apercu=1 obtient bien 100 questions à l'Examen Final Tazawwud
        # (sans ?apercu=1 ni paiement, même l'admin voit d'abord l'écran de paiement !)
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        still_verr = self.client.get(f'/tazawwud/revision/{fin_l.id}/').content.decode('utf-8')
        self.assertIn('1 000 FCFA', still_verr)
        self.assertIn('?apercu=1', still_verr)

        ok_resp = self.client.get(f'/tazawwud/revision/{fin_l.id}/?apercu=1')
        self.assertEqual(ok_resp.status_code, 200)
        import re as _re
        m_json = _re.search(r'<script id="sdm-tz-quiz-data" type="application/json">(.*?)</script>', ok_resp.content.decode('utf-8'), _re.S)
        self.assertIsNotNone(m_json)
        self.assertEqual(len(json.loads(m_json.group(1))), 100)

        # Un utilisateur non-staff ne peut pas contourner via ?apercu=1
        self.user.is_staff = False
        self.user.save(update_fields=['is_staff'])
        blocked = self.client.get(f'/tazawwud/revision/{fin_l.id}/?apercu=1').content.decode('utf-8')
        self.assertIn('1 000 FCFA', blocked)
        self.assertNotIn('?apercu=1', blocked)

    def test_seo_google_search_console_and_twa_assetlinks(self):
        r_rob = self.client.get('/robots.txt')
        self.assertEqual(r_rob.status_code, 200)
        self.assertIn('Sitemap:', r_rob.content.decode('utf-8'))

        r_map = self.client.get('/sitemap.xml')
        self.assertEqual(r_map.status_code, 200)
        self.assertIn('<urlset', r_map.content.decode('utf-8'))
        self.assertIn('/apprentissage/', r_map.content.decode('utf-8'))

        r_al = self.client.get('/.well-known/assetlinks.json')
        self.assertEqual(r_al.status_code, 200)
        self.assertIn('delegate_permission/common.handle_all_urls', r_al.content.decode('utf-8'))

        with patch.dict(os.environ, {'GOOGLE_SITE_VERIFICATION': 'abc123verify'}):
            home_body = self.client.get('/').content.decode('utf-8')
            self.assertIn('<meta name="google-site-verification" content="abc123verify">', home_body)
            g_file = self.client.get('/googleabc123verify.html')
            self.assertEqual(g_file.status_code, 200)
            self.assertIn('google-site-verification: googleabc123verify.html', g_file.content.decode('utf-8'))

        live_gsc = self.client.get('/google21ec32c689efd725.html')
        self.assertEqual(live_gsc.status_code, 200)
        self.assertEqual(live_gsc.content.decode('utf-8').strip(), 'google-site-verification: google21ec32c689efd725.html')

    def test_online_payments_resilience_and_clean_public_ui(self):
        from .models import TazawwudModule, TazawwudLecon, MasaalikAchat, TazawwudAchat
        from .fedapay_service import verifier_transaction_fedapay

        self.client.force_login(self.user)
        mod = TazawwudModule.objects.create(numero=1, titre='Mod Paiement', description='Desc')
        TazawwudLecon.objects.create(
            module=mod, numero=90, titre='Révision Ch.1',
            texte_source='A', explication='B', est_revision_finale=True,
        )
        fin = TazawwudLecon.objects.create(
            module=mod, numero=99, titre='Révision Finale',
            texte_source='A', explication='B', est_revision_finale=True,
        )

        # 1) Les pages de paiement publiques ne doivent exposer ni DexPay/FedaPay ni référence brute
        msj_paywall = self.client.get('/masaalik/debloquer/')
        self.assertEqual(msj_paywall.status_code, 200)
        msj_html = msj_paywall.content.decode('utf-8')
        self.assertNotIn('DexPay', msj_html)
        self.assertNotIn('FedaPay', msj_html)

        tz_paywall = self.client.get(f'/tazawwud/revision/{fin.id}/')
        self.assertEqual(tz_paywall.status_code, 200)
        tz_html = tz_paywall.content.decode('utf-8')
        self.assertNotIn('DexPay', tz_html)
        self.assertNotIn('FedaPay', tz_html)
        self.assertNotIn('Banque ', tz_html)

        # 2) Sans NabooPay : si DexPay retourne 403 -> bascule propre vers Paiement Direct Wave (sans crash ni message technique)
        with self.settings(NABOOPAY_API_KEY=''):
            with patch('bibliotheque.fedapay_service.requests.post') as mock_post:
                mock_post.return_value.status_code = 403
                mock_post.return_value.content = b'{"statusCode":403,"message":"Organization is not active"}'
                mock_post.return_value.text = '{"statusCode":403,"message":"Organization is not active"}'
                mock_post.return_value.json.return_value = {'statusCode': 403, 'message': 'Organization is not active'}

                r_msj = self.client.post('/masaalik/paiement/initier/', {'telephone': '771234567'})
                self.assertEqual(r_msj.status_code, 200)
                body_msj = r_msj.content.decode('utf-8')
                self.assertIn('pay.wave.com/m/M_sn_oKJOjytvdNuN/c/sn/?amount=2500', body_msj)
                self.assertNotIn('Organization is not active', body_msj)
                self.assertNotIn('DexPay', body_msj)
                self.assertNotIn('MSJ-', body_msj)

                r_tz = self.client.post('/tazawwud/paiement/initier/', {'type_achat': 'COMPLET'})
                self.assertEqual(r_tz.status_code, 200)
                body_tz = r_tz.content.decode('utf-8')
                self.assertIn('pay.wave.com/m/M_sn_oKJOjytvdNuN/c/sn/?amount=1000', body_tz)
                self.assertNotIn('Organization is not active', body_tz)
                self.assertNotIn('DexPay', body_tz)
                self.assertNotIn('TZW-', body_tz)

            # 2b) Déclaration structurée du transfert Wave -> passe en attente sans auto-déblocage, puis validation Admin débloque
            from .fedapay_service import valider_achat_et_notifier
            msj_pending = MasaalikAchat.objects.filter(user=self.user).order_by('-date_creation').first()
            r_decl = self.client.post(f'/masaalik/paiement/wave/{msj_pending.id}/', {'telephone': '77 123 45 67', 'wave_info': 'Moustapha'})
            self.assertEqual(r_decl.status_code, 200)
            self.assertIn('Validation en cours', r_decl.content.decode('utf-8'))
            msj_pending.refresh_from_db()
            self.assertEqual(msj_pending.statut, 'PENDING')
            self.assertEqual(msj_pending.metadata_json.get('wave_phone'), '77 123 45 67')

            valider_achat_et_notifier(msj_pending, 'Grand Examen Final', '/masaalik/examen/examen-final/')
            r_chk = self.client.get(f'/masaalik/paiement/statut/{msj_pending.id}/')
            self.assertEqual(r_chk.status_code, 200)
            self.assertIn('Paiement Confirmé !', r_chk.content.decode('utf-8'))

            # 2c) Avec WAVE_API_KEY configurée -> appel direct Wave Checkout API (api.wave.com)
            with self.settings(WAVE_API_KEY='wave_sn_prod_testkey'):
                with patch('bibliotheque.fedapay_service.requests.post') as mock_wave:
                    mock_wave.return_value.status_code = 200
                    mock_wave.return_value.content = b'{"id":"cos-123","wave_launch_url":"https://pay.wave.com/checkout/cos-123"}'
                    mock_wave.return_value.json.return_value = {'id': 'cos-123', 'wave_launch_url': 'https://pay.wave.com/checkout/cos-123'}
                    r_wapi = self.client.post('/tazawwud/paiement/initier/', {'type_achat': 'COMPLET'})
                    self.assertEqual(r_wapi.status_code, 302)
                    self.assertEqual(r_wapi['Location'], 'https://pay.wave.com/checkout/cos-123')
                    self.assertIn('api.wave.com/v1/checkout/sessions', mock_wave.call_args[0][0])

            # 3) Pas de bandeau "Paiement en attente" fantôme si la création de session a échoué
            msj_paywall_after = self.client.get('/masaalik/debloquer/').content.decode('utf-8')
            self.assertNotIn('MSJ-', msj_paywall_after)

            # 4) Si DexPay renvoie 200 sans payment_url -> pas de crash TypeError dans redirect(None)
            with patch('bibliotheque.fedapay_service.requests.post') as mock_post:
                mock_post.return_value.status_code = 200
                mock_post.return_value.content = b'{"data":{"id":"sess_1"}}'
                mock_post.return_value.json.return_value = {'data': {'id': 'sess_1'}}
                r_no_url = self.client.post('/tazawwud/paiement/initier/', {'type_achat': 'COMPLET'})
                self.assertEqual(r_no_url.status_code, 200)

            # 5) Si module_id vide ou invalide -> redirection propre (pas de 500 ValueError)
            r_bad_mod = self.client.post('/tazawwud/paiement/initier/', {'type_achat': 'MODULE', 'module_id': ''})
            self.assertEqual(r_bad_mod.status_code, 302)

            # 6) Si la passerelle renvoie une payment_url valide -> redirection vers checkout
            from django.core.cache import cache
            cache.delete('sdm_dexpay_inactive_v1')
            MasaalikAchat.objects.filter(user=self.user).delete()
            with patch('bibliotheque.fedapay_service.requests.post') as mock_post:
                mock_post.return_value.status_code = 201
                mock_post.return_value.content = b'{"data":{"id":"sess_ok","payment_url":"https://checkout.dexpay.africa/pay/sess_ok"}}'
                mock_post.return_value.json.return_value = {'data': {'id': 'sess_ok', 'payment_url': 'https://checkout.dexpay.africa/pay/sess_ok'}}
                r_ok = self.client.post('/masaalik/paiement/initier/', {'telephone': '771234567'})
                self.assertEqual(r_ok.status_code, 302)
                self.assertEqual(r_ok['Location'], 'https://checkout.dexpay.africa/pay/sess_ok')

        # 7) Vérifier que simulateur Tazawwud refuse les achats non-simulation
        real_achat = TazawwudAchat.objects.create(
            user=self.user, type_achat='COMPLET', montant=1000, reference='TZW-REAL-LOCKED',
            fedapay_transaction_id='sess_real_123', statut='PENDING',
        )
        r_sim = self.client.post(f'/tazawwud/paiement/simulation/{real_achat.reference}/', {'action': 'payer'})
        self.assertEqual(r_sim.status_code, 404)
        real_achat.refresh_from_db()
        self.assertEqual(real_achat.statut, 'PENDING')

        # 8) Vérification référence SDK (/checkout-sessions/reference/{ref})
        with patch('bibliotheque.fedapay_service.requests.get') as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.content = b'{"status":"completed"}'
            mock_get.return_value.json.return_value = {'status': 'completed'}
            ver = verifier_transaction_fedapay('MSJ-TEST-REF')
            self.assertTrue(ver['success'])
            self.assertEqual(ver['status'], 'approved')
            self.assertIn('/checkout-sessions/reference/MSJ-TEST-REF', mock_get.call_args[0][0])

    def test_ambient_khassidas_api_prioritizes_favorites_and_masaalik_paywall_for_admin(self):
        from .models import Khassida, Favori
        from django.contrib.contenttypes.models import ContentType

        k1 = Khassida.objects.create(titre='Mafatihoul Bichr', auteur='Cheikh Ahmadou Bamba', fichier_pdf='khassidas/mb.pdf')
        k2 = Khassida.objects.create(titre='Mawahibou Nafi', auteur='Cheikh Ahmadou Bamba', fichier_pdf='khassidas/mn.pdf')
        Favori.objects.create(user=self.user, content_type=ContentType.objects.get_for_model(Khassida), object_id=k1.id)

        self.client.force_login(self.user)
        amb = self.client.get('/ambient-khassidas-api/')
        self.assertEqual(amb.status_code, 200)
        data = amb.json()
        self.assertIn(k1.id, data['favorite_ids'])
        self.assertEqual(data['items'][0]['id'], k1.id)
        self.assertTrue(data['items'][0]['is_fav'])

        # Même pour un staff sans achat approuvé, /masaalik/examen/examen-final/ montre le paiement par défaut
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        mj_gate = self.client.get('/masaalik/examen/examen-final/')
        self.assertEqual(mj_gate.status_code, 200)
        mj_html = mj_gate.content.decode('utf-8')
        self.assertIn('2500 FCFA', mj_html)
        self.assertIn('?apercu=1', mj_html)
        mj_ok = self.client.get('/masaalik/examen/examen-final/?apercu=1')
        self.assertEqual(mj_ok.status_code, 200)
        self.assertIn('ex-total', mj_ok.content.decode('utf-8'))

    def test_payment_security_webhook_spoof_and_idor_blocked(self):
        from django.contrib.auth import get_user_model
        from .models import MasaalikAchat, TazawwudAchat, AbonnementAchat, TazawwudModule, TazawwudLecon, Profile

        User = get_user_model()
        attacker = User.objects.create_user(username='attacker_u', password='Password123!')
        vict_msj = MasaalikAchat.objects.create(
            user=self.user, type_achat='FINAL', target_slug='examen-final',
            montant=2500, reference='MSJ-SEC-001', statut='PENDING',
        )
        vict_tzw = TazawwudAchat.objects.create(
            user=self.user, type_achat='COMPLET',
            montant=1000, reference='TZW-SEC-001', statut='PENDING',
        )
        tzw_mod = TazawwudModule.objects.create(numero=9, titre='Mod Sec', description='Desc')
        tzw_final = TazawwudLecon.objects.create(
            module=tzw_mod, numero=99, titre='Revision Finale Test',
            texte_source='A', explication='B', est_revision_finale=True,
        )

        # 1) Webhook falsifié sans signature HMAC et rejeté par vérification serveur -> 403 et statut reste PENDING
        with patch('bibliotheque.fedapay_service.requests.get') as mock_get:
            mock_get.return_value.status_code = 404
            mock_get.return_value.content = b'{}'
            mock_get.return_value.json.return_value = {}
            r_wh_m = self.client.post(
                '/masaalik/paiement/webhook/',
                json.dumps({'reference': 'MSJ-SEC-001', 'status': 'completed'}),
                content_type='application/json',
            )
            r_wh_t = self.client.post(
                '/tazawwud/paiement/webhook/',
                json.dumps({'reference': 'TZW-SEC-001', 'status': 'paid'}),
                content_type='application/json',
            )
            self.assertEqual(r_wh_m.status_code, 403)
            self.assertEqual(r_wh_t.status_code, 403)

        vict_msj.refresh_from_db()
        vict_tzw.refresh_from_db()
        self.assertEqual(vict_msj.statut, 'PENDING')
        self.assertEqual(vict_tzw.statut, 'PENDING')

        # 2) Un autre utilisateur ne peut ni lire ni modifier les achats d'un autre (IDOR -> 404)
        self.client.force_login(attacker)
        self.assertEqual(self.client.get(f'/masaalik/paiement/statut/{vict_msj.id}/').status_code, 404)
        self.assertEqual(
            self.client.post(f'/tazawwud/paiement/wave/{vict_tzw.id}/', {'telephone': '771112233'}).status_code,
            404,
        )

        # 3) Cliquer "J'ai déjà payé" sans paiement réel ne débloque JAMAIS l'accès (Abonnement, Masaalik, Tazawwud)
        self.client.get('/paiement-confirmation/')
        self.client.post('/paiement-confirmation/', {'telephone': '77 999 88 77', 'wave_info': 'Faux transfert'})
        att_prof = Profile.objects.get(user=attacker)
        self.assertFalse(att_prof.est_premium)
        self.assertTrue(AbonnementAchat.objects.filter(user=attacker, statut='PENDING').exists())

        att_msj = MasaalikAchat.objects.create(
            user=attacker, type_achat='FINAL', target_slug='examen-final',
            montant=2500, reference='MSJ-FAKE-002', statut='PENDING',
        )
        self.client.post(f'/masaalik/paiement/wave/{att_msj.id}/', {'telephone': '77 999 88 77'})
        att_msj.refresh_from_db()
        self.assertEqual(att_msj.statut, 'PENDING')
        self.assertFalse(MasaalikAchat.get_access_summary(attacker).get('final_exam_unlocked'))
        self.assertIn('2500 FCFA', self.client.get('/masaalik/examen/examen-final/').content.decode('utf-8'))

        att_tzw = TazawwudAchat.objects.create(
            user=attacker, type_achat='COMPLET', montant=1000, reference='TZW-FAKE-002', statut='PENDING',
        )
        self.client.post(f'/tazawwud/paiement/wave/{att_tzw.id}/', {'telephone': '77 999 88 77'})
        att_tzw.refresh_from_db()
        self.assertEqual(att_tzw.statut, 'PENDING')
        self.assertFalse(TazawwudAchat.a_acces_revision(attacker, None))
        self.assertIn('1 000 FCFA', self.client.get(f'/tazawwud/revision/{tzw_final.id}/').content.decode('utf-8'))

    def test_naboopay_v2_checkout_verification_and_webhook(self):
        import hashlib
        import hmac as _hmac
        from .models import MasaalikAchat, TazawwudAchat, AbonnementAchat, Profile

        self.client.force_login(self.user)
        order_msj = '11111111-1111-4111-8111-111111111111'
        order_tzw = '22222222-2222-4222-8222-222222222222'
        order_abo = '33333333-3333-4333-8333-333333333333'

        with self.settings(
            WAVE_API_KEY='',
            NABOOPAY_API_KEY='pk_live_naboo_test_key',
            NABOOPAY_WEBHOOK_SECRET='whsec_naboo_test',
        ):
            # 1) Création de checkout NabooPay v2 pour Masaalik (2500F), Tazawwud (1000F) et Abonnement (1000F)
            with patch('bibliotheque.fedapay_service.requests.post') as mock_post:
                def _naboo_create(url, json=None, headers=None, timeout=None):
                    self.assertEqual(url, 'https://api.naboopay.com/api/v2/transactions')
                    self.assertEqual(headers.get('Authorization'), 'Bearer pk_live_naboo_test_key')
                    self.assertEqual(json.get('method_of_payment'), ['wave', 'orange_money'])
                    price = int(json['products'][0]['price'])
                    oid = order_msj if price == 2500 else (order_tzw if 'Tazawwud' in json['products'][0]['name'] else order_abo)
                    m = type('Resp', (), {})()
                    m.status_code = 200
                    body = {'order_id': oid, 'amount': price, 'checkout_url': f'https://checkout.naboopay.com/checkout/{oid}', 'transaction_status': 'pending'}
                    m.content = str(body).encode('utf-8')
                    m.text = str(body)
                    m.json = lambda b=body: b
                    return m

                mock_post.side_effect = _naboo_create
                r_msj = self.client.post('/masaalik/paiement/initier/', {'telephone': '771234567'})
                self.assertEqual(r_msj.status_code, 302)
                self.assertEqual(r_msj['Location'], f'https://checkout.naboopay.com/checkout/{order_msj}')

                r_tzw = self.client.post('/tazawwud/paiement/initier/', {'type_achat': 'COMPLET'})
                self.assertEqual(r_tzw.status_code, 302)
                self.assertEqual(r_tzw['Location'], f'https://checkout.naboopay.com/checkout/{order_tzw}')

                r_abo = self.client.post('/abonnement/paiement/initier/')
                self.assertEqual(r_abo.status_code, 302)
                self.assertEqual(r_abo['Location'], f'https://checkout.naboopay.com/checkout/{order_abo}')

            msj_a = MasaalikAchat.objects.get(fedapay_transaction_id=order_msj)
            tzw_a = TazawwudAchat.objects.get(fedapay_transaction_id=order_tzw)
            abo_a = AbonnementAchat.objects.get(fedapay_transaction_id=order_abo)

            # 2) Callback tant que NabooPay retourne "pending" -> reste bloqué !
            with patch('bibliotheque.fedapay_service.requests.get') as mock_get:
                mock_get.return_value.status_code = 200
                mock_get.return_value.content = b'{"transaction_status":"pending","amount":2500}'
                mock_get.return_value.json.return_value = {'order_id': order_msj, 'transaction_status': 'pending', 'amount': 2500}
                r_pend = self.client.get(f'/masaalik/paiement/callback/?reference={msj_a.reference}&status=success')
                self.assertEqual(r_pend.status_code, 200)
                msj_a.refresh_from_db()
                self.assertEqual(msj_a.statut, 'PENDING')

            # 3) Sous-paiement détecté sur callback (ex: amount=500 < 2500) -> DECLINED !
            with patch('bibliotheque.fedapay_service.requests.get') as mock_get:
                mock_get.return_value.status_code = 200
                mock_get.return_value.content = b'{"transaction_status":"paid","amount":500}'
                mock_get.return_value.json.return_value = {'order_id': order_msj, 'transaction_status': 'paid', 'amount': 500}
                self.client.get(f'/masaalik/paiement/callback/?reference={msj_a.reference}&status=success')
                msj_a.refresh_from_db()
                self.assertEqual(msj_a.statut, 'DECLINED')

            # 4) Paiement réel "paid" avec montant exact (Tazawwud + Abonnement) -> déblocage automatique !
            with patch('bibliotheque.fedapay_service.requests.get') as mock_get:
                mock_get.return_value.status_code = 200
                mock_get.return_value.content = b'{"transaction_status":"paid","amount":1000}'
                mock_get.return_value.json.return_value = {'order_id': order_tzw, 'transaction_status': 'paid', 'amount': 1000}
                self.client.get(f'/tazawwud/paiement/callback/?reference={tzw_a.reference}&order_id={order_tzw}')
                tzw_a.refresh_from_db()
                self.assertEqual(tzw_a.statut, 'APPROVED')
                self.assertTrue(TazawwudAchat.a_acces_revision(self.user, None))

            # 5) Webhook NabooPay signé HMAC -> active Abonnement Premium automatiquement
            wh_bytes = json.dumps({
                'order_id': order_abo,
                'transaction_status': 'paid',
                'amount': 1000,
            }).encode('utf-8')
            sig = _hmac.new(b'whsec_naboo_test', wh_bytes, hashlib.sha256).hexdigest()
            r_wh = self.client.post(
                '/abonnement/paiement/webhook/',
                wh_bytes,
                content_type='application/json',
                HTTP_X_NABOOPAY_SIGNATURE=sig,
            )
            self.assertEqual(r_wh.status_code, 200)
            abo_a.refresh_from_db()
            self.assertEqual(abo_a.statut, 'APPROVED')
            self.assertTrue(Profile.objects.get(user=self.user).est_premium)

    def test_nahju_bilingual_module_api_and_progress(self):
        from .nahju_data import (
            get_all_chapitres,
            get_chapitre_verbatim_versets,
            get_nahju_exam,
            get_nahju_stats,
        )

        # 1) Invariants données & corpus bilingue (244 versets AR+FR, 12 chapitres, Examen Final 100 Q)
        stats = get_nahju_stats()
        self.assertEqual(stats['total_versets'], 244)
        self.assertEqual(stats['arabic_count'], 244)
        self.assertEqual(stats['french_count'], 244)
        self.assertEqual(stats['bilingual_count'], 244)

        chapitres = get_all_chapitres()
        self.assertEqual(len(chapitres), 12)
        covered_nums = [v['num'] for ch in chapitres for v in get_chapitre_verbatim_versets(ch)]
        self.assertEqual(covered_nums, list(range(1, 245)))

        final_exam = get_nahju_exam('examen-final')
        self.assertIsNotNone(final_exam)
        self.assertEqual(len(final_exam['questions']), 100)
        self.assertEqual(
            {q.get('type') for q in final_exam['questions']},
            {'qcm', 'quiz', 'completer', 'associer', 'vrai_faux'},
        )

        # 2) Pages HTML, PJAX containers, API JSON, recherche & sitemap (cours & portes gratuits, verrouillage séquentiel >= 12/20)
        page_checks = [
            ('/apprentissage/', ['href="/nahju/"', 'id="hub-nj-count"']),
            ('/nahju/', ['id="nj-home-root"', '/nahju/livre/', 'preambule-louanges', '500 FCFA', '/nahju/debloquer/']),
            ('/nahju/livre/', ['id="nj-livre-root"', 'id="njl-list"', '/api/nahju/versets/']),
            ('/nahju/chapitre/preambule-louanges/', ['id="nj-chapter-root"', 'id="sdm-nj-deck"', 'id="sdm-nj-versets"']),
            ('/nahju/chapitre/frere-sincere-epilogue/', ['Progression requise', '12/20', 'preambule-louanges']),
            ('/nahju/examen/porte-1/', ['Progression requise', '12/20', 'preambule-louanges']),
            ('/nahju/examen/mes-erreurs/', ['id="nj-exam-root"']),
            ('/recherche/?q=pudeur', ['/nahju/chapitre/pudeur-salutation-fraternite/']),
            ('/sitemap.xml', ['/nahju/', '/nahju/livre/']),
        ]
        for url, markers in page_checks:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"GET {url} failed with {resp.status_code}")
            body = resp.content.decode('utf-8')
            for marker in markers:
                self.assertIn(marker, body, f"Missing marker {marker!r} on {url}")

        # Invité redirigé vers /login/ uniquement pour l'Examen Final payant (500 FCFA)
        r_guest_final = self.client.get('/nahju/examen/examen-final/')
        self.assertEqual(r_guest_final.status_code, 302)
        self.assertIn('/login/', r_guest_final['Location'])

        r_all = self.client.get('/api/nahju/versets/')
        self.assertEqual(r_all.status_code, 200)
        d_all = r_all.json()
        self.assertTrue(d_all['ok'])
        self.assertEqual(d_all['total'], 244)
        self.assertEqual(len(d_all['versets']), 244)

        r_ch = self.client.get('/api/nahju/versets/?slug=valeur-science-methodes')
        self.assertEqual(r_ch.status_code, 200)
        d_ch = r_ch.json()
        self.assertTrue(d_ch['ok'])
        self.assertEqual(d_ch['total'], 15)
        self.assertEqual(len(d_ch['versets']), 15)

        # 3) Progression session, file d'erreurs & validation "mes-erreurs"
        missed_item = {
            'key': 'nj_c1_comp_test',
            'type': 'completer',
            'chapitre': 'Préambule : Louanges & Objectif',
            'slug': 'preambule-louanges',
            'question': 'Complète : Toute gloire appartient à Allah qui a facilité ___ des cœurs.',
            'accepts': ['la noblesse'],
            'correct_display': 'la noblesse',
            'explication': 'Le Préambule loue Allah pour la noblesse de caractère.',
        }
        r_save = self.client.post(
            '/api/nahju/save-progress/',
            json.dumps({
                'slug': 'preambule-louanges',
                'correct': 5,
                'total': 6,
                'wrong_items': [missed_item],
            }),
            content_type='application/json',
        )
        self.assertEqual(r_save.status_code, 200)
        d_save = r_save.json()
        self.assertTrue(d_save['ok'])
        self.assertEqual(d_save['wrong_count'], 1)
        self.assertIn('nahju_progress', self.client.session)
        self.assertIn('nj_c1_comp_test', self.client.session['nahju_progress']['wrong_questions'])

        r_err = self.client.get('/nahju/examen/mes-erreurs/')
        self.assertEqual(r_err.status_code, 200)
        self.assertIn('nj_c1_comp_test', r_err.content.decode('utf-8'))

        r_fix = self.client.post(
            '/api/nahju/save-progress/',
            json.dumps({
                'slug': 'exam_mes-erreurs',
                'correct': 1,
                'total': 1,
                'is_review_only': True,
                'fixed_keys': ['nj_c1_comp_test'],
            }),
            content_type='application/json',
        )
        self.assertEqual(r_fix.status_code, 200)
        d_fix = r_fix.json()
        self.assertTrue(d_fix['ok'])
        self.assertEqual(d_fix['wrong_count'], 0)
        self.assertEqual(self.client.session['nahju_progress']['wrong_questions'], {})

    def test_nahju_final_exam_500_fcfa_paywall_and_payments(self):
        import hashlib
        import hmac as _hmac
        import re as _re
        from django.contrib.auth import get_user_model
        from django.core.cache import cache
        from .models import NahjuAchat

        self.assertEqual(NahjuAchat.FINAL_EXAM_PRICE, 500)
        self.client.force_login(self.user)

        # 1) Non-payant & non-staff : paywall 500 FCFA affiché proprement (et ?apercu=1 ignoré)
        for url in ('/nahju/debloquer/', '/nahju/examen/examen-final/', '/nahju/examen/examen-final/?apercu=1'):
            r_gate = self.client.get(url)
            self.assertEqual(r_gate.status_code, 200)
            html = r_gate.content.decode('utf-8')
            self.assertIn('500 FCFA', html)
            self.assertIn('100 questions', html)
            self.assertNotIn('DexPay', html)
            self.assertNotIn('FedaPay', html)
            self.assertNotIn('?apercu=1', html)
            self.assertNotIn('sdm-nj-exam-qs', html)

        # 2) Staff voit aussi l'écran 500 FCFA par défaut, puis accède aux 100 Q avec ?apercu=1
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        staff_gate = self.client.get('/nahju/examen/examen-final/').content.decode('utf-8')
        self.assertIn('500 FCFA', staff_gate)
        self.assertIn('?apercu=1', staff_gate)

        staff_prev = self.client.get('/nahju/examen/examen-final/?apercu=1')
        self.assertEqual(staff_prev.status_code, 200)
        prev_body = staff_prev.content.decode('utf-8')
        self.assertIn('id="nj-exam-root"', prev_body)
        m_qs = _re.search(r'<script id="sdm-nj-exam-qs" type="application/json">(.*?)</script>', prev_body, _re.S)
        self.assertIsNotNone(m_qs)
        self.assertEqual(len(json.loads(m_qs.group(1))), 100)

        self.user.is_staff = False
        self.user.save(update_fields=['is_staff'])

        # 3) Fallback Wave direct propre (amount=500) + déclaration transfert reste PENDING
        cache.delete('sdm_dexpay_inactive_v1')
        with self.settings(WAVE_API_KEY='', NABOOPAY_API_KEY=''):
            with patch('bibliotheque.fedapay_service.requests.post') as mock_post:
                mock_post.return_value.status_code = 403
                mock_post.return_value.content = b'{"statusCode":403,"message":"Organization is not active"}'
                mock_post.return_value.text = '{"statusCode":403,"message":"Organization is not active"}'
                mock_post.return_value.json.return_value = {'statusCode': 403, 'message': 'Organization is not active'}
                r_init = self.client.post('/nahju/paiement/initier/', {'telephone': '771234567'})
                self.assertEqual(r_init.status_code, 200)
                init_html = r_init.content.decode('utf-8')
                self.assertIn('pay.wave.com/m/M_sn_oKJOjytvdNuN/c/sn/?amount=500', init_html)
                self.assertNotIn('NHJ-', init_html)
                self.assertNotIn('DexPay', init_html)

        achat_w = NahjuAchat.objects.filter(user=self.user).order_by('-date_creation').first()
        self.assertIsNotNone(achat_w)
        self.assertEqual(achat_w.montant, 500)
        r_decl = self.client.post(f'/nahju/paiement/wave/{achat_w.id}/', {'telephone': '77 123 45 67'})
        self.assertEqual(r_decl.status_code, 200)
        self.assertIn('Validation en cours', r_decl.content.decode('utf-8'))
        achat_w.refresh_from_db()
        self.assertEqual(achat_w.statut, 'PENDING')
        self.assertFalse(NahjuAchat.get_access_summary(self.user).get('final_exam_unlocked'))

        # 4) Anti-spoofing webhook (403) & protection IDOR (404)
        User = get_user_model()
        attacker = User.objects.create_user(username='nhj_attacker', password='Password123!')
        with patch('bibliotheque.fedapay_service.requests.get') as mock_get:
            mock_get.return_value.status_code = 404
            mock_get.return_value.content = b'{}'
            mock_get.return_value.json.return_value = {}
            r_spoof = self.client.post(
                '/nahju/paiement/webhook/',
                json.dumps({'reference': achat_w.reference, 'status': 'paid'}),
                content_type='application/json',
            )
            self.assertEqual(r_spoof.status_code, 403)

        self.client.force_login(attacker)
        self.assertEqual(self.client.get(f'/nahju/paiement/statut/{achat_w.id}/').status_code, 404)
        self.assertEqual(self.client.post(f'/nahju/paiement/wave/{achat_w.id}/', {'telephone': '771112233'}).status_code, 404)

        # 5) NabooPay v2 checkout (500 F), sous-paiement -> DECLINED, puis webhook HMAC 500 F -> déblocage !
        self.client.force_login(self.user)
        order_nhj = '44444444-4444-4444-8444-444444444444'
        with self.settings(
            WAVE_API_KEY='',
            NABOOPAY_API_KEY='pk_live_naboo_test_key',
            NABOOPAY_WEBHOOK_SECRET='whsec_naboo_test',
        ):
            with patch('bibliotheque.fedapay_service.requests.post') as mock_post:
                def _naboo_nhj(url, json=None, headers=None, timeout=None):
                    self.assertEqual(int(json['products'][0]['price']), 500)
                    m = type('Resp', (), {})()
                    m.status_code = 200
                    body = {
                        'order_id': order_nhj,
                        'amount': 500,
                        'checkout_url': f'https://checkout.naboopay.com/checkout/{order_nhj}',
                        'transaction_status': 'pending',
                    }
                    m.content = str(body).encode('utf-8')
                    m.text = str(body)
                    m.json = lambda b=body: b
                    return m

                mock_post.side_effect = _naboo_nhj
                r_chk = self.client.post('/nahju/paiement/initier/', {'telephone': '771234567'})
                self.assertEqual(r_chk.status_code, 302)
                self.assertEqual(r_chk['Location'], f'https://checkout.naboopay.com/checkout/{order_nhj}')

            achat_n = NahjuAchat.objects.get(fedapay_transaction_id=order_nhj)
            self.assertEqual(achat_n.montant, 500)

            # Sous-paiement détecté (amount=100 < 500) -> DECLINED !
            with patch('bibliotheque.fedapay_service.requests.get') as mock_get:
                mock_get.return_value.status_code = 200
                mock_get.return_value.content = b'{"transaction_status":"paid","amount":100}'
                mock_get.return_value.json.return_value = {'order_id': order_nhj, 'transaction_status': 'paid', 'amount': 100}
                self.client.get(f'/nahju/paiement/callback/?reference={achat_n.reference}&status=success')
                achat_n.refresh_from_db()
                self.assertEqual(achat_n.statut, 'DECLINED')
                self.assertFalse(NahjuAchat.get_access_summary(self.user).get('final_exam_unlocked'))

            # Paiement valide via webhook signé HMAC (amount=500) -> APPROVED + déblocage complet
            achat_n.statut = 'PENDING'
            achat_n.save(update_fields=['statut'])
            wh_bytes = json.dumps({
                'order_id': order_nhj,
                'transaction_status': 'paid',
                'amount': 500,
            }).encode('utf-8')
            sig = _hmac.new(b'whsec_naboo_test', wh_bytes, hashlib.sha256).hexdigest()
            r_wh = self.client.post(
                '/nahju/paiement/webhook/',
                wh_bytes,
                content_type='application/json',
                HTTP_X_NABOOPAY_SIGNATURE=sig,
            )
            self.assertEqual(r_wh.status_code, 200)
            achat_n.refresh_from_db()
            self.assertEqual(achat_n.statut, 'APPROVED')
            self.assertTrue(NahjuAchat.get_access_summary(self.user).get('final_exam_unlocked'))

        r_unlocked = self.client.get('/nahju/examen/examen-final/')
        self.assertEqual(r_unlocked.status_code, 200)
        unlocked_body = r_unlocked.content.decode('utf-8')
        self.assertIn('id="nj-exam-root"', unlocked_body)
        self.assertIn('id="sdm-nj-exam-qs"', unlocked_body)

    def test_sequential_learning_progression_12_out_of_20_required(self):
        from .masaalik_data import MASAALIK_PORTES
        from .models import TazawwudModule, TazawwudLecon, TazawwudQuestion, TazawwudChoix, TazawwudProgression

        # ── A) MASAALIKUL JINAAN ──
        self.client.force_login(self.user)
        ch1_slug = MASAALIK_PORTES[0]['chapitres'][0]['slug']
        ch2_slug = MASAALIK_PORTES[0]['chapitres'][1]['slug']
        ch3_slug = MASAALIK_PORTES[0]['chapitres'][2]['slug']
        far_slug = MASAALIK_PORTES[1]['chapitres'][0]['slug']

        # Ch.1 accessible, Ch.2 / chapitre loin / petit test Porte 1 verrouillés au départ
        r_ch1 = self.client.get(f'/masaalik/chapitre/{ch1_slug}/')
        self.assertEqual(r_ch1.status_code, 200)
        self.assertIn('id="sdm-mj-deck"', r_ch1.content.decode('utf-8'))

        for locked_url in (
            f'/masaalik/chapitre/{ch2_slug}/',
            f'/masaalik/chapitre/{far_slug}/',
            '/masaalik/examen/porte-1/',
            '/masaalik/examen/porte-2/',
        ):
            rl = self.client.get(locked_url)
            self.assertEqual(rl.status_code, 200)
            html_l = rl.content.decode('utf-8')
            self.assertIn('Progression requise', html_l)
            self.assertNotIn('id="sdm-mj-deck"', html_l)
            self.assertNotIn('id="sdm-mj-exam-qs"', html_l)

        # Tentative directe de sauvegarde sur un chapitre verrouillé -> 403
        r_tamper = self.client.post(
            '/api/masaalik/save-progress/',
            json.dumps({'slug': ch2_slug, 'correct': 6, 'total': 6}),
            content_type='application/json',
        )
        self.assertEqual(r_tamper.status_code, 403)
        self.assertTrue(r_tamper.json().get('locked'))

        # Échec au Ch.1 avec < 12/20 (5/9 = 11.1/20) -> Ch.1 non validé, Ch.2 toujours verrouillé
        r_fail = self.client.post(
            '/api/masaalik/save-progress/',
            json.dumps({'slug': ch1_slug, 'correct': 5, 'total': 9}),
            content_type='application/json',
        )
        self.assertEqual(r_fail.status_code, 200)
        df = r_fail.json()
        self.assertLess(df['note_20'], 12)
        self.assertFalse(df['passed'])
        self.assertFalse(df['completed'])
        self.assertNotIn('id="sdm-mj-deck"', self.client.get(f'/masaalik/chapitre/{ch2_slug}/').content.decode('utf-8'))

        # Validation du Ch.1 avec exactement 12/20 (6/10) -> débloque Ch.2, garde Ch.3 & Porte 1 verrouillés
        r_pass1 = self.client.post(
            '/api/masaalik/save-progress/',
            json.dumps({'slug': ch1_slug, 'correct': 6, 'total': 10}),
            content_type='application/json',
        )
        self.assertEqual(r_pass1.status_code, 200)
        self.assertEqual(r_pass1.json()['note_20'], 12)
        self.assertTrue(r_pass1.json()['passed'])
        self.assertIn('id="sdm-mj-deck"', self.client.get(f'/masaalik/chapitre/{ch2_slug}/').content.decode('utf-8'))
        self.assertNotIn('id="sdm-mj-deck"', self.client.get(f'/masaalik/chapitre/{ch3_slug}/').content.decode('utf-8'))
        self.assertNotIn('id="sdm-mj-exam-qs"', self.client.get('/masaalik/examen/porte-1/').content.decode('utf-8'))

        # Valider tous les chapitres restants de Porte 1 débloque le petit test Porte 1 mais pas Porte 2
        for ch in MASAALIK_PORTES[0]['chapitres'][1:]:
            rp = self.client.post(
                '/api/masaalik/save-progress/',
                json.dumps({'slug': ch['slug'], 'correct': 4, 'total': 5}),
                content_type='application/json',
            )
            self.assertEqual(rp.status_code, 200)
            self.assertTrue(rp.json()['passed'])

        self.assertIn('id="sdm-mj-exam-qs"', self.client.get('/masaalik/examen/porte-1/').content.decode('utf-8'))
        self.assertNotIn('id="sdm-mj-exam-qs"', self.client.get('/masaalik/examen/porte-2/').content.decode('utf-8'))

        # ── B) NAHJU QADÂ'IL HÂJ ──
        nj_client = Client()
        # 2/6 = 6.7/20 sur Ch.1 -> Ch.2 reste bloqué
        r_nj_fail = nj_client.post(
            '/api/nahju/save-progress/',
            json.dumps({'slug': 'preambule-louanges', 'correct': 2, 'total': 6}),
            content_type='application/json',
        )
        self.assertFalse(r_nj_fail.json()['passed'])
        self.assertNotIn('id="sdm-nj-deck"', nj_client.get('/nahju/chapitre/origine-titre-prieres/').content.decode('utf-8'))

        # 4/6 = 13.3/20 sur Ch.1 -> Ch.2 débloqué, Porte 1 encore bloquée tant que Ch.2 < 12/20
        r_nj_ok1 = nj_client.post(
            '/api/nahju/save-progress/',
            json.dumps({'slug': 'preambule-louanges', 'correct': 4, 'total': 6}),
            content_type='application/json',
        )
        self.assertTrue(r_nj_ok1.json()['passed'])
        self.assertIn('id="sdm-nj-deck"', nj_client.get('/nahju/chapitre/origine-titre-prieres/').content.decode('utf-8'))
        self.assertNotIn('id="sdm-nj-exam-qs"', nj_client.get('/nahju/examen/porte-1/').content.decode('utf-8'))

        # Ch.2 validé à 12/20 -> Porte 1 débloquée
        nj_client.post(
            '/api/nahju/save-progress/',
            json.dumps({'slug': 'origine-titre-prieres', 'correct': 3, 'total': 5}),
            content_type='application/json',
        )
        self.assertIn('id="sdm-nj-exam-qs"', nj_client.get('/nahju/examen/porte-1/').content.decode('utf-8'))

        # ── C) TAZAWWUDU-Ç-ÇIGHÂR ──
        m1 = TazawwudModule.objects.create(numero=1, titre='Bâb 1 Test', description='D1')
        m2 = TazawwudModule.objects.create(numero=2, titre='Bâb 2 Test', description='D2')
        l1 = TazawwudLecon.objects.create(module=m1, numero=1, titre='Dars 1', texte_source='1. A', explication='E1')
        l2 = TazawwudLecon.objects.create(module=m1, numero=2, titre='Dars 2', texte_source='2. B', explication='E2')
        rev1 = TazawwudLecon.objects.create(module=m1, numero=90, titre='Révision Bâb 1', texte_source='R', explication='ER', est_revision_finale=True)
        l3 = TazawwudLecon.objects.create(module=m2, numero=3, titre='Dars 3', texte_source='3. C', explication='E3')
        for lec in (l1, l2, rev1, l3):
            q = TazawwudQuestion.objects.create(lecon=lec, texte=f'Q {lec.titre}', type_question='qcm', explication_reponse='Ex')
            TazawwudChoix.objects.create(question=q, texte='Vrai', est_correct=True)

        # L2, L3 et Révision Bâb 1 verrouillés avant d'avoir >= 12/20 à L1
        self.assertIn('id="sdm-tazawwud-deck"', self.client.get(f'/tazawwud/lecon/{l1.id}/').content.decode('utf-8'))
        for url_blocked in (
            f'/tazawwud/lecon/{l2.id}/',
            f'/tazawwud/quiz/{l2.id}/',
            f'/tazawwud/lecon/{l3.id}/',
            f'/tazawwud/revision/{rev1.id}/',
        ):
            r_b = self.client.get(url_blocked).content.decode('utf-8')
            self.assertIn('Progression requise', r_b)
            self.assertNotIn('id="sdm-tazawwud-deck"', r_b)
            self.assertNotIn('id="sdm-tz-quiz-data"', r_b)

        # POST sur leçon verrouillée L2 -> 403
        r_tz_tamper = self.client.post(
            '/api/tazawwud/save_score/',
            json.dumps({'lecon_id': l2.id, 'correct': 5, 'total': 5, 'score': 50}),
            content_type='application/json',
        )
        self.assertEqual(r_tz_tamper.status_code, 403)

        # Échec à L1 (2/5 = 8/20 < 12) -> pas validé, L2 reste verrouillé
        r_tz_fail = self.client.post(
            '/api/tazawwud/save_score/',
            json.dumps({'lecon_id': l1.id, 'correct': 2, 'total': 5, 'score': 20}),
            content_type='application/json',
        )
        self.assertEqual(r_tz_fail.status_code, 200)
        self.assertFalse(r_tz_fail.json()['passed'])
        prog_db = TazawwudProgression.objects.get(user=self.user)
        self.assertFalse(prog_db.lecons_terminees.filter(id=l1.id).exists())
        self.assertNotIn('id="sdm-tazawwud-deck"', self.client.get(f'/tazawwud/lecon/{l2.id}/').content.decode('utf-8'))

        # Validation L1 (3/5 = 12/20) -> L2 débloqué, L3 & Rev1 toujours verrouillés
        r_tz_ok1 = self.client.post(
            '/api/tazawwud/save_score/',
            json.dumps({'lecon_id': l1.id, 'correct': 3, 'total': 5, 'score': 30}),
            content_type='application/json',
        )
        self.assertEqual(r_tz_ok1.status_code, 200)
        self.assertTrue(r_tz_ok1.json()['passed'])
        self.assertTrue(prog_db.lecons_terminees.filter(id=l1.id).exists())
        self.assertIn('id="sdm-tazawwud-deck"', self.client.get(f'/tazawwud/lecon/{l2.id}/').content.decode('utf-8'))
        self.assertNotIn('id="sdm-tz-quiz-data"', self.client.get(f'/tazawwud/revision/{rev1.id}/').content.decode('utf-8'))
        self.assertNotIn('id="sdm-tazawwud-deck"', self.client.get(f'/tazawwud/lecon/{l3.id}/').content.decode('utf-8'))

        # Validation L2 (4/5 = 16/20) -> Révision Bâb 1 ET L3 (Bâb 2) débloqués
        r_tz_ok2 = self.client.post(
            '/api/tazawwud/save_score/',
            json.dumps({'lecon_id': l2.id, 'correct': 4, 'total': 5, 'score': 40}),
            content_type='application/json',
        )
        self.assertTrue(r_tz_ok2.json()['passed'])
        self.assertIn('id="sdm-tz-quiz-data"', self.client.get(f'/tazawwud/revision/{rev1.id}/').content.decode('utf-8'))
        self.assertIn('id="sdm-tazawwud-deck"', self.client.get(f'/tazawwud/lecon/{l3.id}/').content.decode('utf-8'))

    def test_trilingual_wolof_support_across_all_three_books(self):
        """Vérifie la couverture Wolof 100 % (Masaalik 1562, Nahju 244, Tazawwud 308), APIs et lecteurs."""
        from .masaalik_data import get_masaalik_stats, get_all_masaalik_bilingue_list, MASAALIK_PORTES
        from .nahju_data import get_nahju_stats, get_all_nahju_bilingue_list, NAHJU_PORTES
        from .tazawwud_data import get_tazawwud_stats, get_all_tazawwud_bilingue_api_list
        from .models import TazawwudModule, TazawwudLecon

        # 1. Couverture complète dans les données et statistiques
        ms_stats = get_masaalik_stats()
        nj_stats = get_nahju_stats()
        tz_stats = get_tazawwud_stats()
        self.assertEqual(ms_stats['total_versets'], 1562)
        self.assertEqual(ms_stats['wolof_count'], 1562)
        self.assertEqual(nj_stats['total_versets'], 244)
        self.assertEqual(nj_stats['wolof_count'], 244)
        self.assertEqual(tz_stats['total_versets'], 308)
        self.assertEqual(tz_stats['wolof_count'], 308)

        ms_all = get_all_masaalik_bilingue_list()
        nj_all = get_all_nahju_bilingue_list()
        tz_all = get_all_tazawwud_bilingue_api_list()
        self.assertEqual(len(ms_all), 1562)
        self.assertEqual(len(nj_all), 244)
        self.assertEqual(len(tz_all), 308)
        self.assertTrue(all(str(v.get('wo', '')).strip() for v in ms_all))
        self.assertTrue(all(str(v.get('wo', '')).strip() for v in nj_all))
        self.assertTrue(all(str(v.get('wo', '')).strip() for v in tz_all))
        self.assertTrue(any(str(v.get('two', '')).strip() for v in ms_all))
        self.assertTrue(any(str(v.get('two', '')).strip() for v in nj_all))

        # 2. APIs JSON trilingues
        self.client.force_login(self.user)
        for url, expected_len, require_two in (
            ('/api/masaalik/versets/', 1562, True),
            ('/api/nahju/versets/', 244, True),
            ('/api/tazawwud/versets/', 308, False),
        ):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200)
            payload = r.json()
            items = payload.get('versets', [])
            self.assertEqual(len(items), expected_len)
            self.assertTrue(all(str(v.get('wo', '')).strip() for v in items), url)
            if require_two:
                self.assertTrue(any(str(v.get('two', '')).strip() for v in items), url)

        # 3. Hubs, lecteurs intégraux & chapitres/leçons interactifs
        for hub_url in ('/apprentissage/', '/masaalik/', '/nahju/', '/tazawwud/'):
            rh = self.client.get(hub_url)
            self.assertEqual(rh.status_code, 200)
            body_h = rh.content.decode('utf-8')
            self.assertIn('Wolof', body_h, hub_url)

        for livre_url in ('/masaalik/livre/', '/nahju/livre/', '/tazawwud/livre/'):
            rl = self.client.get(livre_url)
            self.assertEqual(rl.status_code, 200)
            body_l = rl.content.decode('utf-8')
            self.assertIn('sdm_trilingual.js', body_l, livre_url)
            self.assertIn('AR·FR·WO', body_l, livre_url)
            self.assertIn('SDMTrilingual', body_l, livre_url)

        m1 = TazawwudModule.objects.create(numero=1, titre='Bâb 1 Wolof', description='D1')
        l1 = TazawwudLecon.objects.create(module=m1, numero=1, titre='Dars 1 Wolof', texte_source='1. A', explication='E1')
        ms_ch0 = MASAALIK_PORTES[0]['chapitres'][0]['slug']
        nj_ch0 = NAHJU_PORTES[0]['chapitres'][0]['slug']
        for chap_url in (
            f'/masaalik/chapitre/{ms_ch0}/',
            f'/nahju/chapitre/{nj_ch0}/',
            f'/tazawwud/lecon/{l1.id}/',
        ):
            rc = self.client.get(chap_url)
            self.assertEqual(rc.status_code, 200)
            body_c = rc.content.decode('utf-8')
            self.assertIn('AR·FR·WO', body_c, chap_url)
            self.assertIn('SDMTrilingual', body_c, chap_url)
            self.assertIn('renderWolofBlock', body_c, chap_url)
            self.assertIn('"wo":', body_c, chap_url)

    def test_masaalik_audio_book_and_offline_reader_stability(self):
        """Vérifie le livre audio Xam Xam (83 étapes, Partie 1->80, versets alignés) et les correctifs lecteur hors-ligne."""
        from .masaalik_audio_data import (
            get_masaalik_audio_stats,
            get_masaalik_audio_step,
            load_masaalik_audio_lessons,
        )

        load_masaalik_audio_lessons.cache_clear()
        lessons = load_masaalik_audio_lessons()
        stats = get_masaalik_audio_stats()
        self.assertEqual(len(lessons), 83)
        self.assertEqual(stats['total_steps'], 83)
        self.assertEqual(stats['with_audio'], 83)
        self.assertEqual(lessons[0]['part_label'], 'Introduction · Partie 1')
        self.assertTrue(lessons[0]['is_intro'])
        self.assertEqual(lessons[-1]['part_label'], 'Partie 80 (Fin)')
        self.assertEqual(lessons[-1]['v_end'], 1562)
        self.assertTrue(all(str(l.get('audio_url', '')).startswith('https://') for l in lessons))
        # Couverture séquentielle complète des versets 1..1562 sur les leçons 2..83
        covered = set()
        for l in lessons[1:]:
            self.assertGreaterEqual(l['v_start'], 1)
            self.assertGreaterEqual(l['v_end'], l['v_start'])
            covered.update(range(l['v_start'], l['v_end'] + 1))
        self.assertEqual(len(covered), 1562)

        s2 = get_masaalik_audio_step(2)
        self.assertIsNotNone(s2)
        self.assertEqual(s2['v_start'], 1)
        self.assertGreaterEqual(len(s2['versets']), 5)
        self.assertTrue(all(v.get('h1') and v.get('h2') for v in s2['versets']))

        # Pages Xam Xam Livre Audio + API JSON
        r_hub = self.client.get('/apprentissage/')
        self.assertEqual(r_hub.status_code, 200)
        self.assertIn('Diangue Massalikoul Djinane ak Serigne Alioune Badara Ndiaye', r_hub.content.decode('utf-8'))

        r_home = self.client.get('/masaalik/audio/')
        self.assertEqual(r_home.status_code, 200)
        body_home = r_home.content.decode('utf-8')
        self.assertIn('Introduction · Partie 1', body_home)
        self.assertIn('Partie 80 (Fin)', body_home)

        for step in (1, 2, 83):
            rp = self.client.get(f'/masaalik/audio/partie/{step}/')
            self.assertEqual(rp.status_code, 200)
            self.assertIn('mja-audio', rp.content.decode('utf-8'))

        r_api = self.client.get('/api/masaalik/audio/lessons/')
        self.assertEqual(r_api.status_code, 200)
        self.assertEqual(len(r_api.json().get('lessons', [])), 83)

        # Lecteur Hors-Ligne : slots à hauteur fixe (aucun chevauchement flex) et recyclage mémoire
        self.client.force_login(self.user)
        r_dl = self.client.get('/telechargements/')
        self.assertEqual(r_dl.status_code, 200)
        dl_html = r_dl.content.decode('utf-8')
        self.assertIn('vaultRecycle', dl_html)
        self.assertIn('vaultPump', dl_html)
        self.assertIn('display:block;', dl_html)

    def test_books_basmala_khutbah_introductions(self):
        """Vérifie la présence des introductions authentiques (Basmala / Khutbah AR·FR·WO) sur les 3 ouvrages."""
        from .masaalik_data import MASAALIK_EDITION_META
        from .nahju_data import NAHJU_EDITION_META
        from .tazawwud_data import TAZAWWUD_EDITION_META
        from .models import TazawwudModule, TazawwudLecon

        for meta, snippet_ar in (
            (MASAALIK_EDITION_META, "فَمَنْ كَانَ يَرْجُو لِقَاءَ رَبِّهِ"),
            (TAZAWWUD_EDITION_META, "أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ"),
            (NAHJU_EDITION_META, "حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ"),
        ):
            self.assertIn("بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ", meta.get("intro_ar", ""))
            self.assertIn(snippet_ar, meta.get("intro_ar", ""))
            self.assertTrue(len(meta.get("intro_fr", "")) > 120)
            self.assertTrue(len(meta.get("intro_wo", "")) > 120)

        self.client.force_login(self.user)
        m1 = TazawwudModule.objects.create(numero=1, titre='Bâb Intro', description='D1')
        l1 = TazawwudLecon.objects.create(module=m1, numero=1, titre='Dars Intro', texte_source='1. A', explication='E1')

        for url, snippet_ar in (
            ('/masaalik/livre/', "فَمَنْ كَانَ يَرْجُو لِقَاءَ رَبِّهِ"),
            ('/masaalik/chapitre/introduction-egalite/', "فَمَنْ كَانَ يَرْجُو لِقَاءَ رَبِّهِ"),
            ('/masaalik/audio/partie/2/', "فَمَنْ كَانَ يَرْجُو لِقَاءَ رَبِّهِ"),
            ('/tazawwud/livre/', "أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ"),
            (f'/tazawwud/lecon/{l1.id}/', "أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ"),
            ('/nahju/livre/', "حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ"),
            ('/nahju/chapitre/preambule-louanges/', "حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ"),
        ):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            html = r.content.decode('utf-8')
            self.assertIn('sdm-intro-card', html, url)
            self.assertIn(snippet_ar, html, url)

    def test_offline_reader_stability_and_audio_stream_config(self):
        """Vérifie le lecteur hors-ligne anti-crash/retour et la stabilité du streaming audio."""
        import os
        from django.conf import settings

        base = settings.BASE_DIR
        with open(os.path.join(base, 'Procfile'), 'r', encoding='utf-8') as f:
            procfile = f.read()
        self.assertIn('--worker-class gthread', procfile)
        self.assertIn('--timeout 120', procfile)

        with open(os.path.join(base, 'static', 'sw.js'), 'r', encoding='utf-8') as f:
            sw_js = f.read()
        self.assertIn("OFFLINE_PAGES_CACHE = 'sdm-offline-pages-v2'", sw_js)

        with open(os.path.join(base, 'static', 'js', 'sdm_offline_vault.js'), 'r', encoding='utf-8') as f:
            vault_js = f.read()
        self.assertIn("CACHE_NAME = 'sdm-offline-pages-v2'", vault_js)

        with open(os.path.join(base, 'static', 'js', 'sdm_audio_engine.js'), 'r', encoding='utf-8') as f:
            audio_js = f.read()
        self.assertIn('audioProxyFallbackId', audio_js)
        self.assertNotIn("if (proxyUrl && !curSrc.includes('/proxy-audio/')", audio_js)

        self.client.force_login(self.user)
        r_dl = self.client.get('/telechargements/')
        self.assertEqual(r_dl.status_code, 200)
        dl_html = r_dl.content.decode('utf-8')
        self.assertIn('renderVaultSinglePage', dl_html)
        self.assertIn('toggleVaultReadMode', dl_html)
        self.assertIn('showVaultModalError', dl_html)
        self.assertIn('popstate', dl_html)
        self.assertNotIn('contain:content', dl_html)
        self.assertNotIn('window.location.href = fallbackUrl', dl_html)

    def test_serignes_ambient_calendar_zikr_reminders_and_quran_word_animation(self):
        """Vérifie les portraits des Serignes flottants, le calendrier mouride, les rappels Zikr/Al-Kahf et l'animation mot-à-mot du Coran."""
        import os
        from django.conf import settings

        base = settings.BASE_DIR
        with open(os.path.join(base, 'static', 'js', 'sdm_audio_engine.js'), 'r', encoding='utf-8') as f:
            audio_js = f.read()
        self.assertIn("window.addEventListener('online'", audio_js)
        self.assertIn('evt.persisted', audio_js)

        self.client.force_login(self.user)
        r_home = self.client.get('/')
        self.assertEqual(r_home.status_code, 200)
        home_html = r_home.content.decode('utf-8')
        self.assertIn('SDM_SERIGNES_AMBIENT', home_html)
        self.assertIn('applyAmbientSerignes', home_html)
        self.assertIn('serigne_fallou.jpg', home_html)
        self.assertIn('serigne_abdou_ahad.jpg', home_html)
        self.assertIn('home-pinned-program', home_html)

        self.assertTrue(os.path.exists(os.path.join(base, 'static', 'images', 'serignes', 'serigne_fallou.jpg')))
        self.assertTrue(os.path.exists(os.path.join(base, 'static', 'images', 'serignes', 'serigne_abdou_ahad.jpg')))

        r_cal = self.client.get('/calendrier/')
        self.assertEqual(r_cal.status_code, 200)
        cal_html = r_cal.content.decode('utf-8')
        self.assertIn('Grand Magal de Touba', cal_html)
        self.assertIn('Kazu Rajab · Magal de Serigne Fallou Mbacké', cal_html)
        self.assertIn('Gamou (Mawlid al-Nabi', cal_html)
        self.assertNotIn('Gamou Serigne Fallou', cal_html)
        self.assertNotIn('Magal de Serigne Saliou', cal_html)
        self.assertIn('gcal-days-grid', cal_html)
        self.assertIn('Muharram', cal_html)
        self.assertIn('Dhoul Hijja', cal_html)
        self.assertIn('pinCalProgram', cal_html)

        r_zikr = self.client.get('/zikr-compteur/')
        self.assertEqual(r_zikr.status_code, 200)
        zikr_html = r_zikr.content.decode('utf-8')
        self.assertIn('Salatou ala Nabi', zikr_html)
        self.assertIn('remJeudiGueChk', zikr_html)
        self.assertIn('remVendrediKahfChk', zikr_html)
        self.assertIn('surah=18', zikr_html)

        r_coran = self.client.get('/coran/')
        self.assertEqual(r_coran.status_code, 200)
        coran_html = r_coran.content.decode('utf-8')
        self.assertIn('quran-word', coran_html)
        self.assertIn('syncQuranWordHighlight', coran_html)
        self.assertIn('quranWordSweep', coran_html)


