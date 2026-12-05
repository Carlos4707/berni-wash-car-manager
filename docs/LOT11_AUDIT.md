# LOT11_AUDIT.md — Audit initial du dépôt (Lot 11)

**Produit :** Berni-Wash Manager — BERNIWEGI TECHNOLOGY
**Date :** 2026-12-05
**Branche :** `master` (tête `41ade31` : `docs(lot10): preuve finale 225 passed...`)
**Statut :** ⚠️ **AUDIT FACTUEL — AUCUNE LIGNE DE CODE MODIFIÉE, AUCUN TEST GUI EXÉCUTÉ.**
**Méthode :** lecture directe du code, `grep`/`glob`, commandes en lecture seule. Les décisions sont gelées dans `DECISION_LOT11.md` (validé par l'éditeur le 2026-12-05).

> Ce document décrit **ce qui existe réellement**, pas ce qui est prévu. Aucune fonction GUI n'est présentée comme livrée avant preuve d'exécution.

---

## Conclusion liminaire

Le lot 11 part d'une **feuille blanche côté GUI et packaging** : `client/` contient 8 fichiers Python (moteur lot 9) mais **aucun code PySide6, aucun `etat.py`, aucun `i18n_cache.py`**, aucun script de build, aucun `.spec`, aucun workflow CI. PySide6 est déclaré dans `requirements.txt` (`>=6.6.0`) mais **non installé** dans `.venv`.

Avant le GUI, **trois divergences de contrat** entre `client/` et l'API doivent être corrigées (D4.3) : sans cela la synchronisation du GUI ne fonctionnerait pas. Le lot 11 commence donc par ces correctifs TDD, puis le GUI, puis la recette.

---

## 1. État du dépôt

- Arbre de travail propre au départ ; branche `master`, 10 checkpoints lot 10 (`575cd5f` → `41ade31`).
- Lots 0-10 livrés : **225 tests PASS** (`225 passed, 6 warnings en 967,13 s`, exit 0), `ruff check` clean (`docs/PLAN_LOT10.md` §7).
- 861 bases `tenant_*` résiduelles nettoyées avant cet audit → décompte final **0** (piège btrfs, `LOT9_INCIDENT_POSTGRES.md`).

## 2. Arborescence réelle de `client/` (8 fichiers)

| Fichier | Lignes | Rôle |
|---|---:|---|
| `client/__init__.py` | 1 | Commentaire « Client desktop PySide6 » uniquement. |
| `client/local/__init__.py` | 10 | Exporte `DUREE_HORS_LIGNE_HEURES`, `TABLES_LOCALES`, `BaseLocale`. |
| `client/local/schema.py` | 154 | Schéma SQLite réduit (15 tables). |
| `client/local/base.py` | 56 | `BaseLocale`. |
| `client/local/operations.py` | 130 | Outbox `sync_operations`. |
| `client/protocole/__init__.py` | 11 | Exporte `ORDRE_RECONNEXION`. |
| `client/protocole/sync.py` | 81 | Orchestration `verify → push → pull`. |
| `client/protocole/transport.py` | 33 | `Protocol Transport`, `TransportFactice`. |

**Absents :** `client/gui/`, `client/local/etat.py`, `client/local/i18n_cache.py` (pourtant prévus dans `PLAN_LOT9_SQLITE_SYNC.md` §3.2), tout fichier `.ui`, tout `QApplication`/`QWidget`.

### Signatures exactes réutilisables

```python
# client/local/schema.py
DUREE_HORS_LIGNE_HEURES = 120
TABLES_LOCALES: frozenset[str]
DDL: dict[str, str]
INDEXES: tuple[str, ...]

# client/local/base.py
class BaseLocale:
    def __init__(self, chemin: str | Path) -> None
    @property connexion -> sqlite3.Connection  # lève si fermée
    def ouvrir(self) -> None                   # WAL, foreign_keys=ON, busy_timeout=5000
    def initialiser(self) -> None              # DDL + INDEXES, idempotent
    def fermer(self) -> None                   # explicite, pas de destructeur

# client/local/operations.py
VERSION_PAYLOAD = 1
ETAT_PENDING = "pending"
def creer_operation(base, *, tenant_id, device_id, actor_user_id,
                    entity_type, entity_id, operation_type, payload) -> dict
def inscrire_operation(base, operation) -> None
def enregistrer_action(base, operation, action_metier) -> None  # atomicité
def lire_operations(base, etat=None) -> list[dict]

# client/protocole/transport.py
class Transport(Protocol):
    def appeler(self, methode, chemin, corps=None) -> dict: ...
class TransportFactice:
    def __init__(self, reponses=None) -> None

# client/protocole/sync.py
ORDRE_RECONNEXION = ("verify", "push", "pull")
def verifier_machine(transport, *, cle_entreprise, identifiant_installation,
                     empreinte_materielle) -> dict
def pousser(transport, operations) -> dict
def tirer(transport, *, depuis=None) -> dict
def reconnecter(transport, *, operations, cle_entreprise,
                identifiant_installation, empreinte_materielle) -> dict
```

⚠️ `Transport.appeler` n'a **aucun paramètre JWT/header** : le transport concret du GUI devra porter la session en mémoire (D4.2).
⚠️ `creer_operation` importe `empreinte_payload` de `server.services.finance` : **le packaging doit embarquer `server/`**, pas seulement `client/`.

## 3. PySide6 et outillage

- `requirements.txt` l.3 : `pyside6>=6.6.0` (non figé, pas de lockfile, `pyproject.toml` sans `[project]`/`[build-system]`).
- `.venv` : `ModuleNotFoundError: No module named 'PySide6'` ; `pip show PySide6` → paquet absent. Python 3.15.2, x86_64.
- `pip index versions PySide6` → **6.12.1** disponible (dernière version) → figée dans `requirements-gui.txt` (D4.5).
- Aucun `pyinstaller`, `.spec`, `Makefile`, `setup.py`, `.github/workflows`, Dockerfile. `assets/icons/` et `assets/logos/` existent mais sont **vides**. `.gitignore` ignore déjà `dist/`, `build/`, `*.egg-info/`.

## 4. Endpoints utiles au GUI (vérifiés)

`server/main.py` enregistre 15 routers : saas, employes, catalogue, clients, ordres, facturation, caisse, commissions, paiements, partage, i18n, mises_a_jour, sync, support, supervision. `GET /health` → `{"status","app","env"}`.

| Endpoint | Auth | Usage GUI |
|---|---|---|
| `GET /api/i18n/manifeste` | public | Langues + hash avant login |
| `GET /api/i18n/catalogue/{langue}/contenu` | JWT | Messages + hash → `cache_i18n` |
| `POST /api/tenant/login` | public | `{cle_entreprise, code_employe, mot_de_passe, identifiant_installation?}` → `access_token` |
| `POST /api/saas/activate` / `verify` | public | Enrôlement / révocation |
| `POST /api/sync/push` | JWT | File locale → serveur |
| `GET /api/sync/pull?machine_id=&depuis=&limit=` | JWT | Changements distants (limit ≤ 100) |
| `GET /api/sync/etat?machine_id=` | JWT | État affiché |
| `POST /api/sync/checkpoint`, `POST /api/sync/conflit/{id}` | JWT | Progression / conflits |
| `POST/GET /api/support/tickets`, `GET .../{id}/diagnostic` | JWT + permission | Support et diagnostic expurgé |
| `GET /api/supervision/*` | JWT + `supervision:read` | Supervision (lecture seule) |
| `POST /api/mises-a-jour/decision` | JWT | Décision utilisateur, jamais forcée |
| `/api/ordres`, `/api/catalogue`, `/api/clients`, `/api/facturation`, `/api/caisse`, `/api/commissions` | JWT + permissions | Écrans métier |

Tous les path params d'ID sont typés `UUID` → 422 sur identifiant malformé.

## 5. Schémas d'authentification exacts

```python
# server/schemas/employe.py
class EmployeLoginRequest(BaseModel):
    cle_entreprise: str = Field(..., min_length=8)
    code_employe: str
    mot_de_passe: str
    identifiant_installation: str | None = None
class TokenResponse(BaseModel):
    succes: bool
    access_token: str
    token_type: str = "bearer"
    employe: EmployeResponse

# server/schemas/saas.py
class ActivationRequest(BaseModel):
    cle_entreprise: str = Field(..., min_length=8)
    produit: Produit = Produit.BERNI_WASH
    identifiant_installation: str = Field(..., min_length=4)
    empreinte_materielle: str = Field(..., min_length=4)
    nom_poste: str | None = None
class VerificationResponse(BaseModel):
    valide: bool; message: str; avertissement: str | None
    capacite_autorisee, machines_actives, statut_machine, statut_abonnement,
    tenant_id, jours_restants
```

JWT : HS256, 480 minutes, secret via `.env` (`Settings.__repr__` masque les secrets). `get_current_employe` ferme la session tenant dans un `finally`.

## 6. Divergences de contrat à corriger avant le GUI (D4.3)

1. **`reconnecter()` détecte mal la révocation** : `client/protocole/sync.py:71` teste `verification.get("machine_active")`, mais `VerificationResponse` expose `valide`, `statut_machine`, `jours_restants` — pas de `machine_active`. Une machine révoquée n'est donc jamais détectée.
2. **`POST /api/sync/push`** (`server/schemas/sync.py:15-29`) exige `machine_id` et `horodatage_client` ; `creer_operation` produit `created_at_utc` et aucun `machine_id`.
3. **`GET /api/sync/pull`** (`server/api/sync.py:91-95`) exige `machine_id: uuid.UUID` ; `tirer()` ne le transmet pas.
4. `docs/PLAN_LOT9_SQLITE_SYNC.md` l.104 cite `?version_schema=` pour le pull : paramètre absent du code serveur (documentation à corriger, pas le serveur).

→ Correctifs **côté client uniquement**, en TDD, avant tout code GUI. Aucune route serveur publiée n'est modifiée.

## 7. Sécurité à respecter

- JWT en mémoire uniquement (D2.3) : ni SQLite, ni fichier de config, ni log.
- Aucun secret en dur ; `.env` ignoré ; `__repr__` des `Settings` masque déjà les secrets.
- i18n sans fichier embarqué : manifeste public → hash → contenu JWT → `cache_i18n` → repli `fr`.
- Diagnostic affiché uniquement via `DiagnosticReponse` (liste blanche lot 10) : pas de champ brut ni de stack trace.
- Aucune donnée financière sensible en clair côté client (D2.5) ; autorité serveur sur le financier (D2.1).
- Mises à jour : décision utilisateur via `/api/mises-a-jour/*`, aucune installation forcée (politique d'urgence ouverte CDC §17.8).

## 8. Fichiers envisagés (proposition — aucun créé par cet audit)

**(a) Code GUI cross-plateforme partagé (à écrire ici, Fedora) :**
```
client/gui/__init__.py, session.py, transport.py, i18n.py, etat_sync.py,
support.py, app.py, __main__.py
tests/gui_fixtures.py, test_gui_session.py, test_gui_etat_sync.py,
test_gui_i18n_cache.py, test_gui_support_diagnostic.py, test_gui_contrat_sync.py
docs/PLAN_LOT11_GUI_DISTRIBUTIONS.md
requirements-gui.txt                      # pyside6==6.12.1
```

**(b) Packaging Linux (ici) :** `scripts/build_linux.sh`, `packaging/linux/berni-wash.spec`, `packaging/linux/berni-wash.desktop`, `docs/LOT11_RECETTE_LINUX.md`.

**(c) Packaging Windows (collègue) :** `packaging/windows/berni-wash.spec`, `scripts/build_windows.ps1`, `docs/LOT11_RECETTE_WINDOWS.md`. Aucun installateur sans décision.

---

**Fin de l'audit initial.** Le lot 11 n'est pas livré : aucun GUI, aucun test GUI, aucune distribution, aucune preuve d'exécution. Décisions gelées dans `DECISION_LOT11.md`. La preuve RED/GREEN sera consignée dans `PLAN_LOT11_GUI_DISTRIBUTIONS.md` au fur et à mesure de l'exécution réelle.
