# Strategia dell'agente

**Versione non provata in gioco:** nata dall'analisi delle partite del 2026-12-19 (vedi [sandbox.md](sandbox.md)) e dalle prove nel mondo simulato (vedi [simulatore.md](simulatore.md)).

Ogni valore numerico è una **stima** da tarare: l'economia dell'Arena non è pubblica. Intervalli e quote sono le costanti della sezione 1 di `agente.py`, unica fonte: lo stratega parte da lì e `simulatore.torneo` le cambia per nome.

**Promesse** (permanenza): si parte dal minimo dell'intervallo, si sale a gradini e non si scende. **Listino**: parte dal minimo, sale su deficit e cala di un gradino su surplus opposto, ma la somma complessiva non scende oltre il 15% in un turno (protezione fiducia). Il livello di partenza è quello in vigore, quindi vale anche dopo un riavvio. **Mosse singole** (bonus, offerte, fondo sociale): variano liberamente a ogni turno.

| Leva | Regola |
|---|---|
| Listino | Per fascia: sale l'immissione dove manca energia (anche da 0 kWh), sale il prelievo dove avanza; discesa graduale di 1 gradino sul lato in surplus con soglia di tutela sul totale. Fasce notturne `0-8` a prezzo fisso (`FASCE_VETRINA`, vedi sotto), imprese comprese. Non insegue le altre CER |
| Permanenza | Sale se nel turno precedente sono usciti più soci di quanti ne siano entrati; non scende |
| Freno ai rialzi | Nessun rialzo se premi, permanenza e bonus della manche supererebbero `QUOTA_SPESA` dell'incentivo maturato/atteso, o se la cassa netta è negativa |
| Incentivo previsto (per il tetto imprese) | Il più basso fra la media per turno e la proiezione con il sole di ogni mese (curva di addestramento) |
| Imprese | Listino scalato in modo continuo tra `RAPPORTO_IMPRESE_MIN` e `RAPPORTO_IMPRESE_MAX` del listino famiglie per restare entro `QUOTA_IMPRESE` dell'incentivo annuo previsto; permanenza azzerata solo se lo spazio sul tetto non basta nemmeno per la quota fissa |
| Offerte | Bilancio sull'anno: immissione stimata dalla taglia degli impianti contro consumi diurni. Se mancano impianti, produttori di taglia compatibile (scontati per il tasso di accettazione atteso, così un solo produttore grande non blocca il turno); altrimenti consumatori, con lieve priorità a chi ha una batteria. Si fanno in ogni turno tranne l'ultimo, fino a `limits.max_offerte`, anche a chi ha appena rifiutato. La cassa si conta due volte: costo atteso (bonus × probabilità di accettare) entro `QUOTA_CASSA_OFFERTE` della cassa netta, e caso «accettano tutti» entro la cassa più `FIDO_IMPEGNABILE` del fido |
| Bonus | Per tipo di candidato, cresce del 25% dopo ogni rifiuto fino a un massimo |
| Probabilità di accettare | Per gruppo (libero, produttore totale di un'altra CER, altro socio di un'altra CER): quota osservata nelle registrazioni, corretta con gli esiti della manche in corso |
| Fondo sociale | Dinamico: da `QUOTA_SOCIALE` a `QUOTA_SOCIALE_MAX` dell'incentivo maturato al crescere della cassa netta sopra `RISERVA_SOCIALE_EUR`, versato a ogni turno |
| Versamento finale | All'ultimo turno va al fondo sociale la cassa oltre il margine: il maggiore fra `MARGINE_FINALE_EUR` e le uscite dell'ultima chiusura di mese più il caso peggiore di restituzione sulle imprese |
| Campagne | Mirate per fase dell'anno e bilancio energetico (solo consumatori in surplus solare, prosumer/produttori se manca produzione; imprese solo se pagate), in ogni turno tranne l'ultimo, sopra `RISERVA_CAMPAGNE_EUR`; budget `QUOTA_CASSA_CAMPAGNE` della cassa netta e puntata autoregolata su `last_tick.campagne` |
| Profili (opzionale) | Su **Google AI Studio** (`vertexai=False`) tramite Google ADK (`Agent` + `InMemoryRunner`): `gemini-decision-2` primario (0 token in uscita + filtro semantico anti-injection) con ripiego automatico e circuit breaker su `gemini-3.5-flash-lite` (`thinking_level="MINIMAL"`). Riordina i candidati solo *dentro* ciascun tipo di consumatore, senza cambiare spesa. |
| Stratega (opzionale) | Su **Google AI Studio** (`vertexai=False`) tramite Google ADK (`Agent` + `output_schema`) su soli KPI numerici (zero stringhe libere dell'Arena): `gemini-helium` primario (`thinking_level="LOW"`) con ripiego automatico e circuit breaker su `gemini-3.5-flash`. Aggiorna ogni 3 turni poche quote dentro intervalli rigidi, partendo dai valori in vigore. |

Protezioni:

| Caso | Comportamento |
|---|---|
| Cassa netta negativa | Niente offerte né rialzi; listino e permanenza restano |
| Debito oltre metà del fido | Listino e permanenza a zero |
| Errore o decisione non valida in locale | Decisione senza azioni, con listino e permanenza in vigore |
| Decisione respinta dall'Arena | Al turno dopo si invia quella senza azioni |
| Ultimo turno | Niente offerte né campagne: solo il versamento finale |

La resa fotovoltaica usata per stimare la taglia dei produttori viene dalla curva `solare.csv` pubblicata dall'Arena (anno diverso da quelli di gara).

## Limiti

### Del gioco

Arrivano in `limits` a ogni manche e si leggono sempre da lì ([regolamento.md](regolamento.md)). L'agente non ne aggiunge di propri sopra questi.

| Limite | Dove |
|---|---|
| Tetto del listino, della permanenza e del bonus | `limits.listino_max_eur_kwh`, `permanenza_max_eur_mese`, `bonus_max_eur` |
| Numero di offerte per turno | `limits.max_offerte` |
| Campagne: una per tipo, contatti e puntata | `limits.tipi_candidato`, `max_contatti`, `puntata_min_eur`, `puntata_max_eur` |
| Fido: oltre, le azioni a pagamento falliscono e a fine anno il punteggio non supera zero | `limits.fido_eur` |
| Fondo sociale minimo 5% dell'incentivo; tetto ai premi delle imprese, sforamento restituito doppio | regolamento (il valore del tetto non è pubblicato) |
| Tre turni di fila senza decisione valida: eliminati | regolamento |

### Nostri

Scelte del team. Ogni limite è stato provato **da solo** contro l'agente prima delle modifiche, sugli stessi mondi, nei due formati (15 turni e 6 CER / 25 turni e 9 CER). I numeri sono punti di classifica in più ± errore standard, 40 mondi per formato dove c'è l'errore e 20 dove non c'è. Comando: `python -m simulatore.torneo NOME=VALORE --semi 40 [--turni 25 --cer 9]`, che oggi misura la variante contro l'agente attuale.

| Limite | Prima | Ora | Esito della prova | Decisione |
|---|---|---|---|---|
| Tetto nostro di offerte per turno | 12 | tolto | Mai raggiunto nelle registrazioni | **Tolto**: vale solo `limits.max_offerte` |
| Esclusione dei soci di altre CER | solo produttori | tolta | — | **Tolta**: li ordina la probabilità di accettare |
| `RISERVA_EUR` (cassa netta sotto cui niente offerte né rialzi) | 1000 | 0 | 0: +0,21 ± 0,14 / +0,19 ± 0,18; −2000: +0,22 ± 0,11 / +0,08 ± 0,19; 2000: −0,14 / −0,42 | **Allentato** a zero: positivo nei due formati ma entro due errori. Non sotto zero: i soci non si comprano a debito |
| Attesa prima di riproporre un bonus a chi ha rifiutato | 2 turni | tolta | +0,20 ± 0,09 / +0,25 ± 0,16; attesa di 4 turni: −0,21 / −0,20 | **Tolta**: un rifiuto non costa |
| Fine delle offerte | ultimo 15% dell'anno | solo l'ultimo turno | +0,053 ± 0,006 / +0,195 ± 0,010; anche all'ultimo turno: +0,145 ± 0,009 / +0,296 ± 0,012 | **Allentato**. Regge sul valore residuo e sulle rate non addebitate dopo fine anno (coefficienti deboli): per questo l'ultimo turno resta escluso |
| Fine delle campagne | ultimo 15% dell'anno | solo l'ultimo turno | +0,011 ± 0,003 / +0,008 ± 0,002 | **Allentato**, effetto minimo; stesso coefficiente debole |
| `RAPPORTO_IMPRESE_MAX` (listino imprese rispetto alle famiglie) | 0,72 | 0,50 | 0,5: +0,37 ± 0,10 / +0,59 ± 0,12, con meno tagli; 1,0: −0,30 / −0,23 | **Stretto**: meno premi vicino al tetto imprese, fiducia più alta |
| `INTERVALLI_LISTINO` | massimi fino a 0,095 €/kWh | × 0,75 | × 0,75: +0,43 ± 0,10 / +0,90 ± 0,13; × 0,6: +0,62 / +1,47; × 1,25: −0,18 / −0,27 | **Ridotto** di un passo. Il mondo simulato premierebbe tagli più forti, ma la soddisfazione cala (−0,011 / −0,009 a × 0,75, −0,017 / −0,015 a × 0,6) e la reazione dei soci ai premi è il suo punto più debole |
| `QUOTA_CASSA_OFFERTE` (costo atteso delle offerte sulla cassa) | 0,35 | 0,35 | 0,5: +0,07 ± 0,10 / −0,15 ± 0,22; 1,0: −0,02 / −0,12; 0,2: −0,05 / +0,12 | **Tenuto**: allentarlo non rende |
| `FIDO_IMPEGNABILE` (caso «accettano tutti») | 0,25 | 0,25 | 0,5 e 1,0: 0,00 / −0,05 | **Tenuto**: quasi mai vincolante, protegge dall'insolvenza |
| `QUOTA_SPESA` (freno ai rialzi) | 0,40 | 0,40 | 0,6: −0,49 / −0,54; 1,0: −0,98 / −1,62; 0,3: +0,01 / 0,00 | **Tenuto** |
| `QUOTA_IMPRESE` (tetto prudente sui premi alle imprese) | 0,30 | 0,30 | 0,27 da solo: +0,17 ± 0,08 / +0,24 ± 0,07; insieme a rapporto e listino ridotti: −0,01 / +0,06 | **Tenuto**: l'effetto è già preso dal rapporto, e abbassarlo aumenta i tagli |
| `INTERVALLI_PERMANENZA` | 0,8–1,25 e 0,4–0,64 €/mese | uguali | × 1,5: +0,10 ± 0,11 / +0,13 ± 0,15; × 3: +0,12 / −0,40 | **Tenuto**: rumore |
| `BONUS` (primo e massimo per tipo) e rialzo dopo un rifiuto | vedi `agente.py` | uguali | bonus × 1,25: −0,57 / −0,29; × 0,75: +0,04 / +0,01; rialzo 1,0: −0,14 / +0,20; rialzo 1,5: +0,04 / 0,00 | **Tenuti** |
| `QUOTA_SOCIALE` e `QUOTA_SOCIALE_MAX` | 0,10 e 0,20 | 0,14 e 0,26 | Simulatore, insieme (`MARGINE_FINALE_EUR=0;QUOTA_SOCIALE=0.14;QUOTA_SOCIALE_MAX=0.26`, 20 mondi): +0,18 ± 0,13 / +0,11 ± 0,22, nessun insolvente; margine 0 da solo: +0,02 ± 0,01 / 0,00 | **Alzate**: sotto due errori standard, decide l'evidenza dei portali (quote alzate dallo stratega nella sandbox da 2,32, con sociale 5,70) |
| `MARGINE_FINALE_EUR` (cassa che resta all'ultimo turno) | 3000 | 0 | Simulatore, insieme (`MARGINE_FINALE_EUR=0;QUOTA_SOCIALE=0.14;QUOTA_SOCIALE_MAX=0.26`, 20 mondi): +0,18 ± 0,13 / +0,11 ± 0,22, nessun insolvente; margine 0 da solo: +0,02 ± 0,01 / 0,00 | **Tolto**: restano comunque in cassa le uscite dell'ultima chiusura di mese e il caso peggiore sulle imprese |
| `QUOTA_CASSA_CAMPAGNE` e `RISERVA_CAMPAGNE_EUR` | 0,12 e 1500 | uguali | quota 0,25: +0,20 ± 0,14 / −0,04 ± 0,19; quota 0: −0,87 / −1,18; riserva 0: 0,00 / −0,01 | **Tenuti**. Le campagne servono, ma il rendimento per contatto è un coefficiente debole |
| `PUNTATA_TETTO` (tetto nostro alla puntata) | 4,5 | 4,5 | Non provabile: il mondo simulato non restituisce i contatti vinti | **Tenuto** per contenere il costo per contatto |
| Probabilità di accettare e `PESO_STORICO` | adattive | uguali | peso 3: −0,09 / +0,27; peso 30: −0,03 / +0,02 | **Tenuti**: già adattivi |
| Produttori solo entro 1,2 volte l'energia che manca | — | uguale | Non provato | **Tenuto**: un impianto in più del necessario immette energia non condivisa |
| Premi a zero con debito oltre metà del fido | — | uguale | Nessun insolvente nelle prove | **Tenuto**: protezione dall'insolvenza |
| `LIMITI_PARAMETRI` (intervalli dello stratega) | sociale 0,07–0,16 e 0,12–0,28 | 0,08–0,20 e 0,20–0,28 | Estremi provati nel torneo (semi 0–39, 15 e 25 turni): sociale 0,20/0,32 (tetto poi ridotto): −0,04 / −0,10; 0,08/0,20: −0,09 / +0,07; tutti entro due errori standard, nessun insolvente. Nel registro 041924 il modello ha risposto e al turno 2 ha ricopiato gli esempi dello schema (0,10 / 0,20 / 0,72) | Prova dal vivo del 2026-12-20: su tre turni registrati le proposte restano entro 0,05 dai valori in vigore; in tre manche simulate (semi 0–2) `quota_sociale_max` sale fino a 0,32, `rapporto_imprese_max` a 0,58–0,65 e l'economico cala sempre (campione piccolo), con il tetto allora a 0,32. **Ricentrato** il minimo sul default; tetto del massimo tenuto a 0,28. Prova dal vivo ripetuta col tetto a 0,28: `quota_sociale_max` arriva al tetto in tutte e tre le manche, `rapporto_imprese_max` a 0,58–0,70; punti stimati contro nessuno stratega circa −0,19, −0,22, −0,10. Il modello ora riceve `parametri_attuali` e lo schema non ha più esempi numerici |
| `PESO_FV_CONSUMATORI` (fotovoltaico dei soci consumatori nel calcolo dei produttori mancanti) | 0 (implicito) | 0 | Contro 0, semi 0–39: 0,1: −0,10 / −0,29; 0,25: −0,20 / −0,54; 0,5: −0,65 / −1,42; 1: −1,44 / −3,04 | **Lasciato a 0**: l'impianto c'è (nel registro 041924 la piccola industria immette), ma contarlo fa comprare meno produttori e nel simulatore cala l'incentivo |
| `PESO_BONUS_FRENO` (bonus accettati nel freno ai rialzi) | 1 | 1 | Semi 0–39: 0: −0,82 / −1,19. Con listino × 1,33: −0,69 / −1,39; con × 2: −0,83 / −1,64 | **Tenuto** |
| `INTERVALLI_LISTINO`, di nuovo verso l'alto | × 1 | × 1 | Semi 0–39: × 1,33: −0,29 / −0,59; × 2: −0,72 / −1,03 | **Tenuto** nel simulatore. Contro: nel registro 041924 76 uscite su 118 sono `offerta_migliore`, verso CER con premio di immissione fino a 0,081–0,117 €/kWh (noi al più 0,026) |
| Vetrina notturna: immissione nelle fasce 0-4 e 4-8 (`INTERVALLI_LISTINO`, `FASCE_VETRINA`) | 0 | 0,10 €/kWh fisso, intero anche per le imprese, fuori dalla protezione del 15% | Semi 40–79, contro la strategia precedente: +0,87 ± 0,07 / +1,19 ± 0,10, meglio in 39 e 40 mondi su 40, nessun insolvente (scale di [simulatore.md](simulatore.md)) | **Accesa**. Il guadagno dipende da un'ipotesi del simulatore: i candidati confrontano la media semplice del listino. In Arena non è provata |
| `SOGLIA_VETRINA` (guardia) | — | 8% dell'immesso nelle fasce vetrina | Nel mondo simulato la quota arriva a circa il 5%, nelle cinque registrazioni al più a circa il 2% in un turno | Oltre la soglia l'agente lo segnala, non alza nulla e le imprese tornano al rapporto |
| `rapporto_imprese_max` dello stratega (`LIMITI_PARAMETRI`) | 0,40–0,90 | 0,40–0,55 | Nel torneo 0,6–0,9 va da −0,07 a −0,34; dal vivo lo stratega saliva a 0,58–0,70 | **Ristretto** |

### Effetto complessivo

Agente attuale contro quello prima delle modifiche (`RISERVA_EUR`, attesa, fine di offerte e campagne, rapporto imprese, listino), nel mondo simulato ricalibrato:

| Formato | Mondi usati per scegliere (semi 0–39) | Mondi nuovi (semi 40–79) | Soddisfazione | Fiducia | Insolventi |
|---|---|---|---|---|---|
| 15 turni, 6 CER | +1,04 ± 0,13, meglio in 35 su 40 | +0,95 ± 0,15, meglio in 35 su 40 | da 0,626 a 0,614 | da 0,668 a 0,698 | 0 |
| 25 turni, 9 CER | +1,66 ± 0,23, meglio in 36 su 40 | +1,59 ± 0,23, meglio in 35 su 40 | da 0,639 a 0,629 | da 0,757 a 0,808 | 0 |

Soddisfazione, fiducia e insolventi sono dei mondi nuovi. Sono punti del mondo simulato, con le scale di [simulatore.md](simulatore.md): servono a ordinare le varianti, non a prevedere il punteggio dell'Arena. Circa due terzi del guadagno vengono da listino e rapporto imprese (senza: +0,39 ± 0,12 / +0,50 ± 0,18 sui semi 0–39), cioè dal pagare meno i soci: è la parte che dipende di più dalle stime deboli del mondo simulato (vedi «Cosa NON è verificato» in [simulatore.md](simulatore.md)).
