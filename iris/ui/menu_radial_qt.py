# -*- coding: utf-8 -*-
"""Menu Radial em PySide6 - popup circular com N anéis concêntricos
(favoritos SEMPRE visíveis no anel mais interno; clicar numa categoria empurra
mais um anel pra fora, sem fechar os anteriores) e cores vivas só na fatia em
destaque. Portado de `Project G.A.I.A/assistant/ui/menu_radial_qt.py` (ver
`docs/ARQUITETURA.md` na raiz do repo pro histórico da extração e os 4 pontos de
acoplamento com a GAIA que saíram daqui).

Este popup é o CORE do IRIS - zero dependência de GAIA. Categorias extras
(Funções da Gaia, Avatar Overlay, Animações do VTube Studio, Anime Tracker)
não existem aqui: são registradas em runtime por um plugin opcional (ver
`iris/plugins/registry.py` e `plugins/iris_plugin_gaia/`), consultado só
através da interface `ActionProvider` (`iris/plugins/base.py`) - o popup
nunca importa nada de um plugin específico.

Disparado pelo hotkey GLOBAL (Ctrl+Alt+Espaço, registrado em `iris/main.py`)
via `mostrar_menu_radial_qt()` - chamado na thread do hook de teclado, por
isso `main.py` marshalla a chamada pra thread do Qt via `Signal.emit()` antes
de chamar isto (mesmo padrão documentado em `docs/ARQUITETURA.md`)."""
import math
import os
import threading

from PySide6.QtCore import Qt, QTimer, QVariantAnimation, QEasingCurve, Signal
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QWidget

import iris.core.radial_menu as radial_menu
import iris.core.app_launcher as app_launcher_mod
import iris.core.hardware_monitor as hardware_monitor
from iris.core.avisos import avisar_usuario, registro
from iris.plugins import registry as plugin_registry
from iris.ui.geometria_radial import (
    ITEM_MAIS_PAGINA, MAX_NIVEIS_ANINHADOS, RAIO_EXTERNO_1, RAIO_INTERNO,
    angulo_item as _angulo_item,
    corresponde_busca,
    resultados_busca,
    dividir_icone_rotulo as _dividir_icone_rotulo,
    fatia_no_anel as _fatia_no_anel,
    margem_ancora_que_cabe as _margem_ancora_que_cabe,
    paginar,
    raio_externo_nivel as _raio_externo_nivel,
    raio_interno_nivel as _raio_interno_nivel,
    tamanho_para_profundidade as _tamanho_para_profundidade,
)
from iris.ui.desenho_radial import (
    DesenhoRadial, capacidade_nivel, categoria_favoritavel,
)
from iris.ui.qt_widgets import confirmar_acao


# Geometria pura (raios, ângulos, hit-test, paginação) mora em
# `iris/ui/geometria_radial.py` e a pintura em `iris/ui/desenho_radial.py`.
# Aqui ficam estado e interação.
CRESCIMENTO_HOVER = 14


def _profundidade_maxima_configurada(favoritos_atuais, categorias_plugins):
    """Quantos anéis de categoria-dentro-de-categoria são ALCANÇÁVEIS de
    verdade a partir dos favoritos ATUAIS - não o teto técnico
    (`MAX_NIVEIS_ANINHADOS`, que só limita o quanto DÁ pra aninhar) nem
    "quantas categorias existem no sistema" (uma categoria que existe mas
    não está favoritada agora não é alcançável nesta sessão do popup - a
    lista de favoritos não muda sem recriar o popup). Se não há NENHUMA
    categoria favoritada, o popup nunca vai abrir um 2º anel - reservar
    margem pra isso seria espaço 100% desperdiçado. Só categorias PRÓPRIAS
    do usuário aninham mais categorias dentro - categorias de plugin e os 3
    itens especiais (Pastas/Recentes/Steam) sempre abrem uma lista achatada,
    nunca um anel mais fundo."""
    categorias = radial_menu.obter_categorias()
    nomes_categoria = set(categorias.keys())
    categorias_planas = set(CATEGORIAS.keys()) | set(categorias_plugins)
    todas_categorias = nomes_categoria | categorias_planas

    def _profundidade(nome, visitados):
        if nome in categorias_planas:
            return 1
        if nome not in nomes_categoria or nome in visitados:
            return 0  # não é categoria, ou ciclo (A contém B, B contém A)
        visitados = visitados | {nome}
        itens = categorias.get(nome, {}).get("itens", [])
        sub_categorias = [it for it in itens if it in todas_categorias]
        if not sub_categorias:
            return 1
        return 1 + max(_profundidade(sub, visitados) for sub in sub_categorias)

    categorias_favoritadas = [f for f in favoritos_atuais if f in todas_categorias]
    if not categorias_favoritadas:
        return 0
    profundidade_real = max(_profundidade(nome, frozenset()) for nome in categorias_favoritadas)
    return min(profundidade_real, MAX_NIVEIS_ANINHADOS - 1)


ICONES_PASTA = ("📂", "📁")

# ---------------------------------------------------------------------------
# Categorias com conteúdo resolvido em runtime (valor None - ver
# `_subitens_de`). Categorias GENÉRICAS criadas pelo usuário
# (`radial_menu.obter_categorias()`) não entram aqui, são consultadas à parte
# - uma categoria genérica pode conter OUTRA categoria genérica como item,
# permitindo aninhar mais de 1 nível. Categorias de um PLUGIN (ver
# `iris.plugins.registry`) também não entram aqui - são consultadas em
# runtime via `plugin_registry.providers_disponiveis()`.
# ---------------------------------------------------------------------------
CATEGORIAS = {
    radial_menu.ITEM_PASTAS: None,
    radial_menu.ITEM_RECENTES: None,
    radial_menu.ITEM_STEAM: None,
}

# Linhas informativas (sem ação) usadas quando uma categoria dinâmica não tem
# nada de verdade pra mostrar ainda - reconhecidas por `_executar_item` pra
# não tentar "executar" um aviso.
_PREFIXOS_INFO = ("ℹ️", "⏳")


def _e_categoria(rotulo, categorias_plugins):
    return (
        rotulo in CATEGORIAS
        or rotulo in radial_menu.obter_categorias()
        or rotulo in categorias_plugins
    )


def _favoritos_efetivos(categorias_plugins):
    """Favoritos do perfil atual que aparecem AGORA: ficam de fora os
    desativados (categoria desligada ou item desligado) e as categorias de
    plugin cujo serviço não está respondendo (`categorias_plugins` = só as
    disponíveis). Todos continuam na posição salva em `obter_favoritos()`,
    pra reaparecer no mesmo lugar."""
    favoritos = list(radial_menu.obter_favoritos())
    categorias = radial_menu.obter_categorias()
    desativados_fav = radial_menu.obter_favoritos_desativados()
    plugins_registrados = {p.rotulo_categoria for p in plugin_registry.providers_registrados()}
    return [
        f for f in favoritos
        if not (f in categorias and not categorias[f].get("ativa", True))
        and f not in desativados_fav
        and not (f in plugins_registrados and f not in categorias_plugins)
    ]


class RadialMenuQt(DesenhoRadial, QWidget):
    # Resultado de trabalho feito em thread comum volta pra thread do Qt por
    # sinal - nunca mexer no widget (nem `update()`) de fora dela.
    _metricas_prontas = Signal(dict)
    _plugins_prontos = Signal(object)   # (disponíveis, {rótulo contextual: provider})

    def __init__(self):
        super().__init__()
        # Disponibilidade dos plugins: abre com o resultado da última
        # checagem (sem rede) e se corrige quando a checagem em segundo plano
        # terminar - o popup nunca espera o timeout de um serviço parado.
        self._plugins = {p.rotulo_categoria: p for p in plugin_registry.disponiveis_em_cache()}
        self._contextuais = {}   # itens que um plugin pôs no anel de favoritos agora (`itens_contextuais`)
        self._plugins_prontos.connect(self._ao_receber_plugins)
        self._metricas_prontas.connect(self._ao_receber_metricas)
        self._cache_brilho = {}
        self.favoritos_completos = self._favoritos_com_contextuais()
        self.pagina_1 = 0
        self.total_paginas_1 = 1
        self.rotulos = []
        self.n = 0

        # Pilha de níveis ABERTOS além do de favoritos; pilha[0] = 1º anel
        # aberto (clicando uma categoria em favoritos), pilha[1] = 2º anel
        # (clicando uma categoria DENTRO do 1º), etc. Cada entrada:
        # {"categoria": rótulo que abriu este nível, "completos": [...],
        #  "exibidos": [...], "pagina": 0, "total_paginas": 1, "hover": None}.
        self.pilha = []

        self.filtro_busca = ""
        self._universo_busca = None     # apps e pastas conhecidos, lidos na 1ª tecla da busca

        self.indice_hover = None            # hover no anel de FAVORITOS (nível 0)
        self.crescimento_atual = {}         # (chave_nivel, indice) -> px crescidos
        self.animacoes = {}

        self._arrastando_indice = None      # índice sendo arrastado no anel de favoritos (Alt+arrastar), ou None
        self._ancora_tela = None            # (cx, cy) fixo - o popup só REDIMENSIONA em volta dele, nunca se move
        self.tamanho_atual = _tamanho_para_profundidade(0)

        # Ícones reais dos jogos da Steam - lidos 1x aqui (não a cada
        # redesenho, que roda toda hora por causa do relógio).
        self._icones_steam = app_launcher_mod.obter_icones_jogos_steam()

        self._recalcular_exibidos()

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._reposicionar_para_profundidade()

        self.metricas = {"cpu_percent": None, "ram_percent": None, "gpu_percent": None}
        self._buscar_metricas_async()
        self._timer_metricas = QTimer(self)
        self._timer_metricas.timeout.connect(self._buscar_metricas_async)
        # 8s - cada tick cria uma thread + um subprocess nvidia-smi
        # (obter_metricas_sistema); o popup normalmente fica aberto pouco
        # tempo, 8s já é granularidade suficiente pro mostrador de CPU/RAM/GPU
        # sem dobrar o custo de subprocess à toa.
        self._timer_metricas.start(8000)

        self._timer_relogio = QTimer(self)
        self._timer_relogio.timeout.connect(self.update)
        self._timer_relogio.start(1000)

        threading.Thread(target=self._checar_plugins, daemon=True).start()

    def _favoritos_com_contextuais(self):
        """Favoritos que aparecem agora + os itens contextuais dos plugins,
        no fim do anel (nunca salvos nos favoritos)."""
        favoritos = _favoritos_efetivos(self._plugins)
        return favoritos + [r for r in self._contextuais if r not in favoritos]

    def _checar_plugins(self):
        disponiveis = plugin_registry.atualizar_disponibilidade()
        contextuais = plugin_registry.itens_contextuais(disponiveis)
        try:
            self._plugins_prontos.emit((disponiveis, contextuais))
        except RuntimeError:
            pass  # popup já foi fechado

    def _ao_receber_plugins(self, resultado):
        disponiveis, contextuais = resultado
        novos = {p.rotulo_categoria: p for p in disponiveis}
        if set(novos) == set(self._plugins) and list(contextuais) == list(self._contextuais):
            return
        self._plugins = novos
        self._contextuais = contextuais
        self.favoritos_completos = self._favoritos_com_contextuais()
        if any(n["categoria"] not in novos and plugin_registry.provider_por_categoria(n["categoria"]) for n in self.pilha):
            self.pilha = []
            self._reposicionar_para_profundidade()
        self._recalcular_exibidos()
        self.update()

    # ------------------------------------------------------------------
    # Janela dinâmica - só ocupa o espaço que a profundidade atual precisa,
    # crescendo/encolhendo em volta de uma ÂNCORA fixa (o ponto onde o cursor
    # estava ao abrir, já clampado pro tamanho MÁXIMO possível) - assim o
    # popup nunca "pula" de posição ao abrir/fechar um nível, só muda de
    # tamanho ao redor do mesmo centro.
    # ------------------------------------------------------------------
    def _reposicionar_para_profundidade(self):
        if self._ancora_tela is None:
            cursor_pos = QCursor.pos()
            # `screenAt(cursor_pos)` acha o monitor que contém o cursor AGORA
            # (em vez de sempre abrir no monitor primário, ignorando onde o
            # mouse estava de verdade em setups com mais de 1 monitor).
            tela_atual = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
            tela = tela_atual.geometry()
            # Margem por EIXO, não uma única pros dois - a altura de um monitor
            # comum não comporta a mesma margem que a largura (ver
            # `_margem_ancora_que_cabe`). E baseada no que está REALMENTE
            # configurado agora, não no teto técnico (ver
            # `_profundidade_maxima_configurada`).
            profundidade_desejada = _profundidade_maxima_configurada(self.favoritos_completos, self._plugins)
            margem_x = _margem_ancora_que_cabe(tela.width(), profundidade_desejada)
            margem_y = _margem_ancora_que_cabe(tela.height(), profundidade_desejada)
            cx = max(tela.left() + margem_x, min(cursor_pos.x(), tela.right() - margem_x))
            cy = max(tela.top() + margem_y, min(cursor_pos.y(), tela.bottom() - margem_y))
            self._ancora_tela = (cx, cy)

        tamanho = _tamanho_para_profundidade(len(self.pilha))
        self.tamanho_atual = tamanho
        self.setFixedSize(tamanho, tamanho)
        cx, cy = self._ancora_tela
        self.move(int(cx - tamanho / 2), int(cy - tamanho / 2))

    # ------------------------------------------------------------------
    # Busca / paginação
    # ------------------------------------------------------------------
    def _aplicar_filtro(self, lista):
        if not self.filtro_busca:
            return lista
        return [
            r for r in lista
            if corresponde_busca(self.filtro_busca, _dividir_icone_rotulo(r)[1], r, radial_menu.obter_apelido(r))
        ]

    def _universo(self):
        """Tudo o que a busca global alcança além dos favoritos: apps
        conhecidos (fixos, escaneados, manuais) e pastas. Lido uma vez por
        popup, na primeira tecla, para a abertura não pagar a leitura."""
        if self._universo_busca is None:
            pastas = [f"📁 {nome}" for nome in radial_menu.obter_pastas()]
            self._universo_busca = app_launcher_mod.listar_nomes_apps_disponiveis() + pastas
        return self._universo_busca

    def _paginar(self, lista, pagina, limite):
        return paginar(lista, pagina, limite)

    def _recalcular_nivel(self, indice_pilha):
        nivel = self.pilha[indice_pilha]
        filtrados = self._aplicar_filtro(nivel["completos"])
        limite = radial_menu.obter_limite_por_camada_subitens()
        nivel["exibidos"], nivel["pagina"], nivel["total_paginas"] = self._paginar(filtrados, nivel["pagina"], limite)
        nivel["hover"] = None

    def _recalcular_exibidos(self):
        if self.filtro_busca:
            filtrados1 = resultados_busca(self.filtro_busca, self.favoritos_completos, self._universo(), radial_menu.obter_apelido)
        else:
            filtrados1 = self.favoritos_completos
        self.rotulos, self.pagina_1, self.total_paginas_1 = self._paginar(filtrados1, self.pagina_1, radial_menu.obter_limite_por_camada_favoritos())
        self.n = len(self.rotulos)
        self.indice_hover = None
        self.crescimento_atual = {}
        for i in range(len(self.pilha)):
            self._recalcular_nivel(i)
        self._atualizar_hover_cursor_atual()

    def _cadeia_categorias_atual(self):
        """Nomes de categoria já abertos AGORA em qualquer ponto da pilha -
        proteção contra ciclo (categoria A contém B, B contém A de volta):
        nunca deixa empilhar uma categoria que já está aberta em algum nível
        do caminho atual."""
        return {n["categoria"] for n in self.pilha}

    def _referencia_nivel(self, indice_nivel, quantidade_exibida):
        """Ângulo onde a fatia 0 desse anel fica - 90° (topo) pro anel de
        favoritos (nível 0, sem "pai"); pros demais, CENTRALIZADO em volta do
        ângulo onde o botão que abriu esse nível está na tela. Sem âncora
        salva (não deveria acontecer pra nível >= 1, mas não trava se
        acontecer), cai no comportamento antigo (topo)."""
        if indice_nivel <= 0:
            return 90.0
        ancora = self.pilha[indice_nivel - 1].get("angulo_ancora")
        if ancora is None:
            return 90.0
        passo = 360.0 / capacidade_nivel(indice_nivel)
        return (ancora + (quantidade_exibida - 1) * passo / 2) % 360

    def _empilhar_categoria(self, categoria, angulo_ancora=None):
        radial_menu.registrar_uso(categoria)
        nivel = {"categoria": categoria, "completos": self._subitens_de(categoria), "exibidos": [], "pagina": 0, "total_paginas": 1, "hover": None, "angulo_ancora": angulo_ancora}
        self.pilha.append(nivel)
        self._recalcular_nivel(len(self.pilha) - 1)
        self._reposicionar_para_profundidade()
        self._atualizar_hover_cursor_atual()

    def wheelEvent(self, event):
        delta = 1 if event.angleDelta().y() < 0 else -1
        pos = event.position()
        cx = cy = self.tamanho_atual / 2
        distancia = math.hypot(pos.x() - cx, pos.y() - cy)

        if RAIO_INTERNO <= distancia <= RAIO_EXTERNO_1:
            if self.total_paginas_1 > 1:
                self.pagina_1 += delta
                self._recalcular_exibidos()
                self.update()
            return

        for indice_nivel in range(len(self.pilha), 0, -1):
            r_int = _raio_interno_nivel(indice_nivel)
            r_ext = _raio_externo_nivel(indice_nivel)
            if r_int <= distancia <= r_ext:
                nivel = self.pilha[indice_nivel - 1]
                if nivel["total_paginas"] > 1:
                    nivel["pagina"] += delta
                    self._recalcular_nivel(indice_nivel - 1)
                    self._atualizar_hover_cursor_atual()
                return

    def _buscar_metricas_async(self):
        def _trabalho():
            metricas = hardware_monitor.obter_metricas_sistema()
            try:
                self._metricas_prontas.emit(metricas)
            except RuntimeError:
                pass  # popup já foi fechado

        threading.Thread(target=_trabalho, daemon=True).start()

    def _ao_receber_metricas(self, metricas):
        self.metricas = metricas
        self.update()

    def _subitens_de(self, categoria):
        if categoria == radial_menu.ITEM_PASTAS:
            pastas = radial_menu.obter_pastas()
            if not pastas:
                return ["ℹ️ Nenhuma pasta configurada (Configurações > Pastas)"]
            return [f"📁 {nome}" for nome in pastas.keys()]
        if categoria == radial_menu.ITEM_RECENTES:
            recentes = radial_menu.obter_recentes()
            if not recentes:
                return ["ℹ️ Nada usado ainda"]
            return list(recentes)
        if categoria == radial_menu.ITEM_STEAM:
            jogos_instalados = app_launcher_mod.listar_jogos_steam_instalados()
            ordem = radial_menu.mesclar_ordem_steam(jogos_instalados)
            desativados = radial_menu.obter_steam_desativados()
            jogos = [j for j in ordem if j not in desativados]
            if not jogos:
                return ["ℹ️ Nenhum jogo da Steam ativo (escaneie/ative em Configurações > Steam)"]
            return jogos
        provider = plugin_registry.provider_por_categoria(categoria)
        if provider:
            try:
                return provider.listar_subitens() or ["ℹ️ Nada disponível agora"]
            except Exception:
                return ["ℹ️ Erro ao consultar este plugin"]
        categorias_usuario = radial_menu.obter_categorias()
        if categoria in categorias_usuario:
            itens = categorias_usuario[categoria].get("itens", [])
            desativados = set(categorias_usuario[categoria].get("itens_desativados", []))
            return [i for i in itens if i not in desativados]
        return CATEGORIAS.get(categoria) or []

    def _iniciar_animacao(self, chave, destino):
        anim_antiga = self.animacoes.get(chave)
        if anim_antiga:
            anim_antiga.stop()
        origem = self.crescimento_atual.get(chave, 0)
        anim = QVariantAnimation(self)
        anim.setStartValue(float(origem))
        anim.setEndValue(float(destino))
        anim.setDuration(180)
        anim.setEasingCurve(QEasingCurve.OutCubic)

        def _aplicar(valor, c=chave):
            self.crescimento_atual[c] = valor
            self.update()

        anim.valueChanged.connect(_aplicar)
        anim.start()
        self.animacoes[chave] = anim

    def _atualizar_hover(self, pos):
        """Recalcula qual fatia está sob `pos` (coordenadas locais do popup),
        em favoritos e em qualquer nível aberto - também precisa ser chamado
        depois de QUALQUER mudança de conteúdo que não vem de um movimento de
        mouse de verdade (paginar clicando "▸ Mais", abrir uma categoria,
        rolar o scroll, digitar na busca): sem isso, se o conteúdo de um anel
        muda mas o cursor não se move nem 1px, o Qt nunca dispara
        `mouseMoveEvent` de novo, e o destaque de hover fica "grudado" na
        posição antiga mesmo já mostrando um item diferente ali."""
        cx = cy = self.tamanho_atual / 2
        dx, dy = pos.x() - cx, pos.y() - cy

        self._definir_hover(0, _fatia_no_anel(dx, dy, RAIO_INTERNO, RAIO_EXTERNO_1, capacidade_nivel(0), self.n))
        for indice_nivel in range(1, len(self.pilha) + 1):
            self._definir_hover(indice_nivel, self._fatia_sob(indice_nivel, dx, dy))

    def _fatia_sob(self, indice_nivel, dx, dy):
        """Índice da fatia do anel `indice_nivel` (>= 1) sob o ponto, ou None."""
        nivel = self.pilha[indice_nivel - 1]
        n_nivel = len(nivel["exibidos"])
        if not n_nivel:
            return None
        return _fatia_no_anel(
            dx, dy, _raio_interno_nivel(indice_nivel), _raio_externo_nivel(indice_nivel),
            capacidade_nivel(indice_nivel), n_nivel, self._referencia_nivel(indice_nivel, n_nivel),
        )

    def _itens_do_anel(self, indice_nivel):
        return self.rotulos if indice_nivel == 0 else self.pilha[indice_nivel - 1]["exibidos"]

    def _hover_do_anel(self, indice_nivel):
        return self.indice_hover if indice_nivel == 0 else self.pilha[indice_nivel - 1]["hover"]

    def _definir_hover(self, indice_nivel, indice):
        """Único lugar que muda a fatia em destaque de um anel (0 =
        favoritos) - usado pelo mouse e pelas setas do teclado."""
        anterior = self._hover_do_anel(indice_nivel)
        if anterior == indice:
            return
        if indice_nivel == 0:
            self.indice_hover = indice
        else:
            self.pilha[indice_nivel - 1]["hover"] = indice
        chave = f"n{indice_nivel}"
        if anterior is not None:
            self._iniciar_animacao((chave, anterior), 0)
        if indice is not None:
            self._iniciar_animacao((chave, indice), CRESCIMENTO_HOVER)

    def _atualizar_hover_cursor_atual(self):
        self._atualizar_hover(self.mapFromGlobal(QCursor.pos()))
        self.update()

    def _atualizar_icone_cursor(self, alt_pressionado):
        """Mãozinha aberta com Alt segurado sobre o popup, fechada durante o
        arrasto de verdade, seta normal o resto do tempo."""
        if self._arrastando_indice is not None:
            self.setCursor(Qt.ClosedHandCursor)
        elif alt_pressionado:
            self.setCursor(Qt.OpenHandCursor)
        else:
            self.unsetCursor()

    def mouseMoveEvent(self, event):
        pos = event.position()
        self._atualizar_icone_cursor(bool(event.modifiers() & Qt.AltModifier))

        if self._arrastando_indice is not None:
            # Alt+arrastar reordenando ao vivo - troca o item arrastado de
            # lugar com o que estiver embaixo do cursor agora, na hora, sem
            # esperar soltar o botão.
            cx = cy = self.tamanho_atual / 2
            dx, dy = pos.x() - cx, pos.y() - cy
            indice_alvo = _fatia_no_anel(dx, dy, RAIO_INTERNO, RAIO_EXTERNO_1, capacidade_nivel(0), self.n)
            self.indice_hover = self._arrastando_indice
            if indice_alvo is not None and indice_alvo != self._arrastando_indice:
                self.rotulos[self._arrastando_indice], self.rotulos[indice_alvo] = self.rotulos[indice_alvo], self.rotulos[self._arrastando_indice]
                self.favoritos_completos = list(self.rotulos)
                self._arrastando_indice = indice_alvo
            self.update()
            return

        self._atualizar_hover(pos)

    def mousePressEvent(self, event):
        cx = cy = self.tamanho_atual / 2
        pos = event.position()
        dx, dy = pos.x() - cx, pos.y() - cy

        if event.button() == Qt.LeftButton and event.modifiers() & Qt.AltModifier:
            indice_1 = _fatia_no_anel(dx, dy, RAIO_INTERNO, RAIO_EXTERNO_1, capacidade_nivel(0), self.n)
            if indice_1 is not None:
                # `self.rotulos` é só o que está VISÍVEL agora - se algum
                # favorito estiver oculto (busca ativa, paginado, desativado,
                # ou dentro de uma categoria desativada), ele não está em
                # `self.rotulos` e seria APAGADO da lista real ao salvar.
                # Comparar com `radial_menu.obter_favoritos()` (a lista BRUTA
                # salva, sem nenhum filtro) - não com `self.favoritos_completos`,
                # que já vem filtrada e por isso nunca detectaria um item
                # desativado faltando.
                if self.filtro_busca or self.total_paginas_1 > 1 or len(self.rotulos) != len(radial_menu.obter_favoritos()):
                    avisar_usuario("Arrastar pra reordenar só funciona sem busca, com todos os favoritos numa página e nenhum desativado. Nesses casos, reordene em Configurações.")
                    return
                self._arrastando_indice = indice_1
                self._atualizar_icone_cursor(True)
                return

        # Do anel mais EXTERNO (aberto por último) pro mais interno - clique
        # no anel visível na frente tem prioridade.
        for indice_nivel in range(len(self.pilha), 0, -1):
            indice = self._fatia_sob(indice_nivel, dx, dy)
            if indice is not None:
                self._ativar(indice_nivel, indice, event.button())
                return

        indice_1 = _fatia_no_anel(dx, dy, RAIO_INTERNO, RAIO_EXTERNO_1, capacidade_nivel(0), self.n)
        if indice_1 is not None:
            self._ativar(0, indice_1, event.button())
            return

        if event.button() == Qt.LeftButton:
            self.close()

    def _ativar(self, indice_nivel, indice, botao):
        """Age sobre a fatia `indice` do anel `indice_nivel` (0 = favoritos)
        como um clique de `botao` - caminho único pro mouse e pro Enter."""
        if indice_nivel == 0:
            rotulo = self.rotulos[indice]
            if rotulo == ITEM_MAIS_PAGINA:
                if botao == Qt.LeftButton:
                    self.pagina_1 += 1
                    self._recalcular_exibidos()
                    self.update()
                return
            provider_contextual = self._contextuais.get(rotulo)
            if provider_contextual is not None:
                if botao == Qt.LeftButton:
                    self.close()
                    self._executar_item(provider_contextual.rotulo_categoria, rotulo)
                return
            if botao == Qt.MiddleButton:
                self._alternar_favorito(rotulo)
                return
            if botao != Qt.LeftButton:
                return
            if _e_categoria(rotulo, self._plugins):
                self.pilha = []
                angulo_ancora = _angulo_item(indice, capacidade_nivel(0))
                self._empilhar_categoria(rotulo, angulo_ancora=angulo_ancora)
                self.update()
                return
            self.close()
            self._lancar(rotulo)
            return

        nivel = self.pilha[indice_nivel - 1]
        item = nivel["exibidos"][indice]
        if item == ITEM_MAIS_PAGINA:
            if botao == Qt.LeftButton:
                nivel["pagina"] += 1
                self._recalcular_nivel(indice_nivel - 1)
                self._atualizar_hover_cursor_atual()
            return
        if item.startswith(_PREFIXOS_INFO):
            return
        if botao == Qt.MiddleButton:
            if categoria_favoritavel(nivel["categoria"]):
                self._alternar_favorito(item)
            return
        if botao != Qt.LeftButton:
            return
        if _e_categoria(item, self._plugins) and len(self.pilha) < MAX_NIVEIS_ANINHADOS - 1 and item not in self._cadeia_categorias_atual():
            # Categoria (inclusive aninhada) - descarta qualquer coisa ALÉM
            # deste nível e empilha mais um, sem fechar os anteriores
            # ("manter os grupos sempre visíveis e ir trocando os subgrupos").
            referencia_nivel = self._referencia_nivel(indice_nivel, len(nivel["exibidos"]))
            self.pilha = self.pilha[:indice_nivel]
            angulo_ancora = _angulo_item(indice, capacidade_nivel(indice_nivel), referencia_nivel)
            self._empilhar_categoria(item, angulo_ancora=angulo_ancora)
            self.update()
            return
        self.close()
        self._executar_item(nivel["categoria"], item)

    # ------------------------------------------------------------------
    # Teclado: setas escolhem a fatia do anel mais externo, Enter ativa.
    # Com busca digitada e nada escolhido, Enter abre o primeiro resultado.
    # ------------------------------------------------------------------
    def _acionaveis(self, indice_nivel):
        return [
            i for i, item in enumerate(self._itens_do_anel(indice_nivel))
            if item != ITEM_MAIS_PAGINA and not item.startswith(_PREFIXOS_INFO)
        ]

    def _mover_selecao(self, passo):
        indice_nivel = len(self.pilha)
        total = len(self._itens_do_anel(indice_nivel))
        if not total:
            return
        atual = self._hover_do_anel(indice_nivel)
        if atual is None:
            novo = 0 if passo > 0 else total - 1
        else:
            novo = (atual + passo) % total
        self._definir_hover(indice_nivel, novo)
        self.update()

    def _ativar_selecao(self):
        for indice_nivel in range(len(self.pilha), -1, -1):
            indice = self._hover_do_anel(indice_nivel)
            if indice is not None and indice < len(self._itens_do_anel(indice_nivel)):
                self._ativar(indice_nivel, indice, Qt.LeftButton)
                return
        if not self.filtro_busca:
            return
        for indice_nivel in range(len(self.pilha), -1, -1):
            acionaveis = self._acionaveis(indice_nivel)
            if acionaveis:
                self._ativar(indice_nivel, acionaveis[0], Qt.LeftButton)
                return

    def mouseReleaseEvent(self, event):
        if self._arrastando_indice is not None:
            self._arrastando_indice = None
            radial_menu.salvar_favoritos(list(self.rotulos))
            self.favoritos_completos = self._favoritos_com_contextuais()
            self._atualizar_icone_cursor(bool(event.modifiers() & Qt.AltModifier))
            self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Alt:
            self._atualizar_icone_cursor(True)
            return
        if event.key() == Qt.Key_Escape:
            if self.filtro_busca:
                self.filtro_busca = ""
                self._recalcular_exibidos()
                self.update()
            else:
                self.close()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._ativar_selecao()
            return
        if event.key() in (Qt.Key_Right, Qt.Key_Down):
            self._mover_selecao(1)
            return
        if event.key() in (Qt.Key_Left, Qt.Key_Up):
            self._mover_selecao(-1)
            return
        if event.key() == Qt.Key_Backspace:
            if self.filtro_busca:
                self.filtro_busca = self.filtro_busca[:-1]
                self.pagina_1 = 0
                for nivel in self.pilha:
                    nivel["pagina"] = 0
                self._recalcular_exibidos()
                self.update()
            elif self.pilha:
                # sem busca digitada, Backspace volta um anel
                self.pilha.pop()
                self._reposicionar_para_profundidade()
                self._atualizar_hover_cursor_atual()
            return
        texto = event.text()
        if texto == " " and not self.filtro_busca:
            # Achado com log de diagnóstico (2026-08-15) - o próprio hotkey
            # que abre o popup termina em Espaço (Ctrl+Alt+Espaço); esse
            # Espaço physical às vezes vaza pro popup recém-focado como um
            # keyPressEvent normal, batendo bem depois do popup já estar de
            # pé. Sem esse guard, virava o PRIMEIRO caractere da busca -
            # filtrava os favoritos pra só os que tem espaço no nome (ex.:
            # "bloco de notas"), escondendo "calculadora"/"youtube"/
            # "navegador" (nomes de uma palavra só). Ninguém começa uma
            # busca de propósito com espaço, então ignorar é seguro.
            return
        if texto and (texto.isalnum() or texto == " "):
            self.filtro_busca += texto
            self.pagina_1 = 0
            for nivel in self.pilha:
                nivel["pagina"] = 0
            self._recalcular_exibidos()
            self.update()

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Alt:
            self._atualizar_icone_cursor(False)

    def focusOutEvent(self, event):
        self.close()

    def showEvent(self, event):
        """Animação de abertura - fade-in simples via `setWindowOpacity`, sem
        mexer no fechamento (que continua instantâneo - fechar rápido de
        propósito é melhor UX que animar a saída)."""
        super().showEvent(event)
        self.setWindowOpacity(0.0)
        anim = QVariantAnimation(self)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setDuration(120)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.valueChanged.connect(self.setWindowOpacity)
        anim.start()
        self._anim_abertura = anim

    def closeEvent(self, event):
        global _popup_atual
        if _popup_atual is self:
            _popup_atual = None
        self._timer_metricas.stop()
        self._timer_relogio.stop()
        if radial_menu.obter_ranking_automatico_ativo():
            radial_menu.ordenar_favoritos_por_uso()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # Favoritar/desfavoritar por clique do meio
    # ------------------------------------------------------------------
    def _alternar_favorito(self, rotulo):
        favoritos = radial_menu.obter_favoritos()
        if rotulo in favoritos:
            favoritos = [f for f in favoritos if f != rotulo]
            registro.info("'%s' removido dos favoritos.", rotulo)
        else:
            favoritos = favoritos + [rotulo]
            registro.info("'%s' adicionado aos favoritos.", rotulo)
        radial_menu.salvar_favoritos(favoritos)
        self.favoritos_completos = self._favoritos_com_contextuais()
        self._recalcular_exibidos()
        self.update()

    def _lancar(self, rotulo):
        """Abre um app/pasta favoritado. Estendida pra pastas personalizadas."""
        icone, texto = _dividir_icone_rotulo(rotulo)
        if icone in ICONES_PASTA:
            caminho = radial_menu.obter_pastas().get(texto)
            if caminho and os.path.isdir(caminho):
                os.startfile(caminho)
                radial_menu.registrar_recente(rotulo)
                radial_menu.registrar_uso(rotulo)
            else:
                avisar_usuario(f"Pasta '{texto}' não encontrada. Confira em Configurações > Pastas.")
            return

        launcher = app_launcher_mod.AppLauncher()
        app_name, target = launcher.find_app(rotulo, exato=True)
        if not app_name:
            avisar_usuario(f"'{rotulo}' não foi encontrado (pode ter sido desinstalado). Reescaneie os apps em Configurações > Steam ou remova o item.")
            return
        if app_name.lower() == "youtube":
            import webbrowser
            webbrowser.open("https://www.youtube.com")
        elif app_name.lower() == "navegador":
            import webbrowser
            webbrowser.open("https://www.google.com")
        elif not launcher.open_app_cmd(app_name, target):
            avisar_usuario(f"Não consegui abrir '{rotulo}'.")
            return
        radial_menu.registrar_recente(rotulo)
        radial_menu.registrar_uso(rotulo)

    def _executar_item(self, categoria_pai, item):
        provider = plugin_registry.provider_por_categoria(categoria_pai)
        if provider:
            try:
                plugin_registry.executar_provider(
                    provider,
                    item,
                    confirmar=lambda mensagem: confirmar_acao(
                        self,
                        "Confirmar ação do plugin",
                        mensagem,
                    ),
                )
            except Exception as e:
                registro.exception("Erro executando '%s' via plugin '%s'", item, provider.id)
                avisar_usuario(f"'{item}' falhou: {e}")
            return
        # Pastas/Recentes/Steam/categorias genéricas (inclusive aninhadas) -
        # o item em si é um app/pasta lançável, mesma lógica de favoritos.
        self._lancar(item)


_popup_atual = None


def mostrar_menu_radial_qt():
    """Ponto de entrada público - chamado pelo atalho global (ver
    `iris/main.py`), sempre na thread do Qt. 2º toque fecha o popup (toggle).
    Devolve "aberto", "fechado" ou "sem_favoritos" (nada pra mostrar: quem
    chama abre as Configurações em vez de deixar o atalho sem efeito)."""
    global _popup_atual
    if _popup_atual is not None:
        try:
            _popup_atual.close()
        except RuntimeError:
            pass
        _popup_atual = None
        return "fechado"

    plugins = {p.rotulo_categoria: p for p in plugin_registry.disponiveis_em_cache()}
    if not _favoritos_efetivos(plugins):
        return "sem_favoritos"

    janela = RadialMenuQt()
    _popup_atual = janela
    janela.show()
    from iris.ui.primeiro_plano import trazer_para_frente
    trazer_para_frente(janela)
    janela.setFocus()
    return "aberto"
