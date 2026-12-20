"""Strumenti locali di prova, mai usati in gara: l'agente (``agente.py``) non importa nulla da qui.

Si avviano dalla radice del repository con ``python -m simulatore.<modulo>``.

==============  ===================================================================================
modulo          scopo
==============  ===================================================================================
``arena``       Arena finta che parla il protocollo vero: conformità, dati sporchi, injection, guasti
``redteam``     genera con Gemini altri testi ostili per lo scenario ``injection`` di ``arena``
``registri``    legge le partite registrate in ``registrazioni/*.jsonl``
``rigioca``     rigioca una partita registrata con la strategia di oggi e confronta la spesa
``mondo``       mondo simulato: un anno, più CER, conti, soci e punteggio
``bot``         i due bot di riferimento degli organizzatori, ricostruiti dalle registrazioni
``parametri``   parametri del mondo (``parametri.json`` e ``taratura.json``, accanto ai moduli)
``calibra``     registrazioni -> ``parametri.json``, con la tabella degli errori sui conti
``taratura``    tara ingressi e uscite sui soci veri -> ``taratura.json``
``verifica``    mondo simulato contro mondo vero
``torneo``      varianti delle costanti di ``agente.py`` a confronto, sugli stessi mondi
==============  ===================================================================================
"""
