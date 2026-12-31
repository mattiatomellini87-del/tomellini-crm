"""Articoli di un preventivo raccontati al cliente: layout "Privato - da convincere" (specifica 04, §4.12, 31/12/2026).

Funzioni pure: dal gruppo del listino e dalla copia della configurazione ricavano nome, materiale, vetro e maniglia in
parole semplici e scelgono le frasi pronte. Una frase esce solo se quella scelta c'è davvero; un articolo non
riconosciuto resta con il suo nome, senza riquadro.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal

ALTRO = "altro"


@dataclass(frozen=True)
class Tipo:
    uno: str
    tanti: str
    famiglia: str
    prodotto_da_noi: bool = False  # altrimenti si acquista e si prepara
    ricambi: bool = True  # 10 anni (Mattia, 31/12/2026): non per ringhiere e inferriate
    detraibile: bool = False
    enea: bool = False
    si_apre: bool = True


def _serramento(uno: str, tanti: str, si_apre: bool = True) -> Tipo:
    return Tipo(uno, tanti, "serramento", True, detraibile=True, enea=True, si_apre=si_apre)


def _ferro(uno: str, tanti: str, si_apre: bool = False, detraibile: bool = False) -> Tipo:
    return Tipo(uno, tanti, "ferro", True, ricambi=False, detraibile=detraibile, si_apre=si_apre)


TIPI = {
    "finestra": _serramento("la finestra", "le finestre"),
    "portafinestra": _serramento("la portafinestra", "le portefinestre"),
    "porta": _serramento("la porta", "le porte"),
    "scorrevole": _serramento("il serramento scorrevole", "i serramenti scorrevoli"),
    "fisso": _serramento("la vetrata fissa", "le vetrate fisse", False),
    "facciata": _serramento("la facciata in vetro", "le facciate in vetro", False),
    "serramento": _serramento("il serramento", "i serramenti"),
    "scuro": Tipo("lo scuro", "gli scuri", "persiana", True, detraibile=True, enea=True),
    "persiana": Tipo("la persiana", "le persiane", "persiana", True, detraibile=True, enea=True),
    "inferriata_fissa": _ferro("l’inferriata fissa", "le inferriate fisse", detraibile=True),
    "inferriata_apribile": _ferro("l’inferriata apribile", "le inferriate apribili", True, True),
    "ringhiera": _ferro("la ringhiera", "le ringhiere"),
    "recinzione": _ferro("la recinzione", "le recinzioni"),
    "cancello": _ferro("il cancello", "i cancelli", True),
    "scala": _ferro("la scala", "le scale"),
    "corrimano": _ferro("il corrimano", "i corrimano"),
    "tapparella": Tipo("la tapparella", "le tapparelle", "tapparella"),
    "zanzariera": Tipo("la zanzariera", "le zanzariere", "zanzariera"),
    "tenda": Tipo("la tenda", "le tende", "tenda"),
    "frangisole": Tipo("il frangisole", "i frangisole", "tenda"),
    "blindato": Tipo("il portoncino blindato", "i portoncini blindati", "blindato"),
    "porta_interna": Tipo("la porta interna", "le porte interne", "porta_interna"),
    "tagliafuoco": Tipo("la chiusura tagliafuoco", "le chiusure tagliafuoco", "tagliafuoco"),
    "multiuso": Tipo("la porta multiuso", "le porte multiuso", "tagliafuoco"),
    "portone": Tipo("il portone", "i portoni", "portone"),
    "serranda": Tipo("la serranda", "le serrande", "portone"),
}
FAMIGLIE = {  # famiglia con più tipi: come si nomina tutta insieme
    "serramento": ("il serramento", "i serramenti"),
}
MATERIALE_GRUPPO = {
    "TOM_SERRAMENTI": "alluminio", "SERRAMENTI_ALLUMINIO": "alluminio", "TOM_SERRAMENTI_PVC": "PVC",
    "TOM_SERRAMENT_LEGNO": "legno", "TOM_SERRAMENT_ACCIA": "acciaio",
}
# Nell'ordine: la prima regola che corrisponde al nome dell'articolo. Accessori e ricambi del gruppo restano "altro".
_NOMI_SERRAMENTI = [
    (r"porta ?finestra", "portafinestra"), (r"facciata", "facciata"), (r"scorr", "scorrevole"),
    (r"\bfiss[oa]\b", "fisso"), (r"finestra", "finestra"), (r"porta", "porta"), (r"", "serramento"),
]
NOMI = {
    **dict.fromkeys(MATERIALE_GRUPPO, _NOMI_SERRAMENTI),
    "TOM_SERR_REI": [(r"", "tagliafuoco")],
    "TOM_PORTE_REI": [(r"^port.*\brei\b", "tagliafuoco"), (r"^porta multiuso", "multiuso")],
    "TOM_PERSIANE_NEW": [(r"^persiana.*lamelle", "persiana"), (r"^persiana", "scuro")],
    "TOM_INFERRIATE_NEW": [(r"^inferriata apribile", "inferriata_apribile"), (r"^inferriata", "inferriata_fissa")],
    "TOM_PARAPE_E_RECINZ": [(r"^parapetto", "ringhiera"), (r"^recinzione", "recinzione"), (r"^cancello", "cancello")],
    "TOM_SCALE": [(r"^scala", "scala")],
    "TOM_CORRIMAN": [(r"^corrimano", "corrimano")],
    "TOM_TAPPARELLE": [(r"^tapparella", "tapparella")],
    "TOM_ZANZARIERE_NEW": [(r"^zanzariera", "zanzariera")],
    "TOM_TENDE_NEW": [(r"^frangisole", "frangisole"), (r"^(tenda|oscurante)", "tenda")],
    "TOM_PORTE_BLIND_NEW": [(r"^portoncino", "blindato")],
    "TOM_PORTE_INT_NEW": [(r"^porta", "porta_interna")],
    "TOM_PORTONI_NEW": [(r"^(portone|basculante|porta rapida)", "portone")],
    "TOM_SARACINESCE_NEW": [(r"^serranda", "serranda")],
}
PROFILI = ("TOM_PROFILI_NEW", "TOM_PROFILI_PVC_NEW", "TOM_PROFI_LEGNO_NEW", "TOM_PROFILI_ACCIAIO", "TOM_PROFILO_PERSIAN")
VETRI, MANIGLIE = "TOM_VETRI", "TOM_MANIGLIE_NEW"
SMALTIMENTO, SMONTAGGIO = "TOM_SMALTIMENTO", "SMONT_SERRAMENT"


@dataclass
class Articolo:
    tipo: str
    nome: str
    gruppo: str | None = None
    locale: str | None = None
    pezzi: int = 1
    importo: Decimal = Decimal("0")
    larghezza_mm: int = 0
    altezza_mm: int = 0
    aperture: list[str] = field(default_factory=list)
    profilo: str | None = None
    vetro: str | None = None  # com'è scritto nel listino
    maniglia: str | None = None
    varianti: list[str] = field(default_factory=list)
    con_posa: bool = True

    @property
    def dati(self) -> Tipo | None:
        return TIPI.get(self.tipo)

    @property
    def materiale(self) -> str | None:
        profilo = (self.profilo or "").lower()
        if re.search(r"legno alluminio|80iwood", profilo):
            return "legno e alluminio"
        if "balistico" in profilo:
            return "acciaio"
        if self.gruppo in MATERIALE_GRUPPO:
            return MATERIALE_GRUPPO[self.gruppo]
        trovato = re.search(r"\b(aluk|alluminio|legno|pvc)\b", profilo)
        return {"aluk": "alluminio", "pvc": "PVC"}.get(trovato[1], trovato[1]) if trovato else None

    @property
    def taglio_termico(self) -> bool:
        return bool(self.profilo) and not re.search(
            r"no taglio termico|balistico|pallazzo|freddo|\bsa ?\d", self.profilo, re.IGNORECASE
        )


def pulisci(nome: str | None) -> str:
    """Nome del listino senza le note per l'ufficio ("SOLO PORTE E FINESTRE", "NON USARE", "TEST")."""
    testo = re.sub(r"\s*\bNON USARE\b\s*", " ", nome or "").strip()
    testo = re.sub(r"^SOLO [A-Z ]+ - ", "", testo)
    testo = re.sub(r"\s*-?\s*(NO TAGLIO TERMICO )?SOLO\b(?! FORNITURA)[^a-z]*$", "", testo)
    return re.sub(r"\s+TEST\b", "", testo).strip()


SIGLE = {"REI", "RAL", "PVC", "LED", "EI", "XPS", "NM", "RC", "DK"}


def in_minuscolo(testo: str) -> str:
    """Le parole tutte maiuscole del listino in minuscolo, tranne le sigle; la prima lettera resta maiuscola."""
    testo = re.sub(r"\b[A-ZÀ-Ü]{2,}\b", lambda m: m[0] if m[0] in SIGLE or not m[0].strip("IVX") else m[0].lower(), testo)
    return testo[:1].upper() + testo[1:]


def riconosci(gruppo: str | None, nome: str | None) -> str:
    testo = pulisci(nome).lower()
    return next((tipo for regola, tipo in NOMI.get(gruppo or "", []) if re.search(regola, testo)), ALTRO)


# --- Vetro, maniglia, misure ---

_NUMERI = {"singolo": "Vetro singolo", "doppio": "Doppio vetro", "triplo": "Triplo vetro"}
_LASTRA = r"\d+(?:\+\d+)?"


def vetro_leggibile(nome: str) -> str:
    """"Doppio vetro 3+3 camera con gas 3+3 B.E. canalina calda" → "Doppio vetro stratificato 3+3 / 3+3, basso
    emissivo con gas, canalina calda". Un nome che non si capisce resta com'è."""
    testo = pulisci(nome)
    resistente = re.search(r"\bEI (\d+)", testo)
    if resistente:
        return f"Vetro resistente al fuoco EI {resistente[1]}"
    inizio = re.match(r"(singolo|doppio|triplo) vetro\b(.*)", testo, re.IGNORECASE)
    if not inizio:
        return testo
    resto = re.sub(r"camera(\s+\d+(?=\s+con))?(\s+con gas)?(\s+argon)?(\s+\d+ ?mm)?|pvb ?[\d.]+|p6b", " / ", inizio[2],
                   flags=re.IGNORECASE)
    lastre = re.findall(rf"(?<![\w.+]){_LASTRA}(?![\w.+])", resto)
    if len(lastre) != {"singolo": 1, "doppio": 2, "triplo": 3}[inizio[1].lower()]:
        return testo
    tutto = testo.lower()
    aggettivi = [
        a for regola, a in (
            (r"acidato|satinato", "satinato"), (r"extrachiaro", "extrachiaro"), (r"fum[eé]", "fumé"),
            (r"stopsol", "riflettente"), (r"bronzo", "bronzo"), (r"\btemprato", "temprato"), (r"curvo", "curvo"),
        ) if re.search(regola, tutto)
    ]
    stratificato = "+" in lastre[0] and "+" in lastre[-1]
    prima = " ".join([_NUMERI[inizio[1].lower()], *(["stratificato"] if stratificato else []), " / ".join(lastre)])
    basso = "b.e." in tutto
    isolamento = " ".join(x for x in ("basso emissivo" if basso else "", "con gas" if " gas" in tutto else "") if x)
    veneziana = "con veneziana interna" + (" motorizzata" if "motorizzata" in tutto else "") if "veneziana" in tutto else ""
    parti = [prima, isolamento, *aggettivi,
             "antirumore" if e_antirumore(testo) else "", "a controllo solare" if "selettivo" in tutto else "",
             "canalina calda" if "canalina calda" in tutto else "", veneziana]
    return ", ".join(p for p in parti if p)


def e_antirumore(vetro: str) -> bool:
    return bool(re.search(r"acustico|antirumore", vetro, re.IGNORECASE))


def maniglia_leggibile(nome: str) -> str:
    testo = pulisci(nome)
    if "campionario" in testo.lower():
        return "da scegliere nel nostro campionario"
    testo = re.sub(r"^maniglia\s+(modello\s+)?", "", testo, flags=re.IGNORECASE)
    testo = in_minuscolo(testo.replace("NO ROSETTA", "senza rosetta"))
    return testo


def misure(larghezza_mm: int, altezza_mm: int) -> str:
    if not larghezza_mm or not altezza_mm:
        return ""
    larghezza, altezza = (f"{Decimal(x) / 10:f}".rstrip("0").rstrip(".") if x % 10 else str(x // 10)
                          for x in (larghezza_mm, altezza_mm))
    return f"{larghezza} × {altezza} cm".replace(".", ",")


def _apertura(a: Articolo) -> str:
    nomi = set(a.aperture)
    for quale, testo in (("anta_ribalta", "anta-ribalta"), ("alzante_scorrevole", "alzante scorrevole"),
                         ("scorrevole", "scorrevole"), ("traslante", "scorrevole"), ("ribalta", "a ribalta")):
        if quale in nomi:
            return "" if testo == "scorrevole" and a.tipo == "scorrevole" else testo
    return ""


def descrizione(a: Articolo) -> str:
    """Una riga per il cliente, senza misure: "Finestra in alluminio a 2 ante, anta-ribalta"."""
    famiglia = a.dati.famiglia if a.dati else ""
    if famiglia not in ("serramento", "persiana"):
        testo = re.sub(r"\s*\bNO VETRO\b|\s*\bSTANDARD\b|\s+a disegno semplice|\s*\+ ?150 ?mm H\b", "", pulisci(a.nome))
        testo = re.sub(r"\bh ?(\d+)0 ?mm\b", r"alto \1 cm", testo, flags=re.IGNORECASE)
        return in_minuscolo(testo)
    testo = senza_articolo(a.dati.uno).capitalize()
    if a.materiale and a.tipo != "facciata":
        testo += f" in {a.materiale}"
    scritte = re.search(r"\b(\d)\s*ant[ae]\b", a.nome, re.IGNORECASE)
    ante = len(a.aperture) if famiglia == "serramento" and a.aperture else int(scritte[1]) if scritte else 0
    if ante and a.dati.si_apre:
        testo += f" a {ante} {'anta' if ante == 1 else 'ante'}"
    apertura = _apertura(a) if famiglia == "serramento" else ""
    return f"{testo}, {apertura}" if apertura else testo


# --- Elenchi e luoghi ---

_LUOGHI = {
    "del": "soggiorno bagno salone salotto terrazzo balcone corridoio garage giardino disimpegno ripostiglio portico "
           "cortile sottotetto cucinotto tinello poggiolo negozio magazzino vano",
    "della": "cucina camera cameretta sala mansarda taverna cantina lavanderia veranda loggia stanza scala zona cabina",
    "dello": "studio studiolo",
    "delle": "camere scale camerette",
    "dell’": "ingresso ufficio entrata androne",
}
_PREPOSIZIONE = {nome: p for p, nomi in _LUOGHI.items() for nome in nomi.split()}
NUMERI = ["zero", "un", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci"]


def senza_articolo(nome: str) -> str:
    return re.sub(r"^(l’|(il|lo|la|i|gli|le) )", "", nome)


def elenco(parti: list[str]) -> str:
    return " e ".join([", ".join(parti[:-1]), parti[-1]] if len(parti) > 1 else parti)


def _del(locale: str) -> str | None:
    """"Camera matrimoniale" → "della camera matrimoniale"; None se il luogo non si conosce."""
    prima, _, resto = locale.strip().partition(" ")
    preposizione = _PREPOSIZIONE.get(prima.lower())
    if not preposizione:
        return None
    return f"{preposizione}{'' if preposizione.endswith('’') else ' '}{prima.lower()}{' ' + resto if resto else ''}"


def _luoghi(articoli: list[Articolo]) -> str:
    nomi = list(dict.fromkeys((a.locale or "").strip() for a in articoli))
    luoghi = [_del(n) for n in nomi]
    return elenco(luoghi) if luoghi and len(luoghi) <= 4 and all(luoghi) else ""


def _nome(uno: str, tanti: str, articoli: list[Articolo], con_luoghi: bool) -> str:
    nome = uno if sum(a.pezzi for a in articoli) == 1 else tanti
    luoghi = _luoghi(articoli) if con_luoghi else ""
    return f"{nome} {luoghi}" if luoghi else nome


def per_tipo(articoli: list[Articolo]) -> list[list[Articolo]]:
    """Articoli riconosciuti raggruppati per tipo, dall'importo più alto."""
    gruppi: dict[str, list[Articolo]] = {}
    for a in articoli:
        if a.dati:
            gruppi.setdefault(a.tipo, []).append(a)
    return sorted(gruppi.values(), key=lambda g: -sum(a.importo for a in g))


def nomi(articoli: list[Articolo], con_luoghi: bool = False) -> str:
    """"la ringhiera e gli scuri": una voce per tipo, i serramenti tutti insieme se i luoghi non servono."""
    parti: dict[str, tuple[str, str, list[Articolo]]] = {}
    for gruppo in per_tipo(articoli):
        t = gruppo[0].dati
        insieme = not con_luoghi and t.famiglia in FAMIGLIE and len({a.tipo for a in articoli if a.dati
                                                                     and a.dati.famiglia == t.famiglia}) > 1
        uno, tanti = FAMIGLIE[t.famiglia] if insieme else (t.uno, t.tanti)
        parti.setdefault(uno, (uno, tanti, []))[2].extend(gruppo)
    return elenco([_nome(uno, tanti, a, con_luoghi) for uno, tanti, a in parti.values()])


def saluto(articoli: list[Articolo]) -> str:
    """Cosa si propone, per la prima pagina: "cinque nuovi serramenti in alluminio: la portafinestra del soggiorno…"."""
    riconosciuti = [a for a in articoli if a.dati]
    if not riconosciuti:
        return "quello che trova descritto in queste pagine"
    testo = nomi(riconosciuti, con_luoghi=True)
    materiali = {a.materiale for a in riconosciuti}
    pezzi = sum(a.pezzi for a in riconosciuti)
    if pezzi > 1 and {a.dati.famiglia for a in riconosciuti} == {"serramento"} and len(materiali) == 1:
        quanti = NUMERI[pezzi] if pezzi < len(NUMERI) else str(pezzi)
        testo = f"{quanti} nuovi serramenti in {materiali.pop()}: {testo}"
    if len(riconosciuti) < len(articoli):
        testo += ", con gli altri lavori descritti"
    return testo


# --- Riquadri "Cosa prevede la nostra proposta" ---

MATERIALI = {
    ("alluminio", True): ("Alluminio a taglio termico", "Il profilo ha una parte isolante tra interno ed esterno: fa "
                          "passare meno freddo e lascia più spazio al vetro."),
    ("alluminio", False): ("Serramenti in alluminio", "Profili sottili e robusti, che non chiedono di essere "
                           "riverniciati ogni pochi anni."),
    ("acciaio", True): ("Acciaio a taglio termico", "Profili sottili e molto robusti, con una parte isolante tra "
                        "interno ed esterno."),
    ("acciaio", False): ("Serramenti in acciaio", "Profili sottili e molto robusti: più spazio al vetro e alla luce."),
    "legno": ("Legno lamellare", "Più strati di legno incollati tra loro: il profilo resta stabile e porta in casa un "
              "materiale naturale e caldo."),
    "legno e alluminio": ("Legno dentro, alluminio fuori", "In casa il calore del legno, all’esterno un materiale che "
                          "resiste a sole e pioggia."),
    "PVC": ("PVC selezionato", "Il profilo ha più camere interne, che aiutano a trattenere il calore. Lo scegliamo da "
            "produttori selezionati."),
}
VETRO_ANTIRUMORE = ("Vetro antirumore", "Le lastre sono unite da una pellicola che attenua i rumori della strada, "
                    "oltre a trattenere i pezzi se il vetro si rompe.")
VETRO_TRIPLO = ("Triplo vetro", "Tre lastre e due camere: d’inverno il vetro resta meno freddo e accanto alla finestra "
                "si sta meglio.")
VETRO_STRATIFICATO = ("Vetro stratificato di sicurezza", "Se si rompe, i pezzi restano attaccati alla pellicola "
                      "interna. Più tranquillità per chi vive la casa.")
ANTA_RIBALTA = ("Apertura ad anta e ribalta", "Arieggia le stanze inclinando la finestra, senza spalancarla e senza "
                "liberare il davanzale.")
SCORRE = ("Apertura scorrevole", "Si apre di lato e non ingombra: lo spazio davanti resta libero per i mobili e per il "
          "passaggio.")


def _altezza_parapetto(nome: str) -> str:
    trovata = re.search(r"\bh ?(\d+)0 ?mm\b", nome, re.IGNORECASE)
    return f", alta {trovata[1]} cm" if trovata else ""


def _frase(gruppo: list[Articolo]) -> str:
    """Testo del riquadro di un tipo di articolo (non serramenti); solo cose vere per tutti gli articoli del gruppo."""
    tipo, nomi_listino = gruppo[0].tipo, [a.nome.lower() for a in gruppo]
    uno = sum(a.pezzi for a in gruppo) == 1

    def tutti(regola: str) -> bool:
        return all(re.search(regola, n) for n in nomi_listino)

    materiali = {a.materiale for a in gruppo}
    materiale = f"In {materiali.pop()}. " if len(materiali) == 1 and None not in materiali else ""
    motore = all(re.search(r"motor", " ".join([a.nome, *a.varianti]), re.IGNORECASE) for a in gruppo)
    if tipo == "ringhiera":
        altezze = {_altezza_parapetto(n) for n in nomi_listino}
        altezza = altezze.pop() if len(altezze) == 1 else ""
        su_misura = " La costruiamo sulla misura esatta del suo spazio." if uno else " Le costruiamo sulla misura esatta dei suoi spazi."
        if tutti(r"vetro"):
            return "In vetro stratificato: protegge senza chiudere la vista." + su_misura
        if tutti(r"in ferro"):
            return f"{'In ferro verniciato'}{altezza}.{su_misura}"
        return (f"In acciaio inox{altezza}." if tutti(r"in acciaio inox") else "") + su_misura
    if tipo == "scuro":
        return materiale + ("Fa" if uno else "Fanno") + " buio per dormire e " + ("ripara" if uno else "riparano") + \
            " la finestra da sole e pioggia."
    if tipo == "persiana":
        return materiale + ("Ripara" if uno else "Riparano") + " dal sole e " + ("lascia" if uno else "lasciano") + \
            " passare l’aria anche da " + ("chiusa." if uno else "chiuse.")
    if tipo == "tapparella":
        return ("Con motore: si alza e si abbassa senza fatica, anche sulle aperture grandi." if motore
                else "Ripara dal sole e fa buio quando serve, senza ingombrare fuori.")
    if tipo == "zanzariera":
        frase = "Finestre aperte la sera senza insetti."
        if tutti(r"orizzontale"):
            return frase + " Scorre di lato, comoda per il passaggio."
        return frase + (" Scende dall’alto quando serve." if tutti(r"verticale") else "")
    if tipo == "tenda":
        return "Regola la luce e la vista da fuori" + (", con il motore che la muove al posto suo." if motore else ".")
    if tipo == "frangisole":
        return "Lamelle orientabili: ferma il sole prima che scaldi il vetro e lascia entrare la luce che vuole."
    if tipo == "blindato":
        return "È la porta che protegge la casa e la prima cosa che si vede entrando, nella finitura che sceglie con noi."
    if tipo == "tagliafuoco":
        return "Trattiene fiamme e calore per il tempo previsto dalla sua classe. Tra i nostri posatori c’è un " \
               "installatore certificato secondo la norma UNI 11473-3."
    if tipo == "portone":
        if tutti(r"sezionale"):
            return "Sale in verticale e si ferma sotto il soffitto: davanti al garage lo spazio resta libero."
        return "Si apre con il motore, senza scendere dall’auto." if motore else "Chiude il garage in modo semplice e robusto."
    return {
        "inferriata_fissa": "Una protezione sempre presente: può lasciare la finestra aperta e l’inferriata resta al suo posto.",
        "inferriata_apribile": "Protegge come una fissa, e si apre quando deve pulire i vetri o ha bisogno del passaggio libero.",
        "recinzione": "In acciaio verniciato, costruita sulla misura del suo confine.",
        "cancello": "In metallo, costruito sulla misura del suo passaggio.",
        "scala": "Costruita su misura per lo spazio che ha.",
        "corrimano": "Un appoggio sicuro lungo tutta la scala, costruito su misura.",
        "porta_interna": "Separa gli ambienti e completa lo stile della casa, nella finitura che sceglie con noi.",
        "multiuso": "Robusta e pratica per cantine, garage e locali tecnici.",
        "serranda": "In acciaio zincato, con motore: si alza e si abbassa senza sforzo." if motore else "In acciaio zincato.",
    }[tipo]


def _riquadri_serramenti(serramenti: list[Articolo]) -> list[tuple[str, str]]:
    """Materiale, vetro, maniglia, apertura: solo quello che vale per tutti i serramenti (o, per l'apertura, c'è)."""
    riquadri = []
    materiali = {(a.materiale, a.taglio_termico) for a in serramenti}
    if len(materiali) == 1:
        materiale = materiali.pop()
        frase = MATERIALI.get(materiale) or MATERIALI.get(materiale[0])
        riquadri += [frase] if frase else []
    vetri = [vetro_leggibile(a.vetro).lower() if a.vetro else "" for a in serramenti]
    if all("antirumore" in v and "stratificato" in v for v in vetri):
        riquadri.append(VETRO_ANTIRUMORE)
    elif all(v.startswith("triplo") for v in vetri):
        riquadri.append(VETRO_TRIPLO)
    elif all("stratificato" in v for v in vetri):
        riquadri.append(VETRO_STRATIFICATO)
    apribili = [a for a in serramenti if a.dati.si_apre]
    maniglie = {a.maniglia for a in apribili}
    if len(apribili) > 1 and len(maniglie) == 1 and "novae" in (next(iter(maniglie)) or "").lower():
        riquadri.append((f"Maniglia {maniglia_leggibile(maniglie.pop())}",
                         "La stessa su tutti i serramenti che si aprono: la casa resta coordinata stanza dopo stanza."))
    if any("anta_ribalta" in a.aperture for a in serramenti):
        riquadri.append(ANTA_RIBALTA)
    if any(a.tipo == "scorrevole" or {"scorrevole", "alzante_scorrevole"} & set(a.aperture) for a in serramenti):
        riquadri.append(SCORRE)
    return riquadri


def riquadri(articoli: list[Articolo], quanti: int = 4) -> list[tuple[str, str]]:
    """Un riquadro per tipo di articolo dall'importo più alto; se avanza posto, le altre scelte dei serramenti."""
    famiglie: dict[str, list[Articolo]] = {}
    for gruppo in per_tipo(articoli):
        t = gruppo[0].dati
        famiglie.setdefault("serramento" if t.famiglia == "serramento" else gruppo[0].tipo, []).extend(gruppo)
    ordinate = sorted(famiglie.items(), key=lambda x: -sum(a.importo for a in x[1]))
    primi, altri = [], []
    for famiglia, gruppo in ordinate:
        if famiglia == "serramento":
            trovati = _riquadri_serramenti(gruppo)
            primi += trovati[:1]
            altri += trovati[1:]
            continue
        titolo = _nome(gruppo[0].dati.uno, gruppo[0].dati.tanti, gruppo, True)
        if len(titolo) > 48:
            titolo = _nome(gruppo[0].dati.uno, gruppo[0].dati.tanti, gruppo, False)
        primi.append((titolo[0].upper() + titolo[1:], _frase(gruppo)))
    scelti = primi[:quanti]
    return scelti + altri[:quanti - len(scelti)]


def senza_maniglia(a: Articolo) -> bool:
    """Serramento che si apre senza la maniglia scelta: nel listino non è obbligatoria, si avvisa l'ufficio."""
    if not a.dati or a.dati.famiglia != "serramento" or not a.dati.si_apre or a.maniglia:
        return False
    return not a.aperture or any(not x.startswith("fissa") for x in a.aperture)
