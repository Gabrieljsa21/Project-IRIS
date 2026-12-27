# -*- coding: utf-8 -*-
"""Desenho do popup radial: anéis, fatias, brilho, ícones e o centro
(relógio, métricas, busca). Separado de `menu_radial_qt.py`, que fica com
estado e interação (mouse, teclado, plugins). `DesenhoRadial` é um mixin:
lê o estado do popup (`rotulos`, `pilha`, `crescimento_atual`...) e nunca o
altera, a não ser o cache do brilho e a lista de nomes encurtados."""
import math
from datetime import datetime

from PySide6.QtCore import Qt, QRect, QRectF
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QConicalGradient, QRadialGradient, QFont,
    QPen, QBrush, QImage, QPixmap, QFontMetrics,
)
from PySide6.QtWidgets import QGraphicsBlurEffect, QGraphicsScene, QGraphicsPixmapItem

import iris.core.radial_menu as radial_menu
from iris.core import caminhos
from iris.plugins import registry as plugin_registry
from iris.ui.geometria_radial import (
    RAIO_EXTERNO_1, RAIO_INTERNO,
    angulo_item as _angulo_item,
    dividir_icone_rotulo as _dividir_icone_rotulo,
    raio_externo_nivel as _raio_externo_nivel,
    raio_interno_nivel as _raio_interno_nivel,
)

GAP_GRAUS = 3
ALTURA_NOME = 30   # duas linhas da fonte do nome


# A paleta de cor é uma RODA DE COR CONTÍNUA: a cor de uma fatia em destaque
# vem do ÂNGULO ABSOLUTO dela na tela (matiz = função do ângulo), não de um
# índice fixo - a sequência sempre segue a ordem do arco-íris ao redor do
# círculo, se ajustando sozinha a QUALQUER quantidade de itens, sem repetir
# nem pular cores. Como um anel aninhado fica CENTRALIZADO no ângulo do botão
# que abriu ele (ver `_referencia_nivel`), a cor dos itens desse anel
# automaticamente fica parecida com a cor do botão pai.
_SATURACAO_CORES = 0.80


_VALOR_CORES = 0.97


def _cor_por_angulo(angulo_absoluto):
    matiz = ((90 - angulo_absoluto) % 360) / 360.0
    return QColor.fromHsvF(matiz, _SATURACAO_CORES, _VALOR_CORES)


COR_NEUTRA = QColor("#3f4759")


COR_FAVORITO = QColor("#facc15")


# Abreviações de dia da semana/mês em PT-BR pro texto central do popup -
# `strftime` com "%a"/"%b" usa o locale padrão do processo, que é o C/inglês
# (depender de locale instalado é frágil, muda de sistema pra sistema no
# Windows) - mais simples e confiável escrever a tabela na mão.
DIAS_SEMANA_ABREV = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


MESES_ABREV = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")


ICONES_FIXOS = {
    "bloco de notas": "📝",
    "calculadora": "🧮",
    "youtube": "▶️",
    "navegador": "🌐",
    "mixer de volume": "🎚️",
    "som": "🔊",
    "tela": "🖥️",
}


ICONE_PADRAO = "🎮"


_CACHE_PIXMAPS_ICONE = {}


def _carregar_pixmap_icone(caminho):
    """Carrega e cacheia (processo inteiro, não só o popup atual) o ícone
    real de um jogo da Steam - decodificar a imagem toda vez que o popup
    redesenha (o relógio bate a cada 1s) seria desperdício. None se o arquivo
    não existir/não for uma imagem válida - quem chama cai pro emoji
    genérico nesse caso."""
    if not caminho:
        return None
    if caminho not in _CACHE_PIXMAPS_ICONE:
        pixmap = QPixmap(caminhos.resolver_caminho(caminho))
        if pixmap.isNull():
            _CACHE_PIXMAPS_ICONE[caminho] = None
        else:
            _CACHE_PIXMAPS_ICONE[caminho] = pixmap.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return _CACHE_PIXMAPS_ICONE[caminho]


def capacidade_nivel(indice_nivel):
    """Quantas fatias CABEM no anel desse nível, independente de quantas
    existem de verdade agora - o limite configurado é o próprio tamanho fixo
    da fatia (ver `_fatia_no_anel`), nível 0 é o anel de favoritos."""
    if indice_nivel <= 0:
        return radial_menu.obter_limite_por_camada_favoritos()
    return radial_menu.obter_limite_por_camada_subitens()


def categoria_favoritavel(categoria):
    """Categorias cujos SUBITENS são, eles mesmos, coisas que fazem sentido
    favoritar direto no anel de favoritos (apps/pastas) - habilita o
    favoritar por clique do meio dentro do submenu. Categorias de AÇÃO
    (fornecidas por um plugin) ficam de fora por padrão, a não ser que o
    provider marque `subitens_favoritaveis()` como True. Categorias genéricas
    do usuário entram aqui SEMPRE (mesmo aninhadas) - um item dentro delas é
    sempre um app/pasta/outra categoria, nunca uma ação."""
    if categoria in (radial_menu.ITEM_PASTAS, radial_menu.ITEM_RECENTES, radial_menu.ITEM_STEAM):
        return True
    if categoria in radial_menu.obter_categorias():
        return True
    provider = plugin_registry.provider_por_categoria(categoria)
    return bool(provider and provider.subitens_favoritaveis())


def _rotulo_exibicao_app(rotulo):
    """Padroniza a capitalização de nomes de app pra exibição - apps
    escaneados (`iris/core/apps_scanner.py`) são salvos com a chave toda em
    minúsculo, o que faria "Discord"/"Steam"/"Spotify" aparecerem como
    "discord"/"steam"/"spotify" no menu. Só afeta a EXIBIÇÃO - a chave de
    verdade usada pra abrir o app continua intacta."""
    return rotulo.title()



def encurtar(texto, fonte, largura, altura=ALTURA_NOME):
    """O texto inteiro, se ele cabe quebrando linha entre as palavras; senão o maior
    começo que cabe, com reticências. Sem isto o Qt corta a sobra em cima, embaixo e
    dos lados, no meio das letras."""
    metricas = QFontMetrics(fonte)

    def cabe(trecho):
        area = metricas.boundingRect(QRect(0, 0, int(largura), 1000), Qt.AlignHCenter | Qt.TextWordWrap, trecho)
        return area.height() <= altura and area.width() <= largura

    if cabe(texto):
        return texto
    baixo, alto = 0, len(texto) - 1
    while baixo < alto:
        meio = (baixo + alto + 1) // 2
        baixo, alto = (meio, alto) if cabe(texto[:meio].rstrip() + "…") else (baixo, meio - 1)
    return texto[:baixo].rstrip() + "…"


class DesenhoRadial:
    """Mixin de pintura do `RadialMenuQt`."""

    def _path_fatia(self, cx, cy, raio_int, raio_ext, inicio_graus, extensao_graus):
        rect_ext = QRectF(cx - raio_ext, cy - raio_ext, raio_ext * 2, raio_ext * 2)
        rect_int = QRectF(cx - raio_int, cy - raio_int, raio_int * 2, raio_int * 2)
        path = QPainterPath()
        path.arcMoveTo(rect_ext, inicio_graus)
        path.arcTo(rect_ext, inicio_graus, extensao_graus)
        path.arcTo(rect_int, inicio_graus + extensao_graus, -extensao_graus)
        path.closeSubpath()
        return path

    def _desenhar_anel(self, painter, rotulos, capacidade, raio_int, raio_ext, hover_atual, chave_crescimento, resolver_icone_e_texto, todos_coloridos, mostrar_indicador_favorito=False, proxima_categoria=None, referencia=90.0):
        """`capacidade` - o TAMANHO de cada fatia (`passo`) é calculado a
        partir do limite configurado do anel, não da quantidade real de itens
        (`len(rotulos)`) - com menos itens que o limite, eles ocupam só uma
        fatia do tamanho padrão cada, deixando o resto do círculo vazio, em
        vez de esticar pra preencher tudo. `referencia` desloca onde a fatia 0
        fica - 90° (topo) pro anel de favoritos, ou o ângulo calculado por
        `_referencia_nivel` pra qualquer anel aberto a partir de uma
        categoria."""
        n = len(rotulos)
        if n == 0:
            return
        cx = cy = self.tamanho_atual / 2
        passo = 360.0 / capacidade

        paths_e_cores = []
        for i, rotulo in enumerate(rotulos):
            centro = _angulo_item(i, capacidade, referencia)
            inicio = centro - passo / 2 + GAP_GRAUS / 2
            extensao = passo - GAP_GRAUS
            crescimento = self.crescimento_atual.get((chave_crescimento, i), 0)
            path = self._path_fatia(cx, cy, raio_int, raio_ext + crescimento, inicio, extensao)
            destaque = todos_coloridos or (i == hover_atual) or (rotulo == proxima_categoria)
            cor = _cor_por_angulo(centro) if destaque else COR_NEUTRA
            paths_e_cores.append((path, cor, i, destaque))

        algum_destaque = any(d for _, _, _, d in paths_e_cores)
        if algum_destaque:
            # O brilho (traço + desfoque) é a parte cara do desenho. Ele só
            # muda quando muda o que está em destaque ou o quanto a fatia
            # cresceu - repinturas com o mesmo estado (relógio a cada 1 s,
            # métricas) reaproveitam a imagem pronta.
            chave_brilho = (
                chave_crescimento, self.tamanho_atual, capacidade, raio_int, raio_ext, round(referencia, 2),
                tuple(
                    (i, i == hover_atual, round(self.crescimento_atual.get((chave_crescimento, i), 0) * 2))
                    for _, _, i, destaque in paths_e_cores if destaque
                ),
            )
            glow_borrado = self._cache_brilho.get(chave_brilho)
            if glow_borrado is None:
                glow_borrado = self._renderizar_brilho(paths_e_cores, hover_atual)
                if len(self._cache_brilho) > 24:
                    self._cache_brilho.clear()
                self._cache_brilho[chave_brilho] = glow_borrado
            painter.drawImage(0, 0, glow_borrado)

        for path, cor, i, destaque in paths_e_cores:
            centro = _angulo_item(i, capacidade, referencia)
            if destaque:
                gradiente = QConicalGradient(cx, cy, centro - passo / 2)
                cor_escura = QColor(28, 28, 34, 235)
                cor_meio = QColor(min(255, cor.red() // 6 + 30), min(255, cor.green() // 6 + 30), min(255, cor.blue() // 6 + 34), 235)
                gradiente.setColorAt(0.0, cor_escura)
                gradiente.setColorAt(0.5, cor_meio)
                gradiente.setColorAt(1.0, cor_escura)
                painter.setBrush(QBrush(gradiente))
                painter.setPen(QPen(cor, 4 if i == hover_atual else 3))
            else:
                painter.setBrush(QBrush(QColor(32, 32, 38, 220)))
                painter.setPen(QPen(cor, 1.5))
            painter.drawPath(path)

        for i, rotulo in enumerate(rotulos):
            icone, texto = resolver_icone_e_texto(rotulo)
            centro = _angulo_item(i, capacidade, referencia)
            crescimento = self.crescimento_atual.get((chave_crescimento, i), 0)
            raio_texto = (raio_int + raio_ext) / 2 + crescimento / 2
            ang = math.radians(centro)
            tx = cx + raio_texto * math.cos(ang)
            ty = cy - raio_texto * math.sin(ang)
            largura = max(60, 2 * raio_texto * math.sin(math.radians(passo) / 2) - 6)

            if isinstance(icone, QPixmap):
                tam_icone = 44
                painter.drawPixmap(QRectF(tx - tam_icone / 2, ty - 34, tam_icone, tam_icone).toRect(), icone)
            else:
                painter.setPen(QColor("#f1efe9"))
                painter.setFont(QFont("Segoe UI Emoji", 14))
                painter.drawText(QRectF(tx - largura / 2, ty - 26, largura, 22), Qt.AlignCenter, icone)

            painter.setPen(QColor("#f1efe9"))
            painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
            area_nome = QRectF(tx - largura / 2, ty, largura, ALTURA_NOME)
            exibido = encurtar(texto, painter.font(), largura)
            if exibido != texto:
                self._nomes_encurtados[(chave_crescimento, i)] = (texto, area_nome.toRect())
            painter.drawText(area_nome, Qt.AlignCenter | Qt.TextWordWrap, exibido)

            if mostrar_indicador_favorito and rotulo in self.favoritos_completos:
                painter.setPen(COR_FAVORITO)
                painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
                raio_estrela = raio_ext + crescimento - 12
                ex = cx + raio_estrela * math.cos(ang)
                ey = cy - raio_estrela * math.sin(ang)
                painter.drawText(QRectF(ex - 10, ey - 10, 20, 20), Qt.AlignCenter, "★")

    def _renderizar_brilho(self, paths_e_cores, hover_atual):
        glow_img = QImage(self.tamanho_atual, self.tamanho_atual, QImage.Format_ARGB32_Premultiplied)
        glow_img.fill(Qt.transparent)
        glow_painter = QPainter(glow_img)
        glow_painter.setRenderHint(QPainter.Antialiasing)
        for path, cor, i, destaque in paths_e_cores:
            if not destaque:
                continue
            glow_painter.setPen(QPen(cor, 7 if i == hover_atual else 4))
            glow_painter.setBrush(Qt.NoBrush)
            glow_painter.drawPath(path)
        glow_painter.end()

        blur = QGraphicsBlurEffect()
        blur.setBlurRadius(26)
        scene = QGraphicsScene()
        item = QGraphicsPixmapItem(QPixmap.fromImage(glow_img))
        item.setGraphicsEffect(blur)
        scene.addItem(item)
        glow_borrado = QImage(self.tamanho_atual, self.tamanho_atual, QImage.Format_ARGB32_Premultiplied)
        glow_borrado.fill(Qt.transparent)
        p2 = QPainter(glow_borrado)
        p2.setRenderHint(QPainter.Antialiasing)
        scene.render(p2)
        p2.end()
        return glow_borrado

    def _resolver_item(self, rotulo, categoria_pai):
        """Resolve (ícone, texto) de QUALQUER item, em QUALQUER anel.
        `categoria_pai` é None pro anel de favoritos, ou o rótulo da categoria
        que abriu esse anel - usado só pra saber se um jogo da Steam pode
        aparecer aqui (o ícone real da Steam vale em qualquer contexto onde o
        nome bater, não só dentro da categoria "🎮 Steam")."""
        icone, texto = _dividir_icone_rotulo(rotulo)
        if icone is None:
            categorias_usuario = radial_menu.obter_categorias()
            if rotulo in categorias_usuario:
                icone = categorias_usuario[rotulo].get("icone") or "📁"
                texto = rotulo
            else:
                texto = _rotulo_exibicao_app(rotulo)
                icone = ICONES_FIXOS.get(rotulo.lower())
                if icone is None:
                    pixmap = _carregar_pixmap_icone(self._icones_steam.get(rotulo.lower()))
                    if pixmap is not None:
                        icone = pixmap
                    else:
                        icone = ICONE_PADRAO if categoria_pai is None else "•"
        # 🔥 Ícone dinâmico do PRÓPRIO provider (2026-08-24, ex.: capa de anime
        # do plugin MOIRAI) - vale só dentro de uma categoria (nunca no anel de
        # favoritos), e vence o emoji do rótulo, mas ainda perde pro ícone
        # customizado manual do usuário logo abaixo (mesma precedência de
        # sempre: manual > automático > emoji/padrão).
        if categoria_pai is not None:
            provider = plugin_registry.provider_por_categoria(categoria_pai)
            if provider is not None:
                caminho_icone_provider = provider.icone_para_subitem(rotulo)
                if caminho_icone_provider:
                    pixmap_provider = _carregar_pixmap_icone(caminho_icone_provider)
                    if pixmap_provider is not None:
                        icone = pixmap_provider
        # Ícone customizado sempre GANHA de qualquer resolução padrão acima
        # (fixo, real da Steam, ou de categoria), mas só muda a EXIBIÇÃO - a
        # identidade real (`rotulo`) continua intacta.
        icone_customizado = radial_menu.obter_icone_customizado(rotulo)
        if icone_customizado:
            if radial_menu.eh_caminho_icone_customizado(icone_customizado):
                pixmap_customizado = _carregar_pixmap_icone(icone_customizado)
                if pixmap_customizado is not None:
                    icone = pixmap_customizado
                # arquivo sumiu/corrompeu - fica com o ícone padrão já resolvido acima
            else:
                icone = icone_customizado
        apelido = radial_menu.obter_apelido(rotulo)
        if apelido:
            texto = apelido
        return icone, texto

    def paintEvent(self, event):
        # Uma conferência de disco por repintura, não uma por fatia.
        with radial_menu.leitura_em_lote():
            self._pintar()

    def _pintar(self):
        self._nomes_encurtados = {}
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        cx = cy = self.tamanho_atual / 2

        for indice_nivel in range(len(self.pilha), 0, -1):
            nivel = self.pilha[indice_nivel - 1]
            favoritavel = categoria_favoritavel(nivel["categoria"])
            proxima = self.pilha[indice_nivel]["categoria"] if len(self.pilha) > indice_nivel else None
            referencia_nivel = self._referencia_nivel(indice_nivel, len(nivel["exibidos"]))
            self._desenhar_anel(
                painter, nivel["exibidos"], capacidade_nivel(indice_nivel),
                _raio_interno_nivel(indice_nivel), _raio_externo_nivel(indice_nivel),
                nivel["hover"], f"n{indice_nivel}",
                lambda r, cp=nivel["categoria"]: self._resolver_item(r, cp),
                todos_coloridos=False, mostrar_indicador_favorito=favoritavel, proxima_categoria=proxima,
                referencia=referencia_nivel,
            )

        proxima_de_favoritos = self.pilha[0]["categoria"] if self.pilha else None
        self._desenhar_anel(
            painter, self.rotulos, capacidade_nivel(0), RAIO_INTERNO, RAIO_EXTERNO_1, self.indice_hover, "n0",
            lambda r: self._resolver_item(r, None),
            todos_coloridos=False, proxima_categoria=proxima_de_favoritos,
        )

        gradiente_centro = QRadialGradient(cx, cy, RAIO_INTERNO)
        gradiente_centro.setColorAt(0.0, QColor(26, 26, 29, 245))
        gradiente_centro.setColorAt(1.0, QColor(16, 16, 18, 245))
        painter.setBrush(QBrush(gradiente_centro))
        painter.setPen(QPen(QColor("#2f2f34"), 2))
        painter.drawEllipse(QRectF(cx - RAIO_INTERNO, cy - RAIO_INTERNO, RAIO_INTERNO * 2, RAIO_INTERNO * 2))

        cpu = self.metricas.get("cpu_percent")
        if cpu is not None:
            pen_anel = QPen(QColor("#a855f7"), 5)
            pen_anel.setCapStyle(Qt.RoundCap)
            painter.setPen(pen_anel)
            painter.setBrush(Qt.NoBrush)
            raio_anel = RAIO_INTERNO - 8
            rect_anel = QRectF(cx - raio_anel, cy - raio_anel, raio_anel * 2, raio_anel * 2)
            painter.drawArc(rect_anel, 90 * 16, -int(cpu / 100 * 360 * 16))

        # Indicador de página - minimalista, dentro do círculo central em vez
        # de um texto grande na borda inferior; mostra só os anéis que estão
        # de fato paginados agora (favoritos + qualquer nível aberto).
        partes_pagina = []
        if self.total_paginas_1 > 1:
            partes_pagina.append(f"{self.pagina_1 + 1}/{self.total_paginas_1}")
        for nivel in self.pilha:
            if nivel["total_paginas"] > 1:
                partes_pagina.append(f"{nivel['pagina'] + 1}/{nivel['total_paginas']}")
        if partes_pagina:
            painter.setPen(QColor("#8f8d8a"))
            painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
            painter.drawText(QRectF(cx - RAIO_INTERNO, cy - 50, RAIO_INTERNO * 2, 14), Qt.AlignCenter, " · ".join(partes_pagina))

        painter.setPen(QColor("#f1efe9"))
        painter.setFont(QFont("Segoe UI", 16, QFont.Bold))
        painter.drawText(QRectF(cx - RAIO_INTERNO, cy - 32, RAIO_INTERNO * 2, 26), Qt.AlignCenter, datetime.now().strftime("%H:%M"))

        painter.setPen(QColor("#8f8d8a"))
        painter.setFont(QFont("Segoe UI", 8))
        agora_data = datetime.now()
        texto_data = f"{DIAS_SEMANA_ABREV[agora_data.weekday()]}, {agora_data.day:02d} {MESES_ABREV[agora_data.month - 1]}".upper()
        painter.drawText(QRectF(cx - RAIO_INTERNO, cy - 8, RAIO_INTERNO * 2, 16), Qt.AlignCenter, texto_data)

        if cpu is not None:
            texto_hw = f"CPU {cpu:.0f}%"
            ram = self.metricas.get("ram_percent")
            if ram is not None:
                texto_hw += f"  RAM {ram:.0f}%"
            gpu = self.metricas.get("gpu_percent")
            if gpu is not None:
                texto_hw += f"  GPU {gpu:.0f}%"
        else:
            texto_hw = "Carregando..."
        painter.setPen(QColor("#8f8d8a"))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(QRectF(cx - RAIO_INTERNO, cy + 12, RAIO_INTERNO * 2, 30), Qt.AlignCenter | Qt.TextWordWrap, texto_hw)

        # Busca rápida - overlay simples na margem superior, complementa a
        # navegação por clique sem substituí-la.
        if self.filtro_busca:
            painter.setPen(QColor("#f1efe9"))
            painter.setFont(QFont("Segoe UI", 11, QFont.Bold))
            painter.drawText(QRectF(0, 6, self.tamanho_atual, 24), Qt.AlignCenter, f"🔎 {self.filtro_busca}")

        painter.end()
