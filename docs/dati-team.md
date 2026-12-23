# Log del team esterno

Fonte: cartella `Dati/` del branch `ale` del repository pubblico del team vincitore (letta in sola lettura, clonata fuori dal progetto). Lettura e confronto: `python3 -m analisi.dati_team CARTELLA_DATI`. Sono sei manche con lo stesso formato dei nostri log (`eventi.jsonl`, `turni/tick_*.json`, `riepilogo_manche.*`). I punteggi finali non ci sono: il match_end rimanda al portale.

## Le sei manche

| Manche | Tipo | CER | Membri finali | Incentivo (€) | Quota sociale | Cassa (€) | Rivale più grande (membri) |
|---|---|---|---|---|---|---|---|
| `m261219-89cb5b` | reale, 25 turni | `cer_02` | 203 | 34.054 | 37% | −1.739 | 355 |
| `m261219-db1ed7` | reale, 25 turni | `cer_08` | 77 | 14.625 | 6% | −198 | 390 |
| `m261219-43ffd2` | sandbox, 15 turni | `cer_03` | 246 | 79.839 | 40% | 1.429 | 245 |
| `m261219-3e4c92` | sandbox, 15 turni | `cer_01` | 351 | 141.281 | 25% | −3.814 | 350 |
| `m261220-7a0c56` | sandbox, 15 turni | `cer_02` | 217 | 129.077 | 29% | 16.397 | 215 |
| `m261220-db612c` | sandbox, 15 turni | `cer_00` | 271 | 139.673 | 25% | 20.282 | 270 |

Le due manche reali sono le stesse delle nostre (`89cb5b` e `db1ed7`), viste da un'altra CER.

## Conclusioni

- **Scala.** Nelle manche reali le CER migliori arrivano a 355–390 membri; nelle sandbox, con avversari deboli, a 217–351 membri e 130–141 mila € di incentivo. I limiti di plausibilità dei round 1–4 (250 membri, sociale 20–30%) tagliavano comportamenti osservati: dal round 5 sono 400 membri e 40% (`cerarena/batch.py`).
- **Sociale.** Le CER del team versano il 25–40% dell'incentivo nelle sandbox e 37% in una manche reale; 6% nell'altra manche reale, dove sono arrivati con 77 membri.
- **Cassa.** Tre manche chiudono con cassa negativa (fino a −3.814 €, entro il fido di 7.500 €): una cassa negativa non è insolvenza, ma lascia poco margine.
- **Replay nel nostro motore** (decisioni del team, `analisi/dati_team.py`; parametri dei membri ritarati con `python3 -m cerarena.calibra 300 CARTELLA_DATI`, obiettivo di taratura da 1,308 a 1,266):

| Manche | Incentivo sim/reale | Membri finali sim/reale |
|---|---|---|
| `89cb5b` | 1,02 | 117 / 203 |
| `db1ed7` | 2,18 | 117 / 77 |

  L'errore ha segno opposto nelle due manche, quindi non c'è una distorsione sistematica da correggere. Nel replay le altre CER ricevono solo listino e permanenza osservati, senza le loro offerte e campagne (non visibili): per questo i rivali più grandi restano a 107–161 membri contro 355–390 reali. Il confronto non dimostra che il motore sottostimi la crescita.
- **Normalizzazione.** Con i parametri ritarati l'indicatore economico del bot ragionevole differisce poco da quello del passivo (nei mondi di prova circa 2%, sotto il minimo del 10% del denominatore): il punteggio economico viene ridotto dal minimo. Il test relativo è stato adeguato (`tests/test_cerarena.py`).

## Limiti

- Gli avversari del team nelle sandbox erano bot deboli: i loro numeri non sono confrontabili con una finale.
- Gli esiti della finale non sono nel repository.
