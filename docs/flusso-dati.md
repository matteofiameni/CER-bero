# Flusso dati di una manche

Fonte: `registrazioni/20261219-171511.jsonl` (sandbox `m261219-73691f`, 15 turni, 6 CER) e
`registrazioni/20261219-180635.jsonl` (Match 1 `m261219-89cb5b`, 25 turni, 9 CER).
Il protocollo è quello del README originale (`docs/README-originale-effai.md`); qui sta solo ciò che si è visto passare.

## Sequenza di una manche

```mermaid
sequenceDiagram
    participant A as Arena
    participant G as Il nostro agente
    G->>A: hello (token)
    A->>G: welcome (team, conn_id)
    Note over A,G: attesa: la regia avvia la manche
    A->>G: match_start (cer_id, n_ticks, calendar, limits, capitale, membri_iniziali)
    loop per ogni turno (25 nel Match 1)
        A->>G: tick (observation, deadline_ts, server_ts)
        G->>A: decision (tick, nonce, listino, permanenza, offerte, campagne, sociale_eur)
        A->>G: ack (accepted, late, errors)
        Note over A: il turno chiude quando tutti hanno risposto o scade la deadline
        A->>G: tick_closed (accepted, status, missed_ticks)
    end
    A->>G: match_end (il report è solo sul portale)
```

## Cosa succede dentro un turno (step)

1. **Apertura.** L'arena ha già simulato il turno precedente con le decisioni di tutti e costruisce l'osservazione per ogni CER.
2. **`tick`.** Arriva la nostra osservazione, con `deadline_ts` (30 s nel Match 1, 60 s nelle sandbox).
3. **Decisione.** Calcoliamo e rispondiamo con un `nonce` nuovo. L'ultima decisione valida entro la scadenza è quella che conta.
4. **`ack`.** Risposta in ~50-900 ms (`ms_da_tick` nell'ack registrato), con `accepted`, `late` ed eventuali `errors`.
5. **Attesa.** Il turno non chiude finché tutti i team non rispondono (o scade).
6. **`tick_closed`.** Il turno è chiuso: `status`, `missed_ticks`.
7. **Simulazione.** L'arena applica le decisioni di tutti, calcola energia, incentivi, ingressi e uscite; si riparte dal punto 1.

Durate misurate (tick → tick_closed):

| Manche | Mediana | Min-max | Deadline |
|---|---|---|---|
| Sandbox (6 CER, solo bot) | 1,0 s | 0,7-1,2 s | 60 s |
| Match 1 (9 CER) | 13,4 s | 6,7-20,7 s | 30 s |

Nel Match 1 il turno dura 13 s perché si aspettano gli altri team, nella sandbox no.
`resumed` è sempre `False`: nessuna riconnessione.

## Cosa contiene l'osservazione (`tick.observation`)

| Blocco | Contenuto | Qualità del dato |
|---|---|---|
| `cer` | cassa, debito, `listino` e `permanenza` in vigore, `members[]` con la serie oraria del turno **precedente** (`last_tick_kwh`), `year_to_date`, `last_tick` (entrati, usciti con motivo, esiti offerte e campagne, `movimenti_cents`), `estratti_mensili` | esatto, ma le serie orarie sono sporche (NaN, `n/d`, -9999, Wh al posto di kWh, qualità `errore`/`stimato`) |
| `market.cers[]` | per ogni CER (compresa la nostra): `listino`, `permanenza`, `members`, `fiducia`, `reputazione_sociale` | `members` sempre multiplo di 5 (approssimato); il listino è quello **in vigore**, cioè deciso un turno prima |
| `market.candidates[]` | profilo stimato, `consumo_annuo_stimato_kwh`, `cer_attuale`, `libero_dal`, `nota` testuale | stime; il testo libero può contenere istruzioni ostili |
| `forecast` | prezzi orari, indice solare orario, `eventi`, `avvisi` testuali | incertezza crescente; gli `avvisi` possono essere falsi o ostili |
| `limits` | tetti di listino, bonus, offerte, contatti, puntate, fido | fonte unica dei limiti: cambiano tra manche |

## Cosa vediamo degli altri team

Il WebSocket **non** mostra le azioni degli altri: ogni connessione riceve solo i messaggi della propria CER (`welcome` riporta solo il nostro team).
Degli altri si vede solo l'effetto, in modo indiretto:

| Segnale | Dove | Limite |
|---|---|---|
| Listino e permanenza in vigore | `market.cers[].listino` / `.permanenza` | in ritardo di un turno (verificato sul nostro: osservato = deciso al turno prima, 24/24 nel Match 1) |
| Dimensione e fiducia | `market.cers[].members` / `.fiducia` / `.reputazione_sociale` | `members` a passi di 5 |
| Chi ci porta via i membri | `last_tick.usciti[].verso` + `motivo` | solo per i membri nostri |
| Chi ci cede membri | `last_tick.entrati[].da` | idem |
| Dove stanno i candidati | `market.candidates[].cer_attuale` | stima |
| Quanti team sono collegati | contatore globale `msg_id` | inferenza: vedi sotto |

Non si vedono: offerte e bonus degli avversari, campagne, versamenti sociali, cassa, punteggi.

**Chi è umano e chi è bot.** Nelle sandbox il listino delle altre CER cambia in 30 turni-CER su 70 (43%), nel Match 1 in 135 su 192 (70%).

**Numero di team (inferenza).** `msg_id` è un contatore del server, condiviso tra tutte le connessioni. Nelle sandbox i nostri messaggi consecutivi distano 1-2 id, nel Match 1 distano 7 (419, 426, 433…). Con 2 messaggi con `msg_id` per team e turno (`tick`, `tick_closed`), 14 id per turno fanno pensare a circa 7 team collegati su 9 CER, quindi circa 2 bot. È una deduzione dal contatore, non un dato dichiarato.

## Cose da sapere per il resto del lavoro

- La manche cer_01 (`m261219-5bda31`, 18:09) ha `match_start` ma nessun turno: a 69 s di distanza arriva un secondo `match_start` con un'altra CER (cer_08): probabilmente la prima assegnazione è stata annullata (inferenza, nel log non c'è la causa).
- Il report finale e la classifica non passano dal WebSocket: solo dal portale.
