# Guide d’annotation des mots

Ce guide complète le format décrit dans le README. Le projet ne lit pas l’audio; l’écoute et l’annotation se font avec vos outils habituels.

## Une ligne JSONL par unité

Choisissez des unités assez courtes pour identifier clairement une transcription et son hypothèse ASR, par exemple un tour de parole. Donnez à chaque unité un `id` stable et un `split`. Gardez toutes les unités d’un même `speaker_id` dans la même partition. Si les sessions ont un contenu très corrélé, gardez aussi les sessions ensemble.

## Mots et temps

Dans `words`, inscrivez les mots de référence dans l’ordre et leurs intervalles en secondes. `start` et `end` décrivent l’étendue du mot; `end` doit être supérieur à `start`. Les intervalles ne se chevauchent pas dans ce prototype. Les frontières peuvent laisser de petites pauses entre les mots.

Pour chaque mot, `text` contient le mot de référence, `reference_language` son étiquette, et `asr_text` la portion ASR attribuée à ce mot. `asr_text` peut être vide si l’ASR a omis le mot, ou contenir plusieurs mots si l’ASR a développé une région. Une attribution rigoureuse des insertions/déplacements nécessite un alignement temporel explicite. La concaténation des `text` ou `asr_text` n’est pas utilisée à la place des champs de transcription complets.

## Étiquettes

Utilisez `darija`, `arabe_standard`, `français` ou `autre` dans `reference_language`. Annotez la variété réellement employée, pas seulement l’alphabet. Les mots partagés ou les cas pour lesquels la variété ne peut être décidée doivent suivre une convention définie avec les annotateurs; cette version n’a pas d’étiquette de référence « ambigu ». `predicted_language` peut rester `null` si la baseline doit produire les prédictions. Pour évaluer un autre détecteur, renseignez ses sorties (`darija`, `arabe_standard`, `français`, `autre`, `ambigu`) et lancez `--predictions annotated`.

## Transcriptions ASR et partitions

Conservez à la fois `reference_transcript` et `predicted_transcript` avec une convention cohérente pour ponctuation et normalisation. Identifiez dans vos notes le moteur ASR, sa version, ses paramètres et la date de génération. N’ajustez pas le détecteur sur le split test. Vérifiez que la sélection test n’a servi ni au choix des listes lexicales ni aux décisions de normalisation.

Pour les données marocaines, documentez l’écriture en arabe ou en alphabet latin, les variantes de translittération, les emprunts et les conventions de transcription des pauses et répétitions. Gardez un journal de toute correction manuelle et ne modifiez pas les enregistrements originaux.
