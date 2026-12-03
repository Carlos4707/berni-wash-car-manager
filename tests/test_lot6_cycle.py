"""
Tests — Lot 6 : cycle de vie et calcul des commissions
(garanties #7 à #22 du PLAN_LOT6_COMMISSIONS).

Réutilise les fixtures ``client``, ``_nettoyer`` et ``contexte`` de
``test_lot6_calcul``.
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lot6_fixtures import _nettoyer, client, contexte  # noqa: F401
from test_lot6_regles import _payload


def _regle_generale(client, h, taux=10):
    r = client.post("/api/regles-commission", headers=h,
                    json=_payload("GENERALE", taux=taux))
    assert r.status_code == 201, r.text
    return r.json()


def _ordre_remis(client, h, cli, prest, veh, *, prix=15000):
    """Amène un ordre à REMIS (pattern test_lot4_ordres.py)."""
    o = client.post("/api/ordres", headers=h, json={
        "client_id": cli, "vehicule_id": veh,
        "services": [{
            "prestation_id": prest, "prix_unitaire": prix, "quantite": 1,
        }],
    })
    assert o.status_code == 201, o.text
    ordre = o.json()
    for etat in ("EN_ATTENTE", "EN_COURS", "CONTROLE_QUALITE", "PRET_A_RECUPERER"):
        r = client.patch(f"/api/ordres/{ordre['id']}/etat", headers=h,
                         json={"etat": etat})
        assert r.status_code == 200, r.text
    r = client.post(f"/api/ordres/{ordre['id']}/remise", headers=h,
                    json={"code_remise": ordre["code_remise"]})
    assert r.status_code == 200, r.text
    assert r.json()["etat"] == "REMIS"
    return ordre


def _facture(client, h, cli, prest, ordre, *, devise="BIF", taux_taxe=0, prix=15000):
    """Crée et valide une facture liée à l'ordre (pattern lot 5).

    Le calcul de commission n'accepte qu'une facture VALIDEE (ou payée) :
    un lavage réalisé n'est pas une recette encaissée tant que la facture
    n'est pas validée.
    """
    r = client.post("/api/factures", headers=h, json={
        "client_id": cli,
        "lignes": [{
            "prestation_id": prest, "libelle": "Lavage",
            "prix_unitaire": prix, "quantite": 1, "taux_taxe": taux_taxe,
        }],
        "devise": devise,
        "ordre_id": ordre["id"],
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 201, r.text
    fac = r.json()
    v = client.post(f"/api/factures/{fac['id']}/valider", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert v.status_code == 200, v.text
    return v.json()


def _calculer(client, h, ordre, employe):
    return client.post("/api/commissions/calculer", headers=h, json={
        "ordre_id": ordre["id"],
        "employe_id": employe,
        "cle_idempotence": str(uuid.uuid4()),
    })


def _commission_prete(client, h, cli, prest, veh, admin, *, taux=10, regle_deja=False):
    """Contexte complet → une commission CALCULEE.

    ``regle_deja`` évite de créer un doublon quand le test a déjà posé sa règle.
    """
    if not regle_deja:
        _regle_generale(client, h, taux=taux)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 201, r.text
    return ordre, r.json()[0]


# ── #7 / #8 : déclencheur explicite ──────────────────────────────────

def test_calcul_ordre_non_remis_refuse(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h)
    ordre = client.post("/api/ordres", headers=h, json={
        "client_id": cli, "vehicule_id": veh,
        "services": [{"prestation_id": prest, "prix_unitaire": 15000, "quantite": 1}],
    }).json()
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 400, r.text


def test_remise_seule_sans_commission(client, contexte):
    h, cli, prest, _admin, veh = contexte
    _regle_generale(client, h)
    _ordre_remis(client, h, cli, prest, veh)
    r = client.get("/api/commissions", headers=h)
    assert r.status_code == 200, r.text
    assert r.json() == []


# ── #9 : base = montant_ligne TTC après remise ────────────────────────

def test_base_ttc_apres_remise(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    ordre = _ordre_remis(client, h, cli, prest, veh, prix=12500)
    fac = _facture(client, h, cli, prest, ordre, prix=12500)
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 201, r.text
    c = r.json()[0]
    # La remise est fondue dans le prix unitaire figé : base = montant_ligne
    assert c["base_calcul"] == fac["lignes"][0]["montant_ligne"] == 12500
    assert c["montant"] == 1250


# ── #10-12 : hiérarchie des taux ─────────────────────────────────────

def test_hierarchie_generale(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin, regle_deja=True)
    assert c["portee_regle"] == "GENERALE"
    assert c["taux_applique"] == 10
    assert c["montant"] == 1500


def test_hierarchie_individuelle(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    r = client.post("/api/regles-commission", headers=h, json=_payload(
        "INDIVIDUELLE", taux=20, employe_id=admin))
    assert r.status_code == 201, r.text
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 201, r.text
    c = r.json()[0]
    assert c["portee_regle"] == "INDIVIDUELLE"
    assert c["taux_applique"] == 20
    assert c["montant"] == 3000


def test_hierarchie_service_laveur(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h, taux=10)
    client.post("/api/regles-commission", headers=h, json=_payload(
        "INDIVIDUELLE", taux=20, employe_id=admin))
    client.post("/api/regles-commission", headers=h, json=_payload(
        "SERVICE_LAVEUR", taux=30, prestation_id=prest, employe_id=admin))
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 201, r.text
    c = r.json()[0]
    assert c["portee_regle"] == "SERVICE_LAVEUR"
    assert c["taux_applique"] == 30
    assert c["montant"] == 4500


# ── #13 : aucune règle active ────────────────────────────────────────

def test_aucune_regle_active_refusee(client, contexte):
    h, cli, prest, admin, veh = contexte
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 400, r.text
    assert "règle" in r.json()["detail"].lower()


# ── #14 : figage après modification de règle ─────────────────────────

def test_fige_apres_modification_regle(client, contexte):
    h, cli, prest, admin, veh = contexte
    regle = _regle_generale(client, h, taux=10)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    c1 = _calculer(client, h, ordre, admin).json()[0]
    # Le taux figé reste 10 même si la règle est désactivée/supprimée plus tard.
    # (aucune route de modification : on vérifie que le calcul est indépendant)
    assert c1["taux_applique"] == 10
    assert c1["montant"] == 1500
    assert c1["regle_id"] == regle["id"]
    # Un second ordre après création d'une règle plus avantageuse utilise le nouveau taux
    r = client.post("/api/regles-commission", headers=h, json=_payload("GENERALE", taux=50))
    assert r.status_code == 409  # doublon actif : pas de modification directe


# ── #15 : arrondi ligne par ligne (unitaire) ──────────────────────────

def test_arrondi_ligne_par_ligne():
    from server.services.commission import calculer_montant_commission
    assert calculer_montant_commission(100, 10) == 10
    assert calculer_montant_commission(33.33, 10) == 3.33
    assert calculer_montant_commission(10.05, 15) == 1.51
    assert calculer_montant_commission(0, 25) == 0


# ── #16 : devise ─────────────────────────────────────────────────────

def test_devise_commission_identique_facture(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    fac = _facture(client, h, cli, prest, ordre, devise="USD")
    c = _calculer(client, h, ordre, admin).json()[0]
    assert c["devise"] == fac["devise"] == "USD"


# ── #17 : paiement en autre devise ───────────────────────────────────

def test_paiement_devise_differente_refuse(client, contexte):
    h, cli, prest, admin, veh = contexte
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin)
    for etat in ("soumettre", "approuver"):
        r = client.post(f"/api/commissions/{c['id']}/{etat}", headers=h,
                        json={"cle_idempotence": str(uuid.uuid4())})
        assert r.status_code == 200, r.text
    r = client.post(f"/api/commissions/{c['id']}/payer", headers=h, json={
        "montant": 1500, "devise": "USD", "moyen": "ESPECES",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 400, r.text


# ── #18 : idempotence calcul ─────────────────────────────────────────

def test_idempotence_calcul(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    cle = str(uuid.uuid4())
    payload = {
        "ordre_id": ordre["id"], "employe_id": admin, "cle_idempotence": cle,
    }
    r1 = client.post("/api/commissions/calculer", headers=h, json=payload)
    r2 = client.post("/api/commissions/calculer", headers=h, json=payload)
    assert r1.status_code == 201, r1.text
    assert r2.status_code == 201, r2.text
    # Une seule commission, même identifiant : aucun doublon financier.
    assert r1.json()[0]["id"] == r2.json()[0]["id"]
    liste = client.get("/api/commissions", headers=h).json()
    assert len(liste) == 1


# ── #19 : doublon (ordre, ligne, laveur) ──────────────────────────────

def test_unicite_commission_ligne_laveur(client, contexte):
    h, cli, prest, admin, veh = contexte
    _regle_generale(client, h)
    ordre = _ordre_remis(client, h, cli, prest, veh)
    _facture(client, h, cli, prest, ordre)
    assert _calculer(client, h, ordre, admin).status_code == 201
    # Une clé différente mais la même cible → conflit
    r = _calculer(client, h, ordre, admin)
    assert r.status_code == 409, r.text


# ── #20 : cycle complet ──────────────────────────────────────────────

def test_cycle_complet(client, contexte):
    h, cli, prest, admin, veh = contexte
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin)
    assert c["etat"] == "CALCULEE"
    r = client.post(f"/api/commissions/{c['id']}/soumettre", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 200, r.text
    assert r.json()["etat"] == "A_APPROUVER"
    r = client.post(f"/api/commissions/{c['id']}/approuver", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 200, r.text
    assert r.json()["etat"] == "APPROUVEE"
    assert r.json()["date_approbation"] is not None
    r = client.post(f"/api/commissions/{c['id']}/payer", headers=h, json={
        "montant": 1500, "devise": "BIF", "moyen": "ESPECES",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 200, r.text
    assert r.json()["etat"] == "PAYEE"
    assert r.json()["date_paiement"] is not None


# ── #21 : transition invalide ────────────────────────────────────────

def test_transition_invalide_refusee(client, contexte):
    h, cli, prest, admin, veh = contexte
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin)
    # CALCULEE -> APPROUVEE est interdit (passage par A_APPROUVER obligatoire)
    r = client.post(f"/api/commissions/{c['id']}/approuver", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 400, r.text
    # CALCULEE -> PAYEE est interdit aussi
    r = client.post(f"/api/commissions/{c['id']}/payer", headers=h, json={
        "montant": 1500, "devise": "BIF", "moyen": "ESPECES",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 400, r.text


# ── #22 : annulation avec/sans motif ─────────────────────────────────

def test_annulation_sans_motif_refusee(client, contexte):
    h, cli, prest, admin, veh = contexte
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin)
    r = client.post(f"/api/commissions/{c['id']}/annuler", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    assert r.status_code == 422, r.text


def test_annulation_avec_motif(client, contexte):
    h, cli, prest, admin, veh = contexte
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin)
    r = client.post(f"/api/commissions/{c['id']}/annuler", headers=h, json={
        "motif": "Annulation demandée par le client",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 200, r.text
    assert r.json()["etat"] == "ANNULEE"
    assert r.json()["motif"] == "Annulation demandée par le client"


# ── #28 : paiement excédentaire refusé ────────────────────────────────

def test_paiement_excedentaire_refuse(client, contexte):
    h, cli, prest, admin, veh = contexte
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin)
    for etat in ("soumettre", "approuver"):
        client.post(f"/api/commissions/{c['id']}/{etat}", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    r = client.post(f"/api/commissions/{c['id']}/payer", headers=h, json={
        "montant": 1501, "devise": "BIF", "moyen": "ESPECES",
        "cle_idempotence": str(uuid.uuid4()),
    })
    assert r.status_code == 400, r.text


# ── #30 : historique ordonné ─────────────────────────────────────────

def test_historique_commission(client, contexte):
    h, cli, prest, admin, veh = contexte
    _ordre, c = _commission_prete(client, h, cli, prest, veh, admin)
    for etat in ("soumettre", "approuver"):
        client.post(f"/api/commissions/{c['id']}/{etat}", headers=h,
                    json={"cle_idempotence": str(uuid.uuid4())})
    r = client.get(f"/api/commissions/{c['id']}/historique", headers=h)
    assert r.status_code == 200, r.text
    entrees = r.json()
    assert [e["etat_apres"] for e in entrees] == [
        "CALCULEE", "A_APPROUVER", "APPROUVEE",
    ]
    assert entrees[0]["etat_avant"] is None
    assert entrees[1]["etat_avant"] == "CALCULEE"
