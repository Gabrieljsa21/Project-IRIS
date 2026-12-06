# -*- coding: utf-8 -*-
"""Avisos ao usuário e o logger do IRIS.

O IRIS roda em `pythonw` (sem console): `print` não chega a ninguém. Tudo o
que o usuário precisa saber passa por `avisar_usuario` (balão da bandeja,
ligado por `iris/main.py` via `definir_notificador`) e tudo fica registrado
no log (`iris/registro.py`, ligado em `iris/main.py`). Sem dependência de Qt aqui."""

import logging

registro = logging.getLogger("iris")
_notificador = None


def definir_notificador(funcao):
    """`funcao(mensagem)` mostra o aviso na tela (balão da bandeja)."""
    global _notificador
    _notificador = funcao


def avisar_usuario(mensagem):
    """Registra e mostra ao usuário. Seguro sem notificador (testes, boot)."""
    registro.warning(mensagem)
    if _notificador is not None:
        try:
            _notificador(mensagem)
        except Exception:
            registro.exception("Falha ao mostrar aviso na bandeja")
