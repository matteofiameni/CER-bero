# CER-bero

Progetto del **team CERbero** per **CER Arena**, l'hackathon EffAI × GDG Brescia: gestire una Comunità Energetica Rinnovabile (CER) per un anno simulato, un turno alla volta, contro altre CER nello stesso mondo.

L'hackathon è andato male. Questo repository è il lavoro fatto dopo: ripartire da zero, costruire un simulatore dell'Arena e cercare con prove misurabili una **strategia deterministica**, guidata da un criterio intelligente ma senza un modello generativo nel ciclo di decisione.

![Arena grafica del simulatore, ottobre](docs/immagini/arena-ottobre.png)

*L'arena grafica in replay (seed 7001, 11 CER): cerchi per CER, classifica e grafico dei membri in tempo reale.*

## Indice

- [Cosa c'è nel repository](#cosa-cè-nel-repository)
- [Le fonti e i loro limiti](#le-fonti-e-i-loro-limiti)
- [Come funziona il simulatore](#come-funziona-il-simulatore)
- [La strategia](#la-strategia)
- [La ricerca, round dopo round](#la-ricerca-round-dopo-round)
- [Cosa contava davvero](#cosa-contava-davvero)
- [Il confronto finale](#il-confronto-finale)
- [I log del team vincitore](#i-log-del-team-vincitore)
- [Arena grafica](#arena-grafica)
- [Comandi di lavoro](#comandi-di-lavoro)
- [Struttura del repository](#struttura-del-repository)
- [Presentazioni](#presentazioni)
- [L'agente dell'hackathon](#lagente-dellhackathon)
- [Limiti noti](#limiti-noti)
- [Credits](#credits)

## Cosa c'è nel repository

| Parte | Cosa è |
|---|---|
| `cerarena/` | Il simulatore: mondo da un seed, motore dell'Arena, agenti CER indipendenti, ricerca delle strategie, registro delle prove |
| `arena/` | L'arena grafica nel browser, in replay o in diretta |
| `registro/` | Ogni prova eseguita (`prove.jsonl`) e le strategie migliori (`migliori/`) |
| `analisi/` | Gli script dell'analisi dei log e della generazione delle presentazioni |
| `docs/` | Documentazione, analisi dei log, presentazioni in PDF e immagini |
| `agente.py`, `arena_client.py` | L'agente consegnato all'hackathon e l'SDK degli organizzatori, conservati com'erano (non si modificano) |

## Le fonti e i loro limiti

Le uniche fonti reali sono due:

- il **regolamento originale**, in [docs/README-originale-effai.md](docs/README-originale-effai.md);
- i **log delle tre manche giocate**, in `registrazioni/` (fuori da Git), analizzati in [docs/analisi-log.md](docs/analisi-log.md) e [docs/dinamiche.md](docs/dinamiche.md).

I punteggi e le classifiche reali non sono recuperabili. Per questo ogni risultato del simulatore è **relativo al modello**, e il modello è stato convalidato rigiocando le manche reali (vedi [docs/simulatore.md](docs/simulatore.md)). In più, il repository contiene i log di sei manche del team vincitore ([docs/dati-team.md](docs/dati-team.md)): servono a verificare la scala dei membri e del sociale, non i punteggi.

## Come funziona il simulatore

Più CER giocano nello stesso mondo (stesso seed: prezzi, sole, eventi, candidati). Ognuna è un agente separato che vede solo la propria osservazione e risponde con una decisione nel formato del protocollo dell'Arena. Il motore applica i flussi di energia, l'incentivo, le adesioni e le uscite, i conti e il conguaglio di fine anno.

```mermaid
flowchart LR
    W[Mondo da un seed] --> E[Motore: un turno alla volta]
    A1[Agente CER 1] --> E
    A2[Agente CER 2] --> E
    AN[Agente CER N] --> E
    E -- osservazione di ogni CER --> A1 & A2 & AN
    E --> I[Indicatori per CER]
    I --> P[Punteggio normalizzato sui due bot di riferimento]
```

### Il protocollo

Il motore parla gli stessi messaggi dell'Arena vera: un agente scritto per il simulatore gira anche sull'Arena.

```mermaid
sequenceDiagram
    participant A as Agente
    participant M as Arena / motore
    A->>M: hello
    M->>A: welcome, match_start
    loop 25 turni per manche
        M->>A: tick (osservazione propria del turno)
        A->>M: decision (le cinque leve)
        M->>A: ack, tick_closed
    end
    M->>A: match_end
```

### Le cinque leve

| Leva | Cosa decide |
|---|---|
| Listino | €/kWh a immissione e prelievo, in 6 fasce da 4 ore, per privati e imprese |
| Permanenza | € al mese per ogni membro che resta, per categoria |
| Offerte | Bonus una tantum a candidati precisi, pagato a rate |
| Campagne | Puntata per acquistare contatti verso un tipo di utente |
| Fondo sociale | Versamento volontario, con un minimo del 5% dell'incentivo maturato |

### Il punteggio

Quello del regolamento: economico 40%, sociale 25%, incentivo 20%, soddisfazione 15%. Ogni indicatore è normalizzato fra un bot passivo e un bot ragionevole **nello stesso mondo**; un insolvente non supera 0.

```mermaid
pie showData title Pesi del punteggio (%)
    "Economico" : 40
    "Sociale" : 25
    "Incentivo" : 20
    "Soddisfazione" : 15
```

### Mondi casuali

Ogni prova cambia tutto tranne la regola: il seed estrae prezzi, sole, eventi e candidati, e con esso

- il numero di CER (da 7 a 21);
- gli avversari: strategie casuali e archetipi;
- la permanenza minima (30 o 60 giorni);
- la variante di comportamento dei membri: base, fedeli, freddi, sensibili al prezzo, volatili;
- il riferimento sociale e il tetto premi alle imprese (estratto fra 30% e 50% per mondo, perché non è identificabile dai log).

Una strategia vale se regge su tutte le varianti: per questo l'obiettivo di ricerca è `robusto` = 0,7·media + 0,3·peggior variante.

## La strategia

Una strategia è un **genoma**: per ogni leva si sceglie un componente con i suoi parametri (listino, permanenza, reclutamento, sociale, riserva di cassa), oppure una famiglia a manopole con circa 50 costanti. `costruisci(genoma)` produce un agente senza elementi casuali: stessa osservazione, stessa decisione.

```mermaid
flowchart TD
    O[Osservazione propria del turno] --> C[Criterio: regole deterministiche]
    C --> L1[Listino per fascia]
    C --> L2[Permanenza]
    C --> L3[Offerte e campagne]
    C --> L4[Fondo sociale]
    C --> L5[Riserva di cassa]
    L1 & L2 & L3 & L4 & L5 --> D[Decisione nel formato del protocollo]
```

Le componenti sono in `cerarena/strategie.py` e `cerarena/manopole.py`; il dettaglio di ogni leva è in [docs/simulatore.md](docs/simulatore.md).

## La ricerca, round dopo round

Un round è una ricerca evolutiva con regole del punteggio e limiti di plausibilità fissati. Un candidato è valutato su 200 mondi; i migliori passano a una finale su 2.000 mondi nuovi e il campione a una validazione su altri 1.000. Tre insiemi di mondi, mai mescolati.

```mermaid
flowchart LR
    P[Popolazione di circa 20 strategie] --> V[Valutazione su 200 mondi casuali]
    V --> K[Classifica per obiettivo robusto]
    K --> N[Nuova generazione: élite, mutazione, incrocio, individui casuali]
    N --> P
    K -. i 5 migliori .-> F[Finale su 2.000 mondi nuovi]
    F --> VA[Validazione su 1.000 mondi nuovi]
```

Ogni prova è una riga del registro, con versione `MAJOR.MINOR.PATCH`: MAJOR = regole del punteggio e catalogo, MINOR = generazione della ricerca, PATCH = individuo. I punteggi di MAJOR diversi non sono confrontabili. La scala completa, riga per riga, è in [docs/registro-prove.md](docs/registro-prove.md).

Obiettivo robusto del campione di ogni round, sulla validazione da 1.000 mondi (fonte: `registro/prove.jsonl`). Il round 3 fu interrotto alla generazione 6 e non ha validazione. Le regole cambiano da un round all'altro, quindi **le altezze non sono confrontabili fra round**: il confronto è fra strategie dentro lo stesso round.

| Round | Cosa cambia | Obiettivo | Vittorie | Fuori intervallo |
|---|---|---|---|---|
| 0 | Archetipi e prime ricerche, punteggio con tetto 2 per indicatore | +0,89 | 43% | — |
| 1 | Riferimento sociale fisso al 25%, nessun tetto, limiti 30% e 250 membri | +0,94 | 52% | 5% |
| 2 | Limite sociale 20%, insolvenza −0,5, partenza dal campione del round 1 | +0,97 | 48% | 9% |
| 3 | Tetto imprese 30–50% per mondo; interrotto | — | — | — |
| 4 | Limite sociale 30%, partenza dalla strategia a manopole | +1,78 | 48% | 10% |
| 5 | Limiti 400 membri e 40% sociale, modello dei membri ritarato | +3,10 | 78% | 2% |

```mermaid
xychart-beta
    title "Obiettivo robusto del campione, validazione su 1.000 mondi"
    x-axis ["R0", "R1", "R2", "R4", "R5"]
    y-axis "obiettivo" 0 --> 3.5
    bar [0.89, 0.94, 0.97, 1.78, 3.10]
```

Cosa si è scoperto lungo la strada:

- **Round 0.** Con il tetto a 2 gli indicatori si compensavano e dominava il sociale: si è tolto il tetto e fissato il riferimento sociale al 25%.
- **Round 3.** Una strategia che pagava circa il 40% dell'incentivo alle imprese risultava insolvente nel 43% dei mondi (restituzione raddoppiata a fine anno): il tetto alle imprese è diventato un'incertezza di mondo.
- **Round 4.** In una CER tutto ruota attorno alla comunità: il limite sociale è salito da 20% a 30%.
- **Round 5.** I limiti sono stati allargati ai valori osservati nei log del team vincitore (CER fino a 355–390 membri, sociale fino al 40%).

## Cosa contava davvero

Ablazione del campione del round 4, su 300 mondi: ogni leva viene spenta o riportata ai valori di partenza e si misura quanto cala l'obiettivo.

```mermaid
xychart-beta
    title "Ablazione del campione del round 4 (obiettivo su 300 mondi)"
    x-axis ["completo", "senza offerte", "senza campagne", "sociale al minimo", "listino di partenza", "permanenza di partenza"]
    y-axis "obiettivo" 0 --> 2
    bar [1.86, 1.09, 1.91, 1.28, 1.27, 1.90]
```

- **Contano:** le offerte (senza, da 1,86 a 1,09), il sociale (al minimo, 1,28) e il listino (ai valori di partenza, 1,27).
- **Non contano:** le campagne (1,91 senza) e la permanenza (1,90 ai valori di partenza).

Nel campione del round 1 pesava soprattutto il listino: senza, l'obiettivo scendeva da 1,29 a 0,52.

## Il confronto finale

Tre strategie sugli stessi 300 mondi nuovi (seed da 60000), con limiti 400 membri e 40% di sociale. Fonte: `registro/prove.jsonl`, confronto del round 5.

| Strategia | Obiettivo | Vittorie | Insolvenze |
|---|---|---|---|
| **Campione del round 5** | +3,07 | 81% | 2% |
| Strategia a manopole | +2,72 | 69% | 3% |
| Campione del round 4 | +2,20 | 48% | 0% |

```mermaid
xychart-beta
    title "Obiettivo robusto sullo stesso insieme di 300 mondi"
    x-axis ["Campione R5", "Manopole", "Campione R4"]
    y-axis "obiettivo" 0 --> 3.5
    bar [3.07, 2.72, 2.20]
```

**Cautela.** I limiti larghi (400 membri, 40% di sociale) favoriscono chi versa e recluta molto, e i bot di riferimento dell'evento non sono noti: se versassero pochissimo al sociale, il vantaggio di queste strategie sarebbe maggiore. Il campione del round 5 è una strategia da provare su un'Arena vera, non un risultato dell'Arena.

## I log del team vincitore

Sei manche (due reali, quattro sandbox): la CER del team contro la rivale più grande, a fine manche. Fonte: [docs/dati-team.md](docs/dati-team.md).

| Manche | Membri del team | Membri della rivale più grande | Quota sociale |
|---|---|---|---|
| 89cb5b (reale) | 203 | 355 | 37% |
| db1ed7 (reale) | 77 | 390 | 6% |
| 43ffd2 (sandbox) | 246 | 245 | 40% |
| 3e4c92 (sandbox) | 351 | 350 | 25% |
| 7a0c56 (sandbox) | 217 | 215 | 29% |
| db612c (sandbox) | 271 | 270 | 25% |

Le CER migliori arrivano a 355–390 membri: i limiti dei primi round (250) tagliavano comportamenti osservati, ed è per questo che nel round 5 sono saliti a 400.

## Arena grafica

Il replay nel browser mostra una CER per cerchio (raggio = membri, bordo = strategia, riempimento = salute della cassa), il ciclo giorno/notte con prezzo e irraggiamento, la classifica in tempo reale e i grafici delle cinque metriche.

| 1 maggio | 28 ottobre |
|---|---|
| ![Arena al 1 maggio](docs/immagini/arena-maggio.png) | ![Arena al 28 ottobre](docs/immagini/arena-ottobre.png) |

**Sicurezza visiva.** Niente lampeggi: fino a 1 giorno/s si anima il ciclo giorno/notte, da 1 a 5 giorni/s il cielo segue la stagione e non l'ora, oltre i 5 onde e flussi sono spenti. Il cielo passa da un filtro passa-basso (costante di circa 0,8 s) e si rispetta `prefers-reduced-motion`. Il live gira solo su `127.0.0.1`, con un processo per ogni CER.

## Comandi di lavoro

Tutti dalla radice, con Python 3.10 o successivo e solo libreria standard.

### Prove e convalida

```bash
python3 -m unittest discover -s tests                    # prove del motore e delle strategie
python3 -m unittest tests.test_strategie                 # solo le strategie
python3 -m cerarena.convalida [variante]                 # rigioca le tre manche reali e confronta con i log
python3 -m cerarena.calibra [n]                          # tara i parametri dei membri per replay
python3 -m analisi.calibra_mondo                         # ricalibra mondo e profili dai log
```

### Ricerca e confronti

```bash
python3 -m cerarena.batch [mondi]                        # valuta le strategie di base su N mondi casuali
python3 -m cerarena.ottimizza                            # un round di ricerca (processi paralleli)
python3 -m cerarena.confronta 300 60000 a=archetipo b=file.json   # confronto su mondi nuovi (N, primo seed, strategie)
python3 -m cerarena.ablazione_manopole FILE MONDI MAJOR  # ablazione per leva di un campione
python3 -m cerarena.documenta                            # rigenera docs/registro-prove.md dal registro
```

### Arena grafica

```bash
python3 -m cerarena.replay [seed] [file_genoma]          # scrive arena/replay.js
python3 -m http.server 8765 --directory arena            # poi http://127.0.0.1:8765/index.html?auto
python3 -m cerarena.live [porta] [file_genoma]           # live: http://127.0.0.1:PORTA/index.html?live=SEED
```

### Documenti e presentazioni

```bash
python3 -m analisi.genera_slides CARTELLA                # deck dell'analisi dei log (file Slides)
python3 -m analisi.genera_slides_tecnica CARTELLA        # deck dell'implementazione e della strategia
python3 -m analisi.esporta_pdf CARTELLA FILE.pdf         # esporta un deck in PDF (serve Google Chrome)
```

## Struttura del repository

```
.
├── agente.py                  agente dell'hackathon (non si modifica)
├── arena_client.py            SDK degli organizzatori
├── arena/                     arena grafica nel browser
│   ├── index.html
│   └── replay.js              generato da cerarena.replay
├── cerarena/                  il simulatore
│   ├── mondo.py               mondo da un seed (prezzi, sole, eventi, candidati)
│   ├── parametri.py           parametri e varianti dei membri
│   ├── motore.py              l'Arena, un turno alla volta
│   ├── agenti.py              interfaccia Agente e bot di riferimento
│   ├── esegui.py              gioco e punteggio normalizzato
│   ├── strategie.py           componenti per leva, genomi, archetipi
│   ├── manopole.py            famiglia a manopole
│   ├── batch.py, ottimizza.py, confronta.py, ablazione*.py
│   ├── registro.py, documenta.py
│   ├── convalida.py, calibra.py, dati/
│   └── replay.py, live.py
├── analisi/                   analisi dei log e generatori delle presentazioni
├── registro/
│   ├── prove.jsonl            ogni prova, append-only
│   └── migliori/              campioni e migliori di ogni generazione
├── docs/
│   ├── README-originale-effai.md   regolamento originale
│   ├── analisi-log.md, dinamiche.md, dati-team.md, flusso-dati.md
│   ├── simulatore.md, registro-prove.md
│   ├── presentazioni/         PDF delle due presentazioni
│   └── immagini/              screenshot dell'arena
├── tests/                     prove del motore e delle strategie
├── assets/                    loghi e marchio del team
└── registrazioni/             tracce delle partite reali (fuori da Git)
```

## Presentazioni

Due presentazioni, esportate in PDF e conservate nel repository (le texture di sfondo non sono incluse):

- [Analisi dei log](docs/presentazioni/analisi-dei-log.pdf): la sfida, le tre manche reali, mercato, sole, membri, tariffe e messaggi del protocollo.
- [Implementazione e strategia](docs/presentazioni/implementazione-e-strategia.pdf): architettura del simulatore, convalida, strategia, ricerca evolutiva round per round, ablazioni, confronti, log del team vincitore, arena grafica, qualità e limiti.

Esiste anche una versione dell'analisi in PowerPoint: [docs/Analisi.pptx](docs/Analisi.pptx).

## L'agente dell'hackathon

Gli importi li calcola il codice, con regole fisse. Gemini è opzionale: etichetta le note dei candidati (cambiano solo l'ordine degli inviti) e, con lo stratega, ritocca ogni 3 turni alcune quote di spesa entro limiti rigidi, leggendo solo numeri. Il testo libero dell'Arena contiene istruzioni trappola e non viene mai letto.

Avvio (Python 3.10 o successivo, [uv](https://docs.astral.sh/uv/)):

```bash
export ARENA_URL=https://indirizzo-dell-arena
export ARENA_TOKEN=cer_...          # dal portale del team: non va mai in Git
uv run --env-file .env --no-project --with-requirements requirements.txt --with google-adk python agente.py
```

| Variabile o opzione | A cosa serve |
|---|---|
| `ARENA_URL` / `--url` | Indirizzo base dell'Arena, senza percorsi |
| `ARENA_TOKEN` / `--token` | Token dell'agente; meglio la variabile, che non resta nella cronologia della shell |
| `ARENA_TRANSPORT=rest` | Ripiego se il WebSocket è bloccato |
| `ARENA_VERIFY_TLS=0` | Solo con certificato interno |
| `ARENA_MODEL`, `ARENA_STRATEGY_MODEL` | Modelli dei profili e dello stratega |
| `ARENA_STRATEGA=0` | Spegne lo stratega |

L'agente resta collegato fra una manche e l'altra (Ctrl+C per fermarlo); va avviata **una sola copia**. Ogni esecuzione scrive in `registrazioni/` (fuori da Git) un `.txt` leggibile e un `.jsonl` per le analisi; il token è oscurato. Le chiavi Google stanno in `.env`, mai in Git.

## Limiti noti

- I bot di riferimento dell'evento non sono noti: i punteggi sono relativi a quelli ricostruiti da noi.
- I punteggi finali reali non sono disponibili: il simulatore ordina le strategie, non predice la classifica.
- Il tetto premi alle imprese non è identificabile dai log: nei mondi si estrae fra 30% e 50%.
- Il simulatore è tarato su regimi tipici (membri 54–126, sociale 0,5–3,4k € nei log delle tre manche); oltre, e in particolare con i limiti larghi del round 5, i risultati si prendono con cautela.
- Nel registro ci sono anomalie note: prove `5.0.0–5.0.9` duplicate, confronti del round 5 registrati come `3.99.x` e ablazioni `4.9.k` in collisione con la generazione 9 (le future ablazioni usano MINOR 98).

## Credits

Realizzato dal **team CERbero**.

Sfida, regolamento, SDK ed esempi sono di **EffAI × GDG Brescia**, dal [repository ufficiale](https://gitlab.com/effai-developers/hackathlon-effai-googlegdg-esterno); restano dei rispettivi autori.
