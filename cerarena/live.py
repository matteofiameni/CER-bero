"""Arena live: ogni CER è un processo separato che decide da sola; la pagina riceve i turni in diretta (Server-Sent Events).

Uso: python3 -m cerarena.live [porta] [file_genoma_nostro]
Poi apri http://127.0.0.1:<porta>/index.html?live=<seed>  (anche &ritmo=0.5, secondi tra un turno e l'altro).
Il server ascolta solo su 127.0.0.1.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import sys
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from cerarena import strategie as S
from cerarena.batch import scenario
from cerarena.replay import _etichetta, partita

RADICE = Path(__file__).resolve().parent.parent
GENOMA_NOSTRO: dict | None = None


def _lavoratore(conn, genoma: dict):
    """Una CER: riceve l'osservazione, risponde con la decisione. Non condivide stato con le altre."""
    agente = S.costruisci(genoma)
    while True:
        obs = conn.recv()
        if obs is None:
            return
        conn.send(agente.decidi(obs))


class Gestore(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(RADICE / "arena"), **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path != "/live":
            return super().do_GET()
        q = parse_qs(u.query)
        seed = int(q.get("seed", ["7001"])[0])
        ritmo = float(q.get("ritmo", ["0.4"])[0])
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        sc = scenario(seed)
        geni = [json.loads(g) for g in sc.avversari]
        geni.insert(sc.slot, GENOMA_NOSTRO or S.ARCHETIPI["reclutatrice"])
        ctx = mp.get_context("fork")
        pipe, procs = [], []
        for g in geni:
            a, b = ctx.Pipe()
            p = ctx.Process(target=_lavoratore, args=(b, g), daemon=True)
            p.start()
            pipe.append(a); procs.append(p)

        def decidi(obs, _arena):
            for i, o in obs.items():
                pipe[i].send(o)                       # tutte le CER decidono in parallelo
            return {i: pipe[i].recv() for i in obs}

        try:
            for tipo, x in partita(seed, GENOMA_NOSTRO, "nostra", decidi):
                self.wfile.write(f"event: {tipo}\ndata: {json.dumps(x, separators=(',', ':'))}\n\n".encode())
                self.wfile.flush()
                if tipo == "turno":
                    time.sleep(ritmo)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            for a, p in zip(pipe, procs):
                try:
                    a.send(None)
                except OSError:
                    pass
                p.join(timeout=1)


def main():
    global GENOMA_NOSTRO
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8766
    if len(sys.argv) > 2:
        GENOMA_NOSTRO = json.load(open(sys.argv[2]))["genoma"]
    srv = ThreadingHTTPServer(("127.0.0.1", porta), Gestore)
    print(f"arena live su http://127.0.0.1:{porta}/index.html?live=7001")
    srv.serve_forever()


if __name__ == "__main__":
    main()
