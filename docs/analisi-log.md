# Analisi dei log — cosa risulta dai dati

Fonte: `registrazioni/*.jsonl`, caricati con `analisi/log.py` (`log.carica()`).
Manche reali (25 turni da 15 giorni, 9 CER nel mondo): `cer_08` (19/12 18:11), `cer_05` (19/12 21:10), `cer_04` (20/12 11:12).
Le sandbox da 15 turni servono solo da verifica. La manche `cer_01` delle 18:09 non ha turni registrati.
Il punteggio finale delle manche non è nei log (il report era solo sul portale).

## Meccaniche misurate

| Fatto | Dato | Come si riproduce |
|---|---|---|
| L'energia condivisa si ricostruisce dalle serie dei membri | somma oraria `min(Σimm, Σpre)`: 95% dell'ufficiale, correlazione 0,987 | `log.condiviso_da_membri` vs delta di `year_to_date.energia_condivisa_kwh` |
| Tariffa incentivo | ≈ 0,195 €/kWh condiviso con prezzo medio ≲ 100 €/MWh; scende a ≈ 0,165 a 215 €/MWh | delta `incentivo_maturato` / delta `energia_condivisa_kwh` per turno |
| Serie dei membri sporche | stringhe con virgola, `NaN`, `n/d`, `-9999`, valori in Wh invece di kWh (soprattutto con qualità `errore`) | `log.valore`, `log.pulisci` |
| Offerte a candidati già in un'altra CER | accettate 3 su 464 (0,6%) | esiti in `last_tick.offerte` del turno dopo |
| Offerte a candidati liberi | accettate 142 su 324 (44%); famiglie consumatrici ~41% con bonus 50-99 €, ~6% con ≥100 €; prosumer ~93% | idem |
| Uscite dei membri | 194 nelle 3 manche: 149 `offerta_migliore`, 18 `insoddisfazione`, 27 con testo libero come motivo | `last_tick.usciti` |
| Flussi di cassa | `acconto` (80% incentivo) ogni 2 turni, `gestione` ≈ 245 €/mese, `quota_ingresso` +20 € per entrato, `recesso` in entrata, `premio` e `permanenza` in uscita | `movimenti_cents` |

## Cosa facevano le CER che crescevano

Nelle tre manche reali la CER con più membri a fine anno era un'avversaria (`cer_07`: 355; `cer_03`: 390; `cer_02`: 165).
Il loro listino, letto da `market.cers[]`, ha in comune:
- immissione alta di notte (0,06-0,10 €/kWh), cioè nelle fasce in cui quasi nessuno immette;
- immissione bassa a metà giornata (0,01-0,03) e prelievo premiato a metà giornata (0,04-0,09);
- permanenza ≈ 0,5-1,0 €/mese per le famiglie.

Questo spiega perché "pare" generoso ai candidati e costa poco: il premio si paga solo sui kWh scambiati.
Va verificato sul modello: è un'ipotesi, non un risultato.

## Limiti

- Non ho la classifica né i punteggi dei team: "più membri" non equivale a "più punti".
- La soddisfazione dei membri non è osservabile: si vedono solo le uscite.
- Le CER avversarie mostrano solo listino, permanenza, membri, fiducia e reputazione (approssimati).

## Comandi

```bash
python3 -I - <<'PY'
import sys; sys.path.insert(0,'analisi')
import log
for m in log.carica(): print(m.id, m.cer, m.start['kind'], len(m.ticks), m.reale)
PY
```
