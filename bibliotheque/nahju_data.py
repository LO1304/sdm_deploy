"""
Nahju Qadâ'il Hâj (La Voie de la Satisfaction des Besoins) — Cheikh Ahmadou Bamba (KLM)
Parcours interactif étape par étape fidèle aux 244 versets (v.1 à v.244).
Organisation : 4 Grandes Portes, 12 Chapitres, lecteur bilingue Arabe vocalisé / Français,
tests de validation par Porte et Grand Examen Final multi-formats (100 questions).
"""

import json
import os
import re

NAHJU_EDITION_META = {
    "titre_ar": "نَهْجُ قَضَاءِ الْحَاجِ",
    "titre_fr": "Nahju Qadâ'il Hâj — La Voie de la Satisfaction des Besoins",
    "auteur": "Cheikh Ahmadou Bamba (KLM)",
    "edition": "Édition bilingue SDM Mouride (AR / FR)",
    "source_url": "https://cheikhibrafall.com/khassaide/nahdiou-ar-fr/index.html",
    "total_versets": 244,
}
try:
    _nj_json = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nahju_versets_bilingue.json")
    with open(_nj_json, "r", encoding="utf-8") as _f:
        _nj_meta = json.load(_f).get("meta") or {}
    for _k in ("basmala_ar", "intro_ar", "intro_fr", "intro_wo"):
        if _nj_meta.get(_k):
            NAHJU_EDITION_META[_k] = _nj_meta[_k]
except Exception:
    pass

NAHJU_PORTES = [
    {
        "id": 1,
        "code": "porte-1",
        "titre": "Porte I · Préambule & Fondements de l'Œuvre",
        "arabe": "مُقَدِّمَةُ الْكِتَابِ",
        "sous_titre": "2 chapitres · Louanges, modèle des Compagnons, genèse du poème & prières (v.1–45)",
        "icone": "fa-compass",
        "couleur": "from-emerald-600 to-teal-700",
        "accent": "#34D399",
        "chapitres": [
            {
                "num": 1,
                "slug": "preambule-louanges",
                "titre": "Introduction : Louanges, Salât & Modèle des Compagnons",
                "versets": "v.1 – v.18",
                "duree": "4 min",
                "icone": "fa-star-and-crescent",
                "resume": "Cheikh Ahmadou Bamba loue Allah d'avoir fait de la bonne conduite (al-adab) un voile d'honneur, prie sur le Prophète (PSL) élevé sur Al-Burâq, et décrit les vertus héroïques des Compagnons : dépense sans ostentation, confiance totale en Allah et attachement à l'Au-delà.",
                "passages": [
                    {"ref": "v.1 – v.5", "titre": "Humilité & privilège de la bonne conduite", "texte": "L'auteur se nomme humblement le fils de son maître qui ne vante que son prénom Muhammad. Il loue Allah d'avoir fait d'al-adab une parure qui couvre l'ignorance et une modeste ascendance."},
                    {"ref": "v.6 – v.8", "titre": "Prières sur le Prophète (PSL) et sa famille", "texte": "Éloge du Prophète Muhammad (PSL) qui s'éleva sur Al-Burâq pour appeler à Allah par la plus haute éducation morale, ainsi que de sa famille et ses nobles compagnons."},
                    {"ref": "v.9 – v.14", "titre": "Vertus des Compagnons", "texte": "Ils domptèrent leurs âmes charnelles, dépensèrent leurs biens sans ostentation ni hypocrisie, s'en remirent entièrement au Pourvoyeur et n'abandonnèrent aucun ordre divin par peur ou pauvreté."},
                    {"ref": "v.15 – v.18", "titre": "Lumière du savoir et agrément divin", "texte": "Ils dissipèrent les ténèbres par la science, l'action et l'entente fraternelle, goûtant la saveur spirituelle jusqu'à obtenir la satisfaction d'Allah."},
                ],
                "questions": [
                    {"q": "Selon le vers 4, que fait Allah de la belle bienséance (al-adab) ?", "options": ["Un moyen de richesse matérielle", "Un voile qui couvre l'ignorance et une modeste origine", "Une dispense de prière", "Un titre héréditaire"], "answer": 1, "explication": "v.4 : Allah fait de la bonne conduite un voile qui dissimule l'ignorance et une modeste ascendance."},
                    {"q": "À quelles deux catégories d'hommes Allah réserve-t-Il la réussite et la rectitude (v.5) ?", "options": ["Aux gens fortunés et célèbres", "Aux gens de savoir et de bonne conduite", "Aux voyageurs uniquement", "Aux poètes profanes"], "answer": 1, "explication": "v.5 privilégie les gens de science et de noble conduite (ahl al-'ilm wal-âdâb)."},
                    {"q": "Quelle monture céleste est citée dans la prière sur le Prophète (v.6) ?", "options": ["Al-Burâq", "Une chamelle blanche", "Un navire", "Un nuage"], "answer": 0, "explication": "v.6 évoque celui qui s'est élevé sur Al-Burâq lors de l'Ascension."},
                    {"q": "Comment les Compagnons dépensaient-ils leurs richesses (v.10) ?", "options": ["Pour être félicités en public", "Uniquement pour les rois", "Dans la voie d'Allah, sans ostentation ni hypocrisie", "Avec regret"], "answer": 2, "explication": "v.10 : ils dépensèrent leurs biens sans ri'â (ostentation) ni nifâq (hypocrisie)."},
                    {"q": "Qu'est-ce qui ne détourna jamais les Compagnons des ordres d'Allah (v.13–14) ?", "options": ["La peur, la pauvreté ou les richesses des marchés", "Les voyages lointains", "La lecture des livres", "Les conseils des savants"], "answer": 0, "explication": "v.13–14 : ni la crainte, ni le dénuement, ni l'attrait des foires ne les détournèrent."},
                    {"q": "Par quels trois moyens les Compagnons dissipèrent-ils les ténèbres des horizons (v.15) ?", "options": ["L'or, la force et la ruse", "La science, l'action et la concorde", "Le silence, le jeûne et l'exil", "L'isolement et le commerce"], "answer": 1, "explication": "v.15 cite explicitement la science (al-'ilm), l'action (al-'amal) et l'entente (al-wifâq)."},
                ],
            },
            {
                "num": 2,
                "slug": "origine-titre-prieres",
                "titre": "Origine du Poème, Titre & Prières de l'Auteur",
                "versets": "v.19 – v.45",
                "duree": "5 min",
                "icone": "fa-scroll",
                "resume": "Cheikh Ahmadou Bamba explique que ce poème répond à la demande de disciples sincères réclamant un guide versifié d'al-adab. Il révèle sa source — la prose de Cheikh Ahmad Dal-Hâj —, donne le titre de l'œuvre (v.36) et formule d'ardentes invocations de protection et d'agrément.",
                "passages": [
                    {"ref": "v.19 – v.24", "titre": "Demande des disciples et valeur d'al-adab", "texte": "Sans la bienséance, le serviteur est privé de profit. Elle illumine le cœur, rapproche du Paradis, attire l'estime des voisins et éloigne du Feu."},
                    {"ref": "v.25 – v.30", "titre": "La prose d'Al-Hâjî et la concision", "texte": "L'auteur s'empresse de versifier la prose du saint homme al-Hâjî (Dal-Hâj), qui réunit avec concision l'essentiel dispersé chez les anciens."},
                    {"ref": "v.31 – v.36", "titre": "Appel aux étudiants & titre du poème", "texte": "Ce traité profite autant au débutant qu'au maître accompli. Il est intitulé Nahju Qadâ'il Hâj fî Hasdi Zar'i Shaykhinâ ad-Dalhâjî (v.36)."},
                    {"ref": "v.37 – v.45", "titre": "Invocations d'ouverture et transition", "texte": "L'auteur implore l'agrément divin, la préservation contre l'ostentation, la vanité ('ujb) et Satan, avant d'ouvrir l'exposé des règles de conduite."},
                ],
                "questions": [
                    {"q": "En réponse à qui Cheikh Ahmadou Bamba a-t-il composé cet ouvrage (v.19–20) ?", "options": ["À des gouverneurs", "À des disciples repentants demandant un traité sur al-adab", "À des marchands en voyage", "À des poètes de cour"], "answer": 1, "explication": "v.19–20 : des disciples revenus vers Allah demandèrent un poème traitant de la bonne conduite."},
                    {"q": "Quels effets spirituels produit al-adab selon les vers 23–24 ?", "options": ["Il illumine le cœur, rapproche du Paradis et éloigne de l'Enfer", "Il dispense du travail quotidien", "Il garantit un long sommeil", "Il remplace la science"], "answer": 0, "explication": "v.23–24 : la bienséance illumine le cœur, rapproche du Paradis et éloigne des feux."},
                    {"q": "Quelle source en prose est versifiée dans ce poème (v.26 & v.46) ?", "options": ["Le Muwatta", "L'ouvrage en prose du saint Cheikh Ahmad Dal-Hâj", "La Risâla d'Ibn Abî Zayd", "Un recueil d'astronomie"], "answer": 1, "explication": "v.26 & v.46 mentionnent la prose du saint savant Cheikh Ahmad Dal-Hâj."},
                    {"q": "Pourquoi l'auteur préfère-t-il la concision à la prolixité (v.28) ?", "options": ["Par manque de papier", "Parce que le concis suffisant vaut mieux que l'abondance pénible", "Pour cacher les secrets", "Pour imiter la prose profane"], "answer": 1, "explication": "v.28 : tout ce qui est bref et suffisant est meilleur que ce qui est long et ardu."},
                    {"q": "Qui tire profit de ce traité selon le vers 34 ?", "options": ["Les débutants uniquement", "Les savants uniquement", "Le débutant et le savant accompli à égalité", "Les voyageurs seulement"], "answer": 2, "explication": "v.34 : « Le novice et l'accompli y puisent un profit égal, et son bien est sans fin. »"},
                    {"q": "Contre quels deux vices intérieurs majeurs l'auteur demande-t-il protection au vers 39 ?", "options": ["La colère et la faim", "L'ostentation (riyâ') et la vanité ('ujb)", "L'oubli et la fatigue", "La timidité et le silence"], "answer": 1, "explication": "v.39 implore la protection contre ar-riyâ' (l'ostentation) et al-'ujb (l'autosatisfaction)."},
                ],
            },
        ],
    },
    {
        "id": 2,
        "code": "porte-2",
        "titre": "Porte II · Chapitre I : Règles Générales de Bonne Conduite",
        "arabe": "الْبَابُ الْأَوَّلُ · آدَابٌ عَامَّةٌ",
        "sous_titre": "5 chapitres · Droits d'Allah, assemblée, regard, parole, pudeur, salut, parents, voyage & hospitalité (v.46–158)",
        "icone": "fa-hands-holding-circle",
        "couleur": "from-teal-700 to-cyan-800",
        "accent": "#2DD4BF",
        "chapitres": [
            {
                "num": 3,
                "slug": "droits-dieu-egalite",
                "titre": "Section 1 : Droits d'Allah, Douceur & Humilité",
                "versets": "v.46 – v.57",
                "duree": "4 min",
                "icone": "fa-heart",
                "resume": "Le Chapitre I s'ouvre sur la règle d'or d'al-adab : être tendre envers les cadets comme un père et une mère, honorer tout aîné même modeste, n'exiger aucun égard pour soi-même, et traiter tous les hommes comme l'on voudrait être traité, en respectant en eux le droit de leur Créateur.",
                "passages": [
                    {"ref": "v.46 – v.50", "titre": "Les trois piliers d'al-adab", "texte": "Compassion paternelle et maternelle envers le plus jeune, vénération envers l'aîné, et égalité fraternelle envers son semblable pour la seule Face d'Allah."},
                    {"ref": "v.51 – v.54", "titre": "Conseil bienveillant et effacement personnel", "texte": "Ne refuse jamais un conseil salutaire au cadet ; respecte l'aîné fût-il faible ; ne revendique aucun droit d'honneur pour toi-même."},
                    {"ref": "v.55 – v.57", "titre": "La règle de réciprocité", "texte": "Exige la bienséance de toi-même sans l'imposer aux autres, agis envers tous comme tu souhaites qu'on agisse envers toi, et respecte le droit d'Allah en chaque créature."},
                ],
                "questions": [
                    {"q": "Comment le vers 49 définit-il l'attitude à adopter envers le plus jeune et envers l'aîné ?", "options": ["Sévérité envers le jeune, indifférence envers l'aîné", "Compassion parentale envers le jeune et respect envers l'aîné", "Supériorité envers tous deux", "Distance froide envers chacun"], "answer": 1, "explication": "v.49 : être compatissant envers le petit comme père et mère, et honorer l'aîné."},
                    {"q": "Doit-on respecter une personne âgée même si elle paraît faible ou humble (v.52) ?", "options": ["Non, seuls les notables comptent", "Oui, il faut l'honorer même si elle semble faible ou modeste", "Seulement si elle est savante", "Uniquement dans sa famille"], "answer": 1, "explication": "v.52 ordonne explicitement de vénérer l'aîné même s'il paraît faible ou d'humble condition."},
                    {"q": "Que doit penser le disciple quant aux marques de glorification envers sa personne (v.54) ?", "options": ["Qu'il les mérite toujours", "Qu'il ne mérite aucune glorification, même de ceux qui l'aiment", "Qu'il doit les réclamer par écrit", "Qu'elles sont obligatoires"], "answer": 1, "explication": "v.54 : estime que tu n'as droit à aucune marque de vénération."},
                    {"q": "De qui dois-tu exiger l'application des règles de bienséance (v.55) ?", "options": ["D'abord de tes compagnons", "De toi-même, sans l'exiger de tes compagnons", "Uniquement des étrangers", "De personne"], "answer": 1, "explication": "v.55 : exige la bienséance de ta propre âme et ne la réclame pas d'autrui."},
                    {"q": "Quelle règle universelle d'interaction énonce le vers 56 ?", "options": ["Éviter tout contact humain", "Traiter tous les hommes exactement comme tu aimerais qu'ils te traitent", "Ne fréquenter que ses pairs", "Répondre au mal par le mal"], "answer": 1, "explication": "v.56 formule la règle d'or : sois avec chacun comme tu désires qu'il soit avec toi."},
                    {"q": "En vue de qui faut-il respecter les créatures selon les vers 50 et 57 ?", "options": ["Pour obtenir des présents", "Pour plaire à la foule", "Pour la Face du Créateur Tout-Puissant", "Par simple habitude sociale"], "answer": 2, "explication": "v.50 & v.57 rattachent toute bienveillance à l'observance du droit d'Allah pour Sa Face."},
                ],
            },
            {
                "num": 4,
                "slug": "bienseance-assemblee-regard",
                "titre": "Section 2a : Assemblée, Maîtrise du Regard & du Rire",
                "versets": "v.58 – v.84",
                "duree": "5 min",
                "icone": "fa-eye",
                "resume": "Cette section règle la tenue en société et devant les aînés : s'asseoir avec calme sans coller l'aîné ni étendre les jambes vers lui, baisser le regard, éviter l'agitation et la curiosité indiscrète, supporter l'offense avec silence, et modérer rire et parole.",
                "passages": [
                    {"ref": "v.58 – v.62", "titre": "Tenue assise devant un aîné", "texte": "Ne partage sa compagnie que par nécessité (étude, foyer, subsistance), avec gravité et calme, sans t'asseoir contre lui, face à lui, ni tendre les jambes vers lui."},
                    {"ref": "v.63 – v.69", "titre": "Discipline du regard et du maintien", "texte": "Baisse les yeux conformément au Coran, évite de tourner la tête partout, de rire sans frein, de t'agiter ou d'épier ce qui est caché."},
                    {"ref": "v.70 – v.77", "titre": "Silence, patience et retenue de la parole", "texte": "Patiente face à l'injure sans insulter en retour ; modère le rire qui tue le cœur ; devant plus grand que toi, souris sans éclater de rire et attends qu'il te donne la parole."},
                    {"ref": "v.78 – v.84", "titre": "Indulgence, départ poli et vigilance", "texte": "Supporte la rudesse de l'aîné et voile ses faux pas sans colère ; quitte l'assemblée avec tact sans soulever la poussière et ne dors pas parmi des gens éveillés."},
                ],
                "questions": [
                    {"q": "Dans quels cas précis est-il permis de s'asseoir régulièrement avec plus grand que soi (v.58–59) ?", "options": ["Pour les jeux et loisirs", "Par nécessité : étude, logement ou subsistance", "Pour débattre sans fin", "À toute heure sans motif"], "answer": 1, "explication": "v.59 cite l'apprentissage (ta'allum), le logement (suknâ) et la subsistance (ma'âsh)."},
                    {"q": "Que faut-il éviter de faire avec ses jambes face à un aîné (v.62) ?", "options": ["Les plier modestement", "Les étendre dans sa direction", "Les garder jointes", "Se lever lentement"], "answer": 1, "explication": "v.62 interdit d'étendre la jambe vers l'aîné lorsqu'on est assis avec lui."},
                    {"q": "Que révèle l'habitude de multiplier les regards errants, les futilités et l'agitation (v.63–69) ?", "options": ["Une grande science", "La légèreté d'esprit et l'ignorance", "La piété cachée", "La vivacité louable"], "answer": 1, "explication": "v.64 & v.69 qualifient ces attitudes de signes d'ignorance (jahl) et de légèreté (taysh)."},
                    {"q": "Quel effet spirituel produit l'excès de rires selon le vers 73 ?", "options": ["Il fortifie la mémoire", "Il durcit et tue le cœur", "Il purifie l'âme", "Il remplace le dhikr"], "answer": 1, "explication": "v.73 : « L'excès de rire tue le cœur ; modère donc le rire pour plaire au Seigneur. »"},
                    {"q": "Comment réagir si un aîné se montre rude ou commet une maladresse (v.78–79) ?", "options": ["Le critiquer publiquement", "Supporter sa dureté, couvrir son faux pas et garder un cœur sans colère", "Rompre immédiatement", "Répondre par la même dureté"], "answer": 1, "explication": "v.78–79 appellent à supporter sa rudesse, voiler son erreur et présenter des excuses sans colère."},
                    {"q": "Comment quitter une assemblée et comment éviter la gêne (v.81–84) ?", "options": ["Se lever brusquement en soulevant la poussière", "Se lever avec tact sans soulever de poussière, et ne pas dormir parmi des personnes éveillées", "S'allonger sur la natte", "Couper la parole avant de partir"], "answer": 1, "explication": "v.81–84 recommandent un départ plein de tact et interdisent de dormir en assemblée éveillée."},
                ],
            },
            {
                "num": 5,
                "slug": "sobriete-parole-courtoisie",
                "titre": "Section 2b : Sobriété, Maîtrise des Gestes & Courtoisie",
                "versets": "v.85 – v.100",
                "duree": "4 min",
                "icone": "fa-utensils",
                "resume": "Cheikh Ahmadou Bamba enseigne la sobriété face à la nourriture (se nourrir pour avoir la force d'adorer Allah, non par gourmandise), la retenue des mains, l'empressement à rendre service, et une parole douce et véridique qui évite de blesser autrui.",
                "passages": [
                    {"ref": "v.85 – v.88", "titre": "Sobriété alimentaire & danger de la gloutonnerie", "texte": "L'avidité pour la nourriture attire le blâme. Prends seulement ce qui soutient tes forces pour adorer Allah, car la gloutonnerie est la racine de tout mal."},
                    {"ref": "v.89 – v.90", "titre": "Maîtrise des mains", "texte": "Contrôle tes mains : évite les gestes frivoles et ne tends jamais la main vers ce qui n'apporte aucun bien utile."},
                    {"ref": "v.91 – v.93", "titre": "Promptitude au service", "texte": "Si un aîné cherche un commissionnaire ou si quiconque sollicite une aide légitime, empresse-toi d'accomplir le service uniquement pour Allah."},
                    {"ref": "v.94 – v.100", "titre": "Courtoisie verbale & bonne parole", "texte": "Ne dis jamais brutalement « Tu as menti » ou « Tu t'es trompé », même à un enfant. Choisis des formules douces et habitue ta langue au bien."},
                ],
                "questions": [
                    {"q": "Dans quel but le croyant doit-il se nourrir selon le vers 87 ?", "options": ["Pour goûter tous les mets", "Uniquement pour soutenir ses forces afin d'adorer son Seigneur", "Pour impressionner ses hôtes", "Sans aucune limite"], "answer": 1, "explication": "v.87 : « Qu'il te suffise ce qui soutient le corps afin de te fortifier pour obéir au Seigneur. »"},
                    {"q": "Comment le vers 88 qualifie-t-il l'excès de gourmandise (ash-sharah) ?", "options": ["Une simple faiblesse bénigne", "Le commencement de tout mal", "Un signe de générosité", "Une marque de santé"], "answer": 1, "explication": "v.88 avertit que la gloutonnerie est le principe de tout mal (mabda'u kulli sharr)."},
                    {"q": "Que dois-tu faire si tu entends un aîné chercher quelqu'un pour une course ou un besoin (v.91–92) ?", "options": ["Attendre qu'il insiste", "Accomplir aussitôt ce besoin pour lui par amour d'Allah", "Désigner un camarade", "Feindre de ne pas entendre"], "answer": 1, "explication": "v.91–92 incitent à devancer sa demande et accomplir ce service pour Allah."},
                    {"q": "Envers qui est-il même fautif de lancer sèchement « Tu as menti » ou « Tu te trompes » (v.94–95) ?", "options": ["Envers les vieillards seulement", "Envers quiconque, fût-ce un petit enfant", "Envers les étrangers seulement", "Seulement en public"], "answer": 1, "explication": "v.95 précise : « fût-ce un jeune enfant, cela reste une faute »."},
                    {"q": "Quelles formules courtoises suggère le vers 97 pour exprimer un désaccord ?", "options": ["« C'est faux ! »", "« Je ne pensais pas ainsi », « Je croyais autrement » ou « J'ignorais cela »", "Le silence méprisant", "Le rire moqueur"], "answer": 1, "explication": "v.97–98 donnent des tournures douces qui préservent la dignité d'autrui."},
                    {"q": "À quoi faut-il habituer sa langue selon les vers 99–100 ?", "options": ["À la critique constante", "À ne prononcer que de bonnes paroles, selon le hadith prophétique", "Aux débats houleux", "Aux récits futiles"], "answer": 1, "explication": "v.99–100 rappellent le hadith : que celui qui croit en Allah et au Jour Dernier dise du bien ou se taise."},
                ],
            },
            {
                "num": 6,
                "slug": "pudeur-salutation-fraternite",
                "titre": "Section 2c : Démarche, Pudeur, Salut, Visites & Parents",
                "versets": "v.101 – v.131",
                "duree": "6 min",
                "icone": "fa-handshake",
                "resume": "Des règles concrètes du quotidien : marcher avec modestie sans arrogance, préserver sa pudeur (sœur de la religion), saluer et serrer la main avec chaleur, demander permission avant d'entrer, choisir des amis pieux, fuir le mensonge et honorer ses parents.",
                "passages": [
                    {"ref": "v.101 – v.108", "titre": "Démarche modeste & pudeur (muru'ah)", "texte": "Marche sans arrogance ni flânerie vaine ; garde tes vêtements décents sans dévoiler entre nombril et genoux, car la pudeur et l'honneur sont sœurs de la religion."},
                    {"ref": "v.109 – v.115", "titre": "Art du Salâm et de la poignée de main", "texte": "Salue en arrivant, réponds clairement au salut, serre la main droite sans la retirer le premier, serre parfois à deux mains et invoque le bien pour ton frère."},
                    {"ref": "v.116 – v.125", "titre": "Permission d'entrer, amitiés & véracité", "texte": "Demande permission avant d'entrer et baisse les yeux ; choisis des compagnons qui élèvent ta foi ; ne traque pas les défauts d'autrui ; fuis le mensonge et la promesse trahie."},
                    {"ref": "v.126 – v.131", "titre": "Piété filiale & douceur envers tous", "texte": "Obéis avec tendresse à ton père et ta mère ; respecte tous les aînés de la famille et accueille chacun avec un visage ouvert et des paroles douces."},
                ],
                "questions": [
                    {"q": "Quelle est la conséquence d'une démarche arrogante et vantarde (ikhtiyâl) selon le vers 101 ?", "options": ["Elle inspire le respect", "Elle attire le châtiment", "Elle protège du mal", "Elle prouve le courage"], "answer": 1, "explication": "v.101 : « L'arrogance dans la démarche attire un châtiment (nakâl). »"},
                    {"q": "Comment le vers 108 décrit-il la dignité pudique (muru'ah) vis-à-vis de la religion ?", "options": ["Comme une coutume secondaire", "Comme la sœur de la religion : si elle disparaît, la religion s'efface", "Comme réservée aux seuls savants", "Comme incompatible avec la vie sociale"], "answer": 1, "explication": "v.108 : la muru'ah est la sœur de la religion ; là où elle fait défaut, la religion ne subsiste pas."},
                    {"q": "Lors d'une poignée de main respectueuse, qui doit retirer sa main en premier (v.112–113) ?", "options": ["Toi, le plus vite possible", "L'autre personne : ne retire pas la tienne avant qu'elle ne commence", "Tous deux brusquement", "Il faut éviter de serrer la main"], "answer": 1, "explication": "v.112–113 : ne retire pas ta main avant que l'autre ne commence, car arracher sa main vite est réprouvé."},
                    {"q": "Que faire si tu demandes l'autorisation d'entrer chez quelqu'un et qu'on ne te l'accorde pas (v.116–117) ?", "options": ["Insister jusqu'à entrer", "Regarder par la fenêtre", "Rebrousser chemin calmement", "Entrer sans bruit"], "answer": 2, "explication": "v.117 : s'ils autorisent, entre ; sinon, retourne sur tes pas (farji'an hunâkâ)."},
                    {"q": "Pourquoi faut-il choisir soigneusement ses compagnons selon les vers 119–121 ?", "options": ["Car chacun suit la religion et les mœurs de son ami intime", "Pour avoir plus de loisirs", "Pour obtenir des faveurs matérielles", "Par simple curiosité"], "answer": 0, "explication": "v.121 cite le hadith : l'homme est sur la religion de son ami proche (al-mar'u 'alâ dîni khalîlih)."},
                    {"q": "Quels deux travers constituent les fléaux de la parole selon le vers 123 ?", "options": ["Le silence et la lenteur", "Manquer à sa promesse et mentir", "La poésie et la grammaire", "Les questions courtes"], "answer": 1, "explication": "v.123 : khulfu wa'din (trahir sa promesse) et kadhib (le mensonge) sont les fléaux du discours."},
                ],
            },
            {
                "num": 7,
                "slug": "affabilite-voyage-hospitalite",
                "titre": "Section 3 : Affabilité, Savants, Voyage & Hospitalité",
                "versets": "v.132 – v.158",
                "duree": "5 min",
                "icone": "fa-people-carry-box",
                "resume": "Cette dernière section du Chapitre I exalte la bienveillance sociale (moitié de l'intelligence), la visite et le service des pieux savants, l'entraide fraternelle en voyage, le refus de l'oisiveté et de l'avarice, et l'accueil radieux de l'hôte.",
                "passages": [
                    {"ref": "v.132 – v.136", "titre": "Bienveillance & vénération des savants pieux", "texte": "Se faire aimer des gens par la douceur est la moitié de la sagesse. Visite les savants vertueux, sers-les, cherche leurs prières et leur baraka : les honorer, c'est honorer Allah."},
                    {"ref": "v.137 – v.143", "titre": "Égards envers l'aîné en voyage & à table", "texte": "Cède-lui le siège et le lit, assieds-toi à terre, attends son signal avant de manger ou boire, donne-lui les meilleurs mets et rends-lui tout service."},
                    {"ref": "v.144 – v.149", "titre": "Service des compagnons & rejet de l'oisiveté", "texte": "En voyage avec un groupe, veille sur leurs montures et bagages, aide-les sans compter ; fuis la mollesse car la vraie grandeur exige effort et peine."},
                    {"ref": "v.150 – v.154", "titre": "Générosité vs avarice", "texte": "Donne sans retenue à qui y a droit ; fuis l'avarice qui éloigne d'Allah, des hommes et du Paradis, et cultive la générosité."},
                    {"ref": "v.155 – v.158", "titre": "Honorer l'hôte", "texte": "Accueille tout invité avec chaleur, sourire radieux et repas généreux, sans jamais ressentir de gêne car l'hôte repart bientôt."},
                ],
                "questions": [
                    {"q": "Que représente l'affabilité bienveillante envers les gens selon le vers 132 ?", "options": ["Une perte de temps", "La moitié de l'intelligence (nisf al-'aql)", "Une faiblesse sociale", "Un simple divertissement"], "answer": 1, "explication": "v.132 : « On a rapporté que la moitié de l'intelligence réside dans l'affabilité envers les gens. »"},
                    {"q": "À quoi équivaut le fait d'honorer un savant qui met sa science en pratique (v.136) ?", "options": ["À honorer le Seigneur du Trône", "À un simple salut de politesse", "À une obligation commerciale", "À un acte facultatif sans portée"], "answer": 0, "explication": "v.136 : honorer un savant pratiquant relève de la vénération due au Seigneur du Trône."},
                    {"q": "En présence d'un aîné, quand faut-il commencer à manger ou boire (v.140–141) ?", "options": ["Dès que le plat arrive, pour montrer son appétit", "Jamais avant lui : attendre son ordre ou son signal", "En premier par politesse", "Sans se soucier de sa présence"], "answer": 1, "explication": "v.141 : ne le devance jamais ; attends son autorisation et réserve-lui les meilleurs mets (v.142)."},
                    {"q": "À quel prix s'acquiert la vraie grandeur (al-majd) selon les vers 147–149 ?", "options": ["Par le repos et la mollesse", "À la mesure de l'effort soutenu et de la peine (al-kadd)", "Par la paresse", "Par la chance uniquement"], "answer": 1, "explication": "v.149 : la noblesse et la gloire ne s'obtiennent qu'à proportion de l'effort laborieux."},
                    {"q": "De qui l'avare s'éloigne-t-il selon les vers 152–153 ?", "options": ["Seulement des pauvres", "D'Allah, de toutes les créatures et du Paradis", "Des voyageurs uniquement", "De ses seuls adversaires"], "answer": 1, "explication": "v.152–153 : l'avare est loin d'Allah, loin des hommes et conduit loin du Paradis."},
                    {"q": "Pourquoi ne faut-il jamais se montrer contrarié par la présence d'un invité (v.156) ?", "options": ["Parce qu'il va bientôt repartir", "Parce qu'il paie toujours son séjour", "Parce qu'il reste à vie", "Parce qu'il ne mange pas"], "answer": 0, "explication": "v.156 : « Que ton cœur ne se serre pas pour l'hôte, car il repartira bientôt. »"},
                ],
            },
        ],
    },
    {
        "id": 3,
        "code": "porte-3",
        "titre": "Porte III · Chapitre II : Quête du Savoir & Discipline de l'Étudiant",
        "arabe": "الْبَابُ الثَّانِي · طَلَبُ الْعِلْمِ",
        "sous_titre": "2 chapitres · Mérite de la science, jeunesse, effort d'étude, humilité & urgence d'apprendre (v.159–188)",
        "icone": "fa-book-open-reader",
        "couleur": "from-amber-600 to-orange-700",
        "accent": "#FBBF24",
        "chapitres": [
            {
                "num": 8,
                "slug": "valeur-science-methodes",
                "titre": "Mérite du Savoir, Sincérité & Jeunesse",
                "versets": "v.159 – v.173",
                "duree": "4 min",
                "icone": "fa-lightbulb",
                "resume": "Ne laisse pas passer un jour sans apprendre et agir. La science vivifie le cœur et constitue, avec la foi, le véritable critère de supériorité humaine — bien au-dessus des généalogies. L'étude exige prière d'aide divine, sincérité, révision constante, maîtrise de soi et empressement dès la jeunesse.",
                "passages": [
                    {"ref": "v.159 – v.163", "titre": "Savoir, foi et vraie noblesse", "texte": "Le savoir illumine le cœur et chasse l'aveuglement. Les hommes ne se surpassent que par la science et la religion, jamais par l'orgueil de la lignée."},
                    {"ref": "v.164 – v.166", "titre": "Conditions de l'apprentissage", "texte": "Implore l'aide d'Allah, purifie ton cœur par la sincérité, sois assidu aux leçons avec scrupule pieux, modération du sommeil et révision incessante."},
                    {"ref": "v.167 – v.168", "titre": "Lutte contre l'âme charnelle et la paresse", "texte": "Contrarie le nafs instigateur du mal, réduis sommeil et repos superflu, romps avec la paresse et raccourcis tes ambitions mondaines."},
                    {"ref": "v.169 – v.173", "titre": "Apprendre dès la jeunesse", "texte": "Qui néglige d'étudier dans sa jeunesse le regrettera : l'instruction du jeune est comme une gravure dans la pierre, celle du vieillard comme une écriture sur l'eau."},
                ],
                "questions": [
                    {"q": "Quel effet produit la science sur le cœur de l'étudiant (v.160) ?", "options": ["Elle l'endurcit", "Elle le vivifie, l'illumine et dissipe l'aveuglement", "Elle l'alourdit de soucis", "Elle l'isole de la foi"], "answer": 1, "explication": "v.160 : la science vivifie le cœur de celui qui apprend et l'éclaire en chassant la cécité."},
                    {"q": "Par quels deux éléments les êtres humains se surpassent-ils véritablement (v.161–162) ?", "options": ["Par la fortune et les ancêtres", "Par le savoir et la religion", "Par la force physique", "Par le nombre de voyages"], "answer": 1, "explication": "v.161–162 : la distinction vient du savoir et de la foi, non de la lignée familiale."},
                    {"q": "Quel moyen renforce la mémorisation des textes étudiés selon le vers 166 ?", "options": ["Lire une seule fois puis ranger le livre", "Persévérer dans les leçons avec une répétition (takrâr) sans relâche", "Ne réviser qu'une fois l'an", "Attendre la vieillesse"], "answer": 1, "explication": "v.166 recommande la constance et la répétition assidue de ce qu'on a lu."},
                    {"q": "Pourquoi faut-il contrarier son âme charnelle (nafs) pendant les études (v.167) ?", "options": ["Parce qu'elle incline toujours vers ce qui entraîne perdition", "Parce qu'elle aime trop les veilles studieuses", "Pour perdre toute énergie", "Sans raison particulière"], "answer": 0, "explication": "v.167 rappelle que l'âme charnelle incite sans cesse à ce qui mène à la sanction."},
                    {"q": "À quoi les sages comparent-ils l'apprentissage durant la jeunesse (v.172) ?", "options": ["À une gravure sur l'eau", "À une gravure dans la pierre", "À un dessin sur le sable", "À un nuage d'été"], "answer": 1, "explication": "v.172 : l'instruction des jeunes est semblable à une gravure durable dans la pierre."},
                    {"q": "À quoi est comparée l'étude tardive entreprise dans la vieillesse (v.173) ?", "options": ["À une gravure sur le marbre", "À l'écriture tracée sur la surface de l'eau", "À une semence fertile", "À un phare éclatant"], "answer": 1, "explication": "v.173 : apprendre sur le tard ressemble à écrire sur l'eau (difficile à retenir)."},
                ],
            },
            {
                "num": 9,
                "slug": "efforts-concentration-urgence",
                "titre": "Effort d'Étude, Humilité & Urgence d'Apprendre",
                "versets": "v.174 – v.188",
                "duree": "4 min",
                "icone": "fa-fire",
                "resume": "La science est noble et exigeante : elle ne livre même une part d'elle-même que si tu lui donnes tout ton cœur. Elle requiert veilles, sobriété, patience, humilité, abandon du luxe, concentration sans distraction, et refus absolu de remettre l'étude à plus tard car la mort survient soudainement.",
                "passages": [
                    {"ref": "v.174 – v.179", "titre": "L'exigence totale du savoir", "texte": "Le savoir fuit les esprits dissipés et impatients ; il demande d'écarter les bavardages, de veiller la nuit, d'endurer faim et soif et de persévérer avec patience."},
                    {"ref": "v.180 – v.184", "titre": "Humilité & concentration", "texte": "L'étudiant orgueilleux n'atteint pas le but. Renonce à la mollesse confortable, concentre toute ta volonté sur ta leçon et n'écoute pas les disputes oiseuses."},
                    {"ref": "v.185 – v.188", "titre": "Ne jamais remettre à demain (taswîf)", "texte": "N'ajourne pas l'étude en attendant d'être libre de tes tâches : les soucis terrestres ne cessent jamais et la mort frappe à l'improviste."},
                ],
                "questions": [
                    {"q": "Que demande la science pour livrer ne serait-ce qu'une part d'elle-même (v.175) ?", "options": ["Quelques minutes par mois", "Que tu lui consacres tout ton être sans partage", "Un simple achat de livres", "De longs loisirs"], "answer": 1, "explication": "v.175 : « Elle ne cède même une partie à personne tant qu'il ne lui offre pas tout son être. »"},
                    {"q": "Par quelle qualité seule apprivoise-t-on le savoir qualifié de « farouche » (nafûr, v.179) ?", "options": ["L'impatience", "La constance d'un disciple patient (sabûr)", "La vantardise", "La richesse"], "answer": 1, "explication": "v.179 : « Le savoir est farouche ; nul ne l'obtient sinon un jeune patient. »"},
                    {"q": "Qu'advient-il de l'étudiant qui s'enorgueillit (v.180–181) ?", "options": ["Il progresse plus vite", "Il échoue à obtenir l'objet de sa quête", "Il reçoit la lumière du cœur", "Il devient guide automatiquement"], "answer": 1, "explication": "v.180–181 : la lumière s'obtient par l'humilité ; l'orgueilleux ne remporte jamais le succès."},
                    {"q": "Quelle attitude adopter pendant la lecture ou le cours (v.182–184) ?", "options": ["S'étendre sur un lit confortable", "Quitter le luxe, unir toute son attention et ignorer les disputes des gens", "Écouter toutes les rumeurs", "Changer sans cesse d'occupation"], "answer": 1, "explication": "v.182–184 appellent à fuir la mollesse, rassembler sa concentration (himma) et éviter les vaines querelles."},
                    {"q": "Pourquoi est-il périlleux d'attendre d'avoir terminé toutes ses affaires pour étudier (v.185–187) ?", "options": ["Parce que les soucis du bas monde ne s'interrompent jamais", "Parce que les livres disparaissent", "Parce que l'étude est réservée à l'hiver", "Parce qu'on oublie de travailler"], "answer": 0, "explication": "v.187 : les préoccupations mondaines empêchent la guidance et ne s'achèvent jamais."},
                    {"q": "Quel rappel décisif conclut le Chapitre II au vers 188 ?", "options": ["La richesse attend toujours", "La mort survient subitement, souvent en plein milieu des occupations", "La jeunesse dure toujours", "Les loisirs sont prioritaires"], "answer": 1, "explication": "v.188 : la mort arrive à l'improviste (baghtatan) et saisit celui qui était absorbé par ses affaires."},
                ],
            },
        ],
    },
    {
        "id": 4,
        "code": "porte-4",
        "titre": "Porte IV · Chapitre III : Maître Spirituel, Frère Sincère & Épilogue",
        "arabe": "الْبَابُ الثَّالِثُ · الشَّيْخُ وَالْأَخُ وَالْخَاتِمَةُ",
        "sous_titre": "3 chapitres · Vénération du Cheikh, regard spirituel, droit du maître, vrai frère & clôture (v.189–244)",
        "icone": "fa-gem",
        "couleur": "from-amber-700 to-yellow-800",
        "accent": "#FACC15",
        "chapitres": [
            {
                "num": 10,
                "slug": "conduite-maitre-spirituel",
                "titre": "Section 1a : Vénération du Cheikh, Silence & Obéissance",
                "versets": "v.189 – v.202",
                "duree": "4 min",
                "icone": "fa-user-tie",
                "resume": "Ce chapitre détaille la politesse suprême envers le Maître spirituel : le vénérer sans réserve, subvenir à ses besoins, garder le silence et le recueillement devant lui (sans rires ni familiarité excessive), obéir promptement à ses ordres, fuir ses interdits, lui offrir des présents et honorer tout son entourage.",
                "passages": [
                    {"ref": "v.189 – v.190", "titre": "Vénération & service du Cheikh", "texte": "Honore ton cheikh au plus haut point, place-le au rang de seigneur et accomplis ses besoins par tes dons et ton service tout au long de ta vie."},
                    {"ref": "v.191 – v.195", "titre": "Recueillement, silence & révérence", "texte": "Évite rires, plaisanteries, tapage et agitation devant lui ; garde un silence réceptif et ne le traite jamais comme un camarade ordinaire."},
                    {"ref": "v.196 – v.197", "titre": "Promptitude à l'obéissance", "texte": "Écoute avec empressement ce qu'il te prescrit même contre le gré de ton nafs, et fuis aussitôt tout ce qu'il t'interdit en rejetant ta passion."},
                    {"ref": "v.198 – v.202", "titre": "Présents, prévenance & respect des proches", "texte": "Offre-lui régulièrement des présents même modestes (car le don accroît l'amour), devance ses souhaits et respecte sa famille, ses serviteurs et tous ceux qui lui sont liés."},
                ],
                "questions": [
                    {"q": "Comment servir son maître spirituel tout au long de sa vie selon le vers 190 ?", "options": ["Uniquement en paroles", "Par le don généreux et le service actif selon ses moyens", "Une fois par décennie", "Uniquement lorsqu'on a besoin de lui"], "answer": 1, "explication": "v.190 : « Pourvois à ses besoins tant que tu vis, par le don et le service autant que tu peux. »"},
                    {"q": "Quelle attitude corporelle et verbale observer devant son cheikh (v.191–193) ?", "options": ["Plaisanter librement", "Éviter rires, tapage, regards dispersés et excès de paroles ; demeurer silencieux pour recevoir sa guidance", "Parler sans cesse pour montrer son esprit", "S'agiter pour attirer l'attention"], "answer": 1, "explication": "v.191–193 interdisent rires, tapage, mouvements et bavardage devant le cheikh."},
                    {"q": "Contre quel travers de son époque Cheikh Ahmadou Bamba met-il en garde au vers 194–195 ?", "options": ["L'excès de silence", "Traiter le cheikh sans vénération, comme un simple camarade", "L'étude nocturne", "Les cadeaux modestes"], "answer": 1, "explication": "v.194–195 dénoncent la familiarité sans respect et interdisent de traiter le maître en simple camarade."},
                    {"q": "Comment réagir si ton cheikh te commande quelque chose qui déplait à ton âme charnelle (v.196) ?", "options": ["Négocier pour changer l'ordre", "L'écouter et t'empresser de l'exécuter malgré la réticence du nafs", "Attendre d'en avoir envie", "Demander l'avis d'un ami"], "answer": 1, "explication": "v.196 : « Écoute ce qu'il t'indique avec empressement, même si ton âme y répugne. »"},
                    {"q": "Pourquoi recommander d'offrir au maître même un modeste présent (v.198–199) ?", "options": ["Pour l'acheter", "Conformément au hadith : les présents augmentent l'affection", "Pour montrer sa fortune", "Par obligation fiscale"], "answer": 1, "explication": "v.199 s'appuie sur le hadith : « Échangez des présents, vous vous aimerez. »"},
                    {"q": "Qui faut-il également respecter par égard pour son cheikh (v.202) ?", "options": ["Sa famille, ses serviteurs et tous ceux qui lui sont rattachés", "Personne d'autre que lui", "Seulement ses disciples célèbres", "Uniquement ses voisins riches"], "answer": 0, "explication": "v.202 ordonne d'honorer sans exception tous ceux qui lui sont liés (famille, serviteurs et proches)."},
                ],
            },
            {
                "num": 11,
                "slug": "regard-maitre-enseignant",
                "titre": "Section 1b : Regard Spirituel & Droit de l'Enseignant",
                "versets": "v.203 – v.213",
                "duree": "4 min",
                "icone": "fa-sun",
                "resume": "Un seul regard d'amour du Maître peut combler le disciple bien au-delà de longs efforts. Pour recevoir cette grâce et tirer profit de son savoir, le disciple doit s'abandonner entre les mains du Cheikh comme le défunt devant son laveur, vénérer son enseignant, et fuir une science stérile privée de respect.",
                "passages": [
                    {"ref": "v.203 – v.205", "titre": "La grâce du regard d'amour (nadhrat al-hubb)", "texte": "Un regard bienveillant du Cheikh attire les faveurs divines qui enrichissent le disciple et le dispensent d'efforts stériles : ce regard recèle élévation et grâces."},
                    {"ref": "v.206 – v.208", "titre": "Soumission confiante & rang spirituel", "texte": "Tiens-toi devant ton maître comme le défunt devant celui qui le lave rituellement ; cherche l'agrément de ton enseignant pour Allah et sers-le humblement : tu atteindras le rang des rois."},
                    {"ref": "v.209 – v.213", "titre": "Condition du profit & mise en garde", "texte": "Le fruit spirituel dépend strictement du degré de vénération : celui qui mécontente son maître ne réussira pas auprès de ses élèves, et l'auteur prie contre tout savoir qui ne profite pas."},
                ],
                "questions": [
                    {"q": "Que peut opérer un seul regard d'amour du cheikh envers son disciple (v.203–205) ?", "options": ["Un enrichissement spirituel qui surpasse de longs efforts et confère élévation", "Une simple approbation mondaine", "La dispense d'adorer Allah", "Une distraction passagère"], "answer": 0, "explication": "v.204–205 : par ce regard, Allah enrichit le disciple et y place privilèges et élévation."},
                    {"q": "Quelle célèbre image de soumission confiante utilise le vers 206 ?", "options": ["Le voyageur égaré", "Le défunt placé entre les mains de celui qui le lave", "Le cavalier armé", "L'oiseau dans le ciel"], "answer": 1, "explication": "v.206 : « Sois auprès du cheikh comme un mort déposé entre les mains de son laveur pour en tirer profit. »"},
                    {"q": "Que doit rechercher pour Allah celui qui étudie les sciences religieuses (v.207) ?", "options": ["Les éloges de la foule", "L'agrément de son enseignant (ridâ al-mu'allim)", "Des diplômes uniquement", "La victoire dans les débats"], "answer": 1, "explication": "v.207 : « Si tu apprends la science, recherche pour Allah la satisfaction de l'enseignant. »"},
                    {"q": "À quel rang s'élève le disciple qui se tient devant son maître comme un serviteur dévoué (v.208) ?", "options": ["Au rang des rois (darajat al-mulûk)", "Au rang des marchands", "À un simple titre local", "À la solitude"], "answer": 0, "explication": "v.208 : tu atteindras par lui le degré spirituel des rois."},
                    {"q": "Quelle loi spirituelle relie le respect envers le maître et les disciples futurs (v.209–211) ?", "options": ["Aucune relation entre les deux", "Qui ne satisfait pas son maître n'obtiendra pas de ses élèves ce qu'il espère", "Le savoir suffit sans respect", "Le respect nuit à l'autonomie"], "answer": 1, "explication": "v.210–211 : le profit est à la mesure du respect ; qui blesse son maître n'aboutit pas avec ses disciples."},
                    {"q": "De quel fléau l'auteur demande-t-il à Allah de nous préserver au vers 213 ?", "options": ["D'une science stérile et d'un savant dont le savoir ne profite pas", "De la pauvreté passagère", "Du silence prolongé", "Des longs voyages"], "answer": 0, "explication": "v.213 : « Qu'Allah nous préserve ensemble de toute science et de tout savant qui ne profitent point ! »"},
                ],
            },
            {
                "num": 12,
                "slug": "frere-sincere-epilogue",
                "titre": "Section 2 : Le Vrai Frère, Clôture & Prières Finales",
                "versets": "v.214 – v.244",
                "duree": "5 min",
                "icone": "fa-award",
                "resume": "À défaut du maître accompli, rien n'est plus précieux ni plus rare qu'un frère véritable : celui qui agit avec toi, se sacrifie pour ton bien, te relève dans l'épreuve et voile tes défauts. Le poème se clôt par la méthode d'auto-éducation par l'exemple, les actions de grâce et de sublimes prières pour tous les lecteurs.",
                "passages": [
                    {"ref": "v.214 – v.217", "titre": "Portrait du vrai frère", "texte": "Le compagnon sincère est rarissime : il marche avec toi, accepte sa propre peine pour t'être utile, se dévoue lorsque l'épreuve te brise et cache tes défauts pour t'élever."},
                    {"ref": "v.218 – v.225", "titre": "Synthèse & règle d'auto-éducation", "texte": "Ce condensé d'adab suffit à qui le médite et l'applique. L'une des plus belles méthodes est d'imiter le bien vu chez autrui et d'éviter les écarts observés chez les ignorants."},
                    {"ref": "v.226 – v.234", "titre": "Achèvement, louange & salât", "texte": "Le livre s'achève par la gratitude envers Allah et la prière sur Muhammad (PSL), sa famille et ses compagnons unis sans haine, en implorant pardon et surcroît d'amour et de science."},
                    {"ref": "v.235 – v.244", "titre": "Invocations finales pour le lecteur", "texte": "L'auteur prie que ce poème soit pour lui et tous les murîds source de vertu, bénédiction, guérison, voie vers Allah et Son Messager, Paradis, bonne fin et lumières durables."},
                ],
                "questions": [
                    {"q": "Comment Cheikh Ahmadou Bamba qualifie-t-il le vrai frère et l'ami fidèle au vers 214 ?", "options": ["Faciles à trouver partout", "Plus rares que la chose la plus rare", "Réservés aux notables", "Inutiles pour le disciple"], "answer": 1, "explication": "v.214 : « Le frère véritable et l'ami sincère sont plus rares que tout ce qui est rare. »"},
                    {"q": "Quatre traits définissent le vrai frère aux vers 215–217 : lequel en fait partie ?", "options": ["Il s'éloigne dès l'épreuve", "Il divulgue les défauts en public", "Il agit avec toi, se sacrifie pour ton bien, te relève dans l'épreuve et voile tes fautes", "Il cherche uniquement son propre profit"], "answer": 2, "explication": "v.215–217 énumèrent ces quatre signes admirables de la fraternité véritable."},
                    {"q": "Quelle règle pratique de perfectionnement personnel énonce le vers 222 ?", "options": ["Imiter les fautes des autres", "Faire le bien que tu admires chez autrui et délaisser ce que tu réprouves", "Ne jamais observer son entourage", "Se contenter de lire sans agir"], "answer": 1, "explication": "v.222 : « Accomplir ce que tu vois de louable et délaisser ce que tu vois de blâmable. »"},
                    {"q": "Qui éduqua ce sage cité aux vers 223–225 lorsqu'on lui demanda son secret ?", "options": ["Il regardait l'ignorance de l'égaré et s'en écartait aussitôt", "Un roi célèbre", "Il ne fréquentait personne", "Les marchands du port"], "answer": 0, "explication": "v.223–225 : il observait les égarements manifestes de l'ignorant pour mieux les éviter."},
                    {"q": "Par l'intermédiaire de qui l'auteur implore-t-il une belle fin (husn al-khâtima) au vers 241 ?", "options": ["Par le mérite du père de Fâtima la Chaste (le Prophète PSL)", "Par ses propres œuvres", "Par le savoir philosophique", "Par les voyages"], "answer": 0, "explication": "v.241 : « ...bijâhi wâlidi-l-batûli Fâtimah » (par le rang du père de Fâtima)."},
                    {"q": "Quelle promesse conclut les deux derniers vers du poème (v.243–244) ?", "options": ["La richesse terrestre garantie", "Celui qui se pare de bonne conduite obtient le meilleur sort dans les deux mondes", "Le repos perpétuel sans effort", "La fin des épreuves de la vie"], "answer": 1, "explication": "v.243–244 : quiconque s'orne d'al-adab atteint dans les deux Demeures le meilleur des buts."},
                ],
            },
        ],
    },
]

NAHJU_FINAL_COMPLETER = [
    ("Porte I · Ch.1 (v.4)", "Selon le vers 4, Allah a fait de la belle _____ un voile qui couvre l'ignorance et une modeste ascendance.", ["bienséance", "bienseance", "bonne conduite", "adab", "al-adab"], "bienséance", ["bienséance", "richesse", "force", "célébrité"], "v.4 : husn al-adab (la belle bienséance) couvre l'ignorance et la modeste origine."),
    ("Porte I · Ch.1 (v.6)", "Au vers 6, la bénédiction est adressée au Prophète (PSL) qui s'est élevé sur la monture céleste appelée _____.", ["Al-Burâq", "Al-Buraq", "Buraq", "Bouraq"], "Al-Burâq", ["Al-Burâq", "Al-Qalam", "As-Sirât", "Al-Kawthar"], "v.6 évoque celui qui est monté sur Al-Burâq lors de l'Ascension nocturne."),
    ("Porte I · Ch.1 (v.15)", "Les Compagnons ont dissipé les ténèbres par la science, l'action et la _____ fraternelle.", ["concorde", "entente", "union", "wifaq"], "concorde", ["concorde", "colère", "solitude", "fortune"], "v.15 cite explicitement la science, l'action et l'entente (al-wifâq)."),
    ("Porte I · Ch.2 (v.26)", "L'ouvrage versifie le traité en prose du saint savant Cheikh Ahmad _____.", ["Dal-Hâj", "Dal-Haj", "Al-Hâjî", "Al-Haji", "Dalhaj"], "Dal-Hâj", ["Dal-Hâj", "Al-Ghazâlî", "Al-Yadâlî", "Ibn Mâlik"], "v.26 & v.36 & v.46 précisent que le poème versifie la prose de Cheikh Ahmad Dal-Hâj."),
    ("Porte I · Ch.2 (v.34)", "L'utilité de ce poème profite à égalité au _____ comme au savant accompli.", ["débutant", "debutant", "novice"], "débutant", ["débutant", "marchand", "voyageur", "poète"], "v.34 : le novice (mubtadi') et l'accompli (muntahî) profitent pareillement du livre."),
    ("Porte II · Ch.3 (v.49)", "La voie de la bienséance exige de traiter le cadet avec tendresse parentale et de vénérer l'_____.", ["aîné", "aine", "ancien", "grand"], "aîné", ["aîné", "inconnu", "riche", "rival"], "v.49 : compassion envers le plus jeune et vénération envers l'aîné (tawqîr al-kabîr)."),
    ("Porte II · Ch.3 (v.56)", "Au vers 56, comporte-toi avec tous les hommes exactement comme tu aimerais qu'ils soient avec _____.", ["toi", "toi-même", "toi-meme"], "toi", ["toi", "leurs maîtres", "leurs rivaux", "le public"], "v.56 formule la règle d'or de réciprocité bienveillante."),
    ("Porte II · Ch.4 (v.62)", "Lorsqu'on est assis devant un aîné, on ne doit jamais étendre la _____ dans sa direction.", ["jambe", "jambes", "pied"], "jambe", ["jambe", "parole", "courtoisie", "patience"], "v.62 : n'étends jamais la jambe vers lui et baisse ton regard."),
    ("Porte II · Ch.4 (v.73)", "Selon le vers 73, l'excès de _____ endurcit et tue le cœur spirituel.", ["rire", "rires"], "rire", ["rire", "jeûne", "silence", "lecture"], "v.73 : « L'excès de rire tue le cœur ; diminue donc le rire pour plaire au Seigneur. »"),
    ("Porte II · Ch.5 (v.87)", "Il faut manger uniquement ce qui soutient les forces du corps afin d'_____ son Seigneur.", ["adorer", "obéir", "obeir", "servir"], "adorer", ["adorer", "oublier", "critiquer", "fuir"], "v.87 : se nourrir sobrement pour avoir la vigueur d'obéir à Allah."),
    ("Porte II · Ch.5 (v.99)", "Habitue ta _____ à ne prononcer que de bonnes paroles pour gagner le succès.", ["langue", "bouche"], "langue", ["langue", "fortune", "démarche", "fierté"], "v.99 : « Habitue la langue à dire le bien, tu réussiras et seras protégé de tout mal. »"),
    ("Porte II · Ch.6 (v.108)", "La pudeur digne et l'honneur moral (muru'ah) sont décrits comme la sœur de la _____.", ["religion", "foi", "din"], "religion", ["religion", "fortune", "mode", "colère"], "v.108 : là où la muru'ah est perdue, la religion disparaît également."),
    ("Porte II · Ch.6 (v.112)", "En serrant la main d'un interlocuteur, ne retire pas la tienne avant qu'il ne _____ lui-même.", ["commence", "retire", "lâche"], "commence", ["commence", "s'éloigne", "parle", "sourie"], "v.112 : attends que l'autre manifeste le geste de retirer sa main."),
    ("Porte II · Ch.6 (v.121)", "Selon le hadith cité au vers 121, l'homme suit la religion et les mœurs de son _____ intime.", ["ami", "compagnon", "frère"], "ami", ["ami", "voisin", "rival", "vendeur"], "v.121 : al-mar'u 'alâ dîni khalîlih (chacun suit la voie de son ami proche)."),
    ("Porte II · Ch.7 (v.132)", "Se faire aimer des gens par la douceur est qualifié au vers 132 de moitié de l'_____.", ["intelligence", "raison", "sagesse", "aql"], "intelligence", ["intelligence", "force", "fortune", "fatigue"], "v.132 : la bienveillance envers autrui constitue la moitié de l'intelligence (nisf al-'aql)."),
    ("Porte II · Ch.7 (v.149)", "La noblesse et la gloire (al-majd) ne s'acquièrent qu'à la mesure de l'_____ soutenu.", ["effort", "labeur", "travail", "kadd"], "effort", ["effort", "sommeil", "luxe", "bavardage"], "v.149 : al-majd lâ yunâlu illâ bi-qadri-l-kadd."),
    ("Porte III · Ch.8 (v.172)", "L'apprentissage durant la jeunesse est comparé à une gravure durable dans la _____.", ["pierre", "roche", "rocher"], "pierre", ["pierre", "eau", "poussière", "plume"], "v.172 : l'étude du jeune enfant s'ancre comme une gravure dans la pierre."),
    ("Porte III · Ch.9 (v.179)", "La science est dite farouche (nafûr) : seul un disciple _____ peut l'obtenir.", ["patient", "persévérant", "perseverant", "sabur"], "patient", ["patient", "pressé", "orgueilleux", "paresseux"], "v.179 : « Le savoir est farouche ; nul ne l'acquiert sinon un jeune patient. »"),
    ("Porte IV · Ch.11 (v.206)", "Le disciple auprès de son maître spirituel doit être confiant comme le défunt entre les mains du _____.", ["laveur", "laveur rituel"], "laveur", ["laveur", "juge", "roi", "marchand"], "v.206 : « Sois auprès du cheikh comme un mort déposé devant celui qui le lave. »"),
    ("Porte IV · Ch.12 (v.244)", "Nahju Qadâ'il Hâj compte au total _____ versets qui s'achèvent par une prière de lumière.", ["244", "deux cent quarante-quatre"], "244", ["244", "308", "1562", "120"], "L'ensemble du poème versifié compte exactement 244 versets (v.1 à v.244)."),
]

NAHJU_FINAL_VRAI_FAUX = [
    ("Porte I · Ch.1 (v.4)", "Selon le vers 4, une noble conduite (al-adab) peut voiler l'ignorance et une modeste ascendance.", True, "Vrai ! Le vers 4 célèbre précisément ce pouvoir ennoblissant d'al-adab."),
    ("Porte I · Ch.1 (v.10)", "Les Compagnons dépensaient leurs biens pour obtenir les applaudissements de leurs contemporains.", False, "Faux ! Le vers 10 souligne qu'ils dépensaient sans ostentation ni hypocrisie."),
    ("Porte I · Ch.2 (v.34)", "Ce poème est destiné exclusivement aux grands maîtres et ne convient pas aux débutants.", False, "Faux ! Le vers 34 affirme que le débutant et le maître accompli en tirent un profit égal."),
    ("Porte II · Ch.3 (v.52)", "Un aîné doit être respecté même lorsqu'il paraît faible ou de modeste condition sociale.", True, "Vrai ! Le vers 52 ordonne d'honorer tout aîné sans considération de faiblesse ou de rang."),
    ("Porte II · Ch.4 (v.62)", "Il est tout à fait convenable d'étendre les jambes vers un aîné lorsqu'on est assis devant lui.", False, "Faux ! Le vers 62 interdit formellement d'étendre sa jambe vers son aîné."),
    ("Porte II · Ch.4 (v.78)", "Si un aîné commet un faux pas ou se montre rude, le disciple doit voiler son erreur et patienter sans colère.", True, "Vrai ! Les vers 78–79 appellent à la patience, au pardon et à la discrétion."),
    ("Porte II · Ch.5 (v.88)", "La gloutonnerie et l'excès alimentaire sont présentés comme la racine de tout mal.", True, "Vrai ! Le vers 88 avertit contre ash-sharah (l'avidité alimentaire)."),
    ("Porte II · Ch.5 (v.95)", "On peut lancer sèchement à un petit enfant « Tu as menti ! » puisqu'il n'est pas encore adulte.", False, "Faux ! Le vers 95 précise que blesser autrui ainsi est une faute même envers un enfant."),
    ("Porte II · Ch.6 (v.117)", "Si les habitants d'une maison n'autorisent pas l'entrée, le visiteur doit repartir calmement sans insister.", True, "Vrai ! Le vers 117 applique la règle coranique de demande d'autorisation."),
    ("Porte II · Ch.7 (v.153)", "L'avare est proche d'Allah et des gens tant qu'il accomplit ses actes personnels.", False, "Faux ! Les vers 152–153 rappellent que l'avare s'éloigne d'Allah, des créatures et du Paradis."),
    ("Porte III · Ch.8 (v.162)", "L'homme se distingue auprès d'Allah par la prestance de ses ancêtres bien plus que par sa science et sa foi.", False, "Faux ! Les vers 161–162 enseignent que seuls le savoir et la foi élèvent l'être humain."),
    ("Porte III · Ch.9 (v.185)", "Mieux vaut reporter l'apprentissage religieux au jour où l'on n'aura plus aucune occupation professionnelle.", False, "Faux ! Les vers 185–188 avertissent que les soucis ne finissent jamais et que la mort peut survenir soudainement."),
    ("Porte IV · Ch.11 (v.209)", "Le disciple reçoit le fruit véritable de l'éducation à la mesure exacte de son respect envers son maître.", True, "Vrai ! Les vers 209–210 relient directement l'élévation spirituelle au degré de vénération."),
    ("Porte IV · Ch.12 (v.222)", "S'éduquer consiste notamment à pratiquer ce qu'on observe de beau chez autrui et à fuir ce qui est laid.", True, "Vrai ! C'est exactement la règle du vers 222 illustrée par la réponse du sage aux vers 223–225."),
]

_BILINGUE_JSON_PATH = os.path.join(os.path.dirname(__file__), "nahju_versets_bilingue.json")
_NAHJU_BILINGUE_CACHE = None


def _parse_verse_ranges(versets_str):
    """Parse 'v.1 – v.18' ou 'v.19 – v.24 & v.30 – v.35' en tuples (start, end)."""
    ranges = []
    for part in re.split(r"[&,;]", versets_str or ""):
        nums = [int(x) for x in re.findall(r"\d+", part)]
        if len(nums) >= 2:
            ranges.append((nums[0], nums[1]))
        elif len(nums) == 1:
            ranges.append((nums[0], nums[0]))
    return ranges


def load_nahju_versets_bilingue():
    """Charge et met en cache le dictionnaire {num: dict_verset} pour v.1..v.244."""
    global _NAHJU_BILINGUE_CACHE
    if _NAHJU_BILINGUE_CACHE is not None:
        return _NAHJU_BILINGUE_CACHE

    merged = {}
    titres = {}
    if os.path.exists(_BILINGUE_JSON_PATH):
        try:
            with open(_BILINGUE_JSON_PATH, "r", encoding="utf-8") as f:
                raw = json.load(f)
            meta_raw = raw.get("meta") or {}
            for k in ("basmala_ar", "intro_ar", "intro_fr", "intro_wo"):
                if meta_raw.get(k):
                    NAHJU_EDITION_META[k] = meta_raw[k]
            titres_raw = raw.get("titres") or {}
            for k, tinfo in titres_raw.items():
                if isinstance(tinfo, dict):
                    titres[int(k)] = tinfo
            rows = raw.get("versets") or []
            iterable = rows.values() if isinstance(rows, dict) else rows
            for v in iterable:
                if not isinstance(v, dict):
                    continue
                n = int(v["n"])
                h1 = str(v.get("h1") or "").strip()
                h2 = str(v.get("h2") or "").strip()
                ar = str(v.get("ar") or (f"{h1}  ۞  {h2}" if (h1 and h2) else (h1 or h2))).strip()
                fr = str(v.get("fr") or "").strip()
                wo = str(v.get("wo") or "").strip()
                merged[n] = {
                    "num": n,
                    "h1": h1,
                    "h2": h2,
                    "ar": ar,
                    "fr": fr,
                    "wo": wo,
                    "texte": fr,
                }
        except Exception:
            pass

    for n, tinfo in titres.items():
        if n in merged:
            if tinfo.get("ar"):
                merged[n]["titre_ar"] = tinfo["ar"]
            if tinfo.get("fr"):
                merged[n]["titre_fr"] = tinfo["fr"]
            if tinfo.get("wo"):
                merged[n]["titre_wo"] = tinfo["wo"]

    _NAHJU_BILINGUE_CACHE = merged
    return _NAHJU_BILINGUE_CACHE


def get_nahju_stats():
    """Retourne les statistiques réelles de couverture AR/FR/WO de Nahju Qadâ'il Hâj."""
    bi = load_nahju_versets_bilingue()
    return {
        "total_versets": len(bi),
        "arabic_count": sum(1 for v in bi.values() if v.get("ar")),
        "french_count": sum(1 for v in bi.values() if v.get("fr")),
        "wolof_count": sum(1 for v in bi.values() if v.get("wo")),
        "bilingual_count": sum(1 for v in bi.values() if v.get("ar") and v.get("fr")),
    }


def get_all_chapitres():
    """Retourne la liste ordonnée des 12 chapitres enrichis de leur Porte."""
    out = []
    for porte in NAHJU_PORTES:
        for ch in porte["chapitres"]:
            c_copy = dict(ch)
            c_copy["porte_id"] = porte["id"]
            c_copy["porte_code"] = porte["code"]
            c_copy["porte_titre"] = porte["titre"]
            out.append(c_copy)
    return out


def get_chapitre_by_slug(slug):
    """Retourne (chapitre, prev_ch, next_ch) pour un slug donné."""
    all_ch = get_all_chapitres()
    for i, ch in enumerate(all_ch):
        if ch["slug"] == slug:
            prev_ch = all_ch[i - 1] if i > 0 else None
            next_ch = all_ch[i + 1] if i + 1 < len(all_ch) else None
            return ch, prev_ch, next_ch
    return None, None, None


def get_chapitre_verbatim_versets(chapitre):
    """Retourne tous les versets bilingues numérotés couverts par ce chapitre."""
    bi = load_nahju_versets_bilingue()
    out = []
    seen = set()
    for lo, hi in _parse_verse_ranges(chapitre.get("versets", "")):
        for n in range(lo, hi + 1):
            if n in bi and n not in seen:
                seen.add(n)
                out.append(bi[n])
    return out


def get_all_nahju_bilingue_list():
    """Retourne la liste ordonnée des 244 versets enrichis du chapitre."""
    bi = load_nahju_versets_bilingue()
    ch_map = {}
    for ch in get_all_chapitres():
        for lo, hi in _parse_verse_ranges(ch.get("versets", "")):
            for n in range(lo, hi + 1):
                ch_map.setdefault(n, (ch["num"], ch["slug"]))

    out = []
    for n in sorted(bi.keys()):
        v = bi[n]
        ch_num, ch_slug = ch_map.get(n, (0, ""))
        entry = {
            "n": n,
            "h1": v["h1"],
            "h2": v["h2"],
            "fr": v["fr"],
            "wo": v.get("wo", ""),
            "ch": ch_num,
            "slug": ch_slug,
        }
        if v.get("titre_ar"):
            entry["tar"] = v["titre_ar"]
        if v.get("titre_fr"):
            entry["tfr"] = v["titre_fr"]
        if v.get("titre_wo"):
            entry["two"] = v["titre_wo"]
        out.append(entry)
    return out


def build_nahju_deck(chapitre):
    """Construit le deck guidé 1 verset AR=FR par carte avec questions intercalées et synthèse."""
    deck = []
    passages = chapitre.get("passages", [])
    questions = chapitre.get("questions", [])
    verbatim = get_chapitre_verbatim_versets(chapitre)
    slug = chapitre["slug"]
    ch_label = f"Ch.{chapitre['num']} · {chapitre['titre']}"

    def _theme_for_verse(vnum):
        for p in passages:
            for lo, hi in _parse_verse_ranges(p.get("ref", "")):
                if lo <= vnum <= hi:
                    return p["titre"]
        return chapitre["titre"]

    def _make_q_card(q_idx_zero, q_obj):
        return {
            "type": "question",
            "key": f"{slug}:q{q_idx_zero + 1}",
            "slug": slug,
            "chapitre": ch_label,
            "q_num": q_idx_zero + 1,
            "q_total": len(questions),
            "question": q_obj["q"],
            "options": list(q_obj["options"]),
            "answer": int(q_obj["answer"]),
            "explication": q_obj["explication"],
        }

    ar_ok = sum(1 for v in verbatim if v.get("ar"))
    deck.append({
        "type": "intro",
        "tag": f"Leçon {chapitre['num']} · {chapitre['versets']}",
        "titre": chapitre["titre"],
        "texte": chapitre["resume"],
        "etapes_titres": [f"{p['ref']} · {p['titre']}" for p in passages[:6]],
        "meta": f"{len(verbatim)} versets ({ar_ok} en arabe vocalisé + français) · 1 verset par carte · {len(questions)} questions",
        "verbatim_total": len(verbatim),
        "arabic_total": ar_ok,
    })

    total_v = len(verbatim)
    mid_q_count = max(1, len(questions) // 2) if len(questions) >= 3 else (1 if questions else 0)
    q_cursor = 0
    interval = max(1, total_v // (mid_q_count + 1)) if mid_q_count else total_v + 1

    for idx_v, v in enumerate(verbatim, 1):
        deck.append({
            "type": "verse",
            "tag": f"Verset {v['num']} · ({idx_v}/{total_v})",
            "titre": _theme_for_verse(v["num"]),
            "v_index": idx_v,
            "v_total": total_v,
            "verset": v,
        })
        if q_cursor < mid_q_count and idx_v < total_v and (idx_v % interval == 0):
            deck.append(_make_q_card(q_cursor, questions[q_cursor]))
            q_cursor += 1

    deck.append({
        "type": "resume",
        "tag": f"Synthèse · {chapitre['versets']}",
        "titre": "L'essentiel à retenir avant la validation",
        "texte": chapitre["resume"],
        "points": [f"{p['ref']} — {p['titre']}" for p in passages],
    })

    while q_cursor < len(questions):
        deck.append(_make_q_card(q_cursor, questions[q_cursor]))
        q_cursor += 1

    return deck


def _build_nahju_final_100_exam():
    """Construit l'Examen Final de 100 questions couvrant tout Nahju Qadâ'il Hâj (5 formats)."""
    all_ch = get_all_chapitres()

    qcm_pool = []
    seen_qcm = set()
    for round_i in range(6):
        for ch in all_ch:
            qs = ch.get("questions") or []
            if round_i < len(qs) and len(qcm_pool) < 50:
                q = qs[round_i]
                k = f"{ch['slug']}:q{round_i + 1}"
                if k in seen_qcm:
                    continue
                seen_qcm.add(k)
                qcm_pool.append({
                    "key": k,
                    "type": "quiz" if (len(qcm_pool) % 2 == 1) else "qcm",
                    "slug": ch["slug"],
                    "chapitre": f"Ch.{ch['num']} · {ch['titre']} ({ch['versets']})",
                    "question": q["q"],
                    "options": q["options"],
                    "answer": q["answer"],
                    "explication": q["explication"],
                })

    completer_pool = [
        {
            "key": f"final:completer:{idx}",
            "type": "completer",
            "slug": "examen-final",
            "chapitre": chap,
            "question": prompt,
            "accepts": accepts,
            "correct_display": disp,
            "chips": chips,
            "explication": expl,
        }
        for idx, (chap, prompt, accepts, disp, chips, expl) in enumerate(NAHJU_FINAL_COMPLETER[:20], start=1)
    ]

    assoc_pool = []
    for ch in all_ch:
        passages = ch.get("passages") or []
        paires = []
        seen_g, seen_d = set(), set()
        for p in passages:
            g = str(p.get("ref") or "").strip()
            d = str(p.get("titre") or "").strip()
            if g and d and g not in seen_g and d not in seen_d:
                paires.append({"gauche": g, "droite": d})
                seen_g.add(g)
                seen_d.add(d)
            if len(paires) >= 3:
                break
        if len(paires) == 3:
            assoc_pool.append({
                "key": f"final:assoc:{ch['slug']}",
                "type": "associer",
                "slug": ch["slug"],
                "chapitre": f"Ch.{ch['num']} · {ch['titre']} ({ch['versets']})",
                "question": f"Associez chaque passage de « {ch['titre']} » à son thème :",
                "paires": paires,
                "explication": ch.get("resume") or "",
            })

    thematic_assocs = [
        ("Porte I · Préambule (v.1–45)", "Associez chaque référence du Préambule à sa portée :", [
            {"gauche": "Al-Burâq (v.6)", "droite": "Monture de l'Ascension prophétique"},
            {"gauche": "Cheikh Ahmad Dal-Hâj", "droite": "Auteur du texte en prose versifié"},
            {"gauche": "Verset 34", "droite": "Profit égal pour novice et savant"},
        ], "Le Préambule pose l'intention, la source en prose et les prières de protection."),
        ("Porte II · Bienséance (v.46–158)", "Associez chaque règle de conduite à son verset clé :", [
            {"gauche": "Verset 56", "droite": "Traiter autrui comme soi-même"},
            {"gauche": "Verset 73", "droite": "Modérer le rire qui durcit le cœur"},
            {"gauche": "Verset 108", "droite": "La pudeur (muru'ah) sœur de la foi"},
        ], "Le Chapitre I régit le respect mutuel, la parole, le salut et l'hospitalité."),
        ("Porte III · Savoir (v.159–188)", "Associez chaque principe d'étude à sa signification :", [
            {"gauche": "Jeunesse (v.172)", "droite": "Gravure durable dans la pierre"},
            {"gauche": "Savoir farouche (v.179)", "droite": "Dompté par le disciple patient"},
            {"gauche": "Taswîf (v.185)", "droite": "Piège de remettre à demain"},
        ], "Le Chapitre II appelle à l'urgence d'apprendre dans la sincérité et l'humilité."),
        ("Porte IV · Maître & Frère (v.189–244)", "Associez chaque image ou principe à sa leçon :", [
            {"gauche": "Verset 206", "droite": "Défunt remis au laveur rituel"},
            {"gauche": "Verset 215", "droite": "Le vrai frère qui agit avec toi"},
            {"gauche": "Verset 222", "droite": "Imiter le beau et fuir le blâmable"},
        ], "Le Chapitre III couronne l'adab par le respect du maître et la fraternité sincère."),
    ]
    for idx, (chap, prompt, paires, expl) in enumerate(thematic_assocs, start=1):
        assoc_pool.append({
            "key": f"final:assoc:theme{idx}",
            "type": "associer",
            "slug": "examen-final",
            "chapitre": chap,
            "question": prompt,
            "paires": paires,
            "explication": expl,
        })

    vf_pool = [
        {
            "key": f"final:vf:{idx}",
            "type": "vrai_faux",
            "slug": "examen-final",
            "chapitre": chap,
            "question": stmt,
            "options": ["Vrai", "Faux"],
            "answer": 0 if ans else 1,
            "explication": expl,
        }
        for idx, (chap, stmt, ans, expl) in enumerate(NAHJU_FINAL_VRAI_FAUX[:14], start=1)
    ]

    combined = []
    q_i = c_i = a_i = v_i = 0
    while len(combined) < 100 and (q_i < len(qcm_pool) or c_i < len(completer_pool) or a_i < len(assoc_pool) or v_i < len(vf_pool)):
        for _ in range(3):
            if q_i < len(qcm_pool) and len(combined) < 100:
                combined.append(qcm_pool[q_i])
                q_i += 1
        if c_i < len(completer_pool) and len(combined) < 100:
            combined.append(completer_pool[c_i])
            c_i += 1
        if a_i < len(assoc_pool) and len(combined) < 100:
            combined.append(assoc_pool[a_i])
            a_i += 1
        if v_i < len(vf_pool) and len(combined) < 100:
            combined.append(vf_pool[v_i])
            v_i += 1

    if len(combined) < 100:
        for ch in all_ch:
            for qi, q in enumerate(ch.get("questions") or []):
                k = f"{ch['slug']}:q{qi + 1}"
                if k not in seen_qcm and len(combined) < 100:
                    seen_qcm.add(k)
                    combined.append({
                        "key": k,
                        "type": "quiz",
                        "slug": ch["slug"],
                        "chapitre": f"Ch.{ch['num']} · {ch['titre']} ({ch['versets']})",
                        "question": q["q"],
                        "options": q["options"],
                        "answer": q["answer"],
                        "explication": q["explication"],
                    })

    return combined[:100]


def get_nahju_exam(exam_slug):
    """Construit un examen de fin de Porte (porte-1..porte-4, gratuit) ou l'Examen Final 100 Q (500 FCFA)."""
    if exam_slug == "examen-final":
        questions = _build_nahju_final_100_exam()
        return {
            "slug": "examen-final",
            "is_final": True,
            "badge": "🎓 Grand Examen Final · 100 Questions",
            "titre": "Examen Final Intégral · Nahju Qadâ'il Hâj",
            "sous_titre": "100 questions · Tout le livre (4 Portes, 12 Chapitres, v.1–244) · QCM, Compléter, Associer, Vrai/Faux & Quizz",
            "questions": questions,
        }

    porte = next((p for p in NAHJU_PORTES if p["code"] == exam_slug), None)
    if not porte:
        return None

    questions = []
    chapitres = porte.get("chapitres") or []
    target_n = 10 if len(chapitres) >= 3 else 8
    for round_i in range(5):
        for ch in chapitres:
            qs = ch.get("questions") or []
            if round_i < len(qs) and len(questions) < target_n:
                q = qs[round_i]
                questions.append({
                    "key": f"{ch['slug']}:q{round_i + 1}",
                    "slug": ch["slug"],
                    "chapitre": f"Ch.{ch['num']} · {ch['titre']}",
                    "question": q["q"],
                    "options": q["options"],
                    "answer": q["answer"],
                    "explication": q["explication"],
                })
        if len(questions) >= target_n:
            break

    return {
        "slug": porte["code"],
        "is_final": False,
        "badge": f"🏆 Test de Fin · {porte['titre'].split('·')[0].strip()}",
        "titre": f"Test de Validation · {porte['titre']}",
        "sous_titre": porte["sous_titre"],
        "questions": questions,
    }
