"""Testa o contrato de capacidades sem abrir Qt, rede ou processo."""

from iris.plugins.base import ActionProvider
from iris.plugins import registry


class _Provider(ActionProvider):
    id = "teste"
    rotulo_categoria = "Teste"
    tempo_limite_segundos = 3

    def __init__(self):
        self.executados = []

    def capacidades(self):
        return {"rede", "gravar_arquivo"}

    def confirmacao_para(self, item):
        return "Confirmar?" if item == "sensivel" else None

    def esta_disponivel(self):
        return True

    def listar_subitens(self):
        return ["normal", "sensivel"]

    def executar(self, item):
        self.executados.append(item)


def testar_contrato_de_capacidades():
    provider = _Provider()
    registry.registrar_provider(provider)
    assert registry.executar_provider(provider, "normal") is True
    assert registry.executar_provider(provider, "sensivel") is False
    assert registry.executar_provider(provider, "sensivel", lambda _m: False) is False
    assert registry.executar_provider(provider, "sensivel", lambda _m: True) is True
    assert provider.executados == ["normal", "sensivel"]

    class _Invalido(_Provider):
        id = "invalido"

        def capacidades(self):
            return {"teletransporte"}

    try:
        registry.registrar_provider(_Invalido())
    except ValueError:
        pass
    else:
        raise AssertionError("capacidade desconhecida deveria ser rejeitada")
    registry.remover_provider("teste")


if __name__ == "__main__":
    testar_contrato_de_capacidades()
    print("OK: manifesto, fail-closed e confirmação de plugins validados")


class _Lento(ActionProvider):
    id = "lento"
    rotulo_categoria = "Lento"
    tempo_limite_segundos = 0.1

    def __init__(self, espera=1.0):
        import threading
        self.espera = espera
        self.cancelado = threading.Event()

    def cancelar(self):
        self.cancelado.set()

    def esta_disponivel(self):
        import time
        time.sleep(self.espera)
        return True

    def listar_subitens(self):
        return []

    def executar(self, item):
        pass


def testar_capacidade_sensivel_exige_confirmacao_explicita():
    class _SemConfirmacao(_Lento):
        id = "sem_confirmacao"

        def capacidades(self):
            return {"abrir_processo"}

    import pytest
    with pytest.raises(ValueError, match="confirmacao_para"):
        registry.registrar_provider(_SemConfirmacao())

    class _ComConfirmacao(_SemConfirmacao):
        id = "com_confirmacao"

        def confirmacao_para(self, item):
            return None

    registry.registrar_provider(_ComConfirmacao())
    registry.remover_provider("com_confirmacao")


def testar_disponibilidade_respeita_o_prazo():
    import time
    # O "rapido" tem prazo folgado: com 0,1 s ele estourava quando a máquina
    # estava carregada (vários pytest ao mesmo tempo) e o teste falhava à toa.
    # Ficar abaixo da espera do "lento" já prova que ele foi largado.
    rapido, lento = _Lento(espera=0), _Lento(espera=6)
    rapido.id, rapido.rotulo_categoria = "rapido", "Rápido"
    rapido.tempo_limite_segundos = 5
    registry.registrar_provider(rapido)
    registry.registrar_provider(lento)
    try:
        inicio = time.monotonic()
        disponiveis = registry.providers_disponiveis()
        assert time.monotonic() - inicio < lento.espera - 1
        assert [p.id for p in disponiveis] == ["rapido"]
    finally:
        registry.remover_provider("rapido")
        registry.remover_provider("lento")


def testar_trabalho_em_segundo_plano_estourado_e_cancelado(dados_isolados):
    import threading
    _, avisos = dados_isolados
    provider = _Lento()
    liberar = threading.Event()
    provider.rodar_em_segundo_plano(liberar.wait, 5)
    assert provider.cancelado.wait(2)
    liberar.set()
    assert avisos == ["Lento: sem resposta em 0.1 s."]
