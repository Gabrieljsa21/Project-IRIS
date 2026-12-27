# componente: kit-qt v4 (fonte: Project-GAIA/componentes/kit_qt.py; atualizar com scripts/componentes.py)
"""Peças Qt (PySide6) comuns às janelas do ecossistema: cores da GAIA, interruptor,
ⓘ com dica e as linhas do molde de tela (THOTH e Saúde).

- Cores: os mesmos nomes e valores de `ui/qt_widgets.py` da GAIA e de
  `ecossistema.css` (componente `estilo-web`).
- `Switch`: interruptor animado; o texto ao lado troca com o estado.
- `criar_info(texto, titulo="")`: ⓘ com a explicação no hover. Um por opção, ao lado
  dela. O balão e as marcas `# Título` e `- Escolha: explicação` são do componente `dica-qt`.
- `linha_opcao(lay, "Rótulo", controle, "unidade", info=INFO_X)`: uma opção por
  linha; texto vira rótulo, widget entra como está, ⓘ no fim.
- `secao(lay, "TÍTULO", info=None)`: título de seção em dourado; ⓘ só para o
  que vale à seção inteira.
- Nada cortado na lateral: `RotuloElidido`, `BotaoElidido` e `CaixaElidida`
  cedem espaço com "…" (texto inteiro no hover), para o nome de uma linha de
  lista; `RotuloQuebravel` quebra linha até dentro de um link sem espaços.

Componente do ecossistema (`Project-GAIA/docs/COMPONENTES.md`): cada projeto
leva uma cópia idêntica, sem pacote compartilhado; o que é só do projeto fica
no módulo de widgets dele, que importa daqui. Mudança se faz na fonte e se
espalha com `scripts/componentes.py`.
"""
import os
import re

from PySide6.QtCore import Property, QEasingCurve, QEvent, QPoint, QPropertyAnimation, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QWidget

# ---- cores (paleta da GAIA) ----
BG_COLOR = "#0d0d0f"
SURFACE_COLOR = "#1a1a1d"
HIGHLIGHT_COLOR = "#28282c"
BORDA_SUTIL = "#2f2f34"
COR_HOVER_ITEM = "#33333a"
GAIA_GOLD = "#d4af6a"
GAIA_GOLD_HOVER = "#e3c284"
GAIA_SILVER = "#d9d9dc"
TEXT_COLOR = "#f1efe9"
TEXT_DIM = "#8f8d8a"
FONTE_BASE = "Segoe UI"
# Semânticas: dourado preenchido só na ação principal da tela; secundário neutro;
# vermelho para destrutivo ou erro, verde sucesso, âmbar aviso, azul informação e link.
COR_NEUTRA = GAIA_SILVER
COR_PERIGO = "#e5737f"
COR_PERIGO_FUNDO = "#2a1a1e"
COR_PERIGO_FUNDO_HOVER = "#3a1f26"
COR_SUCESSO = "#8fcf9f"
COR_AVISO = "#e9a35f"
COR_INFO = "#9cc9ea"
COR_BOLINHA_SWITCH_LIGADO = HIGHLIGHT_COLOR   # tom escuro da casa, mais suave que o BG sobre o trilho colorido
COR_BOLINHA_SWITCH_DESLIGADO = TEXT_COLOR


def cor_com_alpha(cor_hex, alpha):
    """`"#d4af6a", 0.2` -> `"rgba(212, 175, 106, 0.2)"` para o QSS, sem número solto repetido."""
    cor_hex = cor_hex.lstrip("#")
    r, g, b = (int(cor_hex[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha})"


class Switch(QCheckBox):
    """Interruptor animado (trilho e bolinha). O texto ao lado troca entre
    `texto_on` e `texto_off`; o molde de tela usa o mesmo rótulo nos dois.
    `icone_arquivo` põe uma imagem antes do texto (passe o texto sem emoji)."""

    def __init__(self, texto_on, texto_off, cor=GAIA_GOLD, marcado=False,
                 cor_bolinha_ligado=COR_BOLINHA_SWITCH_LIGADO,
                 cor_bolinha_desligado=COR_BOLINHA_SWITCH_DESLIGADO,
                 icone_arquivo=None, parent=None):
        super().__init__(parent)
        self.texto_on = texto_on
        self.texto_off = texto_off
        self.cor = QColor(cor)
        self._pixmap_icone = None
        if icone_arquivo and os.path.exists(icone_arquivo):
            self._pixmap_icone = QPixmap(icone_arquivo).scaled(18, 18, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.cor_bolinha_ligado = QColor(cor_bolinha_ligado)
        self.cor_bolinha_desligado = QColor(cor_bolinha_desligado)
        self._pos_bolinha = 1.0 if marcado else 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setChecked(marcado)
        self.setText(texto_on if marcado else texto_off)
        self.setFont(QFont(FONTE_BASE, 11))
        self.stateChanged.connect(self._ao_mudar_estado)

        self._anim = QPropertyAnimation(self, b"pos_bolinha")
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def _obter_pos_bolinha(self):
        return self._pos_bolinha

    def _definir_pos_bolinha(self, valor):
        self._pos_bolinha = valor
        self.update()

    pos_bolinha = Property(float, _obter_pos_bolinha, _definir_pos_bolinha)

    def _ao_mudar_estado(self, estado):
        marcado = bool(estado)
        self.setText(self.texto_on if marcado else self.texto_off)
        self._anim.stop()
        self._anim.setStartValue(self._pos_bolinha)
        self._anim.setEndValue(1.0 if marcado else 0.0)
        self._anim.start()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def sizeHint(self):
        fm = self.fontMetrics()
        largura_maior_texto = max(fm.horizontalAdvance(self.texto_on), fm.horizontalAdvance(self.texto_off))
        largura_icone = (self._pixmap_icone.width() + 6) if self._pixmap_icone else 0
        return QSize(46 + 8 + largura_icone + largura_maior_texto, 26)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        largura_trilho, altura_trilho = 42, 21
        y_trilho = (26 - altura_trilho) / 2
        painter.setBrush(self.cor if self.isChecked() else QColor(HIGHLIGHT_COLOR))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(0, int(y_trilho), largura_trilho, altura_trilho, altura_trilho / 2, altura_trilho / 2)

        raio_bolinha = altura_trilho / 2 - 2
        # Fora da animação a bolinha segue o estado real: `setChecked` com
        # `blockSignals(True)` não dispara `stateChanged`.
        if self._anim.state() != QPropertyAnimation.Running:
            self._pos_bolinha = 1.0 if self.isChecked() else 0.0
        x_bolinha = 2 + raio_bolinha + self._pos_bolinha * (largura_trilho - altura_trilho)
        painter.setBrush(self.cor_bolinha_ligado if self.isChecked() else self.cor_bolinha_desligado)
        painter.drawEllipse(QPoint(int(x_bolinha), int(y_trilho + altura_trilho / 2)), int(raio_bolinha), int(raio_bolinha))

        x_texto = largura_trilho + 8
        if self._pixmap_icone:
            painter.drawPixmap(x_texto, int((26 - self._pixmap_icone.height()) / 2), self._pixmap_icone)
            x_texto += self._pixmap_icone.width() + 6

        painter.setPen(QColor(TEXT_COLOR))
        painter.setFont(self.font())
        painter.drawText(QRect(x_texto, 0, self.width() - x_texto, 26), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        painter.end()


def _com_icone(lbl, icone_arquivo, lado, espaco, esticar_texto):
    """`lbl` sozinho, ou num QWidget com a imagem antes dele (passe o texto sem emoji)."""
    if not (icone_arquivo and os.path.exists(icone_arquivo)):
        return lbl
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(espaco)
    lbl_icone = QLabel()
    lbl_icone.setStyleSheet("background: transparent; border: none;")
    lbl_icone.setPixmap(QPixmap(icone_arquivo).scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    layout.addWidget(lbl_icone)
    if esticar_texto:
        layout.addWidget(lbl, stretch=1)
    else:
        layout.addWidget(lbl)
        layout.addStretch(1)
    return container


class _TextoElidido:
    """Texto de uma linha que cede espaço: corta com "…" o que não cabe e mostra o
    texto inteiro no hover. A largura mínima de um rótulo, botão ou caixa comum é o
    texto inteiro, e um nome comprido alargava a lista toda e cortava o resto da
    linha. `text()` devolve sempre o texto inteiro."""

    def __init__(self, texto="", parent=None):
        super().__init__(parent)
        self._texto = str(texto)
        if isinstance(self, QLabel):
            self.setTextFormat(Qt.PlainText)
        regra = self.sizePolicy()   # botão e caixa nascem sem poder ficar menores que o texto
        regra.setHorizontalPolicy(QSizePolicy.Preferred)
        self.setSizePolicy(regra)
        super().setText(self._texto)

    def text(self):
        return self._texto

    def setText(self, texto):
        self._texto = str(texto)
        self._ajustar()
        self.updateGeometry()

    def _em_volta(self):
        """Largura do que não é texto: margens, borda, caixinha."""
        self.ensurePolished()   # negrito e margens vêm do estilo
        return max(0, super().sizeHint().width() - self._medir(super().text()))

    def _medir(self, texto):
        return self.fontMetrics().horizontalAdvance(texto)

    def sizeHint(self):
        return QSize(self._em_volta() + self._medir(self._texto) + 2, super().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(self._em_volta() + self._medir("…"), super().minimumSizeHint().height())

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajustar()

    def changeEvent(self, evento):
        super().changeEvent(evento)
        if evento.type() in (QEvent.FontChange, QEvent.StyleChange):
            self._ajustar()

    def _ajustar(self):
        visivel = self.fontMetrics().elidedText(self._texto, Qt.ElideRight, self.width() - self._em_volta())
        if visivel != super().text():
            super().setText(visivel)
        if visivel != self._texto:
            self.setToolTip(self._texto)
        elif self.toolTip() == self._texto:   # dica própria de quem criou fica
            self.setToolTip("")


class RotuloElidido(_TextoElidido, QLabel):
    """Nome numa linha de lista: cede espaço aos botões (ver `_TextoElidido`)."""


class BotaoElidido(_TextoElidido, QPushButton):
    """Botão com texto que vem de fora e pode não caber."""


class CaixaElidida(_TextoElidido, QCheckBox):
    """Caixa de marcar com um nome que pode não caber."""


ESPACO_INVISIVEL = "\u200b"      # ponto de quebra de linha que não aparece
PALAVRA_LONGA = re.compile(r"\S{25,}")


def _com_quebras(palavra):
    """A palavra com um ponto de quebra entre as letras ("&amp;" conta como uma)."""
    return ESPACO_INVISIVEL.join(re.findall(r"&#?\w+;|.", palavra.group()))


class RotuloQuebravel(QLabel):
    """Rótulo que quebra linha até dentro de uma palavra comprida (link, caminho,
    código): o QLabel só quebra nos espaços, e o resto ficava cortado. O texto lido
    e o copiado saem sem os pontos de quebra."""

    def __init__(self, texto="", parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setText(texto)

    def text(self):
        return super().text().replace(ESPACO_INVISIVEL, "")

    def setText(self, texto):
        # As marcas de um texto em HTML ("<a href=...>") ficam inteiras
        partes = re.split(r"(<[^<>]*>)", str(texto))
        partes[::2] = (PALAVRA_LONGA.sub(_com_quebras, parte) for parte in partes[::2])
        super().setText("".join(partes))
        self._garantir_altura()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._garantir_altura()

    def _garantir_altura(self):
        """Dentro de uma rolagem, o Qt dava a altura do texto numa largura maior e a
        última linha sumia."""
        altura = self.heightForWidth(self.width())
        if altura > 0 and altura != self.minimumHeight():
            self.setMinimumHeight(altura)

    def _copiar(self):
        QGuiApplication.clipboard().setText(self.selectedText().replace(ESPACO_INVISIVEL, ""))

    def keyPressEvent(self, evento):
        if evento.matches(QKeySequence.Copy) and self.hasSelectedText():
            self._copiar()
            return
        super().keyPressEvent(evento)

    def contextMenuEvent(self, evento):
        if not self.hasSelectedText():
            evento.ignore()
            return
        menu = QMenu(self)
        menu.addAction("Copiar", self._copiar)
        menu.exec(evento.globalPos())


def criar_descricao(texto, icone_arquivo=None):
    """Rótulo cinza de opção ou de texto de apoio, com quebra de linha."""
    lbl = RotuloQuebravel(texto)
    lbl.setFont(QFont(FONTE_BASE, 10))
    lbl.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
    return _com_icone(lbl, icone_arquivo, 16, 6, esticar_texto=True)


def criar_titulo_secao(texto, cor=GAIA_GOLD, tamanho=15, icone_arquivo=None):
    """Título em negrito na cor da casa."""
    lbl = QLabel(texto)
    lbl.setFont(QFont(FONTE_BASE, tamanho, QFont.Bold))
    lbl.setStyleSheet(f"color: {cor}; background: transparent; border: none;")
    return _com_icone(lbl, icone_arquivo, tamanho + 12, 8, esticar_texto=False)


def criar_info(texto, titulo=""):
    """ⓘ com a explicação no hover: o rótulo fica curto e o detalhe mora aqui. `titulo` é
    o nome da opção, que abre a dica em dourado; o texto que já traz `# Título` vale mais."""
    if titulo and not texto.startswith("# "):
        texto = f"# {titulo}\n{texto}"
    lbl = QLabel("ⓘ")
    lbl.setFont(QFont(FONTE_BASE, 11))
    lbl.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
    lbl.setToolTip(texto)
    lbl.setCursor(Qt.WhatsThisCursor)
    return lbl


def linha_opcao(lay, *partes, info=None):
    """Uma opção por linha no molde de tela: texto vira rótulo, widget entra
    como está, o ⓘ da opção vai no fim. Devolve o layout da linha."""
    linha = QHBoxLayout()
    for parte in partes:
        linha.addWidget(criar_descricao(parte) if isinstance(parte, str) else parte)
    if info:
        rotulo = partes[0] if isinstance(partes[0], str) else getattr(partes[0], "text", str)()
        linha.addWidget(criar_info(info, rotulo))
    linha.addStretch(1)
    lay.addLayout(linha)
    return linha


def secao(lay, texto, info=None, cor=GAIA_GOLD, tamanho=13, espaco=6):
    """Título de seção (CAIXA ALTA no molde), com `espaco` px antes. O ⓘ aqui
    é só para o que vale à seção inteira; o de cada opção vai na linha dela."""
    if espaco:
        lay.addSpacing(espaco)
    linha = QHBoxLayout()
    linha.addWidget(criar_titulo_secao(texto, cor, tamanho))
    if info:
        linha.addWidget(criar_info(info, texto.capitalize()))
    linha.addStretch(1)
    lay.addLayout(linha)
    return linha
