# componente: json-atomico v1 (fonte: Project-GAIA/componentes/armazenamento.py; atualizar com scripts/componentes.py)
"""Leitura e gravação de JSON sem risco de arquivo pela metade nem de perder dados.

- `gravar_json` escreve num temporário na mesma pasta, confere que ele é um
  JSON válido e troca pelo definitivo com `os.replace` (atômico no mesmo
  disco): fechar o programa ou cair a energia no meio deixa o arquivo antigo
  inteiro. A versão anterior vira `.bak`, mas só se ainda for JSON válido,
  para nunca trocar o último backup bom por um arquivo estragado.
- `ler_json` é tolerante: arquivo ausente devolve o padrão; arquivo ilegível
  vai para `<nome>.corrompido-<data>` (nada se apaga) e volta do `.bak`, ou
  devolve o padrão se não houver backup bom.
- `ler_json_estrito` é para dado que não se pode recriar: devolve None se o
  arquivo não existe e levanta `ArquivoIlegivel` se existe e está estragado,
  e quem chama decide.

Componente do ecossistema (`Project-GAIA/docs/COMPONENTES.md`): cada projeto
leva uma cópia idêntica, sem pacote compartilhado. Mudança se faz na fonte e
se espalha com `scripts/componentes.py`.
"""

import copy
import json
import logging
import os
import shutil
import tempfile
import time
from datetime import datetime

TENTATIVAS_TROCA = 5   # no Windows o os.replace falha se outro processo (antivírus, leitor) estiver com o destino aberto

log = logging.getLogger(__name__)


class ArquivoIlegivel(Exception):
    """O arquivo existe, mas não pôde ser lido como JSON."""


def _carregar(caminho):
    with open(caminho, "r", encoding="utf-8") as arquivo:
        return json.load(arquivo)


def _valido(caminho) -> bool:
    try:
        _carregar(caminho)
        return True
    except (OSError, ValueError):
        return False


def _trocar(origem, destino) -> None:
    for tentativa in range(TENTATIVAS_TROCA):
        try:
            os.replace(origem, destino)
            return
        except PermissionError:
            if tentativa == TENTATIVAS_TROCA - 1:
                raise
            time.sleep(0.05 * (tentativa + 1))


def gravar_texto(caminho, texto: str, *, backup: bool = False, validar=None) -> None:
    """Grava `texto` em `caminho` de uma vez. `validar(temporario)` pode
    levantar exceção para desistir antes da troca (o destino fica intacto)."""
    caminho = os.fspath(caminho)
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    temporario = None
    try:
        # Nome único por gravação: duas threads ou dois processos nunca escrevem no mesmo temporário.
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=pasta, prefix=f".{os.path.basename(caminho)}.",
                                         suffix=".tmp", delete=False) as arquivo:
            temporario = arquivo.name
            arquivo.write(texto)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        if validar:
            validar(temporario)
        if backup and os.path.exists(caminho) and (validar is None or _valido(caminho)):
            try:
                shutil.copy2(caminho, caminho + ".bak")
            except OSError:
                pass
        _trocar(temporario, caminho)
        temporario = None
    finally:
        if temporario and os.path.exists(temporario):
            try:
                os.remove(temporario)
            except OSError:
                pass


def gravar_json(caminho, dados, indent: int | None = 2, *, backup: bool = True) -> None:
    """Grava `dados` como JSON (UTF-8, acentos como estão), com `.bak` da versão anterior válida."""
    texto = json.dumps(dados, ensure_ascii=False, indent=indent) + "\n"
    gravar_texto(caminho, texto, backup=backup, validar=_carregar)


def separar_ilegivel(caminho) -> str | None:
    """Renomeia o arquivo estragado para `<caminho>.corrompido-<data>` em vez de
    apagar ou sobrescrever. Devolve o novo caminho, ou None."""
    caminho = os.fspath(caminho)
    destino = f"{caminho}.corrompido-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}"
    try:
        _trocar(caminho, destino)
        return destino
    except OSError:
        return None


def ler_json_estrito(caminho):
    """Conteúdo do arquivo; None se não existe; `ArquivoIlegivel` se existe e está estragado."""
    caminho = os.fspath(caminho)
    try:
        return _carregar(caminho)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as erro:
        raise ArquivoIlegivel(f"{caminho}: {erro}") from erro


def ler_json(caminho, padrao=None):
    """Conteúdo do arquivo, recuperado do `.bak` se estiver estragado, ou uma
    cópia de `padrao` (nunca o mesmo objeto, para quem chama poder alterar)."""
    caminho = os.fspath(caminho)
    try:
        dados = ler_json_estrito(caminho)
    except ArquivoIlegivel as erro:
        log.warning("JSON ilegível, tentando o .bak: %s", erro)
        separado = separar_ilegivel(caminho)
        try:
            recuperado = _carregar(caminho + ".bak")
        except (OSError, ValueError):
            log.warning("Sem .bak bom para %s; arquivo estragado guardado em %s", caminho, separado)
            return copy.deepcopy(padrao)
        try:
            gravar_json(caminho, recuperado, backup=False)
        except OSError:
            pass
        log.warning("%s restaurado do .bak", caminho)
        return recuperado
    return copy.deepcopy(padrao) if dados is None else dados
