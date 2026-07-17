# Architecture de PatchPilot AI

## Vue d'ensemble

```mermaid
flowchart TD
    A[BugsInPy Dataset<br/>17 projets · 501 bugs] --> B[Pipeline données]
    B --> B1[bugsinpy_loader<br/>bug.info + bug_patch.txt]
    B1 --> B2[document_builder<br/>texte indexé enrichi]
    B2 --> C[Embedder<br/>MiniLM ou TF-IDF]
    C --> D[(FAISS Vector DB<br/>+ documents.jsonl)]

    T[Ticket utilisateur] --> E[Bug Analyzer<br/>fichiers · fonctions · type d'erreur]
    E --> F[Retriever top-k]
    D --> F
    F --> G[Code Locator<br/>votes RAG + recouvrement lexical]
    G --> H[Patch Generator<br/>règles · référence · LLM few-shot]
    H --> I{Sandbox}
    I -->|applique le diff| J[pytest --junitxml<br/>timeout + isolation]
    J --> K[Critic Agent<br/>succès · régression · inefficace]
    K -->|rejet + feedback| H
    K -->|accepté| R[Rapport final<br/>patch + tests + confiance]

    R --> S1[CLI]
    R --> S2[API FastAPI]
    R --> S3[Streamlit]
```

## Modules

| Module | Rôle | Entrées → Sorties |
|---|---|---|
| `data_processing` | Parse le benchmark BugsInPy, construit les documents RAG | `bug.info`/`bug_patch.txt` → `BugDocument` |
| `embeddings` | Vectorisation du texte | textes → vecteurs normalisés (float32) |
| `retrieval` | Index cosinus FAISS (repli NumPy), recherche top-k | requête → [(bug, score)] |
| `agents.bug_analyzer` | Extraction d'entités du ticket (FR/EN) | ticket → `TicketAnalysis` |
| `agents.code_locator` | Vote pondéré RAG + recouvrement lexical sur le projet cible | analyse → [Location] |
| `agents.patch_generator` | 3 stratégies : `rule_based`, `reference_patch`, `llm` | contexte → [PatchCandidate] |
| `sandbox.runner` | Copie temporaire, `git apply` (+ appliqueur Python), pytest | diff → `TestResult` |
| `agents.critic` | Verdict : succès / progrès partiel / régression / non applicable | avant, après → `CriticVerdict` |
| `agents.orchestrator` | Boucle agentique + score de confiance | ticket → `AgentReport` |
| `reporting` | Rapport Markdown | `AgentReport` → `.md` |
| `api` / `cli` / `streamlit` | Interfaces | HTTP / terminal / web |

## Choix de conception

1. **Offline-first.** Tout fonctionne sans clé API ni réseau : repli TF-IDF pour
   les embeddings, repli NumPy pour FAISS, appliqueur de diff Python pour `git`.
2. **Sécurité de la sandbox.** Le projet cible est copié dans un répertoire
   temporaire ; les tests tournent en sous-processus avec timeout ; le patch est
   vérifié (`git apply --check` implicite + vérification de contexte) avant exécution.
3. **Détection de régressions.** La sandbox mesure la *baseline* (échecs avant
   patch) puis compare : `corrigés = avant − après`, `régressions = après − avant`.
4. **Confiance explicable.** `0,25·similarité + 0,15·application + 0,55·succès des
   tests`, plafonné à 0,65 tant que le patch n'est pas validé par des tests.
5. **Extensibilité LLM.** Le backend (API compatible OpenAI) ajoute un candidat
   few-shot construit à partir des bugs similaires — sans changer la boucle.
