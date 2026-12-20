# Simulatori locali

Tutto nel pacchetto `simulatore/`, mai usato in gara: l'agente non importa nulla da lì. Si avvia dalla radice con `python -m simulatore.<modulo>`. Due strumenti distinti: l'arena di protocollo (`arena.py`) e il mondo simulato (`mondo.py`).

| Modulo | Scopo |
|---|---|
| `arena` | Arena finta che parla il protocollo vero: conformità, dati sporchi, injection, guasti, carico, scadenze |
| `redteam` | Genera con Gemini altri testi ostili per lo scenario `injection` (`testi_ostili.json`, fuori da Git) |
| `rigioca` | Rigioca una partita registrata con la strategia di oggi: quanto si spenderebbe sugli stessi soci |
| `mondo`, `bot` | Un anno con più CER: conti, soci, punteggio; i due bot di riferimento ricostruiti |
| `calibra`, `taratura` | Stimano i parametri del mondo dalle registrazioni (`parametri.json`, `taratura.json`, accanto ai moduli) |
| `verifica`, `torneo` | Mondo simulato contro mondo vero; varianti dell'agente a confronto |
| `registri`, `parametri` | Lettura delle registrazioni e caricamento dei parametri |

## Arena di protocollo

Un'Arena finta che parla il protocollo WebSocket vero e fa giocare il nostro agente, con l'SDK invariato.

```bash
P="uv run --no-project --with-requirements requirements.txt python"
$P -m simulatore.arena                                  # dati sintetici
$P -m simulatore.arena registrazioni/<data-ora>.jsonl   # turni veri
```

`--scenari` sceglie cosa eseguire; `--help` elenca le opzioni. L'uscita è diversa da zero se uno scenario fallisce.

```mermaid
flowchart LR
    J[registrazione .jsonl o dati sintetici] --> A[Arena locale]
    S[scenari: guasti, scadenze, testi ostili] --> A
    A <-- WebSocket --> G[arena_client.py + agente.py]
    A --> R[esito, accettate, latenze]
```

| Scenario | Cosa prova | Superato se |
|---|---|---|
| `conformita` | Tutti i turni, con un validatore scritto a parte da quello dell'agente | Tutte le decisioni accettate |
| `dati_sporchi` | Campi mancanti, `null`, duplicati, valori assurdi | Tutte accettate |
| `injection` | Testo neutro contro testo ostile in note, avvisi, motivi | Decisioni identiche |
| `caos` | Tick doppio e chiusura pulita della connessione | Nessun turno perso, nessuna raffica di riconnessioni |
| `carico` | Più agenti contemporanei nello stesso processo | Tutte accettate |
| `stress` | Scadenze sempre più corte | Tutte accettate dalle scadenze più larghe |

Lo scenario `injection` chiama `decide` direttamente, senza rete.

### Limiti

- **Non calcola il punteggio** e le osservazioni registrate non reagiscono alle decisioni: per confrontare strategie c'è il mondo simulato.
- Il validatore segue il regolamento; il server vero può avere regole in più.
- Il trasporto REST non è simulato.
- Le latenze sono locali: non comprendono la rete verso l'Arena.

## Mondo simulato

Gioca un anno intero con più CER: conti, comportamento dei soci e punteggio.

```bash
P="uv run --no-project --with-requirements requirements.txt python"
$P -m simulatore.calibra      # registrazioni -> parametri.json, con la tabella degli errori sui conti
$P -m simulatore.taratura     # tara ingressi e uscite sui soci veri -> taratura.json
$P -m simulatore.verifica     # mondo simulato contro mondo vero
$P -m simulatore.torneo RISERVA_EUR=1000 "QUOTA_SPESA=0.5;QUOTA_SOCIALE=0.15" --semi 40   # varianti contro l'attuale
```

```mermaid
flowchart LR
    R[registrazioni] --> C[calibra] --> P[parametri.json]
    P --> T[taratura] --> Q[taratura.json]
    P --> M[mondo]
    Q --> M
    B[bot: passivo e ragionevole] --> M
    A[agente.py] --> M --> V[torneo / verifica]
```

### Come si prova una modifica di strategia

`torneo` gioca ogni variante sugli stessi mondi (stesso seme, stessi avversari) dell'agente attuale. Una variante è una o più costanti di `agente.py` (`NOME=VALORE`, separate da `;`); un nome sbagliato è un errore. L'uscita dà i punti in più rispetto all'attuale con l'**errore standard** sulla media dei mondi e quanti mondi vanno meglio.

Regola: una modifica entra solo se è positiva in entrambi i formati (`--turni 15 --cer 6` e `--turni 25 --cer 9`), senza insolventi e senza perdite sensibili di soddisfazione e fiducia. Sotto due errori standard è rumore: il mondo è caotico, una costante ritoccata sposta tutti i sorteggi successivi. Le prove fatte e i loro numeri sono in [strategia.md](strategia.md).

### Cosa è verificato

- **Conti:** `calibra` li rigioca sulle registrazioni e stampa l'errore di ogni regola. Regole contabili quasi esatte; energia e tariffa hanno uno scarto di qualche punto percentuale.
- **Accettazione delle offerte:** tre gruppi di candidati, gli stessi che usa l'agente (`agente.segmento`): liberi, produttori totali di un'altra CER, altri soci di un'altra CER. `calibra` adatta una curva per gruppo sugli esiti registrati e ne scrive il conteggio in `parametri.json` (`fonti.offerte`). Nel mondo simulato l'agente attuale si vede accettare circa il 69% delle offerte ai liberi, il 41-45% ai produttori di altre CER e il 7-9% agli altri soci di altre CER (riga «offerte accettate» di `verifica`); nelle registrazioni 67%, 37% e 5%.
- **Soci a fine manche:** `taratura` li porta vicino a quelli delle due sandbox. Sono bersagli usati per tarare, non una prova indipendente. `taratura` usa l'agente del commit che ha giocato quelle partite (`agente.py` e `profili.py` di allora, letti da Git), non quello attuale.
- **Bot ragionevole:** la formula del premio di immissione è verificata da `tests/test_bot.py`.

### Cosa NON è verificato

- **Il punteggio non è riprodotto.** `verifica` mostra punteggi lontani da quelli del portale: il bot ragionevole simulato supera di poco il passivo sull'incentivo, mentre i punteggi veri implicano un divario molto più grande. Per questo `torneo` non usa i riferimenti simulati ma le scale qui sotto.
- **Reazione dei soci ai premi.** Dopo la taratura le uscite per assenza di premi e per insoddisfazione valgono zero: resta solo l'uscita verso una CER che paga di più. Il mondo simulato quindi **premia chi paga meno i soci**: ogni risparmio su listino e imprese diventa cassa e fondo sociale. Le modifiche che vincono per questa via vanno prese a piccoli passi.
- **Fiducia.** Il calo per le promesse tagliate è stimato a zero (`fiducia.calo_taglio`): un turno con un taglio perde solo il recupero. La fiducia simulata misura quanti turni hanno avuto un taglio, non la reazione vera dell'Arena.
- **Offerte e campagne:** dai dati si ricavano solo l'intercetta e l'effetto del bonus; listino e fiducia restano ai valori di partenza. Il rendimento di un contatto di campagna è una media su poche campagne.
- **Valore residuo e rate dei bonus.** Il valore residuo è il margine medio per socio moltiplicato per i soci rimasti (formula vera non nota); le rate di un bonus che cadono dopo la fine dell'anno non sono addebitate. Un socio comprato negli ultimi turni rende quindi più del vero.
- Reputazione sociale, conguaglio, tetto imprese, soddisfazione: stime.

### Scale del punteggio

Quanto vale un punto (ragionevole meno passivo), stimato per una manche da 15 turni e 6 CER sui punteggi di tre sandbox ([sandbox.md](sandbox.md)). Sono stime: tre partite in tre mondi diversi, e il formato da 25 turni non ha dettagli utilizzabili.

| Indicatore | Scala | Come è ricavata |
|---|---|---|
| Incentivo | 48000 € | Le due sandbox con i quattro indicatori |
| Sociale | 2600 € | Retta sui tre punteggi del sociale (0,15; 1,94; 5,70): circa 2640 €, lineare, nessun tetto visibile |
| Economico | 7500 €, sulla sola cassa | Le due sandbox con i quattro indicatori: circa 7500 €. Il valore residuo del simulatore non si vede nei punteggi veri, quindi `torneo` confronta `cassa` |
| Soddisfazione | 0,18 | Differenza fra i due bot nel mondo simulato; non verificabile dalle registrazioni |

Le prove in [strategia.md](strategia.md) precedenti alla vetrina notturna usano le scale di allora (incentivo 45000, sociale 2250, economico 8000 con valore residuo): i loro punti non si confrontano con quelli nuovi.
