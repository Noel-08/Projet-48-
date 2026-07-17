# Évaluation de PatchPilot AI

## 1. Protocole

**Benchmark de localisation RAG (leave-one-out)** — `scripts/run_benchmark.py`

Pour chacun des bugs indexés :

1. on simule un ticket à partir de la description du bug ;
2. on récupère les top-k bugs similaires (le bug lui-même est exclu) ;
3. **hit** si le nom du fichier réellement corrigé figure parmi les fichiers
   corrigés des bugs récupérés.

Ce protocole mesure la capacité du couple *embedder + FAISS* à rapprocher un
rapport de bug des cas historiques pertinents — la première étape du triage
automatique.

**Validation bout-en-bout** — démo `examples/demo_project`

Le ticket « crash on empty headers » est soumis à l'orchestrateur ; le patch
par règle (garde `if not raw_headers`) est appliqué en sandbox et validé par
pytest (4/4 tests, 0 régression).

## 2. Résultats mesurés (embedder TF-IDF, 500 bugs évalués)

| Métrique | Valeur |
|---|---|
| Précision fichier top-1 | **0,640** |
| Précision fichier top-5 | **0,754** |
| Temps moyen par requête | 9,6 ms |
| Temps total (500 requêtes) | 4,8 s |
| Tests unitaires + intégration | 41/41 ✅ |

Fichier brut : [benchmark_results.json](benchmark_results.json) ·
Rapport de démo : [demo_output.md](demo_output.md) · [demo_output.json](demo_output.json)

Reproduction :

```bash
python scripts/build_index.py --data data/BugsInPy --out data/index
python scripts/run_benchmark.py --index data/index
```

## 3. Ablations prévues

| Facteur | Variantes | Mesure |
|---|---|---|
| Embedder | TF-IDF vs all-MiniLM-L6-v2 | top-1 / top-5, temps |
| top_k | 1, 3, 5, 10 | précision fichier |
| Stratégie de génération | règles seules vs + référence vs + LLM | taux de patchs validés |
| max_iterations | 1, 3, 5 | taux de succès, coût/bug |

```bash
python scripts/build_index.py --embedder sentence-transformers --out data/index_st
python scripts/run_benchmark.py --index data/index_st
```

## 4. Coût par bug (ordre de grandeur, mode local)

- indexation : ~27 s pour 501 bugs (TF-IDF, une seule fois) ;
- requête complète (analyse → RAG → localisation → génération) : < 1 s ;
- validation sandbox : dépend de la suite de tests du projet cible
  (0,5 s sur le projet de démo) ;
- mode LLM : + 1 appel API par candidat synthétisé (latence et coût du fournisseur).

## 5. Limites

- La description des bugs BugsInPy est synthétisée à partir des métadonnées
  (`bug.info` + patch) faute de texte de ticket GitHub dans le dataset ;
  un enrichissement par messages de commit/issues améliorerait la similarité.
- Le taux de patchs *validés* sur les projets BugsInPy réels suppose de recréer
  leurs environnements (`setup.sh`, dépendances anciennes) — extension prévue,
  la sandbox actuelle cible les projets Python+pytest standard.
