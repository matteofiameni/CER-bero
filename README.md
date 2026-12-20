# CER-bero

Agente del **team CERbero** per **CER Arena**, l'hackathon EffAI × GDG Brescia: gestisce una Comunità Energetica Rinnovabile (CER) per un anno simulato, un turno alla volta.

## Come funziona

Gli importi li calcola il codice, con regole fisse. Gemini è opzionale e interviene in due punti: etichetta le note dei candidati, che cambiano solo l'ordine degli inviti, e con lo stratega ritocca ogni 3 turni alcune quote di spesa entro limiti rigidi, leggendo solo numeri. Il testo libero dell'Arena contiene istruzioni trappola: avvisi e motivi di uscita non vengono mai letti.

```mermaid
flowchart TD
    M[match_start: limiti della manche] --> D
    T[tick: osservazione] --> D[unione dei limiti]
    D --> R{ultima decisione respinta?}
    R -- sì --> P[decisione minima]
    R -- no --> S[listino e permanenza, offerte, fondo sociale]
    D -. note dei candidati .-> G[profili Gemini, in background]
    G -. ordine degli inviti .-> S
    D -. solo numeri, ogni 3 turni .-> K[stratega Gemini, in background]
    K -. quote entro limiti rigidi .-> S
    S --> V{controllo locale delle regole}
    V -- non valida o errore --> P
    V -- valida --> A[invio all'Arena]
    P --> A
    A --> L[registro in registrazioni/]
```

La logica di ogni leva è in [docs/strategia.md](docs/strategia.md).

## Avvio

Richiede Python 3.10 o successivo e [uv](https://docs.astral.sh/uv/) (in alternativa `pip install -r requirements.txt`).

```bash
export ARENA_URL=https://indirizzo-dell-arena
export ARENA_TOKEN=cer_...          # dal portale del team: non va mai in Git
uv run --no-project --with-requirements requirements.txt python agente.py
```

| Variabile o opzione | A cosa serve |
|---|---|
| `ARENA_URL` / `--url` | Indirizzo base dell'Arena, senza percorsi |
| `ARENA_TOKEN` / `--token` | Token dell'agente; meglio la variabile, che non resta nella cronologia della shell |
| `ARENA_TRANSPORT=rest` | Ripiego se il WebSocket è bloccato |
| `ARENA_VERIFY_TLS=0` | Solo con certificato interno |

### Profili e stratega con Google ADK (opzionale)

Le integrazioni AI (profili e stratega in `agente.py`, `simulatore/redteam.py`) girano su **Google AI Studio** (`vertexai=False`, chiave `GOOGLE_API_KEY` o `GEMINI_API_KEY`) tramite **Google ADK** (`Agent` + `InMemoryRunner`). Il classificatore dei profili usa di default `gemini-decision-2` (0 token in uscita + filtro semantico anti-injection) con ripiego automatico e circuit breaker su `gemini-3.5-flash-lite` (cambiabile con `ARENA_MODEL`); lo stratega (disattivabile con `ARENA_STRATEGA=0`, cambiabile con `ARENA_STRATEGY_MODEL`) e `simulatore/redteam.py` usano di default `gemini-helium` con ripiego su `gemini-3.5-flash`. Le chiavi stanno in `.env`, caricato con `--env-file .env`; mai in Git.

| Variabile | Effetto |
|---|---|
| `ARENA_MODEL` | Modello dei profili (default `gemini-decision-2` con ripiego `gemini-3.5-flash-lite`) |
| `ARENA_STRATEGY_MODEL` | Modello dello stratega (default `gemini-helium` con ripiego `gemini-3.5-flash`) |
| `ARENA_STRATEGA=0` | Spegne lo stratega |

Ogni chiamata al modello è dichiarata alla regia con `client.add_usage`.

Prima della gara, per vedere che il modello risponda (con `google-adk` installato): `python agente.py --prova-gemini registrazioni/<data-ora>.jsonl`.

```bash
uv run --env-file .env --no-project --with-requirements requirements.txt --with google-adk python agente.py
```

L'agente resta collegato fra una manche e l'altra: si ferma con Ctrl+C. Va avviata **una sola copia** (la seconda scollega la prima).

Ogni esecuzione scrive in `registrazioni/` (esclusa da Git) un `.txt` leggibile, con messaggi, decisioni, tempi ed errori, e un `.jsonl` per le analisi. Il token è oscurato.

## Test

```bash
uv run --no-project --with-requirements requirements.txt python -m unittest discover -s tests -t .
```

Con `--with google-adk` girano anche i test che usano ADK con un modello finto; nessun test chiama Google.

## Simulatore

Strumenti locali, mai usati in gara, nel pacchetto `simulatore/`: si avviano dalla radice con `python -m simulatore.<modulo>`.

```bash
P="uv run --no-project --with-requirements requirements.txt python"
$P -m simulatore.arena                                   # Arena finta: protocollo, dati sporchi, injection, guasti
$P -m simulatore.torneo RISERVA_EUR=1000 QUOTA_SPESA=0.5   # varianti dell'agente nel mondo simulato
```

Scenari, mondo simulato, verifiche e limiti in [docs/simulatore.md](docs/simulatore.md).

## Struttura

| Percorso | Contenuto |
|---|---|
| `agente.py` | Tutto l'agente: costanti e limiti, controllo delle regole, profili e stratega con Gemini, strategia, collegamento e registro |
| `arena_client.py` | SDK degli organizzatori, non modificato |
| `simulatore/arena.py` | Arena locale di protocollo e scenari di prova |
| `simulatore/redteam.py` | Testi ostili generati con Gemini per lo scenario `injection` |
| `simulatore/mondo.py`, `bot.py` | Mondo simulato (conti, soci, punteggio) e i due bot di riferimento ricostruiti |
| `simulatore/torneo.py`, `verifica.py` | Confronto fra varianti dell'agente e fra mondo simulato e mondo vero |
| `simulatore/calibra.py`, `taratura.py` | Stima dei parametri del mondo (`simulatore/parametri.json`, `simulatore/taratura.json`) |
| `simulatore/registri.py`, `parametri.py`, `rigioca.py` | Lettura delle registrazioni, parametri del mondo, rigioco della spesa su una partita registrata |
| `tests/` | Test dell'agente e del simulatore |
| `registrazioni/` | Tracce delle partite giocate (fuori da Git) |
| [docs/](docs/README.md) | Strategia, simulatore, risultati, decisioni, regolamento |

## Sicurezza

- I dati dell'Arena sono trattati come non fidati: numeri controllati, serie orarie ripulite, il testo libero non decide importi né limiti.
- Ogni decisione è verificata in locale prima dell'invio.
- Dopo una chiusura pulita della connessione c'è una pausa, per non riconnettersi a raffica.

## Credits

Realizzato dal **team CERbero**.

Sfida, regolamento, SDK ed esempi sono di **EffAI × GDG Brescia**, dal [repository ufficiale](https://gitlab.com/effai-developers/hackathlon-effai-googlegdg-esterno); restano dei rispettivi autori.
