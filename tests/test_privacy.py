from reclamia.privacy import mask_pii


def test_masque_les_donnees_personnelles():
    txt, found = mask_pii("Carte 4970 1234 5678 9012, tél 0612345678, mail a.b@x.ma, CIN AB123456")
    assert "4970" not in txt and "0612345678" not in txt and "a.b@x.ma" not in txt and "AB123456" not in txt
    assert found == {"EMAIL": 1, "CARTE": 1, "TELEPHONE": 1, "CIN": 1}


def test_conserve_numeros_de_commande_et_montants():
    txt, found = mask_pii("Commande CMD-1004 de 6999 MAD")
    assert txt == "Commande CMD-1004 de 6999 MAD" and found == {}
