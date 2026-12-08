# -*- coding: utf-8 -*-
"""Avisos ao usuário e o logger do IRIS.

O IRIS roda em `pythonw` (sem console): `print` não chega a ninguém. Tudo o
que o usuário precisa saber passa por `avisar_usuario` (balão da bandeja,
ligado por `iris/main.py` via `definir_notificador`) e tudo fica registrado
no log (`iris/registro.py`, ligado em `iris/main.py`). Sem dependência de Qt aqui.

Ligado pela GAIA, sem ícone próprio (0.6.0), o aviso vai para a Caixa de
Avisos dela (`enviar_para_gaia`, `POST /iris/aviso` na ponte da porta 8766),
que decide se também sai em toast."""

import json
import logging
import os
import threading
import urllib.request

registro = logging.getLogger("iris")
_notificador = None

URL_AVISO_GAIA = os.environ.get("IRIS_GAIA_BRIDGE_URL", "http://127.0.0.1:8766") + "/iris/aviso"
TIMEOUT_GAIA_S = 3


def definir_notificador(funcao):
    """`funcao(mensagem)` mostra o aviso na tela (balão da bandeja)."""
    global _notificador
    _notificador = funcao


def avisar_usuario(mensagem, nivel=logging.WARNING):
    """Registra e mostra ao usuário. Seguro sem notificador (testes, boot).

    `nivel` vale só para o log: falha fica em WARNING (padrão); notícia que
    não é problema ("Novo(s) em Projects") passa `logging.INFO`, para não
    poluir o filtro de ERROR e WARNING do log."""
    registro.log(nivel, mensagem)
    if _notificador is not None:
        try:
            _notificador(mensagem)
        except Exception:
            registro.exception("Falha ao mostrar aviso na bandeja")


def enviar_para_gaia(mensagem):
    """Manda o aviso para a Caixa de Avisos da GAIA numa thread à parte, para
    não travar o menu. Se a GAIA não responder, o aviso fica só no log."""
    threading.Thread(target=_postar_na_gaia, args=(mensagem,), daemon=True, name="aviso-gaia").start()


def _postar_na_gaia(mensagem):
    corpo = json.dumps({"titulo": "IRIS", "texto": mensagem}).encode("utf-8")
    pedido = urllib.request.Request(URL_AVISO_GAIA, data=corpo, method="POST",
                                    headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT_GAIA_S) as resposta:
            if not json.loads(resposta.read() or b"{}").get("ok"):
                registro.warning("A GAIA recusou o aviso: %s", mensagem)
    except Exception as erro:
        registro.warning("Aviso não chegou à GAIA (%s): %s", erro, mensagem)
