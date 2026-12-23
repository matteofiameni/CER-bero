# Simulatore CER Arena

Pacchetto `cerarena/`: nove CER nello stesso mondo, ciascuna guidata da un agente indipendente che vede solo la propria osservazione. Serve a confrontare strategie deterministiche su migliaia di mondi. Il punteggio vero non è disponibile: ciò che il simulatore dice è relativo al modello (vedi «Limiti»).

## Comandi

```
python3 -m analisi.calibra_mondo        # ricalibra mondo e profili dai log → cerarena/dati/calibrazione.json
python3 -m cerarena.calibra [n]         # tara i parametri dei membri per replay → cerarena/dati/parametri_tarati.json
python3 -m cerarena.convalida [variante]  # rigioca i tre match reali e confronta con il log
python3 -m unittest tests.test_cerarena # prove del motore
python3 -m cerarena.registro            # scala delle prove (Markdown) dal registro registro/prove.jsonl
```

## Struttura

| Modulo | Ruolo |
|---|---|
| `mondo.py` | Mondo da un seed: prezzi, sole, eventi, previsioni; `mondo_da_log` costruisce lo stesso mondo da una manche reale |
| `parametri.py` | Parametri del comportamento dei membri e varianti (`VARIANTI`) per la robustezza |
| `motore.py` | `Arena`: turno per turno; campagne all'asta, scelta dei membri, energia per CER, incentivo, flussi mensili, conguaglio, indicatori |
| `agenti.py` | Interfaccia `Agente` (`decidi(obs) → decisione`) e bot di riferimento (passivo, ragionevole) |
| `esegui.py` | `gioca`, `valuta`: punteggio normalizzato sui due bot di riferimento, sullo stesso mondo |
| `convalida.py`, `calibra.py` | Replay sui log e taratura |
| `registro.py` | Registro append-only delle prove, scala delle versioni |

Osservazioni e decisioni hanno lo stesso formato del protocollo; al posto delle serie orarie dei membri l'osservazione ha la chiave aggiuntiva `cer.sintesi_energia` (immessa, prelevata e condivisa per fascia dell'ultimo turno).

## Cosa è tarato e cosa è ipotesi

- **Tarato sui log:** costi di gestione, quota d'ingresso, acconto 80%, tariffa dell'incentivo in funzione del prezzo, popolazione iniziale (36 famiglie, 9 prosumer, 6 PMI, 4 produttori, 3 PMI prosumer, 2 industrie), profili orari di consumo, prezzo e sole mensili, eventi, fiducia e reputazione.
- **Tarato per replay (parametri dei membri):** pesi di beneficio, fiducia, reputazione e bonus, soglie e rumore di scelta, frequenza di confronto, pool dei candidati. Obiettivo: traiettoria dei membri e incentivo maturato dei tre match.
- **Ipotesi non verificabili:** flessibilità dei consumi, tetto sulle imprese, penale sul sociale mancante, riferimenti dei bot («passivo» e «ragionevole» sono nostre definizioni), valore residuo. Ogni ipotesi ha una variante in `parametri.VARIANTI`.

## Esito della convalida (motore 0.1.0, variante `base`)

Fonte: `python3 -m cerarena.convalida base`, parametri in `cerarena/dati/parametri_tarati.json` (taratura: `python3 -m cerarena.calibra`).

| Match | Membri finali della nostra CER sim / reale | Incentivo maturato sim / reale |
|---|---|---|
| Match 1 | 64 / 54 | 1,55 |
| Match 2 | 43 / 52 | 1,18 |
| Match 3 | 113 / 126 | 1,27 |

- La nostra CER è riprodotta con traiettoria dei membri e incentivo nell'ordine di grandezza giusto, con una sovrastima dell'incentivo del 20–55%.
- Le altre CER restano sottostimate nelle crescite maggiori (nel log arrivano a 205–390 membri) perché il replay non conosce le loro campagne e offerte.
- Le varianti (`prezzo_sensibili`, `fedeli`, `volatili`, `freddi`) si scostano di più per costruzione: sono ipotesi alternative, non tarature.
- Il tasso di uscita per tipo è molto diverso (famiglie 1,7% a turno, industria 25%, produttori 28%): è nel modello come `volatilita_tipo`.

## Limiti

- Le altre CER, nel replay, hanno solo listino e permanenza: mancano le loro campagne e offerte, quindi la crescita delle CER in testa è sottostimata.
- Il punteggio normalizza sui bot di riferimento del server, che non conosciamo: una strategia che sfrutta la normalizzazione (per esempio versare molto al sociale) può valere meno nell'arena vera. Le prove vanno ripetute con riferimenti diversi.
- La convalida confronta ordini di grandezza e traiettorie, non punteggi.

## Strategie, mondi casuali e ricerca (F2 e F3)

- **Genoma di strategia** (`strategie.py`): una scelta di componente per leva, con parametri. `costruisci(genoma)` dà un agente senza elementi casuali.
  - Listino: bilanciamento per fascia (premia il lato scarso, immissione o prelievo), piatto, ancorato al mercato. Modificatori: budget sull'incentivo, tagli limitati, stagionale.
  - Permanenza: costante, anticipata prima della scadenza della permanenza minima, proporzionale al margine.
  - Reclutamento: campagne e offerte guidate dal **valore marginale** di un membro (energia condivisa in più × tariffa − premi − permanenza − gestione), con origine liberi, rivali o tutti.
  - Sociale: minimo legale, proporzionale, finale, massimo sostenibile. Riserva di cassa per tutte le spese.
- **Scenari** (`batch.py`): ogni mondo ha seed, variante dei membri, da 7 a 21 CER (la metà delle volte 9, come in arena), popolazione mista di avversari (archetipi e genomi casuali), definizione dei bot di riferimento (sociale basso, medio, alto), permanenza minima di 30 o 60 giorni, mercato che scala o no col numero di CER.
- **Punteggio:** `media` segue il README. `media_cap` limita ogni indicatore a 2 ed è il valore da ottimizzare finché non conosciamo i bot di riferimento veri: l'indicatore sociale, senza tetto, domina tutto. Il denominatore di normalizzazione ha un minimo relativo del 10%.
- **Ricerca** (`ottimizza.py`): evoluzione (mutazione, incrocio, individui nuovi) su mondi di allenamento; i migliori si riprovano su mondi mai usati. Ogni valutazione è un record in `registro/prove.jsonl` con versione `MAJOR.MINOR.PATCH` (MAJOR = catalogo di componenti, MINOR = generazione, PATCH = individuo), hash del genoma e punteggi per variante e per numero di CER.

```
python3 -m cerarena.batch [mondi]                              # confronto degli archetipi
python3 -m cerarena.ottimizza [gen] [individui] [train] [val]  # ricerca evolutiva
python3 -m unittest discover -s tests                          # prove
```

## Arena grafica e documentazione (F5 e F6)

- `arena/index.html`: replay animato di una partita (CER su un cerchio, ciclo giorno e notte, meteo, imprevisti, campagne, classifica e grafici). Il ciclo orario si anima solo fino a 1 giorno/s e il colore del cielo cambia sempre con un filtro: nessun lampeggio.
- `python3 -m cerarena.replay [seed] [file_genoma]` scrive `arena/replay.js`; si apre `arena/index.html` anche da disco.
- `python3 -m cerarena.live [porta] [file_genoma]` avvia l'arena live: ogni CER è un processo separato che decide da sola, la pagina riceve i turni in diretta. Si apre `http://127.0.0.1:<porta>/index.html?live=<seed>` (`&ritmo=<secondi tra i turni>`).
- `python3 -m cerarena.ablazione [file_genoma] [mondi] [major]`: toglie una leva alla volta e misura la perdita.
- `python3 -m cerarena.documenta` rigenera `docs/registro-prove.md` (scala di tutte le prove) dal registro.

## Confronto con la strategia a manopole

`cerarena/manopole.py` ricostruisce la parte deterministica della strategia a manopole; `python3 -m cerarena.confronta` la mette a confronto con le altre sugli stessi mondi, e le righe sono nel registro con versione `3.0.k`.
- **Parametro non identificabile: tetto premi alle imprese.** Il README dice solo «tetto verificato a fine anno, sforamento restituito raddoppiato». Il simulatore usa il 30% dell'incentivo (`tetto_imprese_quota`, ipotesi nostra); la strategia a manopole assume `0,50·min(1; 0,55/rho)`, cioè circa 43–50%. I log non mostrano il conguaglio finale, quindi il valore non si può ricavare. Una strategia che paga molto alle imprese (la strategia a manopole) risulta insolvente con 30% e sana con 45–50%: il tetto va trattato come incertezza di mondo, non come costante.

## Prossimi passi

- Chiudere il round 2 della ricerca e confrontarlo col round 1 (`docs/registro-prove.md`).
- Riscrivere il README con la sezione sul simulatore.
