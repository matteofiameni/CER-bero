"""Genera i file del deck «Implementazione e strategia» (artifact Slides, stile CERbero).

Le cifre vengono dal registro delle prove (registro/prove.jsonl) e dai documenti in docs/: nessun numero è scritto
a mano se il registro lo contiene. Uso (dalla radice del repo): python3 -m analisi.genera_slides_tecnica <cartella_radice>
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

from analisi import genera_slides as G
from analisi.genera_slides import C, esc, grafico_barre, grafico_linee, lab, piede, svg, testa

# sfondi e figure copiati nell'artifact di questo deck
G.BG_SCURO = "/_blob/cdefb7cab4554900c1e0a92eaf6b772c"
G.BG_CHIARO = "/_blob/2bd6504bebd6574893050bb7a34000fd"
G.EMBLEMA = "/_blob/e09044d2f28fe4b228a67bbbd273924a"
G.FIGURA = "/_blob/06418b83b23ee3b98b53983211b5cb7b"
sez = G.sez

RADICE = Path(__file__).resolve().parent.parent
REG = "registro/prove.jsonl"


def registro():
    return [json.loads(r) for r in open(RADICE / REG)]


def pct(x, d=0):
    return f"{100 * x:.{d}f}%"


def sg(x, d=2):
    return f"{x:+.{d}f}".replace(".", ",")


def cards(voci, h3=40, p=30, gap=28, top=300):
    """Riga di schede (titolo, testo) sotto la testata."""
    corpo = "".join(f'<div class="card"><h3 style="font-size:{h3}px">{esc(t)}</h3><p style="font-size:{p}px;line-height:1.35">{testo}</p></div>' for t, testo in voci)
    return f'<div style="position:absolute;left:128px;top:{top}px;width:1664px;height:{880 - top}px;display:flex;gap:{gap}px;align-items:stretch">{corpo}</div>'


def tabella(testa_, righe, w=1664, top=300, left=128, size=26, evid=None, fitta=True):
    th = "".join(f"<th>{esc(t)}</th>" for t in testa_)
    tr = ""
    for i, r in enumerate(righe):
        stile = f' style="background:{C["calce"]};font-weight:700"' if evid is not None and i == evid else ""
        tr += f"<tr{stile}>" + "".join(f"<td>{c if str(c).startswith('<') else esc(str(c))}</td>" for c in r) + "</tr>"
    return (f'<table class="{"fitta" if fitta else ""}" style="position:absolute;left:{left}px;top:{top}px;width:{w}px;font-size:{size}px">'
            f"<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>")


def nodo(x, y, w, h, t, d, forte=False, scuro=False):
    bg = "background:#3F4641;color:#F6F2E9;" if scuro else ""
    return (f'<div class="node" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{bg}border:{5 if forte else 2}px solid '
            f'{C["ocra"] if forte else C["pietra"]}"><h3>{esc(t)}</h3><p>{esc(d)}</p></div>')


def freccia(x1, y1, x2, y2, colore="#4E574F"):
    return f'<x-connector x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" style="color:{colore}; border-width:4px"></x-connector>'


def costruisci(root: Path):
    sl = root / "project" / "slides"
    sl.mkdir(parents=True, exist_ok=True)
    ordine, sezioni = [], {}

    def salva(id_, html_, inizio=None):
        (sl / f"{id_}.html").write_text(html_)
        ordine.append(id_)
        if inizio:
            sezioni[f"s{len(sezioni) + 1}"] = {"description": inizio, "start": id_}

    def divisore(id_, titolo, sotto, nota):
        return sez(id_, True,
                   f'<img src="{G.FIGURA}" alt="Cerbero a quattro teste" width="760" height="714" style="position:absolute;left:1032px;top:183px">'
                   f'<div style="position:absolute;left:128px;top:380px;width:860px"><h1 style="margin-top:16px">{esc(titolo)}</h1><p style="margin-top:32px">{esc(sotto)}</p></div>', nota)

    rs = registro()
    per = defaultdict(list)
    for r in rs:
        per[r["versione"].split(".")[0]].append(r)

    # miglior robusto per generazione e round
    migl = defaultdict(dict)
    for r in rs:
        n = r["nota"]
        if n.startswith("generazione") and r["risultati"].get("robusto") is not None:
            M, g = r["versione"].split(".")[0], int(n.split()[1].rstrip(","))
            v = r["risultati"]["robusto"]
            if g not in migl[M] or v > migl[M][g][0]:
                migl[M][g] = (v, r["versione"], r["strategia"], r["risultati"])
    valid = {}
    for r in rs:                                   # per round, la validazione del campione (la migliore)
        if r["nota"].startswith("validazione"):
            M = r["versione"].split(".")[0]
            if M not in valid or r["risultati"]["robusto"] > valid[M]["risultati"]["robusto"]:
                valid[M] = r
    finali = defaultdict(list)
    for r in rs:
        if r["nota"].startswith("finale"):
            finali[r["versione"].split(".")[0]].append(r)
    n_prove = len(rs)
    n_mondi = sum(r["mondi"] for r in rs)

    # ------------------------------------------------------------------ apertura
    salva("cover", sez("cover", True,
        f'<img src="{G.EMBLEMA}" alt="Emblema CERbero: cerbero camuno a quattro teste" width="1752" height="1752" style="position:absolute;transform:translate(-50%, -50%);top:50%;left:50%;opacity:0.3;width:1752px;height:1752px">'
        '<div style="position:absolute;left:128px;top:300px;width:1664px;text-align:center">'
        '<h1 style="font-size:150px"><span class="o">IMPLEMENTA</span>ZIONE</h1>'
        '<h3 style="margin-top:24px;font-weight:600">Simulatore, strategia e test, combinazione dopo combinazione</h3>'
        '<p class="eyebrow" style="margin-top:80px">CER ARENA · EFFAI × GDG BRESCIA · TEAM CERBERO</p></div>',
        "Presentazione tecnica del simulatore cerarena/: architettura, strategia, ricerca e scala dei test. Generata da analisi/genera_slides_tecnica.py."), "Apertura")

    agenda = [("1", "Obiettivo e metodo"), ("2", "Il simulatore"), ("3", "La strategia"), ("4", "La ricerca"), ("5", "La scala dei test"), ("6", "I log del team vincitore"), ("7", "Arena grafica e qualità")]
    def riga(n, t):
        return f'<div style="display:flex;align-items:center;gap:32px;height:96px"><p class="big" style="font-size:72px;width:80px">{n}</p><h3 style="font-size:48px">{esc(t)}</h3></div>'
    colonna = lambda voci, x: f'<div style="position:absolute;left:{x}px;top:340px;width:840px;display:flex;flex-direction:column;gap:24px">{"".join(riga(n, t) for n, t in voci)}</div>'
    salva("agenda", sez("agenda", False, '<p class="eyebrow">PERCORSO</p><h2>Cosa vedremo</h2>'
        + colonna(agenda[:4], 128) + colonna(agenda[4:], 1000), "Sette capitoli."))

    # ------------------------------------------------------------------ 1. obiettivo e metodo
    salva("sez-metodo", divisore("sez-metodo", "Obiettivo e metodo", "Dal dopo-hackathon a una strategia deterministica robusta", "Capitolo 1."), "Obiettivo e metodo")
    def banda(i, t, testo, y, forte=False):
        return (f'<div class="card" style="position:absolute;left:128px;top:{y}px;width:1664px;height:152px;display:flex;flex-direction:row;align-items:center;gap:40px;padding:0 32px 0 24px;'
                f'border-left:12px solid {C["ocra"] if forte else C["pietra"]}">'
                f'<p class="big" style="font-size:88px;width:90px;text-align:center;flex:none">{i}</p>'
                f'<h3 style="font-size:40px;width:420px;flex:none">{esc(t)}</h3>'
                f'<p style="font-size:30px;line-height:1.35;flex:1">{testo}</p></div>')
    bande = [("Il punto di partenza", "L’hackathon è andato male: l’agente consegnato non è stato misurato su abbastanza mondi. Il suo codice resta com’era, come ricordo del lavoro di squadra."),
             ("L’obiettivo", "Una strategia deterministica guidata da un criterio intelligente: nessun modello generativo nel ciclo di decisione, risultati ripetibili e verificabili."),
             ("Il metodo", "Un simulatore con CER indipendenti, migliaia di mondi casuali, una ricerca evolutiva e un registro di ogni prova con versione e parametri.")]
    corpo = "".join(banda(i + 1, t, d, 340 + i * 180, forte=i == 2) for i, (t, d) in enumerate(bande))
    salva("problema", sez("problema", False, testa("1 · Obiettivo", "Ripartire da zero, con prove misurabili",
        "Le uniche fonti reali sono il regolamento e i log delle tre manche giocate.") + corpo
        + piede("docs/README-originale-effai.md, registrazioni/*.jsonl"), "Perché un simulatore."))
    pas = [("Dinamiche dai log", "Tre manche reali: prezzi, sole, membri, incentivo", "F0"), ("Motore del mondo", "Un turno alla volta, con le regole del regolamento", "F1"),
           ("Agenti e strategie", "Ogni CER è un agente separato, con il suo protocollo", "F2"), ("Batch e ricerca", "Mondi casuali, evoluzione, robustezza", "F3"),
           ("Registro versioni", "MAJOR.MINOR.PATCH con parametri e risultati", "F4"), ("Arena e documenti", "Replay, live, README, registro delle prove", "F5–F6")]
    larg, gap = 257, 24
    traccia = f'<div style="position:absolute;left:{128 + 40}px;top:{400 + 40 - 3}px;width:{1664 - 80}px;height:6px;background:{C["pietra"]};border-radius:3px"></div>'
    colonne = ""
    for i, (t, d, f) in enumerate(pas):
        x, forte = 128 + i * (larg + gap), i in (1, 3)
        colonne += (f'<p style="position:absolute;left:{x}px;top:{330}px;width:{larg}px;margin:0;font-size:26px;font-weight:700;letter-spacing:3px;color:{C["ocra_s"]}">{f}</p>'
                    f'<div class="big" style="position:absolute;left:{x}px;top:400px;width:80px;height:80px;border-radius:50%;box-sizing:border-box;display:flex;align-items:center;justify-content:center;'
                    f'font-size:48px;line-height:1;background:{C["ocra"] if forte else "#F6F2E9"};color:{"#1B1F1C" if forte else C["ocra_s"]};border:5px solid {C["ocra"] if forte else C["pietra"]}">{i + 1}</div>'
                    f'<div class="card" style="position:absolute;left:{x}px;top:520px;width:{larg}px;height:330px;padding:28px 24px;border-top:8px solid {C["ocra"] if forte else C["pietra"]}">'
                    f'<h3 style="font-size:36px">{esc(t)}</h3><p style="font-size:27px;line-height:1.35">{esc(d)}</p></div>')
    salva("metodo", sez("metodo", False, testa("1 · Metodo", "Sei fasi, dalla lettura dei log all’arena") + traccia + colonne
        + piede("Piano approvato: F0–F6. In ocra le due fasi su cui si regge il risultato: motore e ricerca"), "Le sei fasi del progetto."))

    # ------------------------------------------------------------------ 2. simulatore
    salva("sez-sim", divisore("sez-sim", "Il simulatore", "Pacchetto cerarena/: un mondo, N agenti, un punteggio", "Capitolo 2."), "Il simulatore")
    # flusso del protocollo: sei messaggi, tre dei quali si ripetono a ogni turno
    msg = [("agente", "hello", "L’agente si annuncia"), ("arena", "welcome · match_start", "Conferma e parametri della manche"),
           ("arena", "tick", "Osservazione propria del turno"), ("agente", "decision", "Le cinque leve della CER"),
           ("arena", "ack · tick_closed", "Conferma e chiusura del turno"), ("arena", "match_end", "Fine della manche")]
    w6, g6, y6, h6 = 237, 48, 340, 250

    def msg_nodo(i, chi, nome, desc):
        x = 128 + i * (w6 + g6)
        scuro = chi == "agente"
        stile = (f"background:#3F4641;color:#F6F2E9;border:2px solid #3F4641" if scuro else f'background:{C["calce"]};color:{C["ardesia"]};border:2px solid {C["pietra"]}')
        sotto = "#E9E1D2" if scuro else C["ocra_s"]
        return (f'<div style="position:absolute;left:{x}px;top:{y6}px;width:{w6}px;height:{h6}px;box-sizing:border-box;border-radius:16px;padding:20px 18px;{stile};'
                f'display:flex;flex-direction:column;gap:10px">'
                f'<p style="margin:0;font-size:20px;letter-spacing:3px;font-weight:700;color:{sotto}">{"DA AGENTE" if scuro else "DA ARENA"}</p>'
                f'<h3 style="font-size:32px;line-height:1.15">{esc(nome)}</h3>'
                f'<p style="margin:0;font-size:23px;line-height:1.3">{esc(desc)}</p></div>')
    riga1 = "".join(msg_nodo(i, *m) for i, m in enumerate(msg))
    riga1 += "".join(freccia(128 + i * (w6 + g6) + w6, y6 + h6 // 2, 128 + (i + 1) * (w6 + g6), y6 + h6 // 2) for i in range(5))
    # cornice del ciclo (tick, decision, ack · tick_closed) e freccia di ritorno
    xc0, xc1 = 128 + 2 * (w6 + g6), 128 + 4 * (w6 + g6) + w6
    riga1 += (f'<div style="position:absolute;left:{xc0 - 18}px;top:{y6 - 18}px;width:{xc1 - xc0 + 36}px;height:{h6 + 36 + 70}px;box-sizing:border-box;'
              f'border:3px dashed {C["ocra"]};border-radius:22px"></div>'
              f'<p style="position:absolute;left:{xc0}px;top:{y6 + h6 + 22}px;width:{xc1 - xc0}px;margin:0;text-align:center;font-size:26px;font-weight:700;color:{C["ocra_s"]}">'
              f'↺ si ripete a ogni turno, 25 volte per manche</p>')
    # dentro il turno dell'agente
    pas2 = [("Osservazione", "solo ciò che la CER vede di sé e del mercato"), ("Criterio", "regole deterministiche, senza modello generativo"),
            ("Cinque leve", "listino, permanenza, offerte, campagne, fondo sociale"), ("Decisione", "messaggio nel formato dell’Arena")]
    w4, g4, y4, h4 = 380, 48, 765, 130
    riga2 = lab(128, 716, "DENTRO IL TURNO DELL’AGENTE: DAL TICK ALLA DECISION", w=1200, align="left", colore=C["ocra_s"], bold=True, size=24)
    for i, (t, d) in enumerate(pas2):
        x = 128 + i * (w4 + g4)
        riga2 += nodo(x, y4, w4, h4, f"{i + 1} · {t}", d, forte=i == 1)
        if i < 3:
            riga2 += freccia(x + w4, y4 + h4 // 2, x + w4 + g4, y4 + h4 // 2)
    salva("architettura", sez("architettura", False, testa("2 · Architettura", "Il motore parla il protocollo dell’Arena",
        "Stessi messaggi dell’Arena vera: un agente scritto per il simulatore gira anche sull’Arena.") + riga1 + riga2
        + piede("cerarena/motore.py, cerarena/agenti.py"), "Architettura."))
    salva("mondo", sez("mondo", False, testa("2 · Il mondo", "Le regole del mondo vengono dai log") + tabella(
        ["Dinamica", "Valore"],
        [("Costo di gestione", "200 €/mese + circa 10 €/membro/anno"),
         ("Quota d’ingresso e acconto", "20 €/membro; 80% dell’incentivo"),
         ("Tariffa dell’incentivo", "0,195 €/kWh sotto circa 110 €/MWh, poi −0,00034 per €/MWh"),
         ("Partenza di ogni CER", "60 membri, cassa 2.500 €, fido 7.500 €"),
         ("Mercato", "circa 500 candidati a turno, a somma zero"),
         ("Offerte accettate", "circa 34% a 40–79 €"),
         ("Energia condivisa", "min(immissione, prelievo) ora per ora")], top=300, size=32)
        + piede("log delle tre manche giocate e regolamento dell’evento"), "Dinamiche ricavate dai log."))
    def cella(x, y, w, h, testo, size=24, bg=None, fg=None, bold=False, bordo=None, align="left", raggio=12):
        bg = bg or C["calce"]
        extra = f"color:{fg};" if fg else ""
        extra += f"border:{bordo};" if bordo else ""
        return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;box-sizing:border-box;border-radius:{raggio}px;background:{bg};{extra}'
                f'padding:12px 18px;display:flex;align-items:center;text-align:{align};font-size:{size}px;line-height:1.3;{"font-weight:700;" if bold else ""}">'
                f'<span style="width:100%">{testo}</span></div>')

    # ---- turno: matrice fasi x (riceve, regole, produce)
    fasi = [("1 · Decisioni", "listino, permanenza, offerte, campagne e fondo sociale di ogni CER", "il motore le valida contro i limiti del regolamento", "decisioni valide"),
            ("2 · Mercato", "campagne, offerte e permanenza decise dalle CER", "campagne assegnate all’asta; i membri scelgono per beneficio, fiducia e reputazione", "membri entrati, usciti, cambiati"),
            ("3 · Energia", "immissione e prelievo di ogni socio, ora per ora", "energia condivisa = min(immissione, prelievo) in ogni ora", "kWh condivisi per CER"),
            ("4 · Conti", "kWh condivisi, membri e tariffa dell’incentivo", "incentivo, acconti, premi, costi di gestione e fondo sociale", "cassa e indicatori aggiornati")]
    xs0, wc, gc = 128 + 190, 330, 38
    righe_t = [("RICEVE", 410, 120), ("REGOLE", 542, 170), ("PRODUCE", 724, 110)]
    corpo = ""
    for i, (t, r1, r2, r3) in enumerate(fasi):
        x = xs0 + i * (wc + gc)
        corpo += nodo(x, 300, wc, 90, t, "", forte=i in (1, 3)).replace("<p></p>", "")
        if i < 3:
            corpo += freccia(x + wc, 345, x + wc + gc, 345)
        corpo += cella(x, 410, wc, 120, r1) + cella(x, 542, wc, 170, r2, bg="#FFFFFF", bordo=f'2px solid {C["pietra"]}') + cella(x, 724, wc, 110, r3, bg="#3F4641", fg="#F6F2E9", bold=True)
    for nome, y, h in righe_t:
        corpo += f'<p style="position:absolute;left:128px;top:{y}px;width:176px;height:{h}px;margin:0;display:flex;align-items:center;font-size:24px;font-weight:700;letter-spacing:3px;color:{C["ocra_s"]}">{nome}</p>'
    corpo += cella(128, 852, 1664, 70, "<b>A fine anno</b> · conguaglio · soglia 55% · tetto ai premi per le imprese · sociale minimo 5% dell’incentivo", size=26, bg="#F1DDB8", bordo=f'2px solid {C["ocra"]}')
    salva("turno", sez("turno", False, testa("2 · Il motore", "Cosa succede in un turno") + corpo + piede("regolamento dell’evento; motore del simulatore"), "Il turno."))

    # ---- membri: formula di utilità e decisione
    termini = ["Beneficio economico relativo", "Fiducia nella CER", "Reputazione sociale", "Bonus delle offerte", "Rumore casuale"]
    corpo = ""
    for i, t in enumerate(termini):
        y = 300 + i * 68
        corpo += cella(128, y, 440, 56, t, size=26, bold=True)
        corpo += freccia(568, y + 28, 650, 300 + 2 * 68 + 28 + (i - 2) * 14)
    corpo += nodo(650, 330, 250, 190, "Utilità U", "somma dei cinque termini", forte=True)
    corpo += freccia(900, 390, 1000, 365) + freccia(900, 460, 1000, 505)
    corpo += nodo(1000, 300, 792, 130, "Candidato non ancora socio", "entra se U supera una soglia")
    corpo += nodo(1000, 440, 792, 130, "Socio già in una CER", "cambia solo se la differenza fra le utilità supera un margine")
    corpo += lab(128, 666, "COME SI RENDONO CREDIBILI I PARAMETRI", w=1200, align="left", colore=C["ocra_s"], bold=True, size=24)
    w3, g3 = 500, 82
    pas = [("Taratura sui log", "ricerca locale sui parametri: errore su traiettoria dei membri e incentivo maturato"),
           ("Parametri tarati", "il comportamento dei membri non è osservabile: restano stime, non fatti"),
           ("Più varianti", "più modelli plausibili dei membri; vale la strategia che regge su tutti")]
    for i, (t, d) in enumerate(pas):
        x = 128 + i * (w3 + g3)
        corpo += nodo(x, 712, w3, 150, f"{i + 1} · {t}", d, forte=i == 2)
        if i < 2:
            corpo += freccia(x + w3, 787, x + w3 + g3, 787)
    salva("membri", sez("membri", False, testa("2 · I membri", "Come un socio sceglie la CER") + corpo
        + piede("modello dei membri del simulatore, tarato sui log delle manche reali"), "Modello dei membri."))

    # ---- convalida: rigioco di una manche reale
    pas = [("Log reale", "mondo e decisioni pubbliche di una manche vera"), ("Rigioco", "il motore riceve lo stesso mondo e le stesse decisioni"),
           ("Risultato simulato", "energia condivisa, incentivo, membri"), ("Confronto", "simulato diviso reale, per ogni indicatore")]
    wn, gn = 360, 74.67
    corpo = ""
    for i, (t, d) in enumerate(pas):
        x = round(128 + i * (wn + gn))
        corpo += nodo(x, 300, wn, 130, t, d, forte=i == 3)
        if i < 3:
            corpo += freccia(x + wn, 365, x + wn + round(gn), 365)
    corpo += lab(128, 470, "ESITO SULLE DUE MANCHE REALI VISTE DALLA CER DEL TEAM VINCITORE", w=1200, align="left", colore=C["ocra_s"], bold=True, size=24)
    corpo += tabella(["Manche", "Incentivo simulato / reale", "Membri simulati / reali"],
                     [("Manche 1", "1,02", "117 / 203"), ("Manche 2", "2,18", "117 / 77")], w=860, top=515, left=128, size=26, fitta=False)
    corpo += cella(128, 795, 860, 100, "Gli errori hanno segno opposto: sull’incentivo la prima manche è quasi esatta, la seconda sovrastima. <b>Nessuna distorsione sistematica</b> in un solo verso.", size=24, bg="#F1DDB8", bordo=f'2px solid {C["ocra"]}')
    corpo += cella(1030, 515, 762, 160, "<b>✓ Cosa torna</b><br>Energia condivisa e incentivo della CER di cui si conoscono le decisioni.", size=25, bg="#DDE8DF", bordo=f'2px solid {C["valle"]}')
    corpo += cella(1030, 700, 762, 180, "<b>✕ Cosa no</b><br>Le altre CER: offerte e campagne non sono visibili nei log, quindi la loro crescita è sottostimata.", size=25, bg="#F2D9D2", bordo=f'2px solid {C["ossido"]}')
    salva("convalida", sez("convalida", False, testa("2 · Convalida", "Il motore rigioca le manche reali") + corpo
        + piede("log delle manche reali; confronto ripetibile dopo ogni ritaratura"), "Convalida sui log."))

    # ---- punteggio: pesi, normalizzazione, protezioni
    pesi = [("Economico", 40, "#3F4641", "#F6F2E9"), ("Sociale", 25, "#3F6B52", "#F6F2E9"), ("Incentivo", 20, "#D9902F", "#1B1F1C"), ("Soddisfazione", 15, "#A4432A", "#F6F2E9")]
    corpo = lab(128, 292, "PESO DEI QUATTRO INDICATORI NEL PUNTEGGIO", w=1200, align="left", colore=C["ocra_s"], bold=True, size=24)
    x = 128
    for nome, peso, bg, fg in pesi:
        w = round(1664 * peso / 100)
        corpo += (f'<div style="position:absolute;left:{x}px;top:326px;width:{w - 6}px;height:108px;box-sizing:border-box;border-radius:12px;background:{bg};color:{fg};'
                  f'display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;font-size:26px;line-height:1.1"><b class="big" style="font-size:46px;color:{fg}">{peso}%</b>{nome}</div>')
        x += w
    corpo += lab(128, 470, "OGNI INDICATORE È NORMALIZZATO SULLO STESSO MONDO:  (x − passivo) / (ragionevole − passivo)", w=1664, align="left", colore=C["ocra_s"], bold=True, size=24)
    y0, xa, xb, xe = 585, 300, 900, 1740
    corpo += f'<div style="position:absolute;left:{xa}px;top:{y0 - 3}px;width:{xe - xa}px;height:6px;background:{C["pietra"]};border-radius:3px"></div>'
    corpo += freccia(xe - 20, y0, xe + 24, y0)
    for xx, v, t, d in [(xa, "0", "bot passivo", "non fa nulla di utile"), (xb, "1", "bot ragionevole", "gioca in modo sensato")]:
        corpo += (f'<div class="big" style="position:absolute;left:{xx - 34}px;top:{y0 - 34}px;width:68px;height:68px;border-radius:50%;box-sizing:border-box;background:#F6F2E9;border:5px solid {C["pietra"]};'
                  f'display:flex;align-items:center;justify-content:center;font-size:36px;line-height:1">{v}</div>')
        corpo += lab(xx, y0 + 46, t, w=360, size=26, bold=True) + lab(xx, y0 + 82, d, w=360, size=22, colore=C["pietra"])
    corpo += lab((xb + xe) / 2, y0 - 70, "senza tetto: un valore oltre 1 batte il ragionevole, quanto più è alto tanto meglio", w=800, size=24, colore=C["ocra_s"], bold=True)
    corpo += nodo(128, 740, 810, 160, "Il rischio sul sociale", "Se i bot versano poco, il denominatore è piccolo e l’indicatore esplode. Riferimento fisso al 25% dell’incentivo; denominatore minimo 10%.")
    corpo += nodo(982, 740, 810, 160, "Plausibilità", "Sociale eccessivo o troppi membri: il punteggio vale al più 0. Un insolvente vale −0,5 e non supera mai 0.", forte=True)
    salva("punteggio", sez("punteggio", False, testa("2 · Il punteggio", "Quattro indicatori, normalizzati sullo stesso mondo") + corpo
        + piede("regolamento dell’evento; protezioni del simulatore"), "Punteggio."))

    # ------------------------------------------------------------------ 3. strategia
    salva("sez-str", divisore("sez-str", "La strategia", "Cinque leve, due famiglie di strategie", "Capitolo 3."), "La strategia")
    # ---- leve: pannello dei vincoli
    leve = [("Listino", "€/kWh in 6 fasce da 4 ore, per imprese e privati, in immissione e in prelievo", "0,30", "€/kWh", "massimo, per ogni fascia"),
            ("Permanenza", "€/mese chiesti ai soci, per categoria", "20", "€/mese", "massimo"),
            ("Offerte", "bonus a candidati precisi", "30 · 300", "offerte · €", "al massimo a turno · bonus massimo"),
            ("Campagne", "tipo di candidato, numero di contatti e puntata", "500 · 1–6", "contatti · €", "contatti al massimo · intervallo della puntata"),
            ("Fondo sociale", "€ versati alla comunità nel turno", "5%", "dell’incentivo", "minimo, da raggiungere a fine anno")]
    corpo = ""
    for i, (nome, desc, val, un, nota) in enumerate(leve):
        y = 300 + i * 114
        corpo += (f'<div style="position:absolute;left:128px;top:{y}px;width:330px;height:100px;box-sizing:border-box;border-radius:14px;background:#3F4641;color:#F6F2E9;'
                  f'display:flex;align-items:center;gap:20px;padding:0 24px"><b class="big" style="font-size:54px;color:{C["ocra"]}">{i + 1}</b><h3 style="font-size:36px">{esc(nome)}</h3></div>')
        corpo += cella(470, y, 740, 100, esc(desc), size=26)
        corpo += (f'<div style="position:absolute;left:1222px;top:{y}px;width:570px;height:100px;box-sizing:border-box;border-radius:14px;background:#F1DDB8;border:2px solid {C["ocra"]};'
                  f'display:flex;align-items:center;gap:20px;padding:0 22px"><b class="big" style="font-size:50px;color:{C["ocra_s"]};white-space:nowrap">{esc(val)}</b>'
                  f'<span style="font-size:22px;line-height:1.25"><b>{esc(un)}</b><br>{esc(nota)}</span></div>')
    corpo += lab(128, 878, "LE CINQUE LEVE FORMANO LA DECISIONE DEL TURNO; IL MOTORE LA CONTROLLA CONTRO QUESTI LIMITI", w=1664, align="left", colore=C["ocra_s"], bold=True, size=22)
    salva("leve", sez("leve", False, testa("3 · Le leve", "Cosa si può decidere a ogni turno") + corpo + piede("regolamento dell’evento"), "Le leve."))

    # ---- genoma: una scelta per colonna
    colonne = [("Listino", ["bilanciamento delle fasce", "piatto", "di mercato"], ("Modificatori", "budget dei premi · smorzamento · stagionale")),
               ("Permanenza", ["costante", "anticipata", "proporzionale al margine"], None),
               ("Reclutamento", ["campagne e offerte guidate dal valore marginale di ogni candidato"], None),
               ("Sociale e riserva", ["minimo", "proporzionale", "finale", "massimo"], ("Riserva", "di cassa, con uso del fido"))]
    wcol, gcol = 396, 26
    corpo = ""
    for i, (nome, scelte, extra) in enumerate(colonne):
        x = 128 + i * (wcol + gcol)
        corpo += (f'<div style="position:absolute;left:{x}px;top:300px;width:{wcol}px;height:70px;box-sizing:border-box;border-radius:14px 14px 0 0;background:#3F4641;color:#F6F2E9;'
                  f'display:flex;align-items:center;justify-content:center"><h3 style="font-size:36px">{esc(nome)}</h3></div>')
        corpo += f'<div style="position:absolute;left:{x}px;top:370px;width:{wcol}px;height:430px;box-sizing:border-box;border:2px solid #3F4641;border-top:none;border-radius:0 0 14px 14px;background:rgba(246,242,233,0.55)"></div>'
        y = 392
        for sc in scelte:
            h = 116 if len(sc) > 40 else 60
            corpo += cella(x + 18, y, wcol - 36, h, esc(sc), size=24, bg="#FFFFFF", bordo=f'2px solid {C["pietra"]}', raggio=30, align="center")
            y += h + 12
        if extra:
            corpo += (f'<div style="position:absolute;left:{x + 18}px;top:{y + 8}px;width:{wcol - 36}px;box-sizing:border-box;border:3px dashed {C["ocra"]};border-radius:14px;padding:12px 16px;text-align:center">'
                      f'<b style="font-size:24px;color:{C["ocra_s"]}">{esc(extra[0])}</b><br><span style="font-size:23px;line-height:1.3">{esc(extra[1])}</span></div>')
    corpo += nodo(128, 830, 1664, 80, "Il genoma sceglie una voce per colonna: da questa combinazione l’agente ricava le decisioni di ogni turno", "").replace("<p></p>", "")
    salva("genoma", sez("genoma", False, testa("3 · Famiglia a componenti", "Un genoma sceglie un componente per leva") + corpo + piede("strategie a componenti del simulatore"), "Il genoma a componenti."))

    # ---- manopole: quattro blocchi di regole
    pannelli = [("Listino", "0", "fasce in perdita", ["immissione notturna quasi gratis", "prelievo premiato nelle ore più produttive", "margine minimo su ogni fascia", "tetto ai premi per le imprese"]),
                ("Permanenza", "−2%", "al massimo a turno", ["quota fissa, quasi mai ridotta", "si riduce solo in emergenza di cassa"]),
                ("Reclutamento", "26–35", "offerte a turno", ["circa il 62% a candidati liberi", "sottrazione di soci solo a CER deboli", "campagne con puntata ridotta in modo adattivo"]),
                ("Sociale", "4", "passi, dal minimo alla rampa", ["versamento minimo", "due versamenti iniziali", "quota crescente nel tempo", "rampa finale, dentro un tetto annuo"])]
    wp, hp = 818, 268
    corpo = ""
    for i, (nome, hero, cap, regole) in enumerate(pannelli):
        x, y = 128 + (i % 2) * (wp + 28), 322 + (i // 2) * (hp + 20)
        corpo += (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{wp}px;height:{hp}px;box-sizing:border-box;border-radius:16px;background:{C["calce"]};border:2px solid {C["pietra"]};overflow:hidden">'
                  f'<div style="height:60px;background:#3F4641;color:#F6F2E9;display:flex;align-items:center;padding:0 24px"><h3 style="font-size:34px">{esc(nome)}</h3></div>'
                  f'<div style="display:flex;height:{hp - 60}px">'
                  f'<div style="width:270px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;background:#F1DDB8;border-right:2px solid {C["ocra"]};text-align:center;padding:0 12px">'
                  f'<b class="big" style="font-size:66px;color:{C["ocra_s"]}">{esc(hero)}</b><span style="font-size:22px;line-height:1.2">{esc(cap)}</span></div>'
                  f'<ul style="margin:0;padding:0 24px 0 34px;display:flex;flex-direction:column;justify-content:center;gap:8px;font-size:24px;line-height:1.2;flex:1">'
                  + "".join(f"<li>{esc(r)}</li>" for r in regole) + '</ul></div></div>')
    salva("manopole", sez("manopole", False, testa("3 · Famiglia a manopole", "Una strategia deterministica con circa 50 costanti",
        "Ricostruita dalla parte deterministica dell’agente del team vincitore; ogni costante si muta nella ricerca.") + corpo
        + piede("analisi della strategia del team vincitore"), "Famiglia a manopole."))

    # ---- ricostruzione: cosa si è ripreso e cosa no
    corpo = (f'<div style="position:absolute;left:128px;top:300px;width:760px;height:440px;box-sizing:border-box;border:3px dashed {C["pietra"]};border-radius:20px"></div>'
             + lab(148, 312, "AGENTE DEL TEAM VINCITORE", w=700, align="left", colore=C["pietra"], bold=True, size=22)
             + cella(152, 356, 712, 170, "<b>Parte deterministica</b><br>costanti e regole su listino, permanenza, offerte, campagne, fondo sociale e soglia 55%", size=26, bg="#DDE8DF", bordo=f'2px solid {C["valle"]}')
             + cella(152, 548, 712, 170, "<b>Parte con modello generativo</b><br>regola solo cinque manopole; in più, una discesa del gradiente a 18 passi sul listino", size=26, bg="#F2D9D2", bordo=f'2px solid {C["ossido"]}')
             + freccia(888, 441, 1010, 441, C["valle"]) + freccia(888, 633, 1010, 633, C["ossido"])
             + nodo(1010, 356, 782, 170, "Ricostruita nel simulatore", "la strategia a manopole, con le stesse costanti e gli stessi vincoli", forte=True)
             + nodo(1010, 548, 782, 170, "Non copiata", "sostituita da un punto di partenza con gli stessi vincoli; la ricerca lo affina")
             + cella(128, 775, 1664, 120, "<b>Cautela</b> · gli esiti della finale non sono noti e i punteggi dichiarati dal team non si possono verificare. Il codice originale è stato solo letto, mai eseguito.",
                     size=26, bg="#F1DDB8", bordo=f'3px solid {C["ocra"]}'))
    salva("ricostruzione", sez("ricostruzione", False, testa("3 · La ricostruzione", "Ciò che si è ripreso e ciò che no") + corpo
        + piede("analisi del codice del team vincitore, in sola lettura"), "Come è stata ricostruita."))

    # ------------------------------------------------------------------ helper grafici (div assoluti, coordinate della slide)
    n2 = lambda v, d=2: f"{v:.{d}f}".replace(".", ",")

    def stack(x, y, w, h, parti, cap_size=20):
        """Barra orizzontale a segmenti (didascalia, percentuale, sfondo, testo)."""
        out, xx, tot = "", x, sum(p for _, p, _, _ in parti)
        for cap, pc, bg, fg in parti:
            sw = w * pc / tot
            out += (f'<div style="position:absolute;left:{xx:.0f}px;top:{y}px;width:{sw - 3:.0f}px;height:{h}px;box-sizing:border-box;border-radius:8px;background:{bg};color:{fg};'
                    f'display:flex;align-items:center;justify-content:center;font-size:{24 if sw > 90 else 17}px;font-weight:700;white-space:nowrap">{pc}%</div>')
            out += lab(xx + sw / 2, y + h + 8, cap, w=int(max(sw, 100)), size=cap_size, colore=C["pietra"])
            xx += sw
        return out

    def barh(x, y, w, voci, vmax, evid=None, riga=62, lw=340, fmt=None, colori=None):
        """Barre orizzontali: voci = [(nome, valore)]; la barra evidenziata è in ocra scuro."""
        fmt = fmt or n2
        out, tw = "", w - lw - 110
        for i, (nome, v) in enumerate(voci):
            yy = y + i * riga
            ev = nome == evid
            col = (colori or {}).get(nome) or (C["ossido"] if ev else C["chiaro"])
            lw_ = max(4, tw * v / vmax)
            out += (f'<p style="position:absolute;left:{x}px;top:{yy}px;width:{lw - 16}px;height:{riga - 12}px;margin:0;display:flex;align-items:center;justify-content:flex-end;'
                    f'text-align:right;font-size:24px;line-height:1.15;{"font-weight:700;" if ev else ""}">{esc(nome)}</p>')
            out += f'<div style="position:absolute;left:{x + lw}px;top:{yy + 4}px;width:{lw_:.0f}px;height:{riga - 20}px;border-radius:6px;background:{col}"></div>'
            out += (f'<p style="position:absolute;left:{x + lw + lw_ + 12:.0f}px;top:{yy}px;height:{riga - 12}px;margin:0;display:flex;align-items:center;font-size:26px;font-weight:700">{fmt(v)}</p>')
        return out

    def scheda(x, y, w, h, titolo, testo, size=26, bg=None, accento=None, titolo_size=34):
        bg = bg or C["calce"]
        bordo = f"border-left:12px solid {accento};" if accento else ""
        return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;box-sizing:border-box;border-radius:16px;background:{bg};{bordo}padding:18px 26px;'
                f'display:flex;flex-direction:column;gap:10px;justify-content:center"><h3 style="font-size:{titolo_size}px">{titolo}</h3>'
                f'<p style="margin:0;font-size:{size}px;line-height:1.3">{testo}</p></div>')

    def par(x, y, w, testo, size=23, colore=None, bold=False, align="left"):
        return (f'<p style="position:absolute;left:{x}px;top:{y}px;width:{w}px;margin:0;font-size:{size}px;line-height:1.3;text-align:{align};'
                f'{"font-weight:700;" if bold else ""}{"color:" + colore + ";" if colore else ""}">{testo}</p>')

    def tessera(x, y, w, h, valore, etichetta, vsize=64, bg=None, fg=None, bordo=None):
        bg = bg or C["calce"]
        fg = fg or C["ocra_s"]
        b = f"border:2px solid {bordo};" if bordo else ""
        return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;box-sizing:border-box;border-radius:16px;background:{bg};{b}'
                f'display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;text-align:center;padding:0 8px">'
                f'<b class="big" style="font-size:{vsize}px;line-height:1;color:{fg}">{valore}</b><span style="font-size:22px;line-height:1.2">{etichetta}</span></div>')

    def pillola(x, y, h, lab_, val, size=22):
        w = int((len(lab_) + len(val)) * size * 0.56 + 48)
        return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;box-sizing:border-box;border-radius:{h // 2}px;background:#F1DDB8;border:2px solid {C["ocra"]};'
                f'display:flex;align-items:center;justify-content:center;font-size:{size}px;white-space:nowrap"><b>{esc(lab_)}</b>&nbsp;{esc(val)}</div>'), w

    # ------------------------------------------------------------------ 4. ricerca
    salva("sez-ric", divisore("sez-ric", "La ricerca", "Migliaia di mondi, una strategia che regge", "Capitolo 4."), "La ricerca")

    corpo = nodo(128, 300, 1664, 100, "Seed del mondo", "prezzi, sole, eventi e candidati vengono dal seed; tutto il resto si estrae a ogni prova", forte=True)
    px_, py_ = [128, 692, 1256], [425, 655]
    pw, ph = 536, 215
    box = lambda x, y, t: f'<div style="position:absolute;left:{x}px;top:{y}px;width:{pw}px;height:{ph}px;box-sizing:border-box;border-radius:16px;background:{C["calce"]};padding:16px 22px"><h3 style="font-size:30px">{esc(t)}</h3></div>'
    # 1 numero di CER
    corpo += box(px_[0], py_[0], "Numero di CER") + stack(px_[0] + 22, py_[0] + 76, pw - 44, 56, [("9", 50, "#3F4641", "#F6F2E9"), ("7–8", 10, C["chiaro"], C["ardesia"]), ("10–15", 30, C["ocra"], C["ardesia"]), ("16–21", 10, C["ossido"], "#F6F2E9")])
    # 2 avversari
    corpo += box(px_[1], py_[0], "Avversari") + stack(px_[1] + 22, py_[0] + 76, pw - 44, 56, [("strategie casuali", 60, "#3F4641", "#F6F2E9"), ("archetipi", 40, C["ocra"], C["ardesia"])], cap_size=22)
    # 3 tetto imprese
    xt, wt = px_[2] + 22, pw - 44
    corpo += box(px_[2], py_[0], "Tetto premi alle imprese")
    corpo += (f'<div style="position:absolute;left:{xt}px;top:{py_[0] + 96}px;width:{wt}px;height:16px;border-radius:8px;background:{C["chiaro"]}"></div>'
              f'<div style="position:absolute;left:{xt + wt * 0.30:.0f}px;top:{py_[0] + 88}px;width:{wt * 0.20:.0f}px;height:32px;border-radius:8px;background:{C["ocra"]}"></div>'
              + lab(xt, py_[0] + 128, "0%", w=60, align="left", size=20, colore=C["pietra"]) + lab(xt + wt, py_[0] + 128, "100% dell’incentivo", w=200, align="right", size=20, colore=C["pietra"])
              + lab(xt + wt * 0.40, py_[0] + 56, "30–50% per mondo", w=260, size=22, bold=True, colore=C["ocra_s"])
              + lab(xt, py_[0] + 164, "non identificabile dai log", w=wt, align="left", size=22, colore=C["pietra"]))
    # 4 permanenza minima
    corpo += box(px_[0], py_[1], "Permanenza minima")
    for k, g in enumerate(["30", "60"]):
        corpo += tessera(px_[0] + 22 + k * 250, py_[1] + 70, 232, 120, g, "giorni", vsize=56, bg="#F1DDB8", bordo=C["ocra"])
    corpo += lab(px_[0] + 22 + 241, py_[1] + 196, "una delle due per mondo", w=300, size=20, colore=C["pietra"]) if False else ""
    # 5 variante dei membri
    corpo += box(px_[1], py_[1], "Variante dei membri")
    for k, nm in enumerate(["base", "fedeli", "freddi", "sensibili al prezzo", "volatili"]):
        col_, row_ = k % 3, k // 3
        wpill = [120, 130, 130][col_] if row_ == 0 else [260, 140][col_] if col_ < 2 else 0
        if row_ == 0:
            x_ = px_[1] + 22 + sum([120, 130, 130][:col_]) + col_ * 12
        else:
            x_ = px_[1] + 22 + sum([260, 140][:col_]) + col_ * 12
        corpo += cella(x_, py_[1] + 66 + row_ * 56, wpill, 48, esc(nm), size=21, bg="#FFFFFF", bordo=f'2px solid {C["pietra"]}', align="center", raggio=25)
    corpo += lab(px_[1] + 22, py_[1] + 178, "la strategia vale se regge su tutte", w=pw - 44, align="left", size=22, colore=C["pietra"])
    # 6 riferimento sociale
    corpo += box(px_[2], py_[1], "Riferimento sociale") + tessera(px_[2] + 22, py_[1] + 66, 200, 130, "25%", "fisso", vsize=60, bg="#F1DDB8", bordo=C["ocra"])
    corpo += par(px_[2] + 244, py_[1] + 70, 270, "dell’incentivo, uguale in ogni mondo e indipendente dai bot", size=22)
    salva("scenari", sez("scenari", False, testa("4 · Mondi casuali", "Ogni prova cambia tutto, tranne la regola") + corpo + piede("generatore di scenari del simulatore"), "Scenari."))

    # ---- ricerca evolutiva: ciclo di una generazione
    wn, gn = 380, 48
    ev = [("1 · Popolazione", "circa 20 strategie, con il campione precedente e la strategia a manopole", False),
          ("2 · Valutazione", "ognuna su 200 mondi casuali; un processo per core", False),
          ("3 · Classifica", "per obiettivo robusto", False),
          ("4 · Nuova generazione", "l’élite resta; il resto nasce da mutazione, incrocio e individui casuali", True)]
    corpo = ""
    for i, (t, d, f) in enumerate(ev):
        x = 128 + i * (wn + gn)
        corpo += nodo(x, 300, wn, 160, t, d, forte=f)
        if i < 3:
            corpo += freccia(x + wn, 380, x + wn + gn, 380)
    xl, xr = 128 + wn // 2, 128 + 3 * (wn + gn) + wn // 2
    corpo += (f'<div style="position:absolute;left:{xl}px;top:462px;width:{xr - xl}px;height:36px;box-sizing:border-box;border:4px solid {C["ocra"]};border-top:none;border-radius:0 0 18px 18px"></div>'
              f'<p style="position:absolute;left:{xl - 12}px;top:452px;margin:0;font-size:26px;line-height:1;color:{C["ocra"]}">▲</p>'
              + lab((xl + xr) / 2, 506, "ripete per 10 generazioni", w=500, size=24, colore=C["ocra_s"], bold=True))
    corpo += cella(128, 556, 1664, 84, "<b>Obiettivo robusto</b> = 0,7 · media + 0,3 · peggior variante dei membri: premia la strategia che regge anche nel modello più sfavorevole.", size=26, bg="#F1DDB8", bordo=f'2px solid {C["ocra"]}')
    corpo += lab(128, 664, "TRE INSIEMI DI MONDI, MAI MESCOLATI", w=900, align="left", size=22, colore=C["ocra_s"], bold=True)
    insiemi = [("Ricerca", 200, "ogni generazione", "seed 20000+"), ("Finale", 2000, "i 5 migliori candidati", "seed 40000+"), ("Validazione", 1000, "il campione, su mondi mai visti", "seed 60000+")]
    for i, (nome, nm, uso, seed) in enumerate(insiemi):
        y = 704 + i * 70
        wb = max(10, nm * 0.3)
        corpo += cella(128, y, 380, 58, f"<b>{nome}</b> · {nm:,} mondi".replace(",", "."), size=24, bg="#3F4641", fg="#F6F2E9")
        corpo += f'<div style="position:absolute;left:530px;top:{y + 8}px;width:{wb:.0f}px;height:42px;border-radius:8px;background:{C["ocra"]}"></div>'
        corpo += lab(530 + wb + 14, y + 12, f"{seed} · {uso}", w=800, align="left", size=24, colore=C["ardesia"])
    salva("evoluzione", sez("evoluzione", False, testa("4 · Ricerca evolutiva", "Selezione, mutazione, incrocio, individui casuali") + corpo + piede("ricerca evolutiva del simulatore"), "La ricerca evolutiva."))

    # ---- versioni: anatomia di un numero di versione e riga del registro
    parti_v = [("MAJOR", "5", "regole del punteggio o catalogo di strategie: i punteggi di MAJOR diversi non si confrontano"),
               ("MINOR", "9", "generazione della ricerca; le ablazioni usano un MINOR dedicato"),
               ("PATCH", "4", "individuo della generazione")]
    corpo = ""
    for i, (nm, num, d) in enumerate(parti_v):
        x = 128 + i * 340
        corpo += f'<p style="position:absolute;left:{x}px;top:296px;width:300px;margin:0;text-align:center;font-size:24px;font-weight:700;letter-spacing:3px;color:{C["ocra_s"]}">{nm}</p>'
        corpo += cella(x, 336, 300, 150, f'<span class="big" style="font-size:110px;line-height:1;color:{"#F6F2E9" if i == 0 else C["ocra_s"]}">{num}</span>', bg="#3F4641" if i == 0 else C["calce"], fg="#F6F2E9" if i == 0 else C["ardesia"], align="center", bordo=f'3px solid {C["ocra"]}' if i == 0 else None)
        corpo += cella(x, 502, 300, 210, esc(d), size=23, bg=C["calce"])
        if i < 2:
            corpo += f'<p class="big" style="position:absolute;left:{x + 300}px;top:380px;width:40px;margin:0;text-align:center;font-size:80px;line-height:1">.</p>'
    corpo += cella(128, 740, 980, 150, f"<b>Registro append-only</b><br>{n_prove:,} prove su {n_mondi:,} mondi in totale".replace(",", ".") + " · nessuna riga viene mai riscritta", size=26, bg="#F1DDB8", bordo=f'2px solid {C["ocra"]}')
    campi = ["versione", "strategia", "parametri + hash", "motore", "varianti dei membri", "avversari", "mondi", "risultati", "nota", "data"]
    corpo += (f'<div style="position:absolute;left:1140px;top:296px;width:652px;height:594px;box-sizing:border-box;border-radius:16px;background:#1B1D1C;color:#E9E1D2;padding:24px 28px">'
              f'<p style="margin:0 0 14px 0;font-size:22px;letter-spacing:3px;font-weight:700;color:{C["ocra"]}">UNA RIGA DEL REGISTRO</p>'
              + "".join(f'<p style="margin:0;font-family:ui-monospace,Menlo,monospace;font-size:26px;line-height:1.75"><span style="color:{C["ocra"]}">"{c}"</span>: …</p>' for c in campi) + '</div>')
    salva("versioni", sez("versioni", False, testa("4 · Versioni", "MAJOR.MINOR.PATCH, una riga per ogni prova") + corpo + piede("registro delle prove del simulatore"), "Versioni e registro."))

    # ------------------------------------------------------------------ 5. scala dei test
    salva("sez-test", divisore("sez-test", "La scala dei test", "Round dopo round: cosa cambia, cosa si scopre", "Capitolo 5."), "La scala dei test")
    cap = {"0": "Archetipi e prime ricerche; punteggio con tetto 2 per indicatore", "1": "Riferimento sociale fisso al 25%, nessun tetto, limiti 30% e 250 membri",
           "2": "Limite sociale 20%, insolvenza −0,5, partenza dal campione del round 1", "3": "Tetto imprese 30–50% per mondo; interrotto alla generazione 6",
           "4": "Limite sociale 30%; partenza dalla strategia a manopole", "5": "Limiti 400 membri e 40% sociale; modello dei membri ritarato"}
    corpo = ""
    for x, w, t in [(128, 80, "ROUND"), (230, 640, "COSA CAMBIA"), (900, 500, "VALIDAZIONE · OBIETTIVO ROBUSTO"), (1450, 160, "VITTORIE"), (1630, 162, "FUORI INT.")]:
        corpo += lab(x, 290, t, w=w, align="left", size=20, colore=C["ocra_s"], bold=True)
    for i, M in enumerate("012345"):
        y = 322 + i * 92
        v = valid.get(M)
        ult = M == "5"
        corpo += (f'<div class="big" style="position:absolute;left:128px;top:{y}px;width:80px;height:80px;border-radius:50%;box-sizing:border-box;background:{C["ocra"] if ult else "#F6F2E9"};'
                  f'border:5px solid {C["ocra"] if ult else C["pietra"]};display:flex;align-items:center;justify-content:center;font-size:44px;line-height:1">{M}</div>')
        corpo += cella(230, y, 640, 80, esc(cap[M]), size=22)
        if v:
            r_ = v["risultati"]
            wb = 420 * r_["robusto"] / 3.3
            corpo += f'<div style="position:absolute;left:900px;top:{y + 14}px;width:{wb:.0f}px;height:52px;border-radius:8px;background:{C["ossido"] if ult else C["chiaro"]}"></div>'
            corpo += f'<p style="position:absolute;left:{900 + wb + 12:.0f}px;top:{y}px;height:80px;margin:0;display:flex;align-items:center;font-size:30px;font-weight:700">{sg(r_["robusto"])}</p>'
            corpo += cella(1450, y, 160, 80, pct(r_["vittorie"]), size=28, bold=True, align="center", bg="#DDE8DF")
            corpo += cella(1630, y, 162, 80, pct(r_.get("fuori_intervallo", 0)) if "fuori_intervallo" in r_ else "—", size=28, bold=True, align="center", bg="#F1DDB8")
        else:
            corpo += lab(900, y + 22, "interrotto: nessuna validazione", w=500, align="left", size=26, colore=C["pietra"])
    corpo += lab(128, 886, "I punteggi di round diversi non sono confrontabili: cambiano le regole di plausibilità.", w=1664, align="left", size=22, colore=C["pietra"])
    salva("scala", sez("scala", False, testa("5 · La scala", "Sei regole del gioco, una validazione per ciascuna") + corpo
        + piede("registro delle prove; validazione su 1.000 mondi nuovi"), "Scala dei round."))

    # grafico: miglior robusto per generazione
    cols = {"0": C["chiaro"], "1": C["pietra"], "2": C["valle"], "4": C["ocra"], "5": C["ossido"]}
    serie, et = [], {}
    for M in "01245":
        vals = [migl[M].get(g, (None,))[0] for g in range(10)]
        serie.append((vals, cols[M], 5 if M == "5" else 3, False, True, f"Round {M}"))
    gx = grafico_linee(128, 330, 1250, 560, serie, [""] * 10, 3.5, lambda v: sg(v, 1), ticks=7, ml=100, mr=30)
    leg = "".join(f'<div style="position:absolute;left:1430px;top:{360 + i * 70}px;width:380px;display:flex;align-items:center;gap:16px">'
                  f'<x-shape kind="rounded" style="background:{cols[M]};width:60px;height:14px"></x-shape><p style="font-size:26px">Round {M}</p></div>' for i, M in enumerate("01245"))
    salva("progresso", sez("progresso", False, testa("5 · Il miglioramento", "Il migliore di ogni generazione, round dopo round",
        "Ogni round riparte più in alto perché eredita il campione precedente; dentro il round la ricerca sale a gradini.") + gx
        + lab(753, 900, "generazione della ricerca (0–9)", w=500, colore=C["pietra"]) + leg
        + f'<p style="position:absolute;left:1430px;top:700px;width:380px;font-size:24px;line-height:1.3;color:{C["pietra"]}">Il round 3 non è nel grafico: è stato interrotto alla generazione 6.</p>'
        + piede("registro delle prove; obiettivo robusto sui 200 mondi di ricerca"), "Grafico del migliore per generazione."))

    regole_round = {"0": [("Punteggio", "tetto 2 per indicatore"), ("Ricerca", "6 generazioni × 16 strategie")],
                    "1": [("Tetto punteggio", "nessuno"), ("Riferimento sociale", "25%"), ("Limite sociale", "30%"), ("Limite membri", "250")],
                    "2": [("Limite sociale", "20%"), ("Insolvenza", "−0,5"), ("Partenza", "campione round 1")],
                    "3": [("Tetto imprese", "30–50% per mondo"), ("Nuova famiglia", "strategia a manopole"), ("Esito", "interrotto alla generazione 6")],
                    "4": [("Limite sociale", "30%"), ("Partenza", "strategia a manopole + campioni")],
                    "5": [("Limite membri", "400"), ("Limite sociale", "40%"), ("Modello dei membri", "ritarato su 5 traiettorie")]}

    def scheda_round(id_, M, titolo, sotto, cosa, trovato):
        v = valid.get(M)
        corpo = lab(128, 304, "REGOLE DEL ROUND", w=400, align="left", size=20, colore=C["ocra_s"], bold=True)
        x = 128
        for l_, val in regole_round[M]:
            p_, w_ = pillola(x, 334, 54, l_, val)
            corpo += p_
            x += w_ + 14
        if v:
            r_ = v["risultati"]
            corpo += lab(128, 420, "VALIDAZIONE SU 1.000 MONDI NUOVI", w=560, align="left", size=20, colore=C["ocra_s"], bold=True)
            corpo += tessera(128, 454, 560, 206, sg(r_["robusto"]), "obiettivo robusto", vsize=110, bg="#F1DDB8", bordo=C["ocra"])
            tw = (560 - 2 * 16) // 3
            corpo += tessera(128, 678, tw, 168, pct(r_["vittorie"]), "vittorie", vsize=52, bg="#DDE8DF", fg=C["valle"], bordo=C["valle"])
            corpo += tessera(128 + tw + 16, 678, tw, 168, pct(r_["insolvenze"]), "insolvenze", vsize=52, bg="#F2D9D2", fg=C["ossido"], bordo=C["ossido"])
            corpo += tessera(128 + 2 * (tw + 16), 678, tw, 168, pct(r_.get("fuori_intervallo", 0)) if "fuori_intervallo" in r_ else "—", "fuori intervallo", vsize=52)
        else:
            corpo += tessera(128, 454, 560, 392, "Interrotto", "nessuna validazione: il round è stato fermato", vsize=64, bg=C["calce"])
        corpo += scheda(730, 410, 1062, 180, "Cosa si è cambiato", cosa, size=25, accento=C["pietra"], titolo_size=32)
        corpo += freccia(1261, 594, 1261, 640)
        corpo += scheda(730, 646, 1062, 270, "Cosa si è scoperto", trovato, size=25, accento=C["ocra"], titolo_size=32, bg="#F1DDB8")
        salva(id_, sez(id_, False, testa(f"5 · Round {M}", titolo, sotto) + corpo + piede("registro delle prove; validazione su 1.000 mondi nuovi"), f"Round {M}."))

    scheda_round("r0", "0", "Round 0: archetipi e prime ricerche", "Punteggio con tetto 2 per indicatore, 6 generazioni da 16 strategie.",
                 "Archetipi (passiva, prudente, aggressiva, sociale, reclutatrice) più strategie casuali; ablazione per leva sul vincitore.",
                 "Il sociale pesava troppo: con il tetto a 2 gli indicatori si compensavano e dominava il sociale. Tolto il tetto e fissato il riferimento sociale al 25%.")
    scheda_round("r1", "1", "Round 1: nessun tetto, riferimento fisso", "10 generazioni da 20 strategie su 200 mondi.",
                 "Riferimento sociale fisso al 25% dell’incentivo, niente tetto, limiti di plausibilità 30% di sociale e 250 membri.",
                 "Il campione sembrava ottimo ma era fuori scala: sociale 23,5% dell’incentivo, 152 membri, 30% di insolvenze nei mondi a 9 CER. La ricerca aveva trovato il punto debole delle regole, non una buona strategia.")
    scheda_round("r2", "2", "Round 2: la strategia diventa credibile", "Limite sociale al 20%, insolvenza penalizzata a −0,5.",
                 "Partenza dal campione del round 1, con regole più severe sul sociale e sull’insolvenza.",
                 "Insolvenze scese al 4% e fuori intervallo al 9%. Struttura: listino a bilanciamento, permanenza proporzionale, offerte ai liberi, sociale proporzionale, riserva di cassa.")
    scheda_round("r3", "3", "Round 3: il tetto alle imprese diventa incertezza", "Il tetto premi alle imprese non è nei log: si estrae fra 30% e 50% per mondo.",
                 "Tetto alle imprese per mondo; la strategia a manopole entra nella popolazione e viene confrontata con i campioni.",
                 "Con le vecchie regole la strategia a manopole aveva 43% di insolvenze: pagava circa il 40% dell’incentivo alle imprese e subiva la restituzione doppia a fine anno. Con il tetto variabile scende al 4%. Round interrotto per alzare il limite sociale.")
    scheda_round("r4", "4", "Round 4: la strategia a manopole, ritoccata", "Limite sociale al 30%: in una CER tutto ruota attorno alla comunità.",
                 "Limite sociale da 20% a 30% e partenza dalla strategia a manopole, dal campione del round 2 e dal migliore parziale del round 3.",
                 "La ricerca ha ritoccato le costanti: margine minimo del listino più basso, fino a 35 offerte a turno, sociale minimo al 7,7%. Il campione tocca il limite del 30% solo in 2 mondi su 40.")
    scheda_round("r5", "5", "Round 5: limiti ricavati dai log del team", "400 membri e 40% di sociale; modello dei membri ritarato su 5 traiettorie reali.",
                 "Limiti di plausibilità alzati ai valori osservati nelle manche reali del team vincitore, e parametri dei membri ritarati con le sue due manche in comune con le nostre.",
                 "Il campione è ancora una variante della strategia a manopole: sociale mediano 24% dell’incentivo (massimo 27% su 40 mondi), membri mediani 220 (90° percentile 364). Il limite del 40% non pesa; i limiti larghi favoriscono la strategia che versa molto e recluta molto.")

    # ablazioni
    ab0 = {r["strategia"].replace("ablazione: ", ""): r["risultati"] for r in rs if r["versione"].startswith("0.9.") and r["mondi"] == 300}
    voci = [(k.replace("sociale proporzionale 10%", "sociale 10%"), round(v["media_cap"], 2)) for k, v in ab0.items()]
    voci = sorted(voci, key=lambda x: -x[1])
    ab_html = barh(128, 340, 1100, voci, 1.5, evid="completo", riga=66, lw=320)
    salva("ablaz-r1", sez("ablaz-r1", False, testa("5 · Ablazione", "Quali leve contano nel campione del round 1",
        "Si neutralizza una leva alla volta su 300 mondi: più si perde, più la leva pesa.") + ab_html
        + scheda(1290, 340, 502, 360, "Lettura", f'Senza listino il punteggio crolla da {voci[0][1]} a {dict(voci)["senza listino"]}; senza sociale a {dict(voci)["senza sociale"]}; senza reclutamento a {dict(voci)["senza reclutamento"]}. Permanenza e riserva pesano poco.', size=26, accento=C["ocra"], bg="#F1DDB8")
        + piede("registro delle prove, versioni 0.9.x (300 mondi)"), "Ablazione del campione del round 1."))
    ab4 = [r for r in rs if r["nota"] == "ablazione del campione round 4"]
    voci4 = [(r["strategia"].replace("ablazione: ", ""), r["risultati"]["media_cap"]) for r in ab4]
    d4 = dict(voci4)
    corpo = lab(128, 330, "OBIETTIVO SU 300 MONDI", w=600, align="left", size=20, colore=C["ocra_s"], bold=True)
    colori4 = {n: (C["ossido"] if n == "completo" else (C["ocra"] if v < d4["completo"] - 0.4 else C["chiaro"])) for n, v in voci4}
    corpo += barh(128, 362, 1130, voci4, 2.2, evid="completo", riga=52, lw=420, colori=colori4)
    corpo += scheda(1290, 362, 502, 230, "Contano", f'Senza offerte l’obiettivo scende da {n2(d4["completo"])} a {n2(d4["senza offerte"])}; con il sociale solo al minimo a {n2(d4["sociale solo al minimo"])}.', size=25, accento=C["ocra"], bg="#F1DDB8")
    corpo += scheda(1290, 612, 502, 230, "Non contano", f'Senza campagne ({n2(d4["senza campagne"])}) o con la permanenza ai valori di partenza ({n2(d4["permanenza: valori di partenza"])}) l’obiettivo non cala. La ricerca ha lavorato soprattutto sul listino.', size=25, accento=C["pietra"])
    corpo += lab(128, 846, "In ocra le righe che perdono più di 0,4 punti rispetto al campione completo.", w=1100, align="left", size=22, colore=C["pietra"])
    salva("ablaz-r4", sez("ablaz-r4", False, testa("5 · Ablazione del campione del round 4", "Contano offerte e sociale",
        "Leve spente o riportate ai valori di partenza della ricerca, su 300 mondi.") + corpo
        + piede("registro delle prove, ablazione del campione del round 4 (300 mondi)"), "Ablazione del campione del round 4."))

    # confronti con la strategia di riferimento
    c_old = {r["strategia"]: r for r in rs if r["versione"].startswith("3.0.") and r["nota"].startswith("confronto")}
    c_new = [r for r in rs if r["versione"].startswith("3.99.") and "2026-12-22T22:30" <= r["ts"] < "2026-12-23"]
    c_fin = [r for r in rs if r["versione"].startswith("3.99.") and r["ts"] >= "2026-12-23"]
    c_mid = [r for r in rs if r["versione"].startswith("3.99.") and "2026-12-22T17:00" <= r["ts"] < "2026-12-22T22:00"]
    nome_s = lambda s: "Strategia a manopole" if s in ("manopole",) else s.replace("campione", "Campione round ")
    t1 = [("Strategia a manopole", c_old["manopole"]["risultati"]), ("Campione round 1", c_old["campione1"]["risultati"])]
    t2 = [(nome_s(r["strategia"]), r["risultati"]) for r in c_mid]
    t3 = [(nome_s(r["strategia"]), r["risultati"]) for r in c_new]
    t4 = [(nome_s(r["strategia"]), r["risultati"]) for r in c_fin]

    def confronto_corpo(tab, ev_):
        out = ""
        for x, w, t in [(128, 300, "STRATEGIA"), (440, 640, "OBIETTIVO (0,7·media + 0,3·peggior variante)"), (1110, 200, "VITTORIE"), (1330, 230, "FUORI INTERVALLO"), (1580, 212, "INSOLVENZE")]:
            out += lab(x, 330, t, w=w, align="left", size=18, colore=C["ocra_s"], bold=True)
        vmax = max(r_["robusto"] for _, r_ in tab) * 1.15
        for i, (nome, r_) in enumerate(tab):
            y = 360 + i * 148
            evid = ev_ is not None and i == ev_
            out += cella(128, y, 300, 130, f"<b>{esc(nome)}</b>", size=26, bg="#3F4641" if evid else C["calce"], fg="#F6F2E9" if evid else None)
            wb = max(6, 560 * r_["robusto"] / vmax)
            out += f'<div style="position:absolute;left:440px;top:{y + 24}px;width:{wb:.0f}px;height:82px;border-radius:10px;background:{C["ossido"] if evid else C["chiaro"]}"></div>'
            out += f'<p style="position:absolute;left:{440 + wb + 14:.0f}px;top:{y}px;height:130px;margin:0;display:flex;align-items:center;font-size:36px;font-weight:700">{sg(r_["robusto"])}</p>'
            for x, w, k, bg_, fg_ in [(1110, 200, "vittorie", "#DDE8DF", C["valle"]), (1330, 230, "fuori_intervallo", "#F1DDB8", C["ocra_s"]), (1580, 212, "insolvenze", "#F2D9D2", C["ossido"])]:
                out += tessera(x, y, w, 130, pct(r_.get(k, 0)), "", vsize=48, bg=bg_, fg=fg_)
        return out
    for k, (tit, sott, tab, ev_) in enumerate([
            ("Regole del round 3: imprese a 0,30 fisso", "La strategia a manopole sembra vincere, ma il 43% dei mondi la porta all’insolvenza: paga troppo alle imprese.", t1, None),
            ("Tetto imprese 30–50% per mondo, limite sociale 20%", "Con il tetto variabile le insolvenze della strategia a manopole scendono al 4%; il campione del round 2 la supera sull’obiettivo.", t2, None),
            ("Limite sociale 30%: il campione del round 4", "Il campione del round 4 supera la strategia a manopole sull’obiettivo e resta nell’intervallo credibile.", t3, 1),
            ("Limiti 400 membri e 40% di sociale: il confronto finale", "Con i limiti ricavati dai log del team, il campione del round 5 supera la strategia a manopole anche sulle vittorie.", t4, 1)]):
        salva(f"confronto-{k + 1}", sez(f"confronto-{k + 1}", False, testa(f"5 · Confronto {k + 1} di 4", tit, sott) + confronto_corpo(tab, ev_)
            + '<p style="position:absolute;left:128px;top:830px;width:1664px;font-size:24px;color:#4E574F">300 mondi nuovi (seed 60000+), stesse regole per tutte le strategie.</p>'
            + piede("registro delle prove, confronti sugli stessi mondi"), f"Confronto {k + 1}."))
    f5 = {r["strategia"]: r["risultati"] for r in c_fin}
    k5, m5 = f5["manopole"], f5["campione5"]
    # lettura: confronto testa a testa
    corpo = lab(850, 292, "CAMPIONE ROUND 5", w=420, align="right", size=22, colore=C["ossido"], bold=True) + lab(1070, 292, "STRATEGIA A MANOPOLE", w=420, align="left", size=22, colore=C["pietra"], bold=True)
    metriche = [("Obiettivo", m5["robusto"], k5["robusto"], 3.6, lambda v: sg(v), True), ("Vittorie", m5["vittorie"], k5["vittorie"], 1.0, pct, True),
                ("Insolvenze", m5["insolvenze"], k5["insolvenze"], 0.1, pct, False), ("Fuori intervallo", m5["fuori_intervallo"], k5["fuori_intervallo"], 0.1, pct, False)]
    for i, (nm, a, b, vm, f_, alto) in enumerate(metriche):
        y = 330 + i * 100
        wa, wb = 380 * a / vm, 380 * b / vm
        mig = (a >= b) if alto else (a <= b)
        corpo += f'<div style="position:absolute;left:{850 - wa:.0f}px;top:{y}px;width:{wa:.0f}px;height:68px;border-radius:10px;background:{C["ossido"] if mig else C["chiaro"]}"></div>'
        corpo += f'<div style="position:absolute;left:1070px;top:{y}px;width:{wb:.0f}px;height:68px;border-radius:10px;background:{C["pietra"] if not mig else C["chiaro"]}"></div>'
        corpo += lab(850 - wa - 14, y + 16, f_(a), w=140, align="right", size=30, bold=True) + lab(1070 + wb + 14, y + 16, f_(b), w=140, align="left", size=30, bold=True)
        corpo += lab(960, y + 22, nm, w=200, size=20, colore=C["pietra"], bold=True)
    corpo += f'<div style="position:absolute;left:959px;top:322px;width:2px;height:396px;background:{C["pietra"]}"></div>'
    corpo += scheda(128, 740, 1664, 150, "Cautela", "I limiti larghi (400 membri, 40% di sociale) favoriscono chi versa e recluta molto, e i bot di riferimento dell’evento non sono noti: se versassero pochissimo al sociale, il vantaggio di queste strategie sarebbe maggiore.", size=24, accento=C["ocra"], bg="#F1DDB8", titolo_size=28)
    salva("lettura-confronti", sez("lettura-confronti", False, testa("5 · Cosa dice il confronto finale", "Il campione del round 5 batte la strategia a manopole") + corpo
        + piede("registro delle prove, confronto finale (300 mondi, seed 60000+)"), "Lettura del confronto finale."))

    # ------------------------------------------------------------------ 6. dati del team
    salva("sez-team", divisore("sez-team", "I log del team vincitore", "Sei manche, una verifica dei nostri limiti", "Capitolo 6."), "I log del team vincitore")
    manche = [("89cb5b", "reale", 203, 34054, 37, 355), ("db1ed7", "reale", 77, 14625, 6, 390), ("43ffd2", "sandbox", 246, 79839, 40, 245),
              ("3e4c92", "sandbox", 351, 141281, 25, 350), ("7a0c56", "sandbox", 217, 129077, 29, 215), ("db612c", "sandbox", 271, 139673, 25, 270)]
    corpo = ""
    for x, w, t in [(128, 270, "MANCHE"), (420, 560, "MEMBRI · CER DEL TEAM E RIVALE PIÙ GRANDE"), (1010, 420, "INCENTIVO (€)"), (1470, 322, "QUOTA SOCIALE")]:
        corpo += lab(x, 290, t, w=w, align="left", size=18, colore=C["ocra_s"], bold=True)
    for i, (mid, tipo, mem, inc, soc, riv) in enumerate(manche):
        y = 322 + i * 92
        reale = tipo == "reale"
        corpo += cella(128, y, 270, 80, f"<b>{mid}</b> &nbsp;<span style='font-size:20px'>{tipo}</span>", size=26, bg="#3F4641" if reale else C["calce"], fg="#F6F2E9" if reale else None)
        corpo += f'<div style="position:absolute;left:420px;top:{y + 8}px;width:{520 * mem / 450:.0f}px;height:30px;border-radius:6px;background:{C["ossido"]}"></div>'
        corpo += f'<div style="position:absolute;left:420px;top:{y + 44}px;width:{520 * riv / 450:.0f}px;height:30px;border-radius:6px;background:{C["chiaro"]}"></div>'
        corpo += lab(420 + 520 * mem / 450 + 10, y + 8, mem, w=100, align="left", size=22, bold=True) + lab(420 + 520 * riv / 450 + 10, y + 44, riv, w=100, align="left", size=22, colore=C["pietra"])
        corpo += f'<div style="position:absolute;left:1010px;top:{y + 14}px;width:{300 * inc / 150000:.0f}px;height:52px;border-radius:8px;background:{C["ocra"]}"></div>'
        corpo += lab(1010 + 300 * inc / 150000 + 10, y + 24, f"{inc:,}".replace(",", "."), w=140, align="left", size=24, bold=True)
        corpo += f'<div style="position:absolute;left:1470px;top:{y + 14}px;width:{220 * soc / 40:.0f}px;height:52px;border-radius:8px;background:{C["valle"]}"></div>'
        corpo += lab(1470 + 220 * soc / 40 + 10, y + 24, f"{soc}%", w=100, align="left", size=24, bold=True)
    corpo += (f'<div style="position:absolute;left:{1470 + 220 * 25 / 40:.0f}px;top:316px;width:0;height:560px;border-left:3px dashed {C["pietra"]}"></div>'
              + lab(1470 + 220 * 25 / 40, 880, "25% di riferimento", w=240, size=20, colore=C["pietra"]))
    corpo += lab(420, 880, "rosso: la CER del team · grigio: la rivale più grande", w=700, align="left", size=20, colore=C["pietra"])
    salva("team-tab", sez("team-tab", False, testa("6 · Le sei manche", "Reali e sandbox, con gli stessi messaggi dei nostri log") + corpo
        + piede("log del team vincitore, sei manche"), "Tabella delle sei manche."))

    # conclusioni: tre piccoli grafici
    wpn = 536
    corpo = ""
    for k, t in enumerate(["Scala", "Replay", "Taratura"]):
        corpo += f'<div style="position:absolute;left:{128 + k * (wpn + 28)}px;top:300px;width:{wpn}px;height:590px;box-sizing:border-box;border-radius:16px;background:{C["calce"]};padding:20px 24px"><h3 style="font-size:36px">{t}</h3></div>'
    # 1 scala: asse 0-450 membri
    x0, wsc = 128 + 24, wpn - 48
    xm = lambda v: x0 + wsc * v / 450
    corpo += par(x0, 372, wsc, "membri della CER, da 0 a 450", size=22, colore=C["pietra"], bold=True)
    corpo += f'<div style="position:absolute;left:{x0}px;top:520px;width:{wsc}px;height:14px;border-radius:7px;background:{C["chiaro"]}"></div>'
    corpo += f'<div style="position:absolute;left:{xm(355):.0f}px;top:508px;width:{xm(390) - xm(355):.0f}px;height:38px;border-radius:8px;background:{C["ossido"]}"></div>'
    corpo += f'<div style="position:absolute;left:{xm(250):.0f}px;top:456px;width:0;height:84px;border-left:3px dashed {C["ocra_s"]}"></div>' + lab(xm(250), 424, "limite round 1–4: 250", w=240, size=21, bold=True, colore=C["ocra_s"])
    corpo += f'<div style="position:absolute;left:{xm(400):.0f}px;top:500px;width:0;height:100px;border-left:3px dashed {C["ocra_s"]}"></div>'
    corpo += lab(xm(380), 556, "CER migliori reali: 355–390", w=300, align="right", size=21, colore=C["ossido"], bold=True)
    corpo += lab(xm(400) + 14, 596, "limite dal round 5: 400", w=260, align="right", size=21, bold=True, colore=C["ocra_s"])
    corpo += par(x0, 664, wsc, "Le CER migliori dei log reali arrivano a 355–390 membri: i limiti dei round 1–4 tagliavano comportamenti osservati.")
    # 2 replay: sim/reale
    x2 = 128 + (wpn + 28) + 24
    wr = wpn - 48
    xr_ = lambda v: x2 + wr * v / 2.5
    corpo += par(x2, 372, wr, "incentivo simulato / reale", size=22, colore=C["pietra"], bold=True)
    for i, (nm, v) in enumerate([("Manche 1", 1.02), ("Manche 2", 2.18)]):
        y = 430 + i * 100
        corpo += lab(x2, y - 4, nm, w=200, align="left", size=22, bold=True)
        corpo += f'<div style="position:absolute;left:{x2}px;top:{y + 26}px;width:{wr * v / 2.5:.0f}px;height:40px;border-radius:8px;background:{C["ocra"]}"></div>'
        corpo += lab(x2 + wr * v / 2.5 + 10, y + 32, n2(v), w=100, align="left", size=26, bold=True)
    corpo += f'<div style="position:absolute;left:{xr_(1):.0f}px;top:440px;width:0;height:176px;border-left:3px dashed {C["pietra"]}"></div>' + lab(xr_(1), 620, "1 = uguale al reale", w=240, size=20, colore=C["pietra"])
    corpo += par(x2, 664, wr, "L’incentivo torna; l’errore sui membri ha segno opposto nelle due manche: nessuna distorsione sistematica.")
    # 3 taratura
    x3 = 128 + 2 * (wpn + 28) + 24
    corpo += par(x3, 372, wr, "con due traiettorie in più", size=22, colore=C["pietra"], bold=True)
    for i, (nm, v) in enumerate([("prima", 1.308), ("dopo", 1.266)]):
        y = 430 + i * 100
        corpo += lab(x3, y - 4, f"errore di taratura, {nm}", w=wr, align="left", size=22, bold=True)
        corpo += f'<div style="position:absolute;left:{x3}px;top:{y + 26}px;width:{wr * v / 1.8:.0f}px;height:40px;border-radius:8px;background:{C["chiaro"] if i == 0 else C["valle"]}"></div>'
        corpo += lab(x3 + wr * v / 1.8 + 10, y + 32, n2(v, 3), w=100, align="left", size=26, bold=True)
    corpo += par(x3, 664, wr, "Miglioramento piccolo (circa −3%): il modello dei membri resta una stima.")
    salva("team-concl", sez("team-concl", False, testa("6 · Cosa cambia", "I nostri limiti erano troppo stretti") + corpo + piede("log del team vincitore; taratura del modello dei membri"), "Conclusioni."))

    # ------------------------------------------------------------------ 7. arena e qualità
    salva("sez-arena", divisore("sez-arena", "Arena e qualità", "Vedere le strategie giocare e fidarsi dei numeri", "Capitolo 7."), "Arena grafica e qualità")
    corpo = (f'<div style="position:absolute;left:128px;top:300px;width:1090px;height:470px;box-sizing:border-box;border-radius:16px;background:#1B1D1C;overflow:hidden">'
             f'<div style="position:absolute;left:480px;top:24px;width:110px;height:110px;border-radius:50%;background:{C["ocra"]}"></div>'
             f'<p style="position:absolute;left:380px;top:140px;width:310px;margin:0;text-align:center;color:#E9E1D2;font-size:22px">giorno 12 · 14:00 · 0,19 €/kWh</p>')
    for (cx, cy, r, col) in [(200, 320, 70, C["ossido"]), (390, 300, 95, C["ocra"]), (600, 340, 60, C["valle"]), (780, 290, 80, C["chiaro"]), (940, 350, 50, C["pietra"]), (520, 230, 45, C["ocra"])]:
        corpo += f'<div style="position:absolute;left:{cx - r}px;top:{cy - r}px;width:{2 * r}px;height:{2 * r}px;border-radius:50%;box-sizing:border-box;background:{col};border:5px solid #E9E1D2;opacity:.9"></div>'
    corpo += '</div>'
    corpo += f'<div style="position:absolute;left:128px;top:782px;width:1090px;height:44px;box-sizing:border-box;border-radius:10px;background:{C["calce"]};display:flex;align-items:center;justify-content:space-between;padding:0 20px;font-size:22px"><b>▶ velocità</b><span>da mezza giornata al secondo</span><span>a 45 giorni al secondo</span></div>'
    pann = [("Classifica in tempo reale", 300, 150), ("Grafico a 5 metriche", 468, 190), ("Dettaglio della CER", 676, 150)]
    for t_, y_, h_ in pann:
        corpo += f'<div style="position:absolute;left:1250px;top:{y_}px;width:542px;height:{h_}px;box-sizing:border-box;border-radius:14px;background:{C["calce"]};border:2px solid {C["pietra"]};padding:12px 18px"><h3 style="font-size:26px">{t_}</h3></div>'
    for i, v in enumerate([1.0, 0.78, 0.55, 0.4]):
        corpo += f'<div style="position:absolute;left:1268px;top:{346 + i * 24}px;width:{480 * v:.0f}px;height:16px;border-radius:5px;background:{[C["ossido"], C["ocra"], C["valle"], C["chiaro"]][i]}"></div>'
    pts = " ".join(f"{1268 + k * 56:.0f},{630 - [10, 30, 22, 60, 55, 90, 85, 120, 118][k]}" for k in range(9))
    corpo += f'<svg style="position:absolute;left:0;top:0;width:1920px;height:1080px;pointer-events:none"><polyline points="{pts}" fill="none" stroke="{C["ossido"]}" stroke-width="4"/></svg>'
    corpo += lab(1268, 632, "ricavi · cassa · membri · sociale · soddisfazione", w=500, align="left", size=19, colore=C["pietra"]) + par(1268, 716, 500, "cassa, membri, offerte e storico delle decisioni", size=20, colore=C["pietra"])
    leg4 = [("Cerchi", "raggio = membri, bordo = strategia, riempimento = salute della cassa"), ("Cielo", "sole e luna con ora, prezzo e irraggiamento; maltempo e picchi"),
            ("Replay e live", "da file locale o dal motore, via SSE su 127.0.0.1; ogni CER è un processo")]
    for i, (t_, d_) in enumerate(leg4):
        corpo += scheda(128 + i * 558, 844, 548, 100, t_, d_, size=20, titolo_size=24, accento=C["ocra"])
    salva("arena-ui", sez("arena-ui", False, testa("7 · L’arena grafica", "Una CER è un cerchio, il mondo è il cielo") + corpo + piede("arena grafica del simulatore"), "Arena."))

    # sicurezza visiva: zone di velocità e misure
    zone = [("fino a 1 giorno/s", "il ciclo giorno/notte è animato", "#DDE8DF", C["valle"]), ("da 1 a 5 giorni/s", "il cielo segue la stagione, non l’ora", "#F1DDB8", C["ocra_s"]),
            ("oltre 5, fino a 45 giorni/s", "onde e flussi spenti", "#F2D9D2", C["ossido"])]
    corpo = lab(128, 336, "COSA SI ANIMA A SECONDA DELLA VELOCITÀ DEL REPLAY", w=1000, align="left", size=20, colore=C["ocra_s"], bold=True)
    for i, (t_, d_, bg_, fg_) in enumerate(zone):
        corpo += cella(128 + i * 560, 368, 544, 140, f'<b style="font-size:28px;color:{fg_}">{t_}</b><br>{d_}', size=26, bg=bg_, bordo=f'2px solid {fg_}')
    corpo += lab(128, 540, "MISURE SUL CIELO (SALTO MASSIMO DI LUMINOSITÀ)", w=1000, align="left", size=20, colore=C["ocra_s"], bold=True)
    corpo += tessera(128, 574, 400, 170, "2,7", "livelli su 255 a 1 giorno/s", vsize=84, bg=C["calce"])
    corpo += tessera(548, 574, 400, 170, "2,0", "livelli su 255 a 45 giorni/s", vsize=84, bg=C["calce"])
    corpo += scheda(968, 574, 824, 170, "Filtro passa-basso", "Cielo e pioggia passano da un filtro con costante di circa 0,8 s: nessun cambio brusco, quindi nessun lampeggio.", size=25, accento=C["ocra"], bg="#F1DDB8", titolo_size=30)
    corpo += scheda(128, 768, 1664, 130, "Accessibilità", "Si rispetta la preferenza di sistema per il movimento ridotto (prefers-reduced-motion); il ciclo orario resta animato solo alle velocità basse.", size=25, accento=C["valle"], titolo_size=30)
    salva("sicurezza-visiva", sez("sicurezza-visiva", False, testa("7 · Sicurezza visiva", "Nessun lampeggio, anche a velocità alta",
        "Un replay veloce con il ciclo giorno/notte può provocare fotosensibilità: il cambio è filtrato.") + corpo + piede("misure fatte in Chrome sull’arena grafica"), "Sicurezza visiva."))

    cmds = [("Prove del motore e delle strategie", "python3 -m unittest discover -s tests"), ("Strategia a manopole deterministica e nei limiti", "python3 -m unittest tests.test_strategie"),
            ("Motore contro i log reali", "python3 -m cerarena.convalida"), ("Registro e scala delle prove", "python3 -m cerarena.documenta"),
            ("Confronto su mondi nuovi", "python3 -m cerarena.confronta 300 60000 a=archetipo b=file.json"), ("Ablazione per leva", "python3 -m cerarena.ablazione_manopole FILE MONDI MAJOR")]
    corpo = ""
    for i, (c_, cmd) in enumerate(cmds):
        y = 310 + i * 96
        corpo += cella(128, y, 640, 80, f"<b>{esc(c_)}</b>", size=26, bg=C["calce"])
        corpo += (f'<div style="position:absolute;left:790px;top:{y}px;width:1002px;height:80px;box-sizing:border-box;border-radius:12px;background:#1B1D1C;color:#E9E1D2;display:flex;align-items:center;padding:0 24px;'
                  f'font-family:ui-monospace,Menlo,monospace;font-size:24px;white-space:nowrap;overflow:hidden"><span style="color:{C["ocra"]};margin-right:14px">$</span>{esc(cmd)}</div>')
    salva("test", sez("test", False, testa("7 · Qualità", "Cosa è verificato e come ripeterlo") + corpo + piede("comandi del repository del simulatore"), "Qualità e ripetibilità."))
    salva("limiti", sez("limiti", True, '<p class="eyebrow">LIMITI</p><h2>Cosa non si può dire</h2>'
        '<div style="position:absolute;left:128px;top:310px;width:1664px;display:flex;flex-direction:column;gap:20px">'
        + "".join(
            f'<div style="display:flex;align-items:center;gap:40px;height:180px;background:{C["roccia"]};border-radius:16px;border-left:14px solid {C["ossido"]};padding:0 48px;box-sizing:border-box">'
            f'<p style="font-family:Oswald;font-size:120px;font-weight:700;line-height:1;color:{C["ossido"]};width:150px;flex:none">✕</p>'
            f'<div style="display:flex;flex-direction:column;gap:8px"><h3 style="font-size:46px;color:{C["calce"]}">{esc(t)}</h3>'
            f'<p style="font-size:28px;line-height:1.3;color:{C["arenaria"]}">{esc(d)}</p></div></div>'
            for t, d in [("Nessun punteggio vero", "I punteggi e le classifiche dell’evento non sono recuperabili: ogni numero è relativo ai bot di riferimento ricostruiti."),
                         ("Il tetto alle imprese", "Non è identificabile dai log: si estrae fra 30% e 50% per mondo."),
                         ("Avversari sconosciuti", "Nelle sandbox del team gli avversari erano bot deboli; in una finale sarebbero altre strategie.")])
        + "</div>" + piede("log delle manche reali e del team vincitore"), "Limiti."))
    salva("chiusura", divisore("chiusura", "Prossimo passo", "Confronto finale con la strategia a manopole e verifica su manche di tipo reale", "Chiusura."), "Chiusura")

    adesso = "2026-12-23T01:30:00Z"
    deck = {"v": 5, "createdOnFiles": {"v": 1, "at": adesso}, "lists": "css", "format": {"v": 1, "shared": ["project/deck.css"]}, "title": "CER Arena — Implementazione e strategia",
            "cover": "cover", "order": ordine, "sections": sezioni,
            "faces": {"oswald": {"family": "Oswald", "href": "https://fonts.googleapis.com/css2?family=Oswald:wght@400..700&display=swap"},
                      "public-sans": {"family": "Public Sans", "href": "https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;700&display=swap"}},
            "designSystems": []}
    (root / "project" / "deck.json").write_text(json.dumps(deck, ensure_ascii=False, indent=1))
    css = (RADICE / "analisi" / "deck_tecnica.css").read_text() if (RADICE / "analisi" / "deck_tecnica.css").exists() else ""
    (root / "project" / "deck.css").write_text(css)
    print(f"{len(ordine)} slide in {root}")


if __name__ == "__main__":
    costruisci(Path(sys.argv[1]))
