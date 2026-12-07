# -*- coding: utf-8 -*-
"""Registro em memória dos `ActionProvider` conhecidos pelo processo atual -
populado por quem sobe o app (`iris/main.py`, tentando importar pacotes de
plugin opcionais instalados) ANTES do popup abrir pela 1a vez. O popup
(`iris/ui/menu_radial_qt.py`) só consulta `providers_disponiveis()`, nunca
conhece nenhum plugin especifico em tempo de import."""

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as PrazoEsgotado

from iris.plugins.base import CAPACIDADES_CONHECIDAS, CAPACIDADES_SENSIVEIS, ActionProvider

registro = logging.getLogger(__name__)

_providers = []
_ultimos_disponiveis = []


def registrar_provider(provider):
    """Idempotente por `id` - registrar de novo o mesmo id SUBSTITUI a
    instância antiga (útil se `main.py` recarregar plugins), nunca duplica a
    categoria no popup."""
    capacidades = set(provider.capacidades())
    desconhecidas = capacidades - CAPACIDADES_CONHECIDAS
    if desconhecidas:
        raise ValueError(
            f"Provider '{provider.id}' declarou capacidades desconhecidas: "
            f"{', '.join(sorted(desconhecidas))}"
        )
    if float(provider.tempo_limite_segundos) <= 0:
        raise ValueError(f"Provider '{provider.id}' precisa declarar timeout positivo.")
    sensiveis = capacidades & CAPACIDADES_SENSIVEIS
    if sensiveis and type(provider).confirmacao_para is ActionProvider.confirmacao_para:
        raise ValueError(
            f"Provider '{provider.id}' declara {', '.join(sorted(sensiveis))} e precisa "
            "implementar confirmacao_para (mesmo que devolva None)."
        )
    global _providers
    _providers = [p for p in _providers if p.id != provider.id] + [provider]


def remover_provider(id_provider):
    global _providers
    _providers = [p for p in _providers if p.id != id_provider]


def providers_registrados():
    """TODOS os providers registrados, disponíveis ou não - útil pra UI de
    diagnóstico/Configurações mostrar o que está instalado."""
    return list(_providers)


def _responde(provider):
    try:
        return bool(provider.esta_disponivel())
    except Exception:
        return False


def _resultados_no_prazo(providers, funcao, falha):
    """`funcao(p)` de cada provider em PARALELO; quem passar do próprio
    `tempo_limite_segundos` (contado do início) fica com `falha`, e a thread
    dele é largada em vez de segurar quem chamou."""
    if not providers:
        return []
    executor = ThreadPoolExecutor(max_workers=len(providers))
    inicio = time.monotonic()
    futuros = [executor.submit(funcao, p) for p in providers]
    resultados = []
    for provider, futuro in zip(providers, futuros):
        restante = max(0.0, float(provider.tempo_limite_segundos) - (time.monotonic() - inicio))
        try:
            resultados.append(futuro.result(timeout=restante))
        except PrazoEsgotado:
            registro.warning("Plugin '%s' passou de %ss e foi ignorado nesta checagem.",
                             provider.id, provider.tempo_limite_segundos)
            resultados.append(falha)
    executor.shutdown(wait=False)
    return resultados


def providers_disponiveis():
    """Só os providers que responderam `esta_disponivel() == True` AGORA.
    As checagens rodam em PARALELO, cada uma limitada ao
    `tempo_limite_segundos` do provider: quem não responde a tempo conta como
    indisponível. Bloqueia até a mais lenta terminar ou estourar o prazo - na
    thread da interface, preferir `disponiveis_em_cache()` +
    `atualizar_disponibilidade()` numa thread. O resultado também alimenta o
    cache."""
    global _ultimos_disponiveis
    providers = list(_providers)
    respostas = _resultados_no_prazo(providers, _responde, False)
    disponiveis = [p for p, ok in zip(providers, respostas) if ok]
    _ultimos_disponiveis = [p.id for p in disponiveis]
    return disponiveis


atualizar_disponibilidade = providers_disponiveis


def disponiveis_em_cache():
    """Resultado da ÚLTIMA checagem, sem tocar a rede - o popup abre na hora
    com isto e se corrige quando a checagem em segundo plano termina. Vazio
    antes da primeira checagem."""
    ids = set(_ultimos_disponiveis)
    return [p for p in _providers if p.id in ids]


def _contextuais_de(provider):
    try:
        return [str(i) for i in (provider.itens_contextuais() or [])]
    except Exception:
        registro.exception("Plugin '%s': itens_contextuais() falhou", provider.id)
        return []


def itens_contextuais(providers):
    """{rótulo: provider} dos itens que os providers dados querem no anel de
    favoritos agora. Mesmo prazo e paralelismo da disponibilidade; rótulo
    repetido fica com o primeiro provider."""
    itens = {}
    for provider, rotulos in zip(providers, _resultados_no_prazo(list(providers), _contextuais_de, [])):
        for rotulo in rotulos:
            itens.setdefault(rotulo, provider)
    return itens


def provider_por_categoria(rotulo_categoria):
    for provider in _providers:
        if provider.rotulo_categoria == rotulo_categoria:
            return provider
    return None


def executar_provider(provider, item, confirmar=None):
    """Aplica o portão de confirmação e executa uma ação do provider.

    ``confirmar`` recebe a mensagem declarada pelo plugin. A ausência de um
    callback bloqueia uma ação sensível, o que mantém consumidores futuros em
    fail-closed.
    """
    mensagem = provider.confirmacao_para(item)
    if mensagem and (confirmar is None or not confirmar(mensagem)):
        return False
    provider.executar(item)
    return True
