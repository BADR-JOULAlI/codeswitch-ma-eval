# Prototype d’évaluation du code-switching marocain

Ce projet fournit une première baseline **textuelle** pour des transcriptions déjà annotées et horodatées. Il ne lit pas le signal audio, ne fait pas de transcription ASR et n’entraîne aucun modèle. Il ne télécharge ni modèle ni corpus.

## Prérequis et installation

- Python 3.10 ou plus récent
- Aucune dépendance d’exécution externe

Depuis la racine du projet :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
codeswitch validate data/demo.jsonl
codeswitch evaluate data/demo.jsonl --split test --tolerance 0.30 --out outputs/demo-report.md
```

Sans installation éditable, les commandes équivalentes sont `python -m codeswitch.cli ...` avec `PYTHONPATH=src` (PowerShell : `$env:PYTHONPATH = "src"`). Les commandes `validate` et `evaluate` lisent seulement le JSONL; aucune lecture de fichier audio n’est effectuée.

La démonstration est composée de trois lignes fictives. Elle contient des mots et hypothèses inventés, pas des paroles enregistrées. Le précédent WAV silencieux a été retiré et n’est associé à aucune transcription. Le rapport généré à partir du JSONL de démonstration sert uniquement à illustrer la sortie; il ne constitue pas un résultat scientifique.

## Structure

```text
src/codeswitch/       paquet Python (CLI, baseline et métriques)
data/demo.jsonl       démonstration textuelle fictive
outputs/              rapports Markdown générés
pyproject.toml         métadonnées et commande `codeswitch`
README.md              format, protocole, limites et commandes
```

## Format JSONL

Chaque ligne décrit un enregistrement ou une courte unité d’évaluation. Les champs sont :

- `id`: identifiant unique;
- `split`: `train`, `validation` ou `test`;
- `speaker_id`: facultatif; si fourni, le validateur refuse qu’un locuteur apparaisse dans plusieurs partitions;
- `reference_transcript`, `predicted_transcript`: transcription de référence et hypothèse ASR de l’unité;
- `words`: liste chronologique de mots annotés, avec `start` et `end` en secondes, `text`, `asr_text`, `reference_language` et `predicted_language`.

Langues de référence autorisées : `darija`, `arabe_standard`, `français`, `autre`. `predicted_language` peut être `null`; dans ce cas, `evaluate --predictions rules` lance la baseline. Il peut aussi contenir une de ces langues ou `ambigu`. `asr_text` est le texte ASR attribué à l’intervalle du mot de référence : il peut être vide (suppression) ou contenir plusieurs mots (insertion/expansion). Cette attribution temporelle doit être réalisée par l’annotateur ou un outil d’alignement extérieur.

Extrait minimal :

```json
{"id":"clip-001","split":"test","speaker_id":"spk-01","reference_transcript":"واش غادي؟","predicted_transcript":"واش غادي","words":[{"start":0.0,"end":0.3,"text":"واش","asr_text":"واش","reference_language":"darija","predicted_language":null},{"start":0.31,"end":0.65,"text":"غادي؟","asr_text":"غادي","reference_language":"darija","predicted_language":null}]}
```

Les mots doivent être triés, non chevauchants, et avoir une durée positive. Le CLI vérifie le format, les identifiants et, si `speaker_id` est présent, la séparation des locuteurs. Il ne peut pas contrôler que le texte correspond réellement à l’audio, ni que les transcriptions complètes concordent avec la concaténation des champs `words`.

## Baseline textuelle

La baseline applique une petite liste de mots indicateurs français, darija et arabe standard. Elle regroupe ensuite les mots consécutifs ayant la même étiquette en segments temporels. Les indices faibles et mots inconnus deviennent `ambigu`, plutôt que de recevoir une langue devinée sans indice.

Cette baseline est une référence technique très simple. Elle est fragile face à la translittération, aux variantes orthographiques, au contexte, aux emprunts, aux mots français écrits en arabe et aux mots arabes partagés. La présence de l’alphabet arabe ne permet pas à elle seule de distinguer la darija de l’arabe standard. Une vraie mesure de qualité demande un corpus représentatif et une méthode entraînée/validée sans fuite entre locuteurs.

Pour évaluer des prédictions déjà présentes dans `predicted_language` :

```powershell
codeswitch evaluate data/mes_donnees.jsonl --split test --predictions annotated --out outputs/test.md
```

Pour utiliser la baseline :

```powershell
codeswitch evaluate data/mes_donnees.jsonl --split validation --predictions rules --tolerance 0.30 --out outputs/validation.md
```

`validate` contrôle le JSONL; `evaluate` produit un rapport Markdown et n’écrit pas dans les données sources. Utilisez `validation` pour le développement, puis gardez `test` intact jusqu’à l’évaluation finale.

## Protocole des métriques

- **Détection** : précision, rappel et F1 par langue de référence, au niveau du mot, plus macro-moyenne sur les langues présentes. Une prédiction `ambigu` compte comme erreur de la classe attendue; son taux est donné séparément.
- **WER/CER** : distance d’édition sur les transcriptions complètes fournies, micro-agrégée par groupe. Les enregistrements sont dits code-switchés s’ils contiennent au moins deux langues parmi darija, arabe standard et français; sinon ils sont monolingues. Le rapport compare ces groupes et donne également le global.
- **Frontières** : chaque changement d’étiquette entre mots adjacents produit une frontière au début du mot suivant. Les frontières de référence et prédites sont appariées une seule fois si leur écart absolu ne dépasse pas `--tolerance` secondes (défaut 0,30 s). Le rapport donne précision, rappel, F1 et l’erreur absolue moyenne des frontières appariées. Cela dépend de la précision des timestamps et des frontières de mots.

## Normalisation

Avant WER/CER : Unicode NFC, minuscules, espaces multiples réduits, tatweel et diacritiques arabes retirés, formes alef `أ/إ/آ` ramenées à `ا`. `ى`, `ة`, la ponctuation et les accents français sont conservés. WER sépare sur les espaces; CER compte les caractères Unicode non-espace. Aucun stemming, retrait de ponctuation ni translittération n’est appliqué. Ces choix influencent les scores et doivent rester identiques entre systèmes comparés.

La baseline applique NFC, minuscules, retrait du tatweel/diacritiques et normalisation des formes alef pour ses listes lexicales; elle ne translittère pas la darija.

## Données réelles nécessaires

Pour une évaluation sérieuse, fournir des transcriptions de référence vérifiées, une hypothèse ASR produite par un système identifié, des timestamps mot à mot, une langue de référence par mot, et les prédictions du détecteur évalué. Garder les originaux séparés et créer des partitions par locuteur/session (pas par phrase aléatoire). Le corpus de test doit être gelé. Documenter la provenance, les conventions d’écriture/translittération et les cas incertains. Un corpus assez diversifié en locuteurs, régions et styles est nécessaire pour mesurer la généralisation. Aucun résultat réel n’est inclus dans ce dépôt.

## Vérifications manuelles suggérées

1. Lancer `codeswitch validate data/demo.jsonl`, puis sur votre JSONL.
2. Écouter l’audio original de vos propres données et vérifier quelques frontières et étiquettes, sans associer les textes à la démo fictive.
3. Contrôler les erreurs de transcription et l’alignement des hypothèses ASR avec `asr_text`.
4. Vérifier que locuteurs et sessions ne traversent pas train/validation/test.
5. Comparer les conventions de normalisation avant toute comparaison entre systèmes.

Aucun test automatisé n’est fourni ou lancé dans cette première version.
