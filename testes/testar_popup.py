"""Interações do popup radial (clique, clique do meio, Alt+arrastar, teclado,
busca global, item contextual de plugin) com o Qt fora da tela
(`QT_QPA_PLATFORM=offscreen`): nenhuma janela aparece e nada é lançado."""
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from iris.core import hardware_monitor, radial_menu
from iris.plugins.base import ActionProvider
from iris.ui import menu_radial_qt
from iris.ui.geometria_radial import RAIO_EXTERNO_1, RAIO_INTERNO, angulo_item, fatia_no_anel


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def popup(app, dados_isolados, monkeypatch):
    monkeypatch.setattr(hardware_monitor, "obter_metricas_sistema",
                        lambda: {"cpu_percent": 1, "ram_percent": 2, "gpu_percent": None})
    radial_menu.salvar_favoritos(["bloco de notas", "youtube", "🎮 Steam"])
    janela = menu_radial_qt.RadialMenuQt()
    lancados, executados = [], []
    monkeypatch.setattr(janela, "_lancar", lancados.append)
    monkeypatch.setattr(janela, "_executar_item", lambda categoria, item: executados.append((categoria, item)))
    janela.lancados, janela.executados = lancados, executados
    janela.show()
    yield janela
    janela.close()


def _ponto_favorito(janela, indice):
    capacidade = menu_radial_qt.capacidade_nivel(0)
    angulo = math.radians(angulo_item(indice, capacidade))
    raio = (RAIO_INTERNO + RAIO_EXTERNO_1) / 2
    dx, dy = raio * math.cos(angulo), -raio * math.sin(angulo)
    assert fatia_no_anel(dx, dy, RAIO_INTERNO, RAIO_EXTERNO_1, capacidade, janela.n) == indice
    centro = janela.tamanho_atual / 2
    return QPoint(int(centro + dx), int(centro + dy))


def testar_clique_abre_app_e_categoria(popup):
    QTest.mouseClick(popup, Qt.LeftButton, Qt.NoModifier, _ponto_favorito(popup, 2))
    assert [n["categoria"] for n in popup.pilha] == ["🎮 Steam"]
    QTest.mouseClick(popup, Qt.LeftButton, Qt.NoModifier, _ponto_favorito(popup, 1))
    assert popup.lancados == ["youtube"]


def testar_clique_do_meio_desfavorita(popup):
    QTest.mouseClick(popup, Qt.MiddleButton, Qt.NoModifier, _ponto_favorito(popup, 0))
    assert radial_menu.obter_favoritos() == ["youtube", "🎮 Steam"]


def testar_alt_arrastar_reordena(popup):
    origem, destino = _ponto_favorito(popup, 0), _ponto_favorito(popup, 1)
    QTest.mousePress(popup, Qt.LeftButton, Qt.AltModifier, origem)
    QTest.mouseMove(popup, destino)
    QTest.mouseRelease(popup, Qt.LeftButton, Qt.AltModifier, destino)
    assert radial_menu.obter_favoritos() == ["youtube", "bloco de notas", "🎮 Steam"]


def testar_busca_global_acha_app_fora_dos_favoritos_e_enter_abre(popup):
    QTest.keyClicks(popup, "calc")
    assert popup.filtro_busca == "calc"
    assert popup.rotulos == ["calculadora"]
    QTest.keyClick(popup, Qt.Key_Return)
    assert popup.lancados == ["calculadora"]


def testar_backspace_e_esc_limpam_a_busca_e_esc_fecha(popup):
    QTest.keyClicks(popup, "yo")
    QTest.keyClick(popup, Qt.Key_Backspace)
    assert popup.filtro_busca == "y"
    QTest.keyClick(popup, Qt.Key_Escape)
    assert popup.filtro_busca == ""
    assert popup.rotulos == ["bloco de notas", "youtube", "🎮 Steam"]
    QTest.keyClick(popup, Qt.Key_Escape)
    assert not popup.isVisible()


def testar_setas_escolhem_e_enter_ativa(popup):
    QTest.keyClick(popup, Qt.Key_Right)
    QTest.keyClick(popup, Qt.Key_Right)
    QTest.keyClick(popup, Qt.Key_Return)
    assert popup.lancados == ["youtube"]


def testar_item_contextual_aparece_no_fim_e_executa_pelo_plugin(popup):
    class _Downloads(ActionProvider):
        id = "downloads"
        rotulo_categoria = "📥 Downloads"

        def esta_disponivel(self):
            return True

        def listar_subitens(self):
            return []

        def executar(self, item):
            pass

    provider = _Downloads()
    popup._ao_receber_plugins(([], {"⏳ 2 downloads": provider}))
    assert popup.rotulos[-1] == "⏳ 2 downloads"
    QTest.mouseClick(popup, Qt.MiddleButton, Qt.NoModifier, _ponto_favorito(popup, 3))
    assert "⏳ 2 downloads" not in radial_menu.obter_favoritos()
    QTest.mouseClick(popup, Qt.LeftButton, Qt.NoModifier, _ponto_favorito(popup, 3))
    assert popup.executados == [("📥 Downloads", "⏳ 2 downloads")]


def testar_pintura_com_anel_aberto_e_busca(popup):
    QTest.mouseClick(popup, Qt.LeftButton, Qt.NoModifier, _ponto_favorito(popup, 2))
    QTest.mouseMove(popup, _ponto_favorito(popup, 0))
    assert not popup.grab().isNull()
    QTest.keyClicks(popup, "b")
    assert not popup.grab().isNull()
