# -*- coding: utf-8 -*-
"""Nenhuma aba de Configurações corta conteúdo na lateral nem pede rolagem para
o lado, na menor largura que a janela aceita. Aba nova entra sozinha. O que é
corte quem diz é o componente `largura_qt`."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QWidget

import largura_qt

NOME = "Ferramenta de Produtividade com um nome bem comprido, edição {}"


class PluginFalso:
    id = "plugin_de_teste_com_identificador_comprido"
    rotulo_categoria = "🧩 Categoria de um plugin com nome comprido"
    tempo_limite_segundos = 2.5

    def capacidades(self):
        return {"abrir_programas", "ler_arquivos_do_usuario", "acessar_a_rede_local", "controlar_o_avatar"}


@pytest.fixture
def app():
    app = QApplication.instance() or QApplication([])
    if not largura_qt.carregar_fonte():
        pytest.skip("sem a Segoe UI")
    return app


@pytest.fixture(params=[True, False], ids=["com plugin", "sem plugin"])
def janela(app, dados_isolados, monkeypatch, request):
    """O pior caso de cada aba: listas cheias, nomes e caminhos compridos."""
    from iris.core import app_launcher, radial_menu
    from iris.plugins import registry
    from iris.ui.settings_window import JanelaConfiguracoes

    apps = [NOME.format(i) for i in range(30)]
    monkeypatch.setattr(app_launcher, "listar_nomes_apps_disponiveis", lambda: apps)
    monkeypatch.setattr(app_launcher, "listar_jogos_steam_instalados", lambda: [NOME.format(i).lower() for i in range(30)])
    plugins = [PluginFalso()] if request.param else []
    for funcao in ("providers_registrados", "providers_disponiveis", "disponiveis_em_cache"):
        monkeypatch.setattr(registry, funcao, lambda: plugins)

    radial_menu.criar_perfil("Perfil de trabalho com nome bem comprido", copiar_de=radial_menu.obter_perfil_atual())
    radial_menu.definir_perfil_atual("Perfil de trabalho com nome bem comprido")
    for i in range(12):
        radial_menu.salvar_categoria(f"Categoria comprida de ferramentas de trabalho {i}", apps[:5], icone="📁")
        radial_menu.adicionar_pasta(f"Pasta de projetos do cliente {i}",
                                    f"C:/Workspace/{'pasta_sem_espaco_' * 8}{i}/final")
        radial_menu.definir_apelido(apps[i], "Apelido também comprido para ocupar a linha inteira")
        radial_menu.definir_icone_customizado(apps[i], "🎮")
    radial_menu.salvar_favoritos(apps[:20])
    radial_menu.salvar_pasta_projetos("C:/Workspace/uma_pasta_de_projetos_com_nome_comprido/subpasta")

    janela = JanelaConfiguracoes(atalho_em_uso=lambda: "ctrl+alt+shift+win+space", modo_atalho=lambda: "compartilhado")
    yield janela
    janela.close()


def testar_todas_as_abas(janela):
    vistas = []
    assert largura_qt.medir(janela, ao_medir=vistas.append) == {}
    assert len(vistas) == 6


def testar_largura_inicial(janela):
    assert largura_qt.medir(janela, janela.width()) == {}


def testar_o_medidor_acusa(app):
    """Sem isto, um medidor quebrado aprovaria tudo."""
    tela = QWidget()
    lay = QHBoxLayout(tela)
    for w in (QLabel("um texto comprido demais para a janela"), QPushButton("Botão comprido demais")):
        w.setMinimumWidth(1)
        lay.addWidget(w)
    tela.setMinimumWidth(120)
    achados = " ".join(largura_qt.medir(tela)[""])
    assert "texto cortado" in achados and "botão cortado" in achados


def testar_nomes_do_menu_radial(app, dados_isolados, monkeypatch):
    """O menu desenha o próprio texto: o nome cabe na fatia ou sai com reticências e
    aparece inteiro no balão da fatia em destaque."""
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QFont, QFontMetrics

    from iris.core import hardware_monitor, radial_menu
    from iris.ui import desenho_radial, menu_radial_qt

    monkeypatch.setattr(hardware_monitor, "obter_metricas_sistema", lambda: {"cpu_percent": 1})
    comprido, sem_espaco = NOME.format(1), "Umapalavrasocomnomebemcompridosemespaco"
    radial_menu.salvar_favoritos(["youtube", comprido, sem_espaco])
    baloes = []
    monkeypatch.setattr(menu_radial_qt.dica, "mostrar", lambda texto, area: baloes.append(texto))
    popup = menu_radial_qt.RadialMenuQt()
    popup.show()
    popup.grab()
    nomes = {nome.lower() for nome, _area in popup._nomes_encurtados.values()}
    assert nomes == {comprido.lower(), sem_espaco.lower()}
    for indice in (0, 1, 2):
        popup._definir_hover(0, indice)
    assert [b.lower() for b in baloes] == [comprido.lower(), sem_espaco.lower()]
    popup.close()

    fonte = QFont("Segoe UI", 8, QFont.Bold)
    for largura in (60, 90, 140):
        for texto in ("YouTube", comprido, sem_espaco):
            curto = desenho_radial.encurtar(texto, fonte, largura)
            area = QFontMetrics(fonte).boundingRect(QRect(0, 0, largura, 1000), Qt.AlignHCenter | Qt.TextWordWrap, curto)
            assert area.width() <= largura and area.height() <= desenho_radial.ALTURA_NOME
            assert curto == texto or curto.endswith("…")
