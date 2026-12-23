"""Genera i file del deck «Analisi» (artifact Slides, stile CERbero) in una cartella di lavoro.

Stessi dati e stessi messaggi di analisi/genera_ppt.py. Grafici come SVG di sole linee e forme,
con le etichette come paragrafi sovrapposti (regola del tipo Slides).

Uso (dalla radice del repo): python3 -m analisi.genera_slides <cartella_radice>
La cartella contiene project/deck.json, project/deck.css e project/slides/*.html.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from analisi.genera_artifact import manche_dati, messaggi
from analisi.genera_ppt import NOTE, fm, finali, pretty, serie_cer
from analisi.log import carica

# asset copiati dal template CERbero dentro l'artifact
BG_SCURO = "/_blob/37ffb50005a8879007c87915f1a52222"
BG_CHIARO = "/_blob/4729449750cb7b2c200af5ae2ae9d94b"
EMBLEMA = "/_blob/0aa31abc3c5c6416ce88e9db1f260c7f"
FIGURA = "/_blob/040ce73ea2c401e52246000a475ad10e"

C = dict(ardesia="#1B1D1C", roccia="#3F4641", arenaria="#E9E1D2", calce="#F6F2E9", pietra="#4E574F",
         ocra="#D9902F", ocra_s="#80500F", ossido="#A4432A", valle="#3F6B52", chiaro="#A9AEA6")
MESI_FONTE = "registrazioni/*.jsonl"
esc = html.escape


def mix(a: str, b: str, t: float) -> str:
    ca, cb = bytes.fromhex(a[1:]), bytes.fromhex(b[1:])
    return "#" + "".join(f"{int(ca[i] + (cb[i] - ca[i]) * t):02x}" for i in range(3))


# ---------- struttura delle slide ----------
def sez(id_, scura, corpo, nota=""):
    bg = (f'<img src="{BG_SCURO}" alt="" data-alt="decorative" style="position:absolute;bottom:0;left:0;width:1920px;height:1080px;opacity:0.4">'
          if scura else
          f'<img src="{BG_CHIARO}" alt="" data-alt="decorative" style="position:absolute;top:0;left:0;width:1920px;height:1080px;opacity:0.2">')
    aside = f"\n<aside>{esc(nota)}</aside>" if nota else ""
    return f'<section id="{id_}" class="{"dark" if scura else "light"}" lang="it" data-transition="fade">\n{bg}\n{corpo}{aside}\n</section>\n'


def testa(eyebrow, titolo, lettura=None):
    s = f'<p class="eyebrow">{esc(eyebrow.upper())}</p><h2>{esc(titolo)}</h2>'
    if lettura:
        s += f'<p class="lettura">{esc(lettura)}</p>'
    return s


def piede(fonte):
    return f'<p class="foot">Fonte: {esc(fonte)}</p>'


def lab(x, y, testo, w=120, align="center", size=24, colore=None, bold=False):
    """Etichetta fissata alla slide: x è il centro (center), il bordo destro (right) o sinistro (left)."""
    left = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    st = f"position:absolute;margin:0;left:{left:.0f}px;top:{y:.0f}px;width:{w}px;text-align:{align};font-size:{size}px;line-height:1.1;white-space:nowrap"
    if colore:
        st += f";color:{colore}"
    if bold:
        st += ";font-weight:700"
    return f'<p style="{st}">{esc(str(testo))}</p>'


def svg(x0, y0, w, h, corpo, alt):
    return (f'<svg aria-label="{esc(alt)}" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}" '
            f'style="position:absolute;left:{x0:.0f}px;top:{y0:.0f}px">{corpo}</svg>')


def box(x, y, w, h, interno, fill="calce", extra=""):
    return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;box-sizing:border-box;'
            f'background:{C.get(fill, fill)};border-radius:16px;padding:28px;{extra}">{interno}</div>')


def nice(vmax, k=4):
    import math
    raw = vmax / k
    p = 10 ** math.floor(math.log10(raw))
    m = next(f for f in (1, 2, 2.5, 5, 10) if f * p >= raw) * p
    return [i * m for i in range(k + 1)]


# ---------- grafici ----------
def assi_turno(x0, y0, w, h, n, mesi, ml, mr, mb=70):
    """Asse x di n turni; restituisce (svg, etichette, funzione x)."""
    L, R, B = ml, w - mr, h - mb
    xs = lambda t: L + (t + .5) * (R - L) / n
    s = f'<line x1="{L}" y1="{B}" x2="{R}" y2="{B}" stroke="{C["pietra"]}" stroke-width="2"/>'
    et = ""
    passo = 2 if n > 15 else 1
    ultimo = -999
    for t in range(n):
        if t % passo == 0:
            et += lab(x0 + xs(t), y0 + B + 8, t, w=50)
        if (t == 0 or mesi[t] != mesi[t - 1]) and mesi[t] and xs(t) - ultimo >= 66:
            et += lab(x0 + xs(t), y0 + B + 38, mesi[t], w=70, colore=C["ardesia"], bold=True)
            ultimo = xs(t)
    return s, et, xs


def grafico_linee(x0, y0, w, h, serie, mesi, ymax, formato, ticks=4, ml=110, mr=30, titolo_y=None, etich=None):
    """serie: lista di (valori, colore, spessore, tratteggio, marker, nome). etich: {(i_serie, t): testo}."""
    n = len(serie[0][0])
    T, B = 14, h - 70
    tk = nice(ymax, ticks)
    top = tk[-1]
    y = lambda v: B - (v / top) * (B - T)
    s, et, xs = assi_turno(x0, y0, w, h, n, mesi, ml, mr)
    for v in tk:
        s += f'<line x1="{ml}" y1="{y(v):.1f}" x2="{w - mr}" y2="{y(v):.1f}" stroke="{C["chiaro"]}" stroke-width="1"/>'
        et += lab(x0 + ml - 12, y0 + y(v) - 12, formato(v), w=96, align="right")
    for i, (vals, col, sp, tr, mk, _) in enumerate(serie):
        pts = [(xs(t), y(v)) for t, v in enumerate(vals) if v is not None]
        d = " ".join(("M" if k == 0 else "L") + f"{px_:.1f} {py:.1f}" for k, (px_, py) in enumerate(pts))
        s += f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sp}"' + (' stroke-dasharray="10 8"' if tr else "") + ' stroke-linejoin="round"/>'
        if mk:
            s += "".join(f'<circle cx="{px_:.1f}" cy="{py:.1f}" r="5" fill="{col}"/>' for px_, py in pts)
    for (i, t), testo in (etich or {}).items():
        vals = serie[i][0]
        ex, ey = x0 + xs(t), y0 + y(vals[t])
        if t > n - 3:
            et += lab(ex + 14, ey - 14, testo, w=170, align="left", colore=serie[i][1], bold=True)
        else:
            et += lab(ex, ey - 40, testo, w=170, colore=serie[i][1], bold=True)
    if titolo_y:
        et += lab(x0 + 4, y0 - 34, titolo_y, w=500, align="left", colore=C["pietra"])
    return svg(x0, y0, w, h, s, "Grafico a linee") + et


def grafico_barre(x0, y0, w, voci, evidenzia=None, vmax=None, riga=52, ref=None):
    """voci: lista (nome, valore) già ordinata; barre orizzontali."""
    vmax = vmax or max(v for _, v in voci)
    ml, mr = 150, 90
    h = len(voci) * riga + (50 if ref else 10)
    s, et = "", ""
    xb = lambda v: ml + v / vmax * (w - ml - mr)
    for i, (nome, v) in enumerate(voci):
        col = C["ossido"] if nome == evidenzia else C["chiaro"]
        s += f'<rect x="{ml}" y="{i * riga + 6}" width="{xb(v) - ml:.1f}" height="{riga - 14}" rx="4" fill="{col}"/>'
        et += lab(x0 + ml - 14, y0 + i * riga + 10, nome, w=130, align="right")
        et += lab(x0 + xb(v) + 12, y0 + i * riga + 10, v, w=80, align="left", colore=C["ardesia"], bold=True)
    if ref:
        s += f'<line x1="{xb(ref):.1f}" y1="0" x2="{xb(ref):.1f}" y2="{len(voci) * riga}" stroke="{C["pietra"]}" stroke-width="2" stroke-dasharray="6 6"/>'
        et += lab(x0 + xb(ref), y0 + len(voci) * riga + 6, f"{ref} iniziali", w=200, colore=C["pietra"])
    return svg(x0, y0, w, h, s, "Grafico a barre"), et, h


def heat(x0, y0, w, dati, colore, vmax, righe_et, mesi, cell_h, col_step=2, valore=None, mostra_x=True, ml=96):
    """dati[riga][colonna]; etichette di riga nell'array righe_et ('' per saltare)."""
    nr, nc = len(dati), len(dati[0])
    cw = (w - ml) / nc
    h = nr * cell_h
    s, et = "", ""
    for r in range(nr):
        for c in range(nc):
            v = dati[r][c]
            t = min(1, max(0, v / vmax)) if vmax else 0
            s += f'<rect x="{ml + c * cw + 1:.1f}" y="{r * cell_h + 1}" width="{cw - 2:.1f}" height="{cell_h - 2}" fill="{mix(C["calce"], colore, .06 + .94 * t)}"/>'
            if valore and cw >= 56:
                et += lab(x0 + ml + (c + .5) * cw, y0 + r * cell_h + (cell_h - 24) / 2 - 1, valore(v), w=int(cw), size=24,
                          colore=C["calce"] if t > .55 else C["ardesia"])
    for r, e in enumerate(righe_et):
        if e:
            et += lab(x0 + ml - 12, y0 + r * cell_h + (cell_h - 24) / 2, e, w=84, align="right")
    if mostra_x:
        ultimo = -999
        for c in range(nc):
            if c % col_step == 0:
                et += lab(x0 + ml + (c + .5) * cw, y0 + h + 6, c, w=50)
            if (c == 0 or mesi[c] != mesi[c - 1]) and (c + .5) * cw - ultimo >= 66:
                et += lab(x0 + ml + (c + .5) * cw, y0 + h + 36, mesi[c], w=70, colore=C["ardesia"], bold=True)
                ultimo = (c + .5) * cw
    return svg(x0, y0, w, h, s, "Mappa di calore") + et, h


def codice(righe):
    out = []
    for r in righe:
        n = len(r) - len(r.lstrip(" "))
        out.append("&nbsp;" * n + esc(r.lstrip(" ")))
    return "<br>".join(out)


# ---------- costruzione ----------
def costruisci(root: Path):
    sl = root / "project" / "slides"
    sl.mkdir(parents=True, exist_ok=True)
    ordine, sezioni = [], {}

    def salva(id_, html_, inizio_sez=None):
        (sl / f"{id_}.html").write_text(html_)
        ordine.append(id_)
        if inizio_sez:
            sezioni[f"s{len(sezioni) + 1}"] = {"description": inizio_sez, "start": id_}

    tutte = {m["id"]: m for m in (manche_dati(m) for m in carica())}
    match = sorted((m for m in tutte.values() if m["reale"]), key=lambda m: m["nome"])
    msg = {m["id"]: m for m in messaggi()}

    def divisore(id_, titolo, sotto, nota):
        return sez(id_, True,
                   f'<img src="{FIGURA}" alt="Cerbero a quattro teste" width="760" height="714" style="position:absolute;left:1032px;top:183px">'
                   f'<div style="position:absolute;left:128px;top:380px;width:860px"><h1 style="margin-top:16px">{esc(titolo)}</h1><p style="margin-top:32px">{esc(sotto)}</p></div>', nota)

    # cover
    salva("cover", sez("cover", True,
        f'<img src="{EMBLEMA}" alt="Emblema CERbero: cerbero camuno a quattro teste" width="1752" height="1752" style="position:absolute;transform:translate(-50%, -50%);top:50%;left:50%;opacity:0.3;width:1752px;height:1752px">'
        '<div style="position:absolute;left:128px;top:330px;width:1664px;text-align:center">'
        '<h1 style="font-size:200px"><span class="o">ANALI</span>SI</h1>'
        '<h3 style="margin-top:24px;font-weight:600">I log di CER Arena, turno per turno</h3>'
        '<p class="eyebrow" style="margin-top:80px">CER ARENA · EFFAI × GDG BRESCIA</p></div>',
        "Deck di analisi dei log di CER Arena: overview, flusso, messaggi, un capitolo per ogni match. Generato da analisi/genera_slides.py."), "Apertura")

    # agenda
    voci = [("1", "La sfida", "Cos'è CER Arena e come si vince"), ("2", "Il flusso", "Una manche, passo per passo"), ("3", "I messaggi", "Un esempio reale di ognuno")]
    voci += [(str(4 + i), m["nome"], f"{m['quando']} · {m['n']} turni") for i, m in enumerate(match)]
    voci += [("7", "Tra i match", "Confronto e limiti")]
    cards = "".join(
        f'<div style="display:flex;align-items:center;gap:28px;background:{C["calce"]};border-radius:16px;padding:0 32px;box-sizing:border-box;height:150px">'
        f'<p class="big" style="font-size:80px;width:64px;text-align:center">{n}</p>'
        f'<div style="display:flex;flex-direction:column;gap:4px"><h3 style="font-size:40px">{esc(t)}</h3><p style="font-size:26px;color:{C["pietra"]}">{esc(d)}</p></div></div>'
        for n, t, d in voci)
    nota = (f'<div style="display:flex;flex-direction:column;justify-content:center;gap:6px;background:{C["ardesia"]};border-radius:16px;padding:0 32px;box-sizing:border-box;height:150px">'
            f'<p style="font-size:26px;color:{C["arenaria"]}">Le sandbox servono solo da verifica e non hanno un capitolo.</p>'
            f'<p style="font-size:26px;color:{C["ocra"]}"><b>La nostra CER è esclusa da ogni grafico.</b></p></div>')
    salva("agenda", sez("agenda", False,
        '<p class="eyebrow">IL PERCORSO</p><h2>Cosa c’è in questo deck</h2>'
        f'<div style="position:absolute;left:128px;top:300px;width:1664px;display:grid;grid-template-columns:1fr 1fr;gap:20px">{cards}{nota}</div>'
        + piede("registrazioni/*.jsonl, docs/README-originale-effai.md"), "Il percorso del deck."))

    # la sfida
    salva("sez-sfida", divisore("sez-sfida", "La sfida", "Cos'è CER Arena e come si vince", "Overview: fonte docs/README-originale-effai.md."), "La sfida")
    leve = [("1", "Listino", "€/kWh a immissione e prelievo, in 6 fasce da 4 ore, per privati e imprese. È uno stato: resta finché non cambia."),
            ("2", "Permanenza", "€ al mese per ogni membro che resta, per categoria. Anche questa è uno stato."),
            ("3", "Offerte", "Bonus una tantum a candidati precisi, pagato a rate. Un'azione del turno."),
            ("4", "Campagne", "Puntata per acquistare contatti verso un tipo di utente. Un'azione del turno."),
            ("5", "Fondo sociale", "Versamento volontario, con un minimo del 5% dell'incentivo maturato.")]
    stat = "".join(
        f'<div style="display:flex;flex-direction:column;gap:2px"><p style="font-family:Oswald;font-size:84px;font-weight:700;line-height:1;color:{C["ocra"]}">{b_}</p><p style="font-size:28px;color:{C["arenaria"]}">{esc(t)}</p></div>'
        for b_, t in [("9", "CER nello stesso mondo"), ("1", "anno simulato a turni"), ("5", "leve per decidere")])
    righe = "".join(
        f'<div style="display:flex;align-items:baseline;gap:32px;padding:16px 0;border-bottom:2px solid {C["pietra"]}">'
        f'<p style="font-family:Oswald;font-size:56px;font-weight:700;line-height:1;width:56px;color:{C["ocra_s"]}">{n}</p>'
        f'<h3 style="font-size:40px;width:300px;flex:none">{esc(t)}</h3><p style="font-size:26px;line-height:1.35">{esc(d)}</p></div>'
        for n, t, d in leve)
    salva("sfida-leve", sez("sfida-leve", False,
        testa("1 · La sfida", "Gestire una comunità energetica per un anno")
        + f'<div style="position:absolute;left:128px;top:300px;width:520px;height:640px;box-sizing:border-box;background:{C["ardesia"]};border-radius:16px;padding:40px 44px;display:flex;flex-direction:column;justify-content:space-between">{stat}'
          f'<p style="font-size:24px;color:{C["arenaria"]}">Stesso meteo, stessi prezzi, stessi eventi: ogni CER è guidata da un team diverso.</p></div>'
        + f'<div style="position:absolute;left:700px;top:290px;width:1092px;display:flex;flex-direction:column;border-top:2px solid {C["pietra"]}">{righe}</div>'
        + piede("Readme originale"), "Le cinque leve."))
    barre_ = "".join(f'<div style="width:{pc}%;background:{C[k]};color:{C["calce"]};border-radius:8px;padding:16px 20px;box-sizing:border-box"><p class="num" style="font-family:Oswald;font-size:44px;font-weight:700">{pc}%</p><p style="font-size:24px">{nome}</p></div>' for nome, pc, k in [("Economico", 40, "ardesia"), ("Sociale", 25, "valle"), ("Incentivo", 20, "ossido"), ("Soddisf.", 15, "pietra")])
    formato = ('<table class="fitta" style="width:100%;font-size:28px"><tr><th></th><th>Turni</th><th>Giorni</th><th>Timeout</th><th>CER</th></tr>'
               '<tr><td><b>sandbox</b></td><td>15</td><td>25</td><td>60 s</td><td>6</td></tr>'
               '<tr><td><b>practice · final</b></td><td>25</td><td>15</td><td>30 s</td><td>9</td></tr></table>')
    salva("sfida-punteggio", sez("sfida-punteggio", False,
        testa("1 · La sfida", "Come si vince, e in che formato si gioca")
        + f'<div class="row" style="gap:32px;margin-top:48px"><div class="card" style="flex:1.1"><h3>Punteggio di manche</h3><p style="font-size:26px">Quattro indicatori, normalizzati rispetto a due bot di riferimento (passivo e ragionevole).</p><div style="display:flex;gap:6px">{barre_}</div>'
          '<p style="font-size:26px">L’unica entrata è l’incentivo sull’energia condivisa: min(immissione, prelievo) ora per ora. Capitale 2.500 €, 60 membri iniziali, fido 7.500 €.</p></div>'
          f'<div class="card"><h3>Formato delle manche</h3>{formato}<h3 style="margin-top:16px">Cosa c’è nei log</h3><p style="font-size:26px">Sette manche con turni: quattro sandbox e tre match. Mancano punteggi e classifiche.</p></div></div>'
        + piede("docs/README-originale-effai.md, registrazioni/*.jsonl"), "Punteggio e formato."))

    # il flusso
    salva("sez-flusso", divisore("sez-flusso", "Il flusso", "Una manche, passo per passo", "Fonte: registrazioni del Match 1."), "Il flusso")
    passi = [("1 · hello", "apre la connessione", "agt", "una volta"), ("2 · welcome", "conferma il team", "srv", "una volta"), ("3 · match_start", "regole della manche", "srv", "una volta"),
             ("4 · tick", "il mondo del turno", "srv", "ogni turno"), ("5 · decision", "la nostra scelta", "agt", "entro la deadline"), ("6 · ack", "decisione valida?", "srv", "subito"),
             ("7 · tick_closed", "turno chiuso", "srv", "a turno chiuso"), ("8 · match_end", "fine manche", "srv", "una volta")]
    nw, ng, y0, nh = 186, 25, 560, 210
    xs = [128 + i * (nw + ng) for i in range(8)]
    fl = (f'<div style="position:absolute;left:{xs[3] - 18}px;top:{y0 - 74}px;width:{xs[6] + nw - xs[3] + 36}px;height:{nh + 186}px;box-sizing:border-box;border:4px dashed {C["ocra_s"]};border-radius:24px">'
          f'<p class="eyebrow" style="margin:16px 0 0 22px">RIPETUTO PER OGNI TURNO</p></div>')
    for i, (t, d, who, q) in enumerate(passi):
        bordo = C["ocra"] if who == "agt" else C["ardesia"]
        fl += (f'<div class="node" style="left:{xs[i]}px;width:{nw}px;height:{nh}px;top:{y0}px;border:{5 if who == "agt" else 2}px solid {bordo}"><h3>{esc(t)}</h3><p>{esc(d)}</p></div>')
        fl += lab(xs[i] + nw / 2, y0 + nh + 14, q, w=nw + 24, size=24, colore=C["pietra"])
        if i < 7:
            fl += f'<x-connector x1="{xs[i] + nw}" y1="{y0 + nh / 2}" x2="{xs[i + 1]}" y2="{y0 + nh / 2}" style="color:#4E574F; border-width:4px"></x-connector>'
    yb = y0 + nh + 78
    fl += f'<x-connector x1="{xs[6] + nw / 2}" y1="{y0 + nh + 56}" x2="{xs[6] + nw / 2}" y2="{yb}" style="color:#80500F; border-width:4px"></x-connector>'
    fl += f'<x-connector x1="{xs[6] + nw / 2}" y1="{yb}" x2="{xs[3] + nw / 2}" y2="{yb}" style="color:#80500F; border-width:4px"></x-connector>'
    fl += f'<x-connector x1="{xs[3] + nw / 2}" y1="{yb}" x2="{xs[3] + nw / 2}" y2="{y0 + nh + 56}" style="color:#80500F; border-width:4px"></x-connector>'
    fl += lab((xs[3] + xs[6] + nw) / 2, yb + 10, "turno successivo", w=300, colore=C["ocra_s"], bold=True)
    fl += f'<p style="position:absolute;margin:0;left:128px;top:930px;font-size:24px;color:{C["pietra"]}"><b style="color:{C["ardesia"]}">Bordo scuro</b>: messaggio del server · <b style="color:{C["ocra_s"]}">bordo ocra</b>: messaggio del nostro agente</p>'
    salva("flusso", sez("flusso", False,
        testa("2 · Il flusso", "Una manche è una connessione WebSocket",
              "Dopo l’apertura il server racconta il mondo un turno alla volta e aspetta una decisione. Nel Match 1 un turno dura in mediana 13,4 s e l’ack arriva in 449 ms; in sandbox l’ack arriva in 81 ms.")
        + fl + piede("registrazioni/20261219-180635.jsonl (Match 1), docs/flusso-dati.md"), "Il ciclo tick, decision, ack, tick_closed si ripete a ogni turno."))

    # i messaggi
    salva("sez-msg", divisore("sez-msg", "I messaggi", "Un esempio reale di ogni passo del flusso", "Esempi accorciati dal log del Match 1; hello e decision seguono il formato del README. Token e nome del team sono oscurati."), "I messaggi")

    def slide_msg(id_, titolo, eyebrow, direzione, oggetto, nk, maxd=3, size=24, fonte="registrazioni/20261219-180635.jsonl (Match 1)"):
        righe = pretty(oggetto, maxd=maxd).split("\n")
        cmax, lmax = 62, 18
        righe = [r if len(r) <= cmax else r[: cmax - 1] + "…" for r in righe]
        if len(righe) > lmax:
            righe = righe[: lmax - 1] + ["  …"]
        etich = "SERVER → AGENTE" if direzione == "server" else "AGENTE → SERVER"
        note = "".join(f'<p style="font-family:\'Courier New\',monospace;font-size:24px;font-weight:700;color:{C["ocra_s"]};margin-top:14px">{esc(k)}</p><p style="font-size:24px;line-height:1.3">{esc(v)}</p>' for k, v in NOTE[nk][:4])
        corpo = (testa(eyebrow, titolo)
                 + f'<div style="position:absolute;left:128px;top:300px;width:1030px;height:640px;box-sizing:border-box;background:{C["ardesia"]};border-radius:16px;padding:28px 32px">'
                   f'<p style="font-family:\'Courier New\',monospace;font-size:{size}px;line-height:1.28;color:{C["arenaria"]};white-space:nowrap">{codice(righe)}</p></div>'
                 + f'<div class="card" style="position:absolute;left:1190px;top:300px;width:602px;height:640px;overflow:hidden"><p class="eyebrow" style="margin-bottom:0">{etich}</p>{note}</div>'
                 + piede(fonte))
        salva(id_, sez(id_, False, corpo, f"{titolo}. Esempio reale accorciato."))

    for mid, nk, tit in [("hello", "hello", "Il primo messaggio"), ("welcome", "welcome", "Il server conferma il team"), ("match_start", "match_start", "Le regole della manche"), ("tick", "tick", "Il turno: la struttura")]:
        m = msg[mid]
        slide_msg(f"msg-{mid}", tit, f"3 · I messaggi · {mid}", m["da"], m["json"], nk, maxd=2 if mid == "tick" else 4,
                  fonte="registrazioni/20261219-180635.jsonl (Match 1)" + ("; come da README" if mid == "hello" else ""))
    obs = msg["tick"]["json"]["observation"]
    slide_msg("msg-tick-cer", "Dentro il tick: la nostra CER", "3 · I messaggi · tick › observation.cer", "server", {"cer": obs["cer"]}, "tick-cer", maxd=4)
    slide_msg("msg-tick-market", "Dentro il tick: il mercato", "3 · I messaggi · tick › observation.market", "server", {"market": obs["market"]}, "tick-market", maxd=4)
    slide_msg("msg-tick-forecast", "Dentro il tick: previsione e limiti", "3 · I messaggi · tick › forecast, limits", "server", {"forecast": obs["forecast"], "limits": obs["limits"]}, "tick-forecast", maxd=3)
    for mid, nk, tit in [("decision", "decision", "La decisione del turno"), ("ack", "ack", "La conferma della decisione"), ("tick_closed", "tick_closed", "Il turno è chiuso"), ("match_end", "match_end", "La fine della manche")]:
        m = msg[mid]
        slide_msg(f"msg-{mid}", tit, f"3 · I messaggi · {mid}", m["da"], m["json"], nk, maxd=4, fonte="registrazioni/20261219-180635.jsonl (Match 1)" + ("; come da README" if mid == "decision" else ""))

    # capitoli dei match
    TIPI = {"maltempo_prolungato": "Maltempo prolungato", "ondata_di_calore": "Ondata di calore", "picco_di_prezzo": "Picco di prezzo"}
    COL_EV = {"maltempo_prolungato": C["chiaro"], "ondata_di_calore": C["ossido"], "picco_di_prezzo": C["ocra"]}
    for k, M in enumerate(match):
        cap, p = 4 + k, f"m{k + 1}"
        fonte = f"{MESI_FONTE}, manche {M['id']}"
        R = M["righe"]
        n = M["n"]
        mesi = [r["mese"] for r in R]
        fin = finali(M)
        lead = fin[0][0]
        serie = serie_cer(M)
        pk, lo = max(R, key=lambda r: r["pm"]), min(R, key=lambda r: r["pm"])
        mxh = max(R, key=lambda r: r["pmax"])
        sp = max(R, key=lambda r: r["sole"])
        eb = f"{cap} · {M['nome']}"
        salva(f"{p}-sez", divisore(f"{p}-sez", M["nome"], f"{M['quando']} · {M['kind']} · {n} turni da {M['giorni']} giorni", f"Capitolo {M['nome']}, manche {M['id']}."), M["nome"])

        # panoramica
        tile = [(str(n), f"turni da {M['giorni']} giorni"), (str(len(fin)), "altre CER"), (fm(sum(r["pm"] for r in R) / n), "prezzo medio €/MWh"),
                (str(len(M["eventi"])), "eventi nel forecast"), (str(fin[0][1]), f"membri della CER in testa ({lead})"), (fm(sum(v for _, v in fin) / len(fin)), "membri medi a fine anno")]
        t_html = "".join(f'<div class="card" style="padding:24px 28px;gap:4px"><p class="big" style="font-size:60px">{esc(b)}</p><p style="font-size:24px;color:{C["pietra"]}">{esc(t)}</p></div>' for b, t in tile)
        ev_html = "".join(f'<p style="font-size:28px"><b>{TIPI[e["tipo"]]}</b> · dal {e["dal"]} al {e["al"]} · turni {e["t0"]}-{e["t1"]} · intensità {e["int"]}</p>' for e in M["eventi"][:5]) or '<p style="font-size:26px">Nessun evento.</p>'
        salva(f"{p}-pan", sez(f"{p}-pan", False,
            testa(eb, "Panoramica della manche")
            + f'<div style="position:absolute;left:128px;top:290px;width:1664px;display:grid;grid-template-columns:repeat(6,1fr);gap:16px">{t_html}</div>'
            + f'<div class="card" style="position:absolute;left:128px;top:560px;width:1664px;box-sizing:border-box;gap:6px"><h3>Eventi nel forecast</h3>{ev_html}</div>'
            + piede(fonte), f"Panoramica del {M['nome']}."))

        # prezzo
        lettura = (f"La media del turno va da {fm(lo['pm'])} €/MWh (turno {lo['t']}, {lo['mese']}) a {fm(pk['pm'])} (turno {pk['t']}, {pk['mese']}). "
                   f"Il massimo orario è {fm(mxh['pmax'])} €/MWh al turno {mxh['t']}. Linea piena: media; tratteggio: minimo e massimo orari del turno.")
        gx, gy, gw, gh = 128, 410, 1664, 400
        ch = grafico_linee(gx, gy, gw, gh, [([r["pmax"] for r in R], C["ocra_s"], 2, True, False, "max"), ([r["pm"] for r in R], C["ardesia"], 4, False, True, "media"), ([r["pmin"] for r in R], C["ocra_s"], 2, True, False, "min")],
                           mesi, max(r["pmax"] for r in R) * 1.05, lambda v: fm(v), titolo_y="€/MWh", etich={(1, pk["t"]): f"max {fm(pk['pm'])}", (1, lo["t"]): f"min {fm(lo['pm'])}"})
        ml, mr = 110, 30
        xs_ = lambda t: gx + ml + (t + .5) * (gw - ml - mr) / n
        ev = ""
        cw = (gw - ml - mr) / n
        COL_B = {"maltempo_prolungato": C["roccia"], "ondata_di_calore": C["ossido"], "picco_di_prezzo": C["ocra"]}
        TXT_B = {"maltempo_prolungato": C["calce"], "ondata_di_calore": C["calce"], "picco_di_prezzo": C["ardesia"]}
        # fasce verticali semitrasparenti sul grafico, sotto le righe degli eventi
        for e in M["eventi"]:
            ax0, ax1 = xs_(e["t0"]) - cw / 2, xs_(e["t1"]) + cw / 2
            ev += f'<div style="position:absolute;left:{ax0:.0f}px;top:{gy + 14}px;width:{ax1 - ax0:.0f}px;height:{gh - 84}px;background:{COL_B[e["tipo"]]};opacity:0.22;border-radius:6px"></div>'
        for i, tp in enumerate(TIPI):
            yy = 836 + i * 48
            ev += f'<p style="position:absolute;margin:0;left:{gx + ml - 12 - 150}px;top:{yy + 4}px;width:150px;text-align:right;font-size:24px;line-height:1.1;white-space:nowrap;color:{C["ardesia"]};font-weight:700">{TIPI[tp].split()[0].lower()}</p>'
            ev += f'<div style="position:absolute;left:{gx + ml}px;top:{yy + 17}px;width:{gw - ml - mr}px;height:2px;background:{C["chiaro"]}"></div>'
            for e in [e for e in M["eventi"] if e["tipo"] == tp]:
                ax0, ax1 = xs_(e["t0"]) - cw / 2, xs_(e["t1"]) + cw / 2
                txt = f't{e["t0"]}' if e["t0"] == e["t1"] else f't{e["t0"]}–{e["t1"]}'
                ev += (f'<div style="position:absolute;left:{ax0:.0f}px;top:{yy}px;width:{ax1 - ax0:.0f}px;height:36px;background:{COL_B[tp]};border-radius:8px;display:flex;align-items:center;justify-content:center">'
                       f'<p style="margin:0;font-size:24px;line-height:1;font-weight:700;color:{TXT_B[tp]};white-space:nowrap">{txt}</p></div>')
        salva(f"{p}-prezzo", sez(f"{p}-prezzo", False, testa(eb, "Prezzo dell’energia", lettura) + ch + ev + piede(fonte), f"Prezzo medio e fascia, eventi sotto. Manche {M['id']}."))

        # prezzo per ora
        hmax = max(max(c) for c in M["ore_p"])
        ph = [[M["ore_p"][t][h] for t in range(n)] for h in range(24)]
        et_h = [f"{h}h" if h % 6 == 0 or h == 23 else "" for h in range(24)]
        h_html, hh = heat(128, 400, 1664, ph, C["ossido"], hmax, et_h, mesi, 20)
        salva(f"{p}-ora", sez(f"{p}-ora", False, testa(eb, "Prezzo per ora del giorno",
              f"Ogni cella è il prezzo medio di quell’ora nei giorni del turno: più scura, più cara (massimo {fm(hmax)} €/MWh). Si legge la forma della giornata e come cambia con le stagioni.") + h_html + piede(fonte), "Mappa di calore del prezzo."))

        # sole
        gl = grafico_linee(128, 440, 800, 440, [([r["sole"] for r in R], C["ocra"], 4, False, True, "sole")], mesi, max(r["sole"] for r in R) * 1.1, lambda v: fm(v, 2), titolo_y="indice medio del turno",
                           etich={(0, sp["t"]): fm(sp["sole"], 2)}, ml=100)
        sh = [[M["ore_s"][t][h] for t in range(n)] for h in range(24)]
        h_html, hh = heat(960, 440, 832, sh, C["ocra"], max(max(c) for c in M["ore_s"]), et_h, mesi, 15, col_step=4)
        salva(f"{p}-sole", sez(f"{p}-sole", False, testa(eb, "Indice solare",
              f"L’indice medio tocca {fm(sp['sole'], 2)} al turno {sp['t']} ({sp['mese']}) e scende nei mesi invernali: è il segnale per la produzione fotovoltaica dei soci.") + gl + h_html + piede(fonte), "Indice solare e mappa per ora."))

        # membri
        sali = next((t for t, v in enumerate(serie[lead]) if v is not None and v >= 100), None)
        salto = max(range(1, n), key=lambda t: (serie[lead][t] or 0) - (serie[lead][t - 1] or 0))
        top3 = [c for c, _ in fin[:3]]
        ser = []
        et_m = {}
        for i, (cid, v) in enumerate(sorted(serie.items(), key=lambda kv: kv[0] == lead)):
            e = cid == lead
            ser.append((v, C["ossido"] if e else C["chiaro"], 5 if e else 2, False, False, cid))
            if cid in top3:
                et_m[(i, n - 1)] = f"{cid.replace('cer_', '')} · {v[-1]}"
        gm = grafico_linee(128, 410, 1664, 500, ser, mesi, fin[0][1] * 1.05, lambda v: fm(v), titolo_y="membri", etich=et_m, mr=170)
        salva(f"{p}-membri", sez(f"{p}-membri", False, testa(eb, "Membri delle altre CER",
              f"{lead} chiude con {fin[0][1]} membri su 60 iniziali" + (f" e supera quota 100 al turno {sali}" if sali is not None else "") +
              f"; il salto più grande è al turno {salto} (da {serie[lead][salto - 1]} a {serie[lead][salto]}). Le altre CER chiudono tra {fin[-1][1]} e {fin[1][1]}.") + gm + piede(fonte + " (membri a passi di 5)"), "Membri nel tempo."))

        # finali
        voci_b = [(c, v) for c, v in fin]
        sv, evb, hb = grafico_barre(128, 400, 1100, voci_b, evidenzia=lead, ref=60)
        mediana = sorted(v for _, v in fin)[len(fin) // 2]
        salva(f"{p}-finali", sez(f"{p}-finali", False, testa(eb, "Membri a fine anno",
              f"Osservazione dell’ultimo turno ({n - 1}). {lead} guida con {fin[0][1]}; la mediana delle altre CER è {fm(mediana)}.") + sv + evb
              + f'<div class="card" style="position:absolute;left:1290px;top:410px;width:502px;box-sizing:border-box"><h3>Come leggerlo</h3><p style="font-size:26px">Le barre ordinano le CER per membri finali: è una classifica di quantità. Non è il punteggio di manche, che non è nei log.</p></div>'
              + piede(fonte), "Membri a fine anno."))

        # listino della CER in testa
        mxl = max(max(l["imm"] + l["pre"]) for l in M["lead"]) or 0.01
        fasce = ["0-4", "4-8", "8-12", "12-16", "16-20", "20-24"]
        out = ""
        for j, (chv, tit) in enumerate([("imm", "Immissione"), ("pre", "Prelievo")]):
            dati = [[M["lead"][t][chv][f] for t in range(n)] for f in range(6)]
            yy = 400 + j * 250
            out += lab(128, yy - 2, tit, w=300, align="left", size=28, bold=True)
            h_html, hh = heat(128, yy + 40, 1664, dati, C["valle"], mxl, fasce, mesi, 30, valore=lambda v: fm(v, 3).replace("0,", ","), mostra_x=(j == 1))
            out += h_html
        salva(f"{p}-listino", sez(f"{p}-listino", False, testa(eb, f"Listino della CER in testa ({lead})",
              f"Privati, €/kWh per fascia da 4 ore e turno, stessa scala nelle due mappe (massimo {fm(mxl, 3)}). Più scuro, più alto il premio.") + out + piede(fonte), "Listino della CER in testa."))

        # tariffe medie
        im_max, pe_max = max(R, key=lambda r: r["imm"]), max(R, key=lambda r: r["perm"])
        l1 = grafico_linee(128, 450, 800, 430, [([r["imm"] for r in R], C["valle"], 4, False, True, "imm")], mesi, max(r["imm"] for r in R) * 1.1 or .01, lambda v: fm(v, 3), titolo_y="Listino medio di immissione, €/kWh", ml=120)
        l2 = grafico_linee(992, 450, 800, 430, [([r["perm"] for r in R], C["ocra_s"], 4, False, True, "perm")], mesi, max(r["perm"] for r in R) * 1.1 or .01, lambda v: fm(v, 2), titolo_y="Permanenza media, € al mese per membro", ml=110)
        salva(f"{p}-tariffe", sez(f"{p}-tariffe", False, testa(eb, "Le tariffe delle altre CER",
              f"Al turno 0 listino e permanenza sono a zero (stato iniziale). Il listino medio di immissione arriva a {fm(im_max['imm'], 3)} €/kWh al turno {im_max['t']}; la permanenza media a {fm(pe_max['perm'], 2)} €/mese al turno {pe_max['t']}.") + l1 + l2 + piede(fonte), "Tariffe medie."))

    # tra i match
    salva("tra-sez", divisore("tra-sez", "Tra i match", "Confronto e limiti", "Confronto dei tre match."), "Tra i match")
    lead_fin = {M["nome"]: finali(M)[0][1] for M in match}
    traiett = {M["nome"]: serie_cer(M)[finali(M)[0][0]] for M in match}
    n0 = match[0]["n"]
    ser = [(v, c, 5, False, False, nm) for (nm, v), c in zip(traiett.items(), [C["ossido"], C["ocra_s"], C["valle"]])]
    et = {(i, n0 - 1): f"{nm} · {lead_fin[nm]}" for i, (nm, _) in enumerate(traiett.items())}
    gm = grafico_linee(128, 420, 1100, 480, ser, [""] * n0, max(lead_fin.values()) * 1.05, lambda v: fm(v), titolo_y="membri della CER in testa", etich=et, mr=150)
    sv, evb, hb = grafico_barre(1290, 440, 502, sorted(lead_fin.items(), key=lambda kv: -kv[1]), evidenzia=max(lead_fin, key=lead_fin.get), ref=60)
    salva("tra-1", sez("tra-1", False, testa("7 · Tra i match", "La CER in testa, match per match",
          "Ogni match ha un anno diverso (meteo, prezzi ed eventi cambiano col seed): si confronta solo la forma. " + " ".join(f"{a}: {b}." for a, b in lead_fin.items())) + gm + sv + evb + piede(MESI_FONTE + ", manche dei tre match"), "Confronto della CER in testa."))
    ser = [([r["pm"] for r in M["righe"]], c, 5, False, False, M["nome"]) for M, c in zip(match, [C["ossido"], C["ocra_s"], C["valle"]])]
    et = {(i, n0 - 1): M["nome"] for i, M in enumerate(match)}
    gp = grafico_linee(128, 420, 1664, 480, ser, [""] * n0, max(max(r["pm"] for r in M["righe"]) for M in match) * 1.05, lambda v: fm(v), titolo_y="€/MWh, media del turno", etich=et, mr=170)
    salva("tra-2", sez("tra-2", False, testa("7 · Tra i match", "Il prezzo, match per match",
          "Lo stesso anno simulato ha tre estrazioni diverse: i picchi di prezzo cadono in turni diversi, quindi nessuna strategia può contare su un calendario fisso.") + gp + piede(MESI_FONTE + ", manche dei tre match"), "Prezzo medio nei tre match."))
    lim = [("Nessun punteggio", "Il report e la classifica passano solo dal portale. «Più membri» non equivale a «più punti»."),
           ("Altri team da lontano", "Si vedono listino, permanenza, membri a passi di 5, fiducia e reputazione. Non offerte, campagne o cassa."),
           ("Un anno per manche", "Meteo, prezzi ed eventi cambiano da una manche all’altra: i confronti valgono solo per ciò che il protocollo rende uguale.")]
    righe_l = "".join(
        f'<div style="display:flex;align-items:center;gap:40px;height:180px;background:{C["roccia"]};border-radius:16px;border-left:14px solid {C["ossido"]};padding:0 48px;box-sizing:border-box">'
        f'<p style="font-family:Oswald;font-size:120px;font-weight:700;line-height:1;color:{C["ossido"]};width:150px;flex:none">✕</p>'
        f'<div style="display:flex;flex-direction:column;gap:8px"><h3 style="font-size:52px;color:{C["calce"]}">{esc(t)}</h3>'
        f'<p style="font-size:30px;line-height:1.3;color:{C["arenaria"]}">{esc(d)}</p></div></div>'
        for t, d in lim)
    salva("limiti", sez("limiti", True,
        '<p class="eyebrow">7 · LIMITI</p><h2>Cosa non si può dire</h2>'
        f'<div style="position:absolute;left:128px;top:310px;width:1664px;display:flex;flex-direction:column;gap:20px">{righe_l}</div>'
        + piede("docs/analisi-log.md"), "Limiti dell'analisi."))
    salva("chiusura", divisore("chiusura", "Prossimo passo", "Strategie deterministiche, studiate sugli andamenti round per round", "Si parte dagli andamenti dei tre match."), "Chiusura")

    # indice e stile
    adesso = "2026-12-21T22:00:00Z"
    deck = {"v": 5, "createdOnFiles": {"v": 1, "at": adesso}, "lists": "css", "format": {"v": 1, "shared": ["project/deck.css"]}, "title": "Analisi",
            "cover": "cover", "order": ordine, "sections": sezioni,
            "faces": {"oswald": {"family": "Oswald", "href": "https://fonts.googleapis.com/css2?family=Oswald:wght@400..700&display=swap"},
                      "public-sans": {"family": "Public Sans", "href": "https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;700&display=swap"}},
            "designSystems": [{"title": "Design System — CERbero", "namespace": "cerbero", "artifact": "https://claude.ai/artifact/BS8C2g8PZjjki5Su1k8H6o", "version": "1797843435-dc6a", "copiedAt": adesso}]}
    (root / "project" / "deck.json").write_text(json.dumps(deck, ensure_ascii=False, indent=1))
    css = """:root{--ardesia:#1B1D1C;--roccia:#3F4641;--arenaria:#E9E1D2;--calce:#F6F2E9;--pietra:#4E574F;--ocra:#D9902F;--ocra-scura:#80500F;--ossido:#A4432A;--valle:#3F6B52}
section{padding:128px 128px 160px;font-family:'Public Sans',Arial,sans-serif;font-size:32px;line-height:1.45}
h1,h2,h3,.big{font-family:'Oswald',Arial,sans-serif;margin:0;line-height:1.1}
p,ul{margin:0}
h1{font-size:120px}h2{font-size:72px}h3{font-size:44px}
.light{background:var(--arenaria);color:var(--ardesia)}
.dark{background:var(--ardesia);color:var(--arenaria)}
.eyebrow{font-size:24px;letter-spacing:3px;font-weight:600;color:var(--ocra-scura)}
.dark .eyebrow{color:var(--ocra)}
.lettura{font-size:28px;line-height:1.4;margin-top:16px;color:var(--pietra)}
.row{display:flex;gap:32px;margin-top:64px;align-items:stretch}
.card{flex:1;background:var(--calce);border-radius:16px;padding:32px;display:flex;flex-direction:column;gap:16px;box-sizing:border-box}
.foot{position:absolute;left:128px;bottom:64px;width:1500px;font-size:24px;color:var(--pietra)}
.dark .foot{color:var(--arenaria)}
.big{font-size:120px;color:var(--ocra-scura)}
.o{color:var(--ocra)}
table{border-collapse:collapse}
th,td{border-bottom:2px solid var(--pietra);padding:24px 16px;text-align:left}
th{font-family:'Oswald',Arial,sans-serif;font-weight:600}
table.fitta th,table.fitta td{padding:14px 16px}
section:has(.row){display:flex;flex-direction:column}
.row{flex:1}
.node{position:absolute;box-sizing:border-box;border-radius:16px;background:var(--calce);color:var(--ardesia);padding:12px;display:flex;flex-direction:column;justify-content:center;gap:8px;text-align:center}
.node h3{font-size:30px}
.node p{font-size:24px;line-height:1.3}
"""
    (root / "project" / "deck.css").write_text(css)
    print(f"{len(ordine)} slide in {root}")


if __name__ == "__main__":
    costruisci(Path(sys.argv[1]))
