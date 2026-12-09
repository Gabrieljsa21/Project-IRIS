# -*- coding: utf-8 -*-
"""O `ActionProvider` que conecta o IRIS à GAIA (Funções da Gaia), ver o
`README.md` deste pacote. Avatar (Overlay) e Animações do VTube Studio saíram
na 0.9.0, junto com o VTube Studio da GAIA (código na tag `arquivo-vts`). O `AnimeTrackerProvider`
mudou pra `iris_plugin_moirai` em 2026-08-24 (ver o README.md dele)."""

import json
import os
import socket
import urllib.request

from iris.core.avisos import avisar_usuario
from iris.plugins.base import ActionProvider

# Servidor novo (2026-08-21) pra "Funções da Gaia" - roda no PROCESSO
# PRINCIPAL da GAIA (`integrations/ponte_gaia.py`), sempre ativo. Ver
# o `README.md` deste pacote.
URL_BASE_BRIDGE = os.environ.get("IRIS_GAIA_BRIDGE_URL", "http://127.0.0.1:8766")


def _porta_responde(url_base, timeout=0.3):
    """Checagem de disponibilidade não-invasiva - só confere se algo está
    escutando na porta (TCP connect), sem chamar nenhuma rota de verdade."""
    try:
        host_porta = url_base.split("://", 1)[-1]
        host, _, porta = host_porta.partition(":")
        with socket.create_connection((host, int(porta or 80)), timeout=timeout):
            return True
    except OSError:
        return False


class FuncoesGaiaProvider(ActionProvider):
    """FUNCIONAL (2026-08-21) - o original (`_abrir_funcao_gaia`) fazia uma
    chamada Python DIRETA em `PainelQt.instancia_atual` do MESMO processo;
    como o IRIS roda separado, isso agora passa pelo servidor HTTP novo do
    processo principal da GAIA (`integrations/ponte_gaia.py`, porta 8766,
    sempre ativo)."""

    id = "gaia_funcoes_gaia"
    rotulo_categoria = "⚙️ Funções da Gaia"
    tempo_limite_segundos = 2.0

    def capacidades(self):
        return {"rede", "controlar_janela"}

    def confirmacao_para(self, item):
        return None  # só comandos reversíveis

    def esta_disponivel(self):
        return _porta_responde(URL_BASE_BRIDGE)

    def listar_subitens(self):
        try:
            with urllib.request.urlopen(URL_BASE_BRIDGE + "/funcoes", timeout=2) as resp:
                return json.loads(resp.read())
        except Exception:
            return []

    def executar(self, item):
        def _chamar():
            try:
                corpo = json.dumps({"rotulo": item}).encode("utf-8")
                req = urllib.request.Request(
                    URL_BASE_BRIDGE + "/funcao", data=corpo, method="POST",
                    headers={"Content-Type": "application/json"},
                )
                urllib.request.urlopen(req, timeout=2)
            except Exception:
                avisar_usuario("Função não aberta: a GAIA não respondeu.")
        self.rodar_em_segundo_plano(_chamar)

# 🔥 `AnimeTrackerProvider` mudou pra `iris_plugin_moirai` em 2026-08-24 - o
# Assistente de Animes deixou de ser hospedado pela GAIA (processo próprio,
# Project-MOIRAI, porta 8768) - ver o README.md de `iris_plugin_moirai`.
