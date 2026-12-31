from app.modules.agenti_ia import controlli


def test_partita_iva():
    assert controlli.partita_iva_valida("01234567897")
    assert controlli.partita_iva_valida("IT 01234567897")
    assert not controlli.partita_iva_valida("01234567890")  # cifra di controllo errata
    assert not controlli.partita_iva_valida("00000000000")
    assert not controlli.partita_iva_valida("1234")
    assert not controlli.partita_iva_valida(None)


def test_codice_fiscale():
    assert controlli.codice_fiscale_valido("RSSMRA80A01H501U")
    assert controlli.codice_fiscale_valido("rssmra80a01h501u")
    assert not controlli.codice_fiscale_valido("RSSMRA80A01H501X")
    assert controlli.codice_fiscale_valido("01234567897")  # codice fiscale numerico di una società
    assert not controlli.codice_fiscale_valido("ABC")


def test_sdi_e_pec():
    assert controlli.codice_sdi_valido("ABC1234")
    assert controlli.codice_sdi_valido("UFABCD")  # pubblica amministrazione: 6 caratteri
    assert not controlli.codice_sdi_valido("AB12")
    assert controlli.email_valida("ufficio@pec.esempio.test")
    assert not controlli.email_valida("senza-chiocciola")


def test_nome_confrontabile():
    assert controlli.nome_confrontabile("Infissi Finti S.r.l.") == controlli.nome_confrontabile("INFISSI FINTI SRL")
    assert controlli.nome_confrontabile("Rossi Srl Unipersonale") == "rossi"
