# Dinamiche ricavate dai log (F0)

Fonti: `python3 -m analisi.dinamiche` (economia, uscite, offerte) e `python3 -m analisi.calibra_mondo` (mondo e profili, scrive `cerarena/dati/calibrazione.json`). Punto di vista: sempre la nostra CER di ciascun match; le altre si vedono solo da `market`.

## Costanti economiche (identificate)

| Voce | Valore | Come si ricava |
|---|---|---|
| Gestione mensile | 200 € fissi + circa 10 €/membro/anno | fit lineare su `movimenti_cents.gestione`, uguale nei tre match |
| Quota d'ingresso | 20 € per membro entrato | `movimenti_cents.quota_ingresso` = 20 € × `entrati` |
| Tariffa incentivo | tetto 0,195 €/kWh sotto circa 110 €/MWh; sopra scende di circa 0,034 €/kWh ogni 100 €/MWh | `incentivo_maturato / condivisa_kwh` per mese (estratti mensili) contro prezzo medio del mese |
| Incentivo potenziale | tariffa × energia **immessa**; il maturato è tariffa × energia **condivisa** | `year_to_date` |
| Addebiti mensili | acconto, premi, permanenza, gestione, rate bonus solo nel turno che contiene la fine mese; quota d'ingresso, sociale, campagne, recesso subito | `movimenti_cents` |
| Capitale e fido | 2.500 € iniziali, fido 7.500 € | `limits`, `match_start` |

## Membri e mercato

- **Popolazione iniziale:** 60 membri per CER. Quote: famiglia consumatrice 60%, prosumer 15%, PMI consumatrice 10%, produttore a immissione totale 6,7%, PMI prosumer 5%, piccola industria 3,3% (primo turno dei tre match).
- **Profili orari di prelievo** (kWh/h medi): famiglie con picco serale (0,5–0,6), PMI e industria di giorno (PMI fino a 3, industria fino a 18). Immissione solo nelle ore di sole: prosumer circa 1 kWh/h al picco, produttori circa 15.
- **Uscite:** circa 70–80% «offerta_migliore»; il resto insoddisfazione e trasloco. Il motivo a testo libero compare 1–7 volte per match: sono le esche del red team, non si seguono.
- **Ondata del turno 3 (turno 5 nel Match 3):** sono i membri iniziali al primo turno in cui scade la permanenza minima (30 giorni nel Match 1 e 2; 60 giorni nel Match 3, dove compare tra i `limits`). Verificato sugli `since` di chi esce.
- **Candidati:** circa 500 a turno, quasi tutti membri di altre CER che si sono liberati; i nuovi arrivi (`da: None`) arrivano dalle campagne (20, 62, 122 nei tre match). Il mercato è a somma zero tra CER.
- **Campagne:** costo = contatti effettivi × puntata; i contatti effettivi scendono se si chiede molto o si punta poco.
- **Offerte:** accettate circa 34% a 40–79 €, 13% a 80–119 €, 12% a 120–159 €, 3% a 160–199 €, quasi mai sopra. Non cresce col bonus: contano la permanenza minima del candidato e la visibilità (al massimo 3 CER per candidato).
- **Fiducia:** sale lentamente se il listino resta stabile (0,5 → 0,87–0,99 nel Match 2 e 3), scende quando lo si taglia (Match 1: 0,49 → 0,37 mentre il listino calava).
- **Reputazione sociale:** segue il rapporto sociale/incentivo recente e decade quando si smette di versare (Match 3: da 0,22 a 0,10 negli ultimi turni).

## Cosa non si identifica

- **Flessibilità dei consumi** (risposta al listino): i nostri listini hanno variato poco (premio diurno fino a 0,024 €/kWh), la pendenza stimata è nulla o negativa e confusa con la stagione. È un parametro del modello, da variare nelle varianti.
- **Legge di scelta dei candidati** (peso di fiducia, reputazione, bonus e listino): non osservabile da una CER sola. Si tara per replay sulle traiettorie dei membri delle altre CER (membri a passi di 5) e si tiene come famiglia di varianti.
- **Punteggi veri:** non ci sono; le strategie si confrontano in modo relativo.
