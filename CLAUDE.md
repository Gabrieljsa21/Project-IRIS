# Project IRIS

Menu radial para Windows (PySide6), aberto por atalho global, que lança programas, pastas, sites e jogos da Steam. Roda sozinho. A GAIA o liga e fala com ele pelo canal de comandos local na porta `8767` (`abrir_menu`, `configuracoes`, `ping`). Plugins opcionais acrescentam categorias.

## Ao mudar o código

- A porta `8767` é a trava de instância única e também o canal de comandos (`iris/core/canal.py`). Comando novo entra na tupla `COMANDOS` e a GAIA que o usa sobe junto, com os dois processos reiniciados juntos.
- Com `IRIS_SEM_ICONE_BANDEJA=1` (marcado pela GAIA ao ligar o IRIS) o ícone da bandeja não aparece e os avisos vão para a Caixa de Avisos da GAIA (`avisos.enviar_para_gaia`, `POST /iris/aviso` na porta 8766). Ligado pelo `.vbs` do IRIS, o ícone continua. Todo aviso ao usuário passa por `avisar_usuario` (`iris/core/avisos.py`), nunca por `print`: o processo roda em `pythonw`.
- Dados do usuário ficam em `data/` (`menu_radial_config.json`, `apps_manuais.json`), fora do git. Ler e gravar por `iris/core/armazenamento.py` (cópia do componente `json-atomico`; caminhos em `iris/core/caminhos.py`): a gravação é atômica, com `.bak`, e arquivo ilegível vira `.corrompido-<data>` em vez de ser sobrescrito. Nunca gravar o JSON direto.
- Item removido pelo usuário da categoria Projects não volta: a lista `projetos_conhecidos` da configuração guarda o que já foi oferecido.
- Plugins são descobertos pelo grupo de entry points `iris.plugins`. Provider que declara capacidade sensível (`CAPACIDADES_SENSIVEIS` em `iris/plugins/base.py`) precisa implementar `confirmacao_para`, senão o registro o recusa. Rede e IO de provider passam por `rodar_em_segundo_plano`, que vigia o `tempo_limite_segundos`.
- `iris/registro.py`, `iris/core/armazenamento.py`, `iris/ui/kit_qt.py` e `testes/largura_qt.py` são cópias marcadas de `Project-GAIA/componentes/`: mudança vai na fonte e chega aqui por `python ../Project-GAIA/scripts/componentes.py --aplicar --repo <worktree>`.
- O popup se divide em `iris/ui/menu_radial_qt.py` (estado e interação), `iris/ui/desenho_radial.py` (pintura, mixin `DesenhoRadial`) e `iris/ui/geometria_radial.py` (contas puras, sem Qt).
- `iris/ui/qt_widgets.py` é cópia vendorizada dos widgets da GAIA, sem pacote compartilhado entre repositórios.
- Log em `%LOCALAPPDATA%\Ecossistema\IRIS\Logs\AAAA-MM-DD.log`, 30 dias (`iris/registro.py`, cópia do componente `log`; só `iris/main.py` chama `configurar`). Módulo novo usa `logging.getLogger(__name__)` ou o `registro` de `iris/core/avisos.py`. Antes de perguntar ao usuário o que aconteceu, ler o log.
- Testes: `python -m pytest` no venv do projeto (pasta `testes/`, arquivos `testar_*.py`; só `testar_popup.py` usa Qt, fora da tela, com `QT_QPA_PLATFORM=offscreen`). Rodar da raiz do repositório.

## Ao subir para o git

Cada PR leva, no mesmo commit:

- versão nova em `pyproject.toml` e entrada no `CHANGELOG.md` sob `## [X.Y.Z] - AAAA-MM-DD`; tag `vX.Y.Z` no commit mesclado;
- `docs/ARQUITETURA.md` quando a decisão técnica mudar;
- `docs/FUNCIONALIDADES.md` quando mudar o que o usuário vê e usa;
- `docs/TODO.md` só com pendências: item feito sai do arquivo;
- os READMEs dos plugins em `plugins/`, quando o contrato deles mudar.

Padrão completo: `../Project-GAIA/docs/PADRAO_PROJETOS.md`.

## Reiniciar depois de mesclar

Python não recarrega código. Encerrar o IRIS (menu da bandeja da GAIA, "Sair" no ícone próprio ou o processo `pythonw` do venv) e abrir `iniciar_iris_oculto.vbs`, ou ligar pela GAIA. Conferir abrindo o menu pelo atalho global.
