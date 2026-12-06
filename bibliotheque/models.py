from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
import uuid


# ── KHASSIDA ──
class Khassida(models.Model):
    titre = models.CharField(max_length=255, db_index=True)
    auteur = models.CharField(max_length=255, default="Cheikh Ahmadou Bamba")
    fichier_pdf = models.FileField(upload_to='khassidas/')
    image_couverture = models.ImageField(upload_to='couvertures/', blank=True, null=True)
    est_premium = models.BooleanField(default=False, help_text="Cocher pour réserver ce contenu aux utilisateurs Premium")

    def __str__(self):
        return self.titre


# ── CORAN ──
class Coran(models.Model):
    titre = models.CharField(max_length=100, db_index=True)
    numero = models.IntegerField(blank=True, null=True)
    traduction_fr = models.TextField(blank=True, null=True)
    fichier_pdf = models.FileField(upload_to='coran_pdf/', blank=True, null=True)
    fichier_audio = models.FileField(upload_to='coran_audio/', blank=True, null=True)
    est_premium = models.BooleanField(default=False, help_text="Cocher pour réserver ce contenu aux utilisateurs Premium")

    def __str__(self):
        return self.titre


# ── ZIKR ──
class Zikr(models.Model):
    titre = models.CharField(max_length=200, db_index=True)
    texte_arabe = models.TextField(blank=True)
    transcription = models.TextField(blank=True)
    traduction = models.TextField(blank=True)
    objectif_par_defaut = models.PositiveIntegerField(default=33)
    fichier_audio = models.FileField(upload_to='zikrs_audio/', blank=True, null=True)
    est_premium = models.BooleanField(default=False, help_text="Cocher pour réserver ce contenu aux utilisateurs Premium")

    def __str__(self):
        return self.titre

# ── ZIKR COMMUNAUTAIRE ──
class SessionZikrCommunautaire(models.Model):
    titre = models.CharField(max_length=200, help_text="Ex: Grand Zikr du Vendredi")
    zikr = models.ForeignKey(Zikr, on_delete=models.CASCADE, related_name='sessions_communautaires', null=True, blank=True)
    zikr_personnalise = models.TextField(blank=True, null=True, help_text="Formule personnalisée si aucun zikr prédéfini n'est choisi")
    objectif_global = models.PositiveIntegerField(default=100000, help_text="Objectif total à atteindre par la communauté")
    compteur_actuel = models.PositiveIntegerField(default=0, help_text="Progression actuelle")
    createur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions_creees')
    est_prive = models.BooleanField(default=False)
    code_partage = models.CharField(max_length=50, blank=True, null=True, unique=True)
    date_debut = models.DateTimeField(auto_now_add=True)
    date_fin = models.DateTimeField(blank=True, null=True)
    est_actif = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if self.est_prive and not self.code_partage:
            self.code_partage = str(uuid.uuid4())[:8]
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-date_debut']

    def __str__(self):
        return self.titre

class ParticipationZikrCommunautaire(models.Model):
    session = models.ForeignKey(SessionZikrCommunautaire, on_delete=models.CASCADE, related_name='participations')
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='participations_zikr')
    contribution = models.PositiveIntegerField(default=0)
    date_derniere_contribution = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('session', 'utilisateur')
        ordering = ['-contribution', 'date_derniere_contribution']

    def __str__(self):
        return f"{self.utilisateur.username} - {self.contribution} sur {self.session.titre}"

# ── HISTORIQUE ──
class Historique(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='historiques')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    date_lecture = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_lecture']

    def __str__(self):
        return f"{self.user.username} a écouté un(e) {self.content_type.model} (ID: {self.object_id}) le {self.date_lecture}"


# ── PROGRESSION LECTURE ──
class ProgressionLecture(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='progressions')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    page_actuelle = models.PositiveIntegerField(default=1)
    derniere_mise_a_jour = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'content_type', 'object_id')

    def __str__(self):
        return f"{self.user.username} - {self.content_object} (Page {self.page_actuelle})"


# ── WIRD ──
class Wird(models.Model):
    titre = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(max_length=200, unique=True, blank=True, null=True, db_index=True)
    auteur = models.CharField(max_length=255, default="Cheikh Ahmadou Bamba")
    introduction = models.TextField()
    description_courte = models.TextField(blank=True, help_text="Résumé pour la liste")
    image_couverture = models.ImageField(upload_to='wirds/', blank=True, null=True)
    transcription = models.TextField(blank=True, help_text="Transcription")
    traduction = models.TextField(blank=True, help_text="Traduction")
    nombre_repetitions = models.IntegerField(default=100)
    fichier_audio = models.FileField(upload_to='audios/wird', blank=True, null=True)
    est_premium = models.BooleanField(default=False, help_text="Cocher pour réserver ce contenu aux utilisateurs Premium")

    def __str__(self):
        return self.titre


class EtapeWird(models.Model):
    TYPES = [
        ('prep', 'Préparation'), ('protec', 'Protection'), ('invoc', 'Invocation'),
        ('istighfar', 'Istighfar'), ('shahada', 'Shahada'), ('salawat', 'Salawat'),
        ('tawheed', 'Tawheed'), ('cloture', 'Clôture'), ('quranic', 'Quranique')
    ]
    wird = models.ForeignKey(Wird, on_delete=models.CASCADE, related_name='etapes')
    numero = models.PositiveIntegerField()
    titre_arabe = models.CharField(max_length=255)
    titre_francais = models.CharField(max_length=255)
    texte_arabe = models.TextField()
    transliteration = models.TextField(blank=True)
    traduction_francais = models.TextField(blank=True)
    repetitions = models.PositiveIntegerField(default=1)
    duree_estimee = models.PositiveIntegerField(default=1, help_text="Minutes")
    notes_spirituelles = models.TextField(blank=True)
    type = models.CharField(max_length=20, choices=TYPES, default='invoc')
    conseil_spirituel = models.TextField(blank=True)
    fichier_audio = models.FileField(upload_to='audios/etapes/', blank=True, null=True)

    class Meta:
        ordering = ['numero']
        unique_together = ('wird', 'numero')

    def __str__(self):
        return f"{self.wird.titre} - Etape {self.numero}: {self.titre_francais}"


# ── CONTENU DU JOUR ──
class ContenuDuJour(models.Model):
    verset_du_jour = models.TextField(help_text="Verset en arabe et en français")
    beuyit_du_jour = models.TextField(help_text="vers de khassida")
    rappel_dujour = models.TextField()
    date = models.DateField(auto_now_add=True)

    def __str__(self):
        return f"Contenu du jour pour {self.date}"


# ── PARAMÈTRES PRIÈRE ──
class ParametresPriere(models.Model):
    ville = models.CharField(max_length=100, default="Touba")
    activer_adhan = models.BooleanField(default=True)
    fichier_adhan = models.FileField(upload_to='audios/adhan', blank=True, null=True)
    rappel_avant_priere = models.IntegerField(help_text="Minutes avant l'heure de la prière", default=15)

    def __str__(self):
        return f"Paramètres pour {self.ville}"


# ── PROFIL UTILISATEUR ──
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    est_premium = models.BooleanField(default=False)
    est_certifie = models.BooleanField(default=False, help_text="Badge Compte Certifié SDM")
    date_expiration = models.DateField(null=True, blank=True)
    type_soutien = models.CharField(max_length=20, choices=[('DON', 'Don'), ('ABO', 'Abonnement')], null=True)
    fcm_token = models.CharField(max_length=255, blank=True, null=True, help_text="Jeton Firebase Cloud Messaging pour les notifications push")
    latitude = models.FloatField(blank=True, null=True, help_text="Latitude pour le calcul des heures de prières")
    longitude = models.FloatField(blank=True, null=True, help_text="Longitude pour le calcul des heures de prières")
    fuseau_horaire = models.CharField(max_length=50, blank=True, null=True, help_text="Ex: Africa/Dakar")

    # Préférences de notifications
    notif_prieres = models.BooleanField(default=True, help_text="Recevoir les rappels de prière")
    notif_wird = models.BooleanField(default=True, help_text="Recevoir les rappels du wird quotidien")
    notif_nouveau_contenu = models.BooleanField(default=True, help_text="Être alerté des nouveaux Khassidas ou Audios")

    def __str__(self):
        return f"Profil de {self.user.username}"

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    try:
        instance.profile.save()
    except Profile.DoesNotExist:
        Profile.objects.create(user=instance)


# ── SONS / AUDIO ──
class Son(models.Model):
    CATEGORIES = [
        ('CORAN', 'Coran'),
        ('KHASSIDA', 'Khassida'),
        ('ADHAN', 'Adhan'),
        ('WAKHTANE', 'Wakhtane'),
        ('XAM_XAM', 'Xam Xam'),
        ('ZIKR', 'Zikr'),
        ('RAJASS', 'Rajass'),
    ]

    titre = models.CharField(max_length=200, db_index=True)
    auteur_voix = models.CharField(max_length=150, blank=True, null=True, help_text="Nom du Kourel, du conférencier ou du Rajass")
    categorie = models.CharField(max_length=20, choices=CATEGORIES, default='KHASSIDA', db_index=True)
    fichier_audio = models.FileField(
        upload_to='sons/',
        blank=True,
        null=True
    )
    lien_audio_externe = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        help_text="Lien Cloudinary ou externe (prioritaire sur le fichier local)"
    )
    date_ajout = models.DateTimeField(auto_now_add=True)
    est_premium = models.BooleanField(default=False, help_text="Cocher pour réserver ce contenu aux utilisateurs Premium")

    def __str__(self):
        return f"{self.titre} ({self.get_categorie_display()})"

    class Meta:
        verbose_name = "Son"
        verbose_name_plural = "Sons"
        ordering = ['-date_ajout']


# ── HISTORIQUE ZIKR ──
class HistoriqueZikr(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    zikr = models.ForeignKey(Zikr, on_delete=models.CASCADE)
    nombre_total = models.PositiveIntegerField()
    date_seance = models.DateTimeField(auto_now_add=True)


# ── PROGRESSION GÉNÉRALE ──
class ProgressionGenerale(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    derniere_lecture = models.DateTimeField(auto_now=True)
    termine = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Progression Générale"


# ── HISTORIQUE CONSULTATION ──
class HistoriqueConsultation(models.Model):
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    titre = models.CharField(max_length=255)
    categorie = models.CharField(max_length=50)
    date_vue = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} a lu {self.titre} ({self.date_vue})"


# ── FAVORIS ──
class Favori(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favoris')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    date_ajout = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_ajout']
        unique_together = ('user', 'content_type', 'object_id')

    def __str__(self):
        return f"{self.user.username} a ajouté un(e) {self.content_type.model} (ID: {self.object_id}) à ses favoris"


# ── TELECHARGEMENTS ──
class Telechargement(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='telechargements')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    date_telechargement = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_telechargement']
        unique_together = ('user', 'content_type', 'object_id')

    def __str__(self):
        return f"{self.user.username} a téléchargé un(e) {self.content_type.model} (ID: {self.object_id})"



# ── HISTORIQUE WIRD ──
class HistoriqueWird(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    wird = models.ForeignKey(Wird, on_delete=models.CASCADE)
    etape_max = models.PositiveIntegerField(default=1)
    complete = models.BooleanField(default=False)
    temps_total = models.DurationField(null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    derniere_activite = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.wird.titre} ({'Fini' if self.complete else 'En cours'})"

# ── NOTIFICATIONS ──
class Notification(models.Model):
    TYPES_NOTIF = [
        ('PRIERE', 'Prière'),
        ('WIRD', 'Wird'),
        ('ZIKR', 'Zikr'),
        ('NOUVEAU', 'Nouveau Contenu'),
        ('RAPPEL', 'Rappel Spirituel'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    titre = models.CharField(max_length=200)
    message = models.TextField()
    type_notif = models.CharField(max_length=20, choices=TYPES_NOTIF, default='RAPPEL')
    url_action = models.CharField(max_length=255, blank=True, null=True, help_text="URL vers laquelle rediriger au clic")
    est_lue = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_creation']
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return f"Notif ({self.type_notif}) pour {self.user.username}: {self.titre}"


# ── PROGRESSION WIRD ──
class ProgressionWird(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    wird = models.ForeignKey(Wird, on_delete=models.CASCADE)
    etape_courante = models.PositiveIntegerField(default=1)
    repetitions_faites = models.PositiveIntegerField(default=0)
    temps_ecoule = models.DurationField(null=True, blank=True)
    derniere_modif = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'wird')

# ── KAAMIL BI (Khatm du Coran) ──
class SessionKaamil(models.Model):
    titre = models.CharField(max_length=200, default="KAAMIL BI - Lecture du Coran", help_text="Titre de la session")
    createur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions_kaamil_creees')
    est_prive = models.BooleanField(default=False, help_text="Si coché, accessible uniquement par lien")
    code_partage = models.CharField(max_length=50, blank=True, null=True, unique=True)
    date_debut = models.DateTimeField(auto_now_add=True)
    est_actif = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if self.est_prive and not self.code_partage:
            self.code_partage = str(uuid.uuid4())[:8]
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.titre} ({'Privé' if self.est_prive else 'Public'})"

class JukkiKaamil(models.Model):
    session = models.ForeignKey(SessionKaamil, on_delete=models.CASCADE, related_name='jukkis')
    numero = models.IntegerField(help_text="Numéro du Jukki (1 à 30)")
    utilisateur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='jukkis_pris')
    est_termine = models.BooleanField(default=False)
    date_prise = models.DateTimeField(null=True, blank=True)
    date_fin = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('session', 'numero')
        ordering = ['numero']

    def __str__(self):
        return f"Jukki {self.numero} - {self.session.titre}"

@receiver(post_save, sender=SessionKaamil)
def creer_les_30_jukkis(sender, instance, created, **kwargs):
    if created:
        jukkis = [JukkiKaamil(session=instance, numero=i) for i in range(1, 31)]
        JukkiKaamil.objects.bulk_create(jukkis)


# ── QUIZZ ISLAMIQUE ──
class CategorieQuiz(models.Model):
    nom = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    icone = models.CharField(max_length=50, default='fa-solid fa-book', help_text="Classe FontAwesome")

    def __str__(self):
        return self.nom

class NiveauQuiz(models.Model):
    numero = models.IntegerField(unique=True)
    nom = models.CharField(max_length=100)
    points_requis = models.IntegerField(default=0, help_text="Points cumulés nécessaires pour débloquer ce niveau")

    class Meta:
        ordering = ['numero']

    def __str__(self):
        return f"Niveau {self.numero}: {self.nom}"

class Question(models.Model):
    categorie = models.ForeignKey(CategorieQuiz, on_delete=models.CASCADE, related_name='questions')
    niveau = models.ForeignKey(NiveauQuiz, on_delete=models.CASCADE, related_name='questions')
    texte = models.TextField()
    points = models.IntegerField(default=10)
    explication = models.TextField(blank=True, null=True, help_text="Affiché après réponse pour éduquer le joueur")

    def __str__(self):
        return self.texte

class Choix(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choix')
    texte = models.CharField(max_length=255)
    est_correct = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.texte} ({self.question.texte})"

class ScoreJoueur(models.Model):
    utilisateur = models.OneToOneField(User, on_delete=models.CASCADE, related_name='score_quiz')
    points_totaux = models.IntegerField(default=0)
    niveau_actuel = models.ForeignKey(NiveauQuiz, on_delete=models.SET_NULL, null=True, blank=True)

    def verifier_niveau(self):
        niveaux = NiveauQuiz.objects.filter(points_requis__lte=self.points_totaux).order_by('-points_requis')
        if niveaux.exists():
            self.niveau_actuel = niveaux.first()
            self.save()

    def __str__(self):
        return f"{self.utilisateur.username} - {self.points_totaux} pts"

@receiver(post_save, sender=User)
def creer_score_joueur(sender, instance, created, **kwargs):
    if created:
        ScoreJoueur.objects.create(utilisateur=instance)

class DefiMultijoueur(models.Model):
    createur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='defis_crees')
    code_partage = models.CharField(max_length=10, unique=True, blank=True)
    niveau_choisi = models.ForeignKey(NiveauQuiz, on_delete=models.CASCADE)
    date_creation = models.DateTimeField(auto_now_add=True)
    est_actif = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.code_partage:
            self.code_partage = str(uuid.uuid4())[:6].upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Défi {self.code_partage} par {self.createur.username}"

class ParticipationDefi(models.Model):
    defi = models.ForeignKey(DefiMultijoueur, on_delete=models.CASCADE, related_name='participations')
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE)
    score = models.IntegerField(default=0)
    date_participation = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('defi', 'utilisateur')

    def __str__(self):
        return f"{self.utilisateur.username} - {self.score} pts sur Défi {self.defi.code_partage}"

# ── TAZAWWUDU-Ç-ÇIGHÂR (Gamification) ──

class TazawwudModule(models.Model):
    numero = models.IntegerField(unique=True)
    titre = models.CharField(max_length=255)
    description = models.TextField()
    icone = models.CharField(max_length=100, default="fa-book-open")
    
    class Meta:
        ordering = ['numero']

    def __str__(self):
        return f"Module {self.numero} : {self.titre}"

class TazawwudLecon(models.Model):
    module = models.ForeignKey(TazawwudModule, on_delete=models.CASCADE, related_name="lecons")
    numero = models.IntegerField()
    titre = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    texte_source = models.TextField(help_text="Texte original du livre", blank=True, null=True)
    explication = models.TextField(help_text="Explication pédagogique", blank=True, null=True)
    a_retenir = models.TextField(help_text="Points clés (Markdown)", blank=True, null=True)
    vers_debut = models.IntegerField(blank=True, null=True)
    vers_fin = models.IntegerField(blank=True, null=True)
    est_revision_finale = models.BooleanField(default=False, help_text="Vrai si c'est la révision intense de fin de module")

    class Meta:
        ordering = ['module__numero', 'numero']

    def __str__(self):
        return f"{self.module.numero}.{self.numero} - {self.titre}"

class TazawwudQuestion(models.Model):
    TYPE_CHOICES = [
        ('qcm', 'QCM'),
        ('vrai_faux', 'Vrai/Faux'),
        ('association', 'Association'),
        ('texte_court', 'Réponse Courte'),
    ]
    DIFFICULTE_CHOICES = [
        ('facile', 'Facile'),
        ('moyen', 'Moyen'),
        ('difficile', 'Difficile'),
    ]
    lecon = models.ForeignKey(TazawwudLecon, on_delete=models.CASCADE, related_name="questions")
    texte = models.CharField(max_length=500)
    type_question = models.CharField(max_length=20, choices=TYPE_CHOICES, default='qcm')
    difficulte = models.CharField(max_length=20, choices=DIFFICULTE_CHOICES, default='moyen')
    ordre = models.IntegerField(default=0)
    donnees_extra = models.JSONField(default=dict, blank=True, help_text="Paires pour association ou variantes texte court")
    explication_reponse = models.TextField(help_text="S'affiche après la réponse pour expliquer")
    points = models.IntegerField(default=10)

    class Meta:
        ordering = ['ordre', 'id']

    def __str__(self):
        return f"[{self.get_type_question_display()}] {self.texte}"

class TazawwudChoix(models.Model):
    question = models.ForeignKey(TazawwudQuestion, on_delete=models.CASCADE, related_name="choix")
    texte = models.CharField(max_length=255)
    est_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.texte

class TazawwudConcept(models.Model):
    lecon = models.ForeignKey(TazawwudLecon, on_delete=models.CASCADE, related_name="concepts")
    titre = models.CharField(max_length=255)
    definition = models.TextField()

    def __str__(self):
        return self.titre

class TazawwudProgression(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="tazawwud_progression")
    module_courant = models.ForeignKey(TazawwudModule, on_delete=models.SET_NULL, null=True, blank=True)
    lecon_courante = models.ForeignKey(TazawwudLecon, on_delete=models.SET_NULL, null=True, blank=True)
    lecons_terminees = models.ManyToManyField(TazawwudLecon, related_name="users_termines", blank=True)
    concepts_maitrises = models.ManyToManyField(TazawwudConcept, related_name="users_maitrises", blank=True)
    concepts_a_revoir = models.ManyToManyField(TazawwudConcept, related_name="users_a_revoir", blank=True)
    score_total = models.IntegerField(default=0)
    serie_jours = models.IntegerField(default=0)
    derniere_activite = models.DateField(auto_now=True)

    # ── Vies & Motivation ──
    vies_actuelles = models.IntegerField(default=3)
    vies_max = models.IntegerField(default=3)
    derniere_recuperation_vie = models.DateTimeField(default=timezone.now)

    # ── Social & Visibilité ──
    est_profil_public = models.BooleanField(default=True, help_text="Permet aux compagnons de voir la progression")
    points_semaine = models.IntegerField(default=0)
    derniere_semaine_reset = models.IntegerField(default=0)

    def __str__(self):
        return f"Progression de {self.user.username}"

    def verifier_semaine_reset(self):
        """Réinitialise les points hebdomadaires si la semaine ISO a changé."""
        from django.utils import timezone
        now = timezone.now().date()
        current_year_week = now.year * 100 + now.isocalendar()[1]
        if self.derniere_semaine_reset != current_year_week:
            self.points_semaine = 0
            self.derniere_semaine_reset = current_year_week
            self.save(update_fields=['points_semaine', 'derniere_semaine_reset'])

    def ajouter_points(self, points):
        self.verifier_semaine_reset()
        self.score_total += points
        self.points_semaine += points
        self.save(update_fields=['score_total', 'points_semaine'])

    def perdre_vie(self):
        if self.vies_actuelles > 0:
            self.vies_actuelles -= 1
            self.save(update_fields=['vies_actuelles'])
        return self.vies_actuelles

    def recharger_vies(self, nb=None):
        if nb is None:
            self.vies_actuelles = self.vies_max
        else:
            self.vies_actuelles = min(self.vies_max, self.vies_actuelles + nb)
        self.save(update_fields=['vies_actuelles'])
        return self.vies_actuelles

class TazawwudReponseHistorique(models.Model):
    """Enregistre chaque réponse pour identifier les notions mal maîtrisées."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tazawwud_reponses_historique")
    question = models.ForeignKey(TazawwudQuestion, on_delete=models.CASCADE, related_name="tentatives")
    est_correct = models.BooleanField()
    reponse_donnee = models.TextField(blank=True, null=True)
    date_tentative = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_tentative']

    def __str__(self):
        return f"{self.user.username} - {self.question.texte[:30]} ({'OK' if self.est_correct else 'ERR'})"

class TazawwudAchat(models.Model):
    """Gestion des paiements FedaPay pour les révisions intensives."""
    TYPE_ACHAT_CHOICES = [
        ('MODULE', 'Révision Intensive par Chapitre (500 FCFA)'),
        ('COMPLET', 'Forfait Complet Révisions & Finale (2000 FCFA)'),
    ]
    STATUT_CHOICES = [
        ('PENDING', 'En attente'),
        ('APPROVED', 'Payé / Validé'),
        ('DECLINED', 'Refusé'),
        ('CANCELED', 'Annulé'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tazawwud_achats")
    type_achat = models.CharField(max_length=20, choices=TYPE_ACHAT_CHOICES)
    module = models.ForeignKey(TazawwudModule, on_delete=models.SET_NULL, null=True, blank=True, related_name="achats")
    montant = models.IntegerField(help_text="Montant en FCFA (500 ou 2000)")
    reference = models.CharField(max_length=100, unique=True)
    fedapay_transaction_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='PENDING')
    date_creation = models.DateTimeField(auto_now_add=True)
    date_confirmation = models.DateTimeField(null=True, blank=True)
    metadata_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.user.username} - {self.type_achat} - {self.statut} ({self.montant} FCFA)"

    @classmethod
    def a_acces_revision(cls, user, module=None):
        """Vérifie si l'utilisateur a débloqué la révision d'un module ou tout le livre."""
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.is_staff:
            return True
        # Forfait complet valide ?
        if cls.objects.filter(user=user, type_achat='COMPLET', statut='APPROVED').exists():
            return True
        # Achat du module spécifique valide ?
        if module and cls.objects.filter(user=user, type_achat='MODULE', module=module, statut='APPROVED').exists():
            return True
        return False

class TazawwudCompagnon(models.Model):
    """Lien social entre apprenants."""
    STATUT_CHOICES = [
        ('EN_ATTENTE', 'En attente'),
        ('ACCEPTE', 'Accepté'),
        ('REFUSE', 'Refusé'),
    ]
    demandeur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tazawwud_demandes_envoyees")
    ami = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tazawwud_demandes_recues")
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='EN_ATTENTE')
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('demandeur', 'ami')
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.demandeur.username} -> {self.ami.username} ({self.statut})"

class TazawwudDefi(models.Model):
    """Défis de quiz entre compagnons."""
    STATUT_CHOICES = [
        ('EN_ATTENTE', 'En attente'),
        ('TERMINE', 'Terminé'),
        ('ANNULE', 'Annulé'),
    ]
    createur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tazawwud_defis_crees")
    adversaire = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="tazawwud_defis_recus")
    code = models.CharField(max_length=12, unique=True)
    module = models.ForeignKey(TazawwudModule, on_delete=models.SET_NULL, null=True, blank=True)
    questions_ids = models.JSONField(default=list)
    score_createur = models.IntegerField(null=True, blank=True)
    score_adversaire = models.IntegerField(null=True, blank=True)
    vainqueur = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="tazawwud_defis_gagnes")
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='EN_ATTENTE')
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_creation']

    def __str__(self):
        return f"Défi {self.code} ({self.createur.username} vs {self.adversaire.username if self.adversaire else '?'})"

class TazawwudBadge(models.Model):
    nom = models.CharField(max_length=100)
    description = models.TextField()
    icone = models.CharField(max_length=100)
    condition = models.CharField(max_length=255, help_text="Description de la condition d'obtention")

    def __str__(self):
        return self.nom

class TazawwudUserBadge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tazawwud_badges")
    badge = models.ForeignKey(TazawwudBadge, on_delete=models.CASCADE)
    date_obtention = models.DateTimeField(auto_now_add=True)


# ── WEB PUSH (VAPID) POUR NOTIFICATIONS BARRE OS MÊME APP FERMÉE ──
class WebPushConfig(models.Model):
    """Stocke la paire de clés VAPID persistante en base (singleton)."""
    public_key = models.TextField()
    private_key_pem = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"VAPID Config #{self.id}"


class WebPushSubscription(models.Model):
    """Abonnement Web Push d'un appareil (utilisateur connecté ou invité) + horaires de rappels."""
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="webpush_subscriptions")
    endpoint = models.TextField(unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    tz_offset_min = models.IntegerField(default=0, help_text="getTimezoneOffset() JS en minutes (0 pour Dakar/UTC)")
    prefs_json = models.JSONField(default=dict, blank=True)
    prayers_json = models.JSONField(default=list, blank=True)
    fired_json = models.JSONField(default=dict, blank=True)
    last_seen_son_id = models.IntegerField(default=0)
    last_seen_khassida_id = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        who = self.user.username if self.user else 'Invité'
        return f"PushSub({who}, active={self.is_active})"


class MasaalikAchat(models.Model):
    """Gestion des paiements Wave / DexPay pour les Tests Finaux & Portes de Masaalikul Jinaan."""

    UNIT_PRICE = 250
    FULL_RAW_PRICE = 1250
    FULL_PROMO_PRICE = 1060  # -15% sur 1 250 FCFA (1062.5 -> 1 060 FCFA)
    ORDERED_TARGETS = ['porte-1', 'porte-2', 'porte-3', 'porte-4', 'examen-final']
    DOOR_MAX_VERSE = {1: 601, 2: 872, 3: 1087, 4: 1562}

    TARGET_LABELS = {
        'porte-1': 'Test de Fin · Porte I (débloque Porte II)',
        'porte-2': 'Test de Fin · Porte II (débloque Porte III)',
        'porte-3': 'Test de Fin · Porte III (débloque Porte IV)',
        'porte-4': 'Test de Fin · Porte IV (accès Examen Final)',
        'examen-final': 'Grand Examen Final · Masaalikul Jinaan',
        'COMPLET': 'Pack Complet Masaalikul Jinaan (-15%)',
    }

    TYPE_ACHAT_CHOICES = [
        ('PORTE', 'Test Final de Grande Porte (250 FCFA)'),
        ('FINAL', 'Grand Examen Final (250 FCFA)'),
        ('COMPLET', 'Pack Complet Tout Masaalikul Jinaan (-15%)'),
    ]
    STATUT_CHOICES = [
        ('PENDING', 'En attente'),
        ('APPROVED', 'Payé / Validé'),
        ('DECLINED', 'Refusé'),
        ('CANCELED', 'Annulé'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="masaalik_achats")
    type_achat = models.CharField(max_length=20, choices=TYPE_ACHAT_CHOICES)
    target_slug = models.CharField(max_length=40, db_index=True, default='porte-1')
    montant = models.IntegerField(help_text="Montant en FCFA (250 ou 1060 promo -15%)")
    reference = models.CharField(max_length=100, unique=True)
    fedapay_transaction_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='PENDING')
    date_creation = models.DateTimeField(auto_now_add=True)
    date_confirmation = models.DateTimeField(null=True, blank=True)
    metadata_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.user.username} - {self.target_slug} - {self.statut} ({self.montant} FCFA)"

    @classmethod
    def get_access_summary(cls, user):
        """Calcule les Portes et Tests Finaux débloqués ainsi que le tarif promo (-15%) restant."""
        is_staff = bool(user and user.is_authenticated and (user.is_superuser or user.is_staff))
        if is_staff:
            unlocked_targets = set(cls.ORDERED_TARGETS)
            return {
                'is_staff': True,
                'has_full_pack': True,
                'paid_targets': set(cls.ORDERED_TARGETS),
                'unlocked_doors': {1, 2, 3, 4},
                'unlocked_exams': set(cls.ORDERED_TARGETS),
                'remaining_targets': [],
                'remaining_count': 0,
                'raw_total': 0,
                'pack_price': 0,
                'discount_fcfa': 0,
                'max_verse': 1562,
            }

        paid_targets = set()
        has_full_pack = False
        if user and user.is_authenticated:
            approved = list(
                cls.objects.filter(user=user, statut='APPROVED').values_list('type_achat', 'target_slug')
            )
            for t_achat, t_slug in approved:
                if t_achat == 'COMPLET' or t_slug == 'COMPLET':
                    has_full_pack = True
                    paid_targets = set(cls.ORDERED_TARGETS)
                    break
                if t_slug in cls.ORDERED_TARGETS:
                    paid_targets.add(t_slug)

        if has_full_pack:
            unlocked_doors = {1, 2, 3, 4}
            unlocked_exams = set(cls.ORDERED_TARGETS)
            remaining = []
        else:
            # Progression séquentielle : Porte I est toujours ouverte à l'étude ;
            # Porte k+1 et Test Final k+1 nécessitent que Porte 1..k soient payés.
            unlocked_doors = {1}
            unlocked_exams = set()
            if 'porte-1' in paid_targets:
                unlocked_exams.add('porte-1')
                unlocked_doors.add(2)
                if 'porte-2' in paid_targets:
                    unlocked_exams.add('porte-2')
                    unlocked_doors.add(3)
                    if 'porte-3' in paid_targets:
                        unlocked_exams.add('porte-3')
                        unlocked_doors.add(4)
                        if 'porte-4' in paid_targets:
                            unlocked_exams.add('porte-4')
                            if 'examen-final' in paid_targets:
                                unlocked_exams.add('examen-final')
            remaining = [t for t in cls.ORDERED_TARGETS if t not in paid_targets]

        rem_count = len(remaining)
        raw_total = rem_count * cls.UNIT_PRICE
        if rem_count == len(cls.ORDERED_TARGETS):
            pack_price = cls.FULL_PROMO_PRICE
        elif rem_count > 1:
            pack_price = int((raw_total * 0.85) // 5) * 5
        elif rem_count == 1:
            pack_price = cls.UNIT_PRICE
        else:
            pack_price = 0

        max_door = max(unlocked_doors) if unlocked_doors else 1
        return {
            'is_staff': False,
            'has_full_pack': has_full_pack or (rem_count == 0),
            'paid_targets': paid_targets,
            'unlocked_doors': unlocked_doors,
            'unlocked_exams': unlocked_exams,
            'remaining_targets': remaining,
            'remaining_count': rem_count,
            'raw_total': raw_total,
            'pack_price': pack_price,
            'discount_fcfa': max(0, raw_total - pack_price),
            'max_verse': cls.DOOR_MAX_VERSE.get(max_door, 601),
        }

    @classmethod
    def get_required_unlock_target_for_door(cls, summary, door_num):
        """Retourne le slug du premier test manquant pour accéder aux chapitres de door_num, ou None si libre."""
        if door_num <= 1 or door_num in summary['unlocked_doors']:
            return None
        for idx in range(1, door_num):
            slug = f'porte-{idx}'
            if slug not in summary['paid_targets']:
                return slug
        return f'porte-{max(1, door_num - 1)}'

    @classmethod
    def get_required_unlock_target_for_exam(cls, summary, exam_slug):
        """Retourne le slug du premier test à payer pour passer exam_slug, ou None si débloqué."""
        if exam_slug in summary['unlocked_exams'] or exam_slug == 'mes-erreurs':
            return None
        if exam_slug == 'examen-final':
            for slug in cls.ORDERED_TARGETS:
                if slug not in summary['paid_targets']:
                    return slug
            return 'examen-final'
        if exam_slug.startswith('porte-'):
            try:
                d_num = int(exam_slug.split('-')[1])
            except (IndexError, ValueError):
                return 'porte-1'
            for idx in range(1, d_num + 1):
                slug = f'porte-{idx}'
                if slug not in summary['paid_targets']:
                    return slug
            return exam_slug
        return 'porte-1'


