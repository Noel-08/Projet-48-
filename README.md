# PatchPilot AI 🛠️

**Agent intelligent de recommandation de correctifs Python.**
À partir d'un ticket de bug en langage naturel, PatchPilot :

1. **analyse** le ticket (fichiers, fonctions, type d'erreur, mots-clés) ;
2. **retrouve** les bugs historiques similaires du benchmark **BugsInPy** (RAG : embeddings + FAISS) ;
3. **localise** le fichier et la fonction probablement fautifs ;
4. **propose un patch** (règles de transformation, patchs de référence, LLM optionnel) ;
5. **valide le patch dans une sandbox** en exécutant les tests du projet (boucle patch → test → critique) ;
6. produit un **rapport complet** avec score de confiance.

```
Ticket utilisateur ──▶ Bug Analyzer ──▶ Retriever (FAISS) ──▶ Code Locator
                                                              │
                              ┌───────────────────────────────┘
                              ▼
                      Patch Generator ──▶ Sandbox pytest ──▶ Critic
                              ▲               (applique,      │ verdict
                              └────────── itération ──────────┘
                                              ▼
                                     Rapport final (patch validé,
                                     tests, régressions, confiance)
```

---

## Installation

```bash
git clone <votre-fork> PatchPilot-AI && cd PatchPilot-AI
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .          # installe le package + la commande `patchpilot`
```

Python ≥ 3.10 requis.

## Démarrage rapide (5 minutes)

### 1. Télécharger le benchmark BugsInPy

```bash
python scripts/download_bugsinpy.py
# → data/BugsInPy (17 projets, 501 bugs réels)
```

### 2. Construire l'index vectoriel

```bash
python scripts/build_index.py --data data/BugsInPy --out data/index
# embedder "auto" : sentence-transformers/all-MiniLM-L6-v2 s'il est disponible,
# sinon repli TF-IDF 100 % local (--embedder tfidf|sentence-transformers).
```

### 3. Démo complète (boucle agent → patch → tests)

Un mini-projet **volontairement bugué** est fourni (`examples/demo_project`) :
`parse_headers()` plante sur une requête sans en-têtes (2 tests échouent).

```bash
patchpilot submit \
  --title "Crash when request header is empty" \
  --description "parse_headers() raises TypeError: NoneType object is not iterable when the request has no headers." \
  --target examples/demo_project
```

Sortie (extrait) :

```
Patch validé par les tests en 1 itération(s) (4 tests passés, 2 corrigé(s), 0 régression(s)).

## Patch recommandé
+    if not raw_headers:
+        return {}

## Score de confiance
73%
```

Le code source du projet cible n'est **jamais modifié** : tout se passe dans une
copie temporaire (sandbox).

### 4. API FastAPI

```bash
patchpilot serve --port 8000
# ou : uvicorn patchpilot.api.main:app --reload
```

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/health` | état du service et nb de bugs indexés |
| POST | `/tickets` | soumet un ticket → rapport complet (JSON) |
| GET | `/similar?query=...&k=5` | top-k des bugs similaires |

```bash
curl -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{"description": "parse_headers() crashes on empty headers",
       "target_path": "examples/demo_project"}'
```

Documentation interactive : http://127.0.0.1:8000/docs

### 5. Interface web Streamlit

```bash
streamlit run app/streamlit_app.py
```

Formulaire de ticket → localisation, bugs similaires, patch (coloration diff),
détail des itérations de validation, score de confiance, export du rapport.

### 6. Tests et benchmark

```bash
pytest                              # 41 tests unitaires + intégration
python scripts/run_benchmark.py     # précision de localisation (leave-one-out)
```

## Évaluation (mesures réelles)

Benchmark de localisation RAG en **leave-one-out sur 500 bugs BugsInPy**
(requête = description du bug, hit = le vrai fichier corrigé est retrouvé) :

| Métrique | Valeur |
|---|---|
| Précision fichier **top-1** | **64,0 %** |
| Précision fichier **top-5** | **75,4 %** |
| Temps moyen par requête | 9,6 ms |
| Tests du projet | 41/41 ✅ |

*Mesuré avec l'embedder TF-IDF (repli local). À réévaluer avec
sentence-transformers : `python scripts/build_index.py --embedder sentence-transformers`.*

Détails : [docs/evaluation.md](docs/evaluation.md) · [docs/benchmark_results.json](docs/benchmark_results.json)

## Structure du dépôt

```
PatchPilot-AI/
├── configs/default.yaml        # configuration (embedder, top-k, LLM, timeouts)
├── scripts/
│   ├── download_bugsinpy.py    # étape 1 : télécharge BugsInPy
│   ├── build_index.py          # étape 2 : documents → embeddings → FAISS
│   └── run_benchmark.py        # évaluation leave-one-out de la localisation
├── src/patchpilot/
│   ├── data_processing/        # loader BugsInPy + construction des documents
│   ├── embeddings/             # sentence-transformers / TF-IDF (auto-repli)
│   ├── retrieval/              # index FAISS (+ repli NumPy) et retriever
│   ├── agents/                 # bug_analyzer, code_locator, patch_generator,
│   │                           # critic, orchestrator (boucle agentique)
│   ├── sandbox/                # copie isolée, application de patch, pytest
│   ├── llm/                    # backend LLM optionnel (API compatible OpenAI)
│   ├── reporting/              # rapport Markdown
│   ├── api/                    # FastAPI
│   └── cli.py                  # download / index / submit / serve
├── app/streamlit_app.py        # interface web
├── examples/demo_project/      # mini-projet bugué pour la démo live
├── tests/                      # 41 tests + fixtures (mini-dataset BugsInPy)
└── docs/                       # architecture, évaluation, sortie de démo
```

## Configuration

`configs/default.yaml` :

```yaml
embedder: auto                     # auto | sentence-transformers | tfidf
model_name: sentence-transformers/all-MiniLM-L6-v2
retrieval: { top_k: 5 }
agent: { max_iterations: 3 }
sandbox: { test_timeout_s: 120 }
llm: { base_url: "", api_key: "", model: gpt-4o-mini }   # optionnel
```

Variables d'environnement : `PATCHPILOT_EMBEDDER`, `PATCHPILOT_LLM_BASE_URL`,
`PATCHPILOT_API_KEY`, `PATCHPILOT_LLM_MODEL`.

### Mode LLM (optionnel)

Sans clé, PatchPilot fonctionne à 100 % localement (récupération + règles).
Avec une API compatible OpenAI, le générateur ajoute un candidat **few-shot**
synthétisé par le LLM (les bugs similaires servent d'exemples) :

```bash
export PATCHPILOT_LLM_BASE_URL=https://api.openai.com/v1
export PATCHPILOT_API_KEY=sk-...
```

## Couverture du cahier des charges

| Fonctionnalité MVP | Statut |
|---|---|
| Indexation complète d'un dépôt BugsInPy | ✅ 501 bugs, 17 projets |
| Localisation fichier/fonction via RAG + embeddings | ✅ top-1 64 % / top-5 75 % |
| Proposition de patch (génération) | ✅ règles + référence + LLM optionnel |
| Rapport de tests (pass/fail) | ✅ JUnit, JSON + Markdown |
| **Extras** | |
| Boucle itérative patch → test → critique | ✅ `max_iterations` configurable |
| Détection et rapport des régressions | ✅ comparaison avant/après |
| Interface web | ✅ Streamlit + API FastAPI |
| Benchmark multi-bug + coût-temps | ✅ `run_benchmark.py` |

## Limites et pistes d'amélioration

- La validation complète sur les projets BugsInPy réels nécessite de créer les
  environnements de chaque projet (`setup.sh` du benchmark) — hors périmètre du MVP ;
  la sandbox est démontrée sur le projet exemple et sur tout projet Python+pytest.
- Les règles de génération couvrent les classes d'erreurs courantes
  (None/vide, accès dict) ; le backend LLM étend la couverture.
- Ablations prévues : embedder TF-IDF vs MiniLM, top-k, nombre d'itérations
  (voir [docs/evaluation.md](docs/evaluation.md)).

## Références

- Widyasari et al., *BugsInPy: a database of existing bugs in Python programs
  to enable controlled testing and debugging studies*, ESEC/FSE 2020.
  https://github.com/soarsmu/BugsInPy
