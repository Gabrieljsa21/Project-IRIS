# -*- coding: utf-8 -*-
"""Caminhos do IRIS ancorados na RAIZ do repositório, e não no diretório de
onde o processo foi iniciado: rodar `iris` de outra pasta usa os mesmos dados."""

import os

RAIZ_PROJETO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PASTA_DADOS = os.path.join(RAIZ_PROJETO, "data")


def caminho_dados(nome_arquivo):
    return os.path.join(PASTA_DADOS, nome_arquivo)


def resolver_caminho(caminho):
    """Caminho relativo (formato salvo nos JSONs, ex.: `assets/icones_
    customizados/x.png`) vira absoluto a partir da raiz do projeto; absoluto
    passa direto."""
    if not caminho or os.path.isabs(caminho):
        return caminho
    return os.path.join(RAIZ_PROJETO, caminho)
