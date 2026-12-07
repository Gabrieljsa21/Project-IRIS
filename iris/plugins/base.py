# -*- coding: utf-8 -*-
"""Interface minima que um plugin do IRIS implementa pra adicionar uma
categoria extra ao popup radial - sem o core (`iris/`) precisar saber nada
sobre quem implementa (GAIA ou qualquer outra coisa). Ver `registry.py` pro
registro consultado pelo popup, e `plugins/iris_plugin_gaia/` pro unico
consumidor real hoje."""

import logging
import threading
from abc import ABC, abstractmethod

registro = logging.getLogger(__name__)


CAPACIDADES_CONHECIDAS = {
    "rede",
    "abrir_processo",
    "ler_arquivo",
    "gravar_arquivo",
    "controlar_janela",
}

# Capacidades que mexem fora do IRIS. Quem declara uma delas precisa
# implementar `confirmacao_para` na própria classe (mesmo que devolva sempre
# None): o registro recusa o provider que só herda o padrão, para a decisão
# "esta ação pede confirmação?" ser sempre explícita.
CAPACIDADES_SENSIVEIS = {"abrir_processo", "gravar_arquivo", "controlar_janela"}


class ActionProvider(ABC):
    """Cada instancia vira UMA categoria extra no anel de favoritos, exibida
    só quando `esta_disponivel()` responde True. `id` precisa ser unico entre
    todos os providers registrados (usado pelo registry e pra roteamento de
    clique); `rotulo_categoria` é o texto (com emoji, mesmo padrão visual do
    resto do popup) mostrado de verdade na fatia."""

    id: str
    rotulo_categoria: str
    tempo_limite_segundos: float = 10.0

    def capacidades(self) -> set[str]:
        """Efeitos externos que o provider pode realizar.

        O default vazio mantém plugins antigos em modo restrito e faz o
        registry rejeitar capacidades desconhecidas. Disponibilidade informa
        se o serviço responde; esta declaração informa o que o plugin pode
        fazer quando o usuário executa uma ação.
        """
        return set()

    def confirmacao_para(self, item: str) -> str | None:
        """Mensagem de confirmação para uma ação sensível, ou ``None``."""
        return None

    def cancelar(self) -> None:
        """Chamado pelo framework quando um trabalho de
        `rodar_em_segundo_plano` passa de `tempo_limite_segundos`. O padrão
        não faz nada; quem consegue interromper o trabalho (fechar a conexão,
        marcar uma flag) implementa aqui."""
        return None

    def rodar_em_segundo_plano(self, funcao, *args, avisar: bool = True) -> threading.Thread:
        """Roda `funcao(*args)` numa thread e vigia o prazo: passou de
        `tempo_limite_segundos`, chama `cancelar()` e avisa o usuário (só no
        log com `avisar=False`, para trabalho que o usuário não pediu). É o
        jeito certo de um provider fazer rede ou IO a partir de `executar`
        ou `listar_subitens` sem travar o popup."""
        def _rodar():
            try:
                funcao(*args)
            except Exception:
                registro.exception("Plugin '%s': trabalho em segundo plano falhou", self.id)

        thread = threading.Thread(target=_rodar, daemon=True, name=f"plugin-{self.id}")
        thread.start()

        def _vigiar():
            thread.join(float(self.tempo_limite_segundos))
            if thread.is_alive():
                mensagem = f"{self.rotulo_categoria}: sem resposta em {self.tempo_limite_segundos:g} s."
                if avisar:
                    from iris.core.avisos import avisar_usuario
                    avisar_usuario(mensagem)
                else:
                    registro.warning(mensagem)
                try:
                    self.cancelar()
                except Exception:
                    registro.exception("Plugin '%s': cancelar() falhou", self.id)

        threading.Thread(target=_vigiar, daemon=True, name=f"prazo-{self.id}").start()
        return thread

    def itens_contextuais(self) -> list:
        """Itens que o provider quer mostrar AGORA no anel de favoritos, fora
        da categoria dele (ex.: "⏳ 2 downloads" enquanto houver download).
        Some quando a lista volta vazia. Clique num deles chama `executar`
        com o rótulo, pelo mesmo portão de confirmação. Roda fora da thread
        da interface, junto da checagem de disponibilidade, então pode
        consultar o serviço, dentro de `tempo_limite_segundos`."""
        return []

    @abstractmethod
    def esta_disponivel(self) -> bool:
        """Chamado toda vez que o popup abre (nunca cacheado pelo core) -
        decide se a categoria aparece agora. Ex.: checar se um serviço HTTP
        local responde, ou se um pacote opcional está instalado."""
        raise NotImplementedError

    @abstractmethod
    def listar_subitens(self) -> list:
        """Rótulos (com emoji, mesmo padrão do resto do popup) exibidos DENTRO
        da categoria - resolvido em runtime, nunca fixo. Lista vazia é válida
        (o popup mostra a categoria mesmo sem subitens ainda). Um item cujo
        rótulo comece com "ℹ️ " ou "⏳ " é tratado pelo popup como AVISO (sem
        ação nenhuma associada, clique nele não chama `executar`) - use esse
        prefixo pra mensagens tipo "nada disponível agora"/"carregando"."""
        raise NotImplementedError

    @abstractmethod
    def executar(self, item: str) -> None:
        """Chamado quando o usuário clica em `item` (um dos rótulos devolvidos
        por `listar_subitens`) - nunca bloqueia a GUI thread por muito tempo;
        trabalho de rede/IO deve rodar em thread própria, igual o resto do
        popup já faz (ver `iris/ui/menu_radial_qt.py`)."""
        raise NotImplementedError

    def subitens_favoritaveis(self) -> bool:
        """True se os subitens desta categoria fazem sentido favoritar
        isoladamente no anel principal (clique do meio) - False (padrão) pra
        categorias de AÇÃO (ex.: "Funções da Gaia", "Avatar Overlay"), onde
        cada subitem é um comando, não um app/pasta lançável sozinho."""
        return False

    def icone_para_subitem(self, item: str):
        """Caminho de um arquivo de imagem pra usar como ícone de UM subitem
        específico (ex.: capa de um anime, já baixada/cacheada em disco pelo
        próprio provider) - None (padrão) deixa o popup usar o emoji do
        rótulo, igual sempre foi. Chamado a CADA repaint do popup (o mesmo
        ritmo de `_carregar_pixmap_icone` em `iris/ui/menu_radial_qt.py`, que
        já cacheia o QPixmap por caminho) - nunca deve fazer rede/IO pesado
        aqui, só devolver um caminho já resolvido de antemão (em
        `listar_subitens`, por exemplo)."""
        return None
