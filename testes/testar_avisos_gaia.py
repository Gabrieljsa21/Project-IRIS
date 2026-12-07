# -*- coding: utf-8 -*-
"""Aviso do IRIS ligado pela GAIA (0.6.0): vai por `POST /iris/aviso` para a
Caixa de Avisos dela; com a GAIA fora do ar, fica só no log sem erro."""
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from iris.core import avisos


def _porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_aviso_chega_na_gaia(monkeypatch):
    recebidos = []

    class _Gaia(BaseHTTPRequestHandler):
        def do_POST(self):
            tamanho = int(self.headers.get("Content-Length", 0))
            recebidos.append((self.path, json.loads(self.rfile.read(tamanho))))
            corpo = b'{"ok": true}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *_args):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), _Gaia)
    threading.Thread(target=servidor.handle_request, daemon=True).start()
    monkeypatch.setattr(avisos, "URL_AVISO_GAIA", f"http://127.0.0.1:{servidor.server_address[1]}/iris/aviso")
    avisos._postar_na_gaia("Pasta 'X' não encontrada.")
    servidor.server_close()
    assert recebidos == [("/iris/aviso", {"titulo": "IRIS", "texto": "Pasta 'X' não encontrada."})]


def test_gaia_fora_do_ar_fica_no_log(monkeypatch, caplog):
    monkeypatch.setattr(avisos, "URL_AVISO_GAIA", f"http://127.0.0.1:{_porta_livre()}/iris/aviso")
    avisos._postar_na_gaia("teste")
    assert "não chegou à GAIA" in caplog.text
