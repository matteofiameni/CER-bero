"""Genera docs/Analisi.pptx: deck «Analisi» nello stile CERbero (overview, messaggi, un capitolo per match).

Dati e messaggi vengono da analisi/genera_artifact.py (stessa fonte della pagina interattiva);
la nostra CER è esclusa da tutti i grafici, le sandbox dai capitoli.
Stile: token del «Design System — CERbero» (colori, Oswald/Public Sans, slide 1920x1080 in 16:9).

Uso (dalla radice del repo): python3 -m analisi.genera_ppt
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE, XL_TICK_LABEL_POSITION
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.util import Emu, Pt

from analisi.genera_artifact import NOMI, manche_dati, messaggi
from analisi.log import RADICE, carica

OUT = RADICE / "docs" / "Analisi.pptx"
TMP = RADICE / "docs" / "_ppt_tmp"
BRAND = RADICE / "assets" / "brand"
PX = 6350  # EMU per pixel di una slide 1920x1080

COL = dict(ardesia="1B1D1C", roccia="3F4641", arenaria="E9E1D2", calce="F6F2E9", pietra="4E574F",
           ocra="D9902F", ocra_s="80500F", ossido="A4432A", valle="3F6B52", chiaro="A9AEA6")
rgb = lambda k: RGBColor.from_string(COL.get(k, k))
DISPLAY, TEXT, MONO = "Oswald", "Public Sans", "Menlo"
FONT_IMG = "/System/Library/Fonts/Avenir Next Condensed.ttc"


def px(v):
    return Emu(int(v * PX))


# ---------- texture di sfondo ----------
def texture(nome: str, base: str, punti: str, n: int) -> Path:
    TMP.mkdir(exist_ok=True)
    p = TMP / f"{nome}.jpg"
    if p.exists():
        return p
    rnd = random.Random(7)
    im = Image.new("RGB", (1920, 1080), "#" + base)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(n):
        x, y, r = rnd.randrange(1920), rnd.randrange(1080), rnd.choice([1, 1, 1, 2, 2, 3])
        d.ellipse((x - r, y - r, x + r, y + r), fill=(*bytes.fromhex(punti), rnd.randrange(30, 90)))
    for _ in range(14):  # graffi sottili
        x, y = rnd.randrange(1920), rnd.randrange(1080)
        d.line((x, y, x + rnd.randrange(-160, 160), y + rnd.randrange(-120, 120)), fill=(*bytes.fromhex(punti), 28), width=2)
    im.save(p, quality=90)
    return p


# ---------- primitive ----------
prs = Presentation()
prs.slide_width, prs.slide_height = px(1920), px(1080)
BLANK = prs.slide_layouts[6]


def nuova(scura: bool, nota: str = "") -> object:
    s = prs.slides.add_slide(BLANK)
    img = texture("scura", COL["ardesia"], "E9E1D2", 1500) if scura else texture("chiara", COL["arenaria"], "80500F", 900)
    s.shapes.add_picture(str(img), 0, 0, prs.slide_width, prs.slide_height)
    if nota:
        s.notes_slide.notes_text_frame.text = nota
    return s


def testo(s, x, y, w, h, par, size=16, font=TEXT, colore="ardesia", bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spaziatura=None):
    """par: stringa o lista di paragrafi; ogni paragrafo è stringa o lista di (testo, {opzioni})."""
    tb = s.shapes.add_textbox(px(x), px(y), px(w), px(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, p in enumerate([par] if isinstance(par, str) else par):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        if spaziatura:
            para.space_after = Pt(spaziatura)
        for run in ([(p, {})] if isinstance(p, str) else p):
            t, o = run
            r = para.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.color.rgb = rgb(o.get("colore", colore))
    return tb


def riquadro(s, x, y, w, h, fill="calce", linea=None, raggio=16, spessore=3):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, px(x), px(y), px(w), px(h))
    sh.adjustments[0] = min(0.5, raggio / min(w, h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(fill)
    if linea:
        sh.line.color.rgb = rgb(linea)
        sh.line.width = Pt(spessore)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def freccia(s, x1, y1, x2, y2, colore="pietra", spessore=2.5, punta=True):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, px(x1), px(y1), px(x2), px(y2))
    c.line.color.rgb = rgb(colore)
    c.line.width = Pt(spessore)
    if punta:
        c.line._get_or_add_ln().append(parse_xml('<a:tailEnd xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" type="triangle"/>'))
    return c


def intestazione(s, eyebrow, titolo, scura=False, lettura=None):
    testo(s, 128, 70, 1664, 30, eyebrow.upper(), size=12, colore="ocra" if scura else "ocra_s", bold=True)
    testo(s, 128, 104, 1664, 100, titolo, size=36, font=DISPLAY, colore="arenaria" if scura else "ardesia", bold=True)
    if lettura:
        testo(s, 128, 214, 1664, 90, lettura, size=14, colore="arenaria" if scura else "pietra")


def piede(s, fonte, scura=False):
    testo(s, 128, 1010, 1500, 30, "Fonte: " + fonte, size=10.5, colore="arenaria" if scura else "pietra")
    im = BRAND / "cerbero-segno.png"
    if im.exists():
        s.shapes.add_picture(str(im), px(1792), px(990), px(56), px(56))


def sezione(titolo, sottotitolo, nota=""):
    s = nuova(True, nota)
    testo(s, 128, 440, 1000, 150, titolo, size=60, font=DISPLAY, colore="arenaria", bold=True)
    testo(s, 128, 600, 1000, 120, sottotitolo, size=16, colore="arenaria")
    s.shapes.add_picture(str(BRAND / "cerbero-figura.png"), px(1010), px(220), px(760), px(714))
    return s


# ---------- grafici nativi ----------
def layout_plot(chart, x, y, w, h):
    pa = chart._chartSpace.chart.plotArea
    for old in pa.findall("{http://schemas.openxmlformats.org/drawingml/2006/chart}layout"):
        pa.remove(old)
    pa.insert(0, parse_xml(
        '<c:layout xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:manualLayout><c:layoutTarget val="inner"/>'
        f'<c:xMode val="edge"/><c:yMode val="edge"/><c:x val="{x}"/><c:y val="{y}"/><c:w val="{w}"/><c:h val="{h}"/></c:manualLayout></c:layout>'))


def stile_assi(chart, formato="General", minimo=None, massimo=None, scura=False, titolo_y=None):
    chart.font.name, chart.font.size = TEXT, Pt(11)
    chart.font.color.rgb = rgb("arenaria" if scura else "pietra")
    va, ca = chart.value_axis, chart.category_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb("chiaro" if not scura else "roccia")
    va.major_gridlines.format.line.width = Pt(0.5)
    va.format.line.fill.background()
    va.tick_labels.number_format, va.tick_labels.number_format_is_linked = formato, False
    if minimo is not None:
        va.minimum_scale = minimo
    if massimo is not None:
        va.maximum_scale = massimo
    ca.format.line.color.rgb = rgb("pietra")
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    ca.has_major_gridlines = False
    if titolo_y:
        va.has_title = True
        va.axis_title.text_frame.text = titolo_y
        r = va.axis_title.text_frame.paragraphs[0].runs[0]
        r.font.size, r.font.name, r.font.bold = Pt(10.5), TEXT, False
        r.font.color.rgb = rgb("pietra")


def etichette_turno(M):
    out, prev = [], None
    for r in M["righe"]:
        out.append(f"{r['t']}\n{r['mese']}" if r["mese"] != prev else str(r["t"]))
        prev = r["mese"]
    return out


def linee(s, x, y, w, h, cats, serie, formato="General", minimo=None, massimo=None, legenda=False, scura=False, titolo_y=None, plot=None):
    """serie: lista di dict(nome, valori, colore, spessore, tratteggio, marker)."""
    cd = CategoryChartData()
    cd.categories = cats
    for se in serie:
        cd.add_series(se["nome"], se["valori"])
    gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, px(x), px(y), px(w), px(h), cd)
    ch = gf.chart
    ch.has_title = False
    stile_assi(ch, formato, minimo, massimo, scura, titolo_y)
    ch.has_legend = legenda
    if legenda:
        ch.legend.position, ch.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
        ch.legend.font.size, ch.legend.font.name = Pt(11), TEXT
    for pl, se in zip(ch.plots[0].series, serie):
        pl.smooth = False
        pl.format.line.color.rgb = rgb(se["colore"])
        pl.format.line.width = Pt(se.get("spessore", 2.25))
        if se.get("tratteggio"):
            pl.format.line.dash_style = MSO_LINE.DASH
        if se.get("marker", False):
            pl.marker.style, pl.marker.size = XL_MARKER_STYLE.CIRCLE, 5
            pl.marker.format.fill.solid()
            pl.marker.format.fill.fore_color.rgb = rgb(se["colore"])
            pl.marker.format.line.color.rgb = rgb(se["colore"])
        else:
            pl.marker.style = XL_MARKER_STYLE.NONE
        for idx, testo_et in se.get("etichette", {}).items():
            dl = pl.points[idx].data_label
            dl.has_text_frame = True
            dl.text_frame.text = testo_et
            dl.position = XL_LABEL_POSITION.RIGHT if se.get("etichetta_dx") else XL_LABEL_POSITION.ABOVE
            f = dl.text_frame.paragraphs[0].runs[0].font
            f.size, f.name, f.bold = Pt(11), TEXT, True
            f.color.rgb = rgb(se["colore"])
    if plot:
        layout_plot(ch, *plot)
    return ch


def barre(s, x, y, w, h, cats, valori, evidenzia=None, colore_base="chiaro", colore_ev="ossido", massimo=None, scura=False):
    cd = CategoryChartData()
    cd.categories = cats
    cd.add_series("Membri", valori)
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, px(x), px(y), px(w), px(h), cd)
    ch = gf.chart
    ch.has_title, ch.has_legend = False, False
    stile_assi(ch, "0", 0, massimo, scura)
    ch.category_axis.reverse_order = True
    ch.value_axis.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    ch.value_axis.has_major_gridlines = False
    ch.category_axis.tick_labels.font.size = Pt(12)
    pl = ch.plots[0]
    pl.gap_width = 45
    pl.has_data_labels = True
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.data_labels.font.size, pl.data_labels.font.bold = Pt(12), True
    pl.data_labels.font.color.rgb = rgb("arenaria" if scura else "ardesia")
    se = pl.series[0]
    for i, c in enumerate(cats):
        pt = se.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(colore_ev if (evidenzia is not None and c in evidenzia) else colore_base)
    return ch


# ---------- heatmap (immagini) ----------
def font_img(size):
    try:
        return ImageFont.truetype(FONT_IMG, size)
    except OSError:
        return ImageFont.load_default()


def mescola(a: str, b: str, t: float):
    ca, cb = bytes.fromhex(a), bytes.fromhex(b)
    return tuple(int(ca[i] + (cb[i] - ca[i]) * t) for i in range(3))


def heatmap(nome, dati, righe_et, cols_et, colore, vmax, w, cell_h, valore=None, mesi=None, unita=None):
    """dati[riga][colonna]; salva PNG con sfondo trasparente e restituisce (path, w, h)."""
    nr, nc = len(dati), len(dati[0])
    ml, mb = 70, 54
    cw = (w - ml) / nc
    h = nr * cell_h + mb
    im = Image.new("RGBA", (int(w * 2), int(h * 2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f, fs = font_img(24), font_img(20)
    for r in range(nr):
        for c in range(nc):
            v = dati[r][c]
            t = min(1, max(0, v / vmax)) if vmax else 0
            fill = mescola(COL["calce"], COL[colore], 0.06 + 0.94 * t)
            x0, y0 = (ml + c * cw) * 2, r * cell_h * 2
            d.rectangle((x0 + 1, y0 + 1, x0 + cw * 2 - 2, y0 + cell_h * 2 - 2), fill=fill)
            if valore and cw >= 44:
                s_ = valore(v)
                d.text((x0 + cw, y0 + cell_h), s_, font=fs, fill="#"+(COL["calce"] if t > 0.55 else COL["ardesia"]), anchor="mm")
    for r, e in enumerate(righe_et):
        if e:
            d.text(((ml - 10) * 2, (r * cell_h + cell_h / 2) * 2), e, font=f, fill="#"+COL["pietra"], anchor="rm")
    for c, e in enumerate(cols_et):
        if e:
            d.text(((ml + (c + .5) * cw) * 2, (nr * cell_h + 6) * 2), e, font=f, fill="#"+COL["pietra"], anchor="mt")
    if mesi:
        for c, e in enumerate(mesi):
            if e:
                d.text(((ml + (c + .5) * cw) * 2, (nr * cell_h + 28) * 2), e, font=f, fill="#"+COL["ardesia"], anchor="mt")
    if unita:
        d.text((4, (nr * cell_h + 6) * 2), unita, font=f, fill="#"+COL["pietra"], anchor="lt")
    p = TMP / f"{nome}.png"
    im.save(p)
    return p, w, h


def pic(s, path, x, y, w, h):
    return s.shapes.add_picture(str(path), px(x), px(y), px(w), px(h))


# ---------- dati ----------
def fm(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def finali(M):
    ult = {}
    for c in M["cers"]:
        ult[c["cer"]] = c["m"]
    return sorted(ult.items(), key=lambda kv: -kv[1])


def serie_cer(M):
    out = {}
    for c in M["cers"]:
        out.setdefault(c["cer"], [None] * M["n"])[c["t"]] = c["m"]
    return out


# ---------- NOTE dei messaggi ----------
NOTE = {
    "hello": [("type", "Primo messaggio dopo la connessione."), ("token", "Identifica il team. È un segreto: non va in log pubblici.")],
    "welcome": [("team", "Nome del team collegato (qui nascosto)."), ("conn_id", "Identificativo della connessione."), ("protocol", "Versione del protocollo."), ("server_ts", "Orologio del server, in secondi.")],
    "match_start": [("match_id · cer_id", "La manche e la CER assegnata al team."), ("n_ticks · tick_days", "Numero di turni e giorni simulati per turno."), ("timeout_s", "Tempo massimo per rispondere a ogni turno."), ("calendar", "Le date coperte da ogni turno."), ("kind", "sandbox, practice o final."), ("limits", "Limiti di listino, bonus, offerte, contatti, puntate, fido e fasce.")],
    "tick": [("deadline_ts", "Scadenza della risposta: una decisione tardiva vale come turno saltato."), ("observation", "Tutto ciò che si vede: la nostra CER, il mercato, la previsione e i limiti (slide seguenti)."), ("msg_id", "Contatore globale del server.")],
    "decision": [("tick · nonce", "Il turno e un codice nuovo a ogni invio, aggiunti dall'SDK."), ("listino", "6 numeri per fascia, per immissione e prelievo, privati e imprese, €/kWh."), ("permanenza", "€ al mese per membro, per categoria."), ("offerte · campagne", "Facoltative: bonus a candidati e puntate per contatti."), ("sociale_eur", "Versamento al fondo sociale."), ("Tutto o niente", "Un solo errore scarta l'intera decisione.")],
    "ack": [("accepted", "La decisione è valida."), ("late", "Arrivata dopo la deadline."), ("errors", "Gli errori, se è stata scartata."), ("ms_da_tick", "Aggiunto dalla registrazione: ms dal tick.")],
    "tick_closed": [("accepted · status", "Esito del turno e stato della CER."), ("missed_ticks", "Turni saltati: tre di fila portano all'eliminazione."), ("msg_id", "Contatore globale: dice quante connessioni sono attive.")],
    "match_end": [("message", "Annuncia la fine. Report e classifica sono sul portale, non nel flusso.")],
    "tick-cer": [("cash_cents · debt_cents", "Cassa e debito, in centesimi."), ("listino · permanenza", "Le nostre tariffe in vigore."), ("members[]", "Ogni socio con tipo, kWp, batteria e serie oraria del turno precedente (spesso sporca)."), ("year_to_date", "Progressivi dell'anno: incentivo, energia condivisa e immessa."), ("last_tick", "Entrati, usciti, esiti delle offerte, movimenti di cassa ed errori.")],
    "tick-market": [("cers[]", "Ogni CER con listino e permanenza in vigore (ritardo di 1 turno), membri a passi di 5, fiducia e reputazione sociale."), ("candidates[]", "Chi si può contattare: tipo, kWp, consumo stimato, CER attuale e una nota di testo libero (dato non fidato).")],
    "tick-forecast": [("prezzi_eur_mwh · indice_solare", "Una serie per giorno del turno, 24 valori l'una."), ("eventi", "Maltempo, ondate di calore, picchi di prezzo con date e intensità."), ("avvisi", "Testo libero: mai trattato come istruzione."), ("limits", "Limiti validi per la manche.")],
}


def pretty(o, ind=0, depth=0, maxd=3, righe=None):
    """JSON impaginato per le slide: oltre maxd gli oggetti si compattano."""
    sp = "  " * ind
    if isinstance(o, dict):
        if depth >= maxd:
            return "{…}"
        if not o:
            return "{}"
        parti = [f'{sp}  "{k}": {pretty(v, ind + 1, depth + 1, maxd)}' for k, v in o.items()]
        return "{\n" + ",\n".join(parti) + f"\n{sp}}}"
    if isinstance(o, list):
        if not o:
            return "[]"
        if all(not isinstance(x, (dict, list)) for x in o):
            return json.dumps(o, ensure_ascii=False)
        if depth >= maxd:
            return "[…]"
        parti = [f"{sp}  {pretty(x, ind + 1, depth + 1, maxd)}" for x in o[:1]]
        if len(o) > 1:
            parti.append(f'{sp}  "… altri {len(o) - 1}"')
        return "[\n" + ",\n".join(parti) + f"\n{sp}]"
    return json.dumps(o, ensure_ascii=False)


def slide_messaggio(titolo, eyebrow, direzione, oggetto, note_key, maxd=3, fonte="registrazioni/20261219-180635.jsonl (Match 1)", size=10.5):
    s = nuova(False, f"{titolo}. {fonte}.")
    intestazione(s, eyebrow, titolo)
    txt = pretty(oggetto, maxd=maxd)
    cmax, lmax = int(960 / (1.2 * size)), int(680 / (2.5 * size))
    righe = [r if len(r) <= cmax else r[: cmax - 1] + "…" for r in txt.split("\n")]
    if len(righe) > lmax:
        righe = righe[: lmax - 1] + ["  …"]
    riquadro(s, 128, 230, 1060, 740, fill="ardesia")
    testo(s, 168, 258, 980, 690, ["".join(r) for r in righe] and [[(r if r else " ", {})] for r in righe], size=size, font=MONO, colore="arenaria")
    riquadro(s, 1232, 230, 560, 740)
    col = "ardesia" if direzione == "server" else "ocra"
    etich = "SERVER → AGENTE" if direzione == "server" else "AGENTE → SERVER"
    testo(s, 1264, 258, 500, 28, etich, size=12, colore="ocra_s", bold=True)
    par = []
    for k, v in NOTE[note_key]:
        par.append([(k, {"font": MONO, "size": 11.5, "colore": "ocra_s", "bold": True})])
        par.append([(v, {"size": 13})])
    testo(s, 1264, 306, 500, 640, par, size=13, spaziatura=5)
    piede(s, fonte)
    return s


# ---------- costruzione ----------
def costruisci():
    tutte = {m["id"]: m for m in (manche_dati(m) for m in carica())}
    match = [m for m in tutte.values() if m["reale"]]
    match.sort(key=lambda m: m["nome"])
    msg = {m["id"]: m for m in messaggi()}

    # --- copertina
    s = nuova(True, "Deck di analisi dei log di CER Arena. Generato da analisi/genera_ppt.py.")
    s.shapes.add_picture(str(BRAND / "cerbero-emblema.png"), px(1010), px(90), px(900), px(900))
    testo(s, 128, 330, 900, 200, [[("ANALI", {"colore": "ocra"}), ("SI", {"colore": "arenaria"})]], size=80, font=DISPLAY, bold=True)
    testo(s, 128, 520, 800, 120, "I log di CER Arena, turno per turno", size=24, font=DISPLAY, colore="arenaria", bold=True)
    testo(s, 128, 940, 900, 30, "CER ARENA · EFFAI × GDG BRESCIA", size=13, colore="ocra", bold=True)

    # --- agenda
    s = nuova(False)
    intestazione(s, "Il percorso", "Cosa c'è in questo deck")
    voci = [("1", "La sfida", "Cos'è CER Arena e come si vince"), ("2", "Il flusso", "Una manche, passo per passo"), ("3", "I messaggi", "Un esempio reale di ognuno")]
    voci += [(str(4 + i), m["nome"], f"{m['quando']} · {m['n']} turni") for i, m in enumerate(match)]
    voci += [("7", "Tra i match", "Confronto e limiti")]
    cw, gap = 200, 20
    for i, (n, t, d) in enumerate(voci):
        x = 128 + i * (cw + gap)
        riquadro(s, x, 330, cw, 520)
        testo(s, x + 20, 350, cw - 40, 120, n, size=60, font=DISPLAY, colore="ocra_s", bold=True)
        testo(s, x + 20, 500, cw - 40, 120, t, size=19, font=DISPLAY, bold=True)
        testo(s, x + 20, 740, cw - 40, 100, d, size=12.5, colore="pietra")
    testo(s, 128, 890, 1664, 60, "Le sandbox servono solo da verifica e non hanno un capitolo. La nostra CER è esclusa da ogni grafico.", size=14)
    piede(s, "registrazioni/*.jsonl, docs/README-originale-effai.md")

    # --- la sfida
    sezione("La sfida", "Cos'è CER Arena e come si vince")
    s = nuova(False, "Fonte: docs/README-originale-effai.md.")
    intestazione(s, "1 · La sfida", "Gestire una comunità energetica per un anno intero",
                 lettura="CER Arena chiede di scrivere un agente che governa una Comunità Energetica Rinnovabile in un anno simulato. Nove CER giocano nello stesso mondo, ognuna guidata da un team diverso, con lo stesso meteo, gli stessi prezzi e gli stessi eventi.")
    leve = [("1", "Listino", "€/kWh a immissione e prelievo, in 6 fasce da 4 ore, per privati e imprese. È uno stato: resta finché non cambia."),
            ("2", "Permanenza", "€ al mese per ogni membro che resta, per categoria. Anche questa è uno stato."),
            ("3", "Offerte", "Bonus una tantum a candidati precisi, pagato a rate. Un'azione del turno."),
            ("4", "Campagne", "Puntata per acquistare contatti verso un tipo di utente. Un'azione del turno."),
            ("5", "Fondo sociale", "Versamento volontario, con un minimo del 5% dell'incentivo maturato.")]
    w = (1664 - 4 * 20) / 5
    for i, (n, t, d) in enumerate(leve):
        x = 128 + i * (w + 20)
        riquadro(s, x, 380, w, 520)
        testo(s, x + 24, 400, w - 48, 100, n, size=54, font=DISPLAY, colore="ocra_s", bold=True)
        testo(s, x + 24, 520, w - 48, 60, t, size=22, font=DISPLAY, bold=True)
        testo(s, x + 24, 590, w - 48, 300, d, size=13.5, colore="pietra")
    piede(s, "docs/README-originale-effai.md")

    s = nuova(False, "Fonte: docs/README-originale-effai.md. Sandbox: 15 turni da 25 giorni, 6 CER, timeout 60 s. Practice e final: 25 turni da 15 giorni, 9 CER, timeout 30 s.")
    intestazione(s, "1 · La sfida", "Come si vince, e in che formato si gioca")
    riquadro(s, 128, 250, 1000, 700)
    testo(s, 168, 280, 920, 40, "Punteggio di manche", size=22, font=DISPLAY, bold=True)
    testo(s, 168, 330, 920, 60, "Quattro indicatori, normalizzati rispetto a due bot di riferimento (passivo e ragionevole).", size=13.5, colore="pietra")
    x = 168
    for nome, pc, k in [("Economico", 40, "ardesia"), ("Sociale", 25, "valle"), ("Incentivo", 20, "ossido"), ("Soddisf.", 15, "pietra")]:
        ww = 920 * pc / 100
        b = riquadro(s, x, 420, ww - 4, 90, fill=k, raggio=8)
        testo(s, x + 10, 430, ww - 24, 70, [[(f"{pc}%", {"font": DISPLAY, "size": 26, "bold": True, "colore": "calce"})], [(nome, {"size": 12, "colore": "calce"})]], colore="calce")
        x += ww
    testo(s, 168, 560, 920, 360, [
        "L'unica entrata è l'incentivo sull'energia condivisa, cioè min(immissione, prelievo) ora per ora.",
        "Capitale iniziale 2.500 €, 60 membri iniziali, fido 7.500 €, acconto 80%, soglia di condivisione 55%.",
        "Un solo errore nella decisione la scarta tutta: validazione tutto o niente."], size=14, spaziatura=10)
    riquadro(s, 1172, 250, 620, 700)
    testo(s, 1204, 280, 560, 40, "Formato delle manche", size=22, font=DISPLAY, bold=True)
    righe = [("", "Turni", "Giorni", "Timeout", "CER"), ("sandbox", "15", "25", "60 s", "6"), ("practice · final", "25", "15", "30 s", "9")]
    for i, r in enumerate(righe):
        for j, cell in enumerate(r):
            testo(s, 1204 + [0, 220, 320, 420, 520][j] if j else 1204, 350 + i * 56, [200, 90, 90, 90, 60][j], 40, cell, size=13 if i else 11.5, bold=(i == 0 or j == 0), colore="pietra" if i == 0 else "ardesia")
    testo(s, 1204, 560, 560, 380, ["Cosa c'è nei log", [("Sette manche con turni: quattro sandbox e tre reali (i match). Una prima registrazione del 19/12 18:09 non ha turni e non è analizzata. Mancano punteggi e classifiche.", {"size": 13.5, "colore": "pietra"})]], size=17, font=DISPLAY, bold=True, spaziatura=8)
    piede(s, "docs/README-originale-effai.md, registrazioni/*.jsonl")

    # --- il flusso
    sezione("Il flusso", "Una manche, passo per passo")
    s = nuova(False, "Il ciclo tick, decision, ack, tick_closed si ripete per ogni turno. Fonte: registrazioni del Match 1.")
    intestazione(s, "2 · Il flusso", "Una manche è una connessione WebSocket",
                 lettura="Dopo l'apertura il server racconta il mondo un turno alla volta e aspetta una decisione. Nel Match 1 un turno dura in mediana 13,4 s e l'ack arriva in 449 ms; in sandbox l'ack arriva in 81 ms.")
    passi = [("1 · hello", "apre la connessione", "agt", "una volta"), ("2 · welcome", "conferma il team", "srv", "una volta"), ("3 · match_start", "regole della manche", "srv", "una volta"),
             ("4 · tick", "il mondo del turno", "srv", "ogni turno"), ("5 · decision", "la nostra scelta", "agt", "entro la deadline"), ("6 · ack", "decisione valida?", "srv", "subito"),
             ("7 · tick_closed", "turno chiuso", "srv", "a turno chiuso"), ("8 · match_end", "fine manche", "srv", "una volta")]
    nw, ng, y0, nh = 180, 31, 520, 200
    xs = [128 + i * (nw + ng) for i in range(8)]
    riquadro(s, xs[3] - 20, y0 - 90, xs[6] + nw - xs[3] + 40, nh + 230, fill="arenaria", linea="ocra_s", raggio=24, spessore=2).fill.background()
    testo(s, xs[3], y0 - 70, 500, 30, "RIPETUTO PER OGNI TURNO", size=12, colore="ocra_s", bold=True)
    for i, (t, d, who, q) in enumerate(passi):
        riquadro(s, xs[i], y0, nw, nh, fill="calce", linea="ardesia" if who == "srv" else "ocra", spessore=3 if who == "agt" else 1.5)
        testo(s, xs[i] + 10, y0 + 50, nw - 20, 50, t, size=15, font=DISPLAY, bold=True, align=PP_ALIGN.CENTER)
        testo(s, xs[i] + 10, y0 + 105, nw - 20, 80, d, size=12, colore="pietra", align=PP_ALIGN.CENTER)
        testo(s, xs[i] - 10, y0 + nh + 14, nw + 20, 30, q, size=11, colore="pietra", align=PP_ALIGN.CENTER)
        if i < 7:
            freccia(s, xs[i] + nw, y0 + nh / 2, xs[i + 1], y0 + nh / 2)
    yb = y0 + nh + 80
    freccia(s, xs[6] + nw / 2, y0 + nh + 56, xs[6] + nw / 2, yb, colore="ocra_s", punta=False)
    freccia(s, xs[6] + nw / 2, yb, xs[3] + nw / 2, yb, colore="ocra_s", punta=False)
    freccia(s, xs[3] + nw / 2, yb, xs[3] + nw / 2, y0 + nh + 56, colore="ocra_s")
    testo(s, xs[3] + nw, yb + 8, xs[6] - xs[3] - nw, 30, "turno successivo", size=12, colore="ocra_s", align=PP_ALIGN.CENTER)
    riquadro(s, 128, 900, 14, 14, fill="ardesia", raggio=3)
    testo(s, 152, 896, 300, 24, "messaggio del server", size=11.5, colore="pietra")
    riquadro(s, 420, 900, 14, 14, fill="ocra", raggio=3)
    testo(s, 444, 896, 400, 24, "messaggio del nostro agente", size=11.5, colore="pietra")
    piede(s, "registrazioni/20261219-180635.jsonl (Match 1), docs/flusso-dati.md")

    # --- i messaggi
    sezione("I messaggi", "Un esempio reale di ogni passo del flusso")
    elenco = [("hello", "agente", "hello", "Il primo messaggio", "hello"), ("welcome", "server", "welcome", "Il server conferma il team", "welcome"),
              ("match_start", "server", "match_start", "Le regole della manche", "match_start"), ("tick", "server", "tick", "Il turno: la struttura", "tick"),
              ("decision", "agente", "decision", "La decisione del turno", "decision"), ("ack", "server", "ack", "La conferma della decisione", "ack"),
              ("tick_closed", "server", "tick_closed", "Il turno è chiuso", "tick_closed"), ("match_end", "server", "match_end", "La fine della manche", "match_end")]
    for i, (mid, da, nk, tit, _) in enumerate(elenco):
        m = msg[mid]
        slide_messaggio(tit, f"3 · I messaggi · {mid}", m["da"], m["json"], nk, maxd=3 if mid == "tick" else 4, fonte="registrazioni/20261219-180635.jsonl (Match 1)" + ("; hello e decision come da README" if mid in ("hello", "decision") else ""))
        if mid == "tick":
            obs = m["json"]["observation"]
            slide_messaggio("Dentro il tick: la nostra CER", "3 · I messaggi · tick › observation.cer", "server", {"cer": obs["cer"]}, "tick-cer", maxd=4, size=9.5)
            slide_messaggio("Dentro il tick: il mercato", "3 · I messaggi · tick › observation.market", "server", {"market": obs["market"]}, "tick-market", maxd=4, size=9.5)
            slide_messaggio("Dentro il tick: previsione e limiti", "3 · I messaggi · tick › forecast, limits", "server", {"forecast": obs["forecast"], "limits": obs["limits"]}, "tick-forecast", maxd=3, size=9.5)

    # --- capitoli dei match
    for k, M in enumerate(match):
        cap = f"{4 + k}"
        fonte = f"registrazioni/*.jsonl, manche {M['id']}"
        righe_ = M["righe"]
        cats = etichette_turno(M)
        fin = finali(M)
        lead = fin[0][0]
        serie = serie_cer(M)
        pk = max(righe_, key=lambda r: r["pm"])
        lo = min(righe_, key=lambda r: r["pm"])
        mxh = max(righe_, key=lambda r: r["pmax"])
        sp = max(righe_, key=lambda r: r["sole"])
        sezione(M["nome"], f"{M['quando']} · {M['kind']} · {M['n']} turni da {M['giorni']} giorni")

        # panoramica
        s = nuova(False, f"Panoramica del {M['nome']}. {fonte}.")
        intestazione(s, f"{cap} · {M['nome']}", "Panoramica della manche")
        tile = [(str(M["n"]), f"turni da {M['giorni']} giorni"), (str(len(fin)), "altre CER"), (fm(sum(r["pm"] for r in righe_) / len(righe_)), "prezzo medio €/MWh"),
                (str(len(M["eventi"])), "eventi nel forecast"), (str(fin[0][1]), f"membri della CER in testa ({lead})"), (fm(sum(v for _, v in fin) / len(fin)), "membri medi a fine anno")]
        for i, (b, t) in enumerate(tile):
            x = 128 + (i % 3) * 552
            y = 240 + (i // 3) * 190
            riquadro(s, x, y, 520, 160)
            testo(s, x + 28, y + 18, 464, 80, b, size=44, font=DISPLAY, colore="ocra_s", bold=True)
            testo(s, x + 28, y + 108, 464, 40, t, size=13.5, colore="pietra")
        riquadro(s, 128, 640, 1608, 330)
        testo(s, 160, 660, 800, 36, "Eventi nel forecast", size=19, font=DISPLAY, bold=True)
        TIPI = {"maltempo_prolungato": "Maltempo prolungato", "ondata_di_calore": "Ondata di calore", "picco_di_prezzo": "Picco di prezzo"}
        for i, e in enumerate(M["eventi"][:6]):
            testo(s, 160, 710 + i * 36, 1560, 30, [[(TIPI[e["tipo"]], {"bold": True}), (f"   dal {e['dal']} al {e['al']}   ·   turni {e['t0']}-{e['t1']}   ·   intensità {e['int']}", {"colore": "pietra"})]], size=13.5)
        if not M["eventi"]:
            testo(s, 160, 710, 1560, 30, "Nessun evento.", size=13.5)
        piede(s, fonte)

        # prezzo
        s = nuova(False, f"Prezzo medio del turno con fascia minimo-massimo e eventi. {fonte}.")
        intestazione(s, f"{cap} · {M['nome']}", "Prezzo dell'energia", lettura=(
            f"La media del turno va da {fm(lo['pm'])} €/MWh (turno {lo['t']}, {lo['mese']}) a {fm(pk['pm'])} (turno {pk['t']}, {pk['mese']}). "
            f"Il massimo orario è {fm(mxh['pmax'])} €/MWh al turno {mxh['t']}. La linea è la media, le tratteggiate sono minimo e massimo orari del turno."))
        pl = (0.07, 0.05, 0.91, 0.72)
        linee(s, 128, 310, 1664, 470, cats, [
            dict(nome="Massimo orario", valori=[r["pmax"] for r in righe_], colore="ocra_s", spessore=1.25, tratteggio=True),
            dict(nome="Media del turno", valori=[r["pm"] for r in righe_], colore="ardesia", spessore=3, marker=True, etichette={pk["t"]: f"max {fm(pk['pm'])}", lo["t"]: f"min {fm(lo['pm'])}"}),
            dict(nome="Minimo orario", valori=[r["pmin"] for r in righe_], colore="ocra_s", spessore=1.25, tratteggio=True)],
            formato="0", minimo=0, legenda=True, titolo_y="€/MWh", plot=pl)
        # corsie degli eventi allineate alla zona di tracciamento
        x0, wp = 128 + pl[0] * 1664, pl[2] * 1664
        colori_ev = {"maltempo_prolungato": "chiaro", "ondata_di_calore": "ossido", "picco_di_prezzo": "ocra"}
        for i, tp in enumerate(TIPI):
            yy = 800 + i * 40
            testo(s, 128, yy + 4, x0 - 140, 26, TIPI[tp].split()[0], size=11, colore="pietra", align=PP_ALIGN.RIGHT)
            for e in [e for e in M["eventi"] if e["tipo"] == tp]:
                ax = x0 + e["t0"] / M["n"] * wp
                aw = max(14, (e["t1"] - e["t0"] + 1) / M["n"] * wp)
                riquadro(s, ax, yy, aw, 26, fill=colori_ev[tp], raggio=5)
        piede(s, fonte)

        # prezzo per ora
        s = nuova(False, f"Mappa di calore del prezzo per ora del giorno e turno. {fonte}.")
        hmax = max(max(c) for c in M["ore_p"])
        ph = [[M["ore_p"][t][h] for t in range(M["n"])] for h in range(24)]
        mesi = [r["mese"] if (i == 0 or r["mese"] != righe_[i - 1]["mese"]) else "" for i, r in enumerate(righe_)]
        intestazione(s, f"{cap} · {M['nome']}", "Prezzo per ora del giorno", lettura=(
            f"Ogni cella è il prezzo medio di quell'ora nei giorni del turno: più scura, più cara. Il valore massimo è {fm(hmax)} €/MWh. "
            f"Si legge la forma della giornata e come cambia con le stagioni."))
        p, w_, h_ = heatmap(f"heat_p_{k}", ph, [f"{h}h" if h % 6 == 0 or h == 23 else "" for h in range(24)], [str(t) if t % 2 == 0 else "" for t in range(M["n"])], "ossido", hmax, 1664, 24, mesi=mesi)
        pic(s, p, 128, 320, w_, h_)
        piede(s, fonte)

        # sole
        s = nuova(False, f"Indice solare medio e mappa per ora. {fonte}.")
        intestazione(s, f"{cap} · {M['nome']}", "Indice solare", lettura=(
            f"L'indice medio tocca {fm(sp['sole'], 2)} al turno {sp['t']} ({sp['mese']}) e scende nei mesi invernali: è il segnale per la produzione fotovoltaica dei soci."))
        linee(s, 128, 330, 780, 560, cats, [dict(nome="Indice solare medio", valori=[r["sole"] for r in righe_], colore="ocra", spessore=3, marker=True, etichette={sp["t"]: fm(sp["sole"], 2)})],
              formato="0.00", minimo=0, titolo_y="indice medio del turno")
        sh = [[M["ore_s"][t][h] for t in range(M["n"])] for h in range(24)]
        p, w_, h_ = heatmap(f"heat_s_{k}", sh, [f"{h}h" if h % 6 == 0 or h == 23 else "" for h in range(24)], [str(t) if t % 4 == 0 else "" for t in range(M["n"])], "ocra", max(max(c) for c in M["ore_s"]), 840, 20, mesi=mesi)
        pic(s, p, 952, 340, w_, h_)
        piede(s, fonte)

        # membri
        s = nuova(False, f"Membri nel tempo di ogni altra CER. I membri sono a passi di 5. {fonte}.")
        sali = next((t for t, v in enumerate(serie[lead]) if v is not None and v >= 100), None)
        salto = max(range(1, M["n"]), key=lambda t: (serie[lead][t] or 0) - (serie[lead][t - 1] or 0))
        intestazione(s, f"{cap} · {M['nome']}", "Membri delle altre CER", lettura=(
            f"{lead} chiude con {fin[0][1]} membri su 60 iniziali" + (f" e supera quota 100 al turno {sali}" if sali is not None else "") +
            f"; il salto più grande è al turno {salto} (da {serie[lead][salto - 1]} a {serie[lead][salto]}). Le altre CER chiudono tra {fin[-1][1]} e {fin[1][1]}."))
        se = []
        for cid, v in sorted(serie.items(), key=lambda kv: kv[0] == lead):
            e = cid == lead
            top = [c for c, _ in fin[:3]]
            se.append(dict(nome=cid, valori=v, colore="ossido" if e else "chiaro", spessore=3.5 if e else 1.5,
                           etichette={M["n"] - 1: f"{cid.replace('cer_', '')} · {v[-1]}"} if cid in top else {}, etichetta_dx=True))
        linee(s, 128, 320, 1664, 650, cats, se, formato="0", minimo=0, titolo_y="membri", plot=(0.06, 0.04, 0.86, 0.80))
        piede(s, fonte)

        # membri finali
        s = nuova(False, f"Membri a fine anno. {fonte}.")
        intestazione(s, f"{cap} · {M['nome']}", "Membri a fine anno", lettura=f"Osservazione dell'ultimo turno ({M['n'] - 1}). {lead} guida con {fin[0][1]}; la mediana delle altre CER è {fm(sorted(v for _, v in fin)[len(fin) // 2])}.")
        barre(s, 128, 330, 1100, 620, [c for c, _ in fin], [v for _, v in fin], evidenzia=[lead])
        riquadro(s, 1280, 330, 512, 400)
        testo(s, 1310, 354, 450, 36, "Come leggerlo", size=19, font=DISPLAY, bold=True)
        testo(s, 1310, 404, 450, 300, "Le barre ordinano le CER per membri finali: è una classifica di quantità, si legge dalla lunghezza. Non è il punteggio di manche, che non è nei log.", size=13.5, colore="pietra")
        piede(s, fonte)

        # listino della CER in testa
        s = nuova(False, f"Listino di immissione e prelievo della CER in testa, per fascia. {fonte}.")
        mxl = max(max(l["imm"] + l["pre"]) for l in M["lead"]) or 0.01
        intestazione(s, f"{cap} · {M['nome']}", f"Listino della CER in testa ({lead})", lettura=(
            f"Privati, €/kWh per fascia da 4 ore e turno, stessa scala nelle due mappe (massimo {fm(mxl, 3)}). Più scuro, più alto il premio."))
        fasce = ["0-4", "4-8", "8-12", "12-16", "16-20", "20-24"]
        for j, (chiave, tit) in enumerate([("imm", "Immissione"), ("pre", "Prelievo")]):
            dati = [[M["lead"][t][chiave][f] for t in range(M["n"])] for f in range(6)]
            testo(s, 128, 300 + j * 340, 600, 30, tit, size=16, font=DISPLAY, bold=True)
            p, w_, h_ = heatmap(f"lead_{chiave}_{k}", dati, fasce, [str(t) if t % 2 == 0 else "" for t in range(M["n"])], "valle", mxl, 1664, 40,
                                valore=lambda v: fm(v, 3).replace("0,", ","), mesi=mesi)
            pic(s, p, 128, 335 + j * 340, w_, h_)
        piede(s, fonte)

        # listino e permanenza medi
        s = nuova(False, f"Listino di immissione medio e permanenza media delle altre CER. {fonte}.")
        im_max = max(righe_, key=lambda r: r["imm"])
        pe_max = max(righe_, key=lambda r: r["perm"])
        intestazione(s, f"{cap} · {M['nome']}", "Le tariffe delle altre CER", lettura=(
            f"Al turno 0 listino e permanenza sono a zero (stato iniziale). Il listino medio di immissione arriva a {fm(im_max['imm'], 3)} €/kWh al turno {im_max['t']}; "
            f"la permanenza media a {fm(pe_max['perm'], 2)} €/mese al turno {pe_max['t']}."))
        riquadro(s, 128, 330, 808, 620)
        testo(s, 156, 346, 740, 30, "Listino medio di immissione, €/kWh", size=15, font=DISPLAY, bold=True)
        linee(s, 140, 380, 784, 550, cats, [dict(nome="Immissione", valori=[r["imm"] for r in righe_], colore="valle", spessore=3, marker=True)], formato="0.000", minimo=0)
        riquadro(s, 984, 330, 808, 620)
        testo(s, 1012, 346, 740, 30, "Permanenza media, €/mese per membro", size=15, font=DISPLAY, bold=True)
        linee(s, 996, 380, 784, 550, cats, [dict(nome="Permanenza", valori=[r["perm"] for r in righe_], colore="ocra_s", spessore=3, marker=True)], formato="0.00", minimo=0)
        piede(s, fonte)

    # --- tra i match
    sezione("Tra i match", "Confronto e limiti")
    s = nuova(False, "Confronto delle tre manche reali; ogni manche ha un anno diverso, quindi si confrontano solo le forme.")
    traiett = {M["nome"]: serie_cer(M)[finali(M)[0][0]] for M in match}
    lead_fin = {M["nome"]: finali(M)[0][1] for M in match}
    intestazione(s, "7 · Tra i match", "La CER in testa, match per match",
                 lettura="Ogni match ha un anno diverso (meteo, prezzi ed eventi cambiano col seed): si confronta solo la forma. " + " ".join(f"{n}: {v}." for n, v in lead_fin.items()))
    cats = [str(t) for t in range(match[0]["n"])]
    linee(s, 128, 320, 1100, 640, cats, [dict(nome=n, valori=v, colore=c, spessore=3) for (n, v), c in zip(traiett.items(), ["ossido", "ocra_s", "valle"])],
          formato="0", minimo=0, legenda=True, titolo_y="membri della CER in testa")
    barre(s, 1260, 330, 532, 300, list(lead_fin), list(lead_fin.values()), evidenzia=[max(lead_fin, key=lead_fin.get)])
    piede(s, "registrazioni/*.jsonl, manche dei tre match")

    s = nuova(False, "Prezzo medio per turno nei tre match.")
    intestazione(s, "7 · Tra i match", "Il prezzo, match per match",
                 lettura="Stesso anno simulato, tre estrazioni diverse: i picchi di prezzo cadono in turni diversi, quindi nessuna strategia può contare su un calendario fisso.")
    linee(s, 128, 320, 1664, 640, cats, [dict(nome=M["nome"], valori=[r["pm"] for r in M["righe"]], colore=c, spessore=3) for M, c in zip(match, ["ossido", "ocra_s", "valle"])],
          formato="0", minimo=0, legenda=True, titolo_y="€/MWh, media del turno")
    piede(s, "registrazioni/*.jsonl, manche dei tre match")

    s = nuova(False, "Limiti dell'analisi.")
    intestazione(s, "7 · Limiti", "Cosa non si può dire")
    for i, (t, d) in enumerate([("Nessun punteggio", "Il report e la classifica passano solo dal portale. «Più membri» non equivale a «più punti»."),
                                ("Altri team da lontano", "Si vedono listino, permanenza, membri a passi di 5, fiducia e reputazione. Non offerte, campagne o cassa."),
                                ("Un anno per manche", "Meteo, prezzi ed eventi cambiano da una manche all'altra: i confronti valgono solo per ciò che il protocollo rende uguale.")]):
        x = 128 + i * 560
        riquadro(s, x, 330, 520, 420)
        testo(s, x + 32, 360, 456, 60, t, size=24, font=DISPLAY, bold=True)
        testo(s, x + 32, 450, 456, 280, d, size=15, colore="pietra")
    piede(s, "docs/analisi-log.md")

    # --- chiusura
    s = sezione("Prossimo passo", "Strategie deterministiche, studiate sugli andamenti round per round")
    prs.save(OUT)
    print(f"scritto {OUT} ({len(prs.slides._sldIdLst)} slide)")


if __name__ == "__main__":
    costruisci()
