# Funcionalidades do IRIS

Estado atual do que o usuário vê e usa, conferido no código (`iris/main.py`, `iris/ui/`, `iris/core/`). O histórico fica no `CHANGELOG.md`.

## Menu radial

- Abre com o atalho global, `Ctrl+Alt+Espaço` por padrão. Se outro programa já usa a combinação, o IRIS passa a um modo compartilhado e o atalho continua funcionando.
- O anel central mostra os favoritos. Clicar em uma categoria abre um novo anel por fora, e dá para encadear vários níveis.
- Anéis com mais itens que o limite ficam em páginas, trocadas pela roda do mouse sobre o anel.
- Digitar busca em tudo o que o IRIS conhece, sem depender de acento: o anel central mostra primeiro os favoritos que batem e depois os outros apps e pastas, com os que começam pelo texto na frente. Os anéis de categoria abertos também filtram. Setas movem a seleção e `Enter` ativa (sem seleção, abre o primeiro resultado).
- `Esc` limpa a busca e, sem busca, fecha o menu. `Backspace` apaga uma letra e, sem busca, volta um anel.
- Clicar fora do menu o fecha.
- `Alt` mais arrastar reordena os favoritos. Só funciona sem busca, com todos os favoritos numa página e nenhum desativado; nos outros casos (inclusive com item temporário de plugin no anel) um aviso manda reordenar nas Configurações.
- O popup mostra o relógio e as métricas de CPU, memória e GPU.
- O menu abre programas, pastas, sites, atalhos e jogos da Steam instalados. Cada abertura conta como uso, para o ranking automático.

## Categorias padrão

- **Steam:** todos os jogos instalados, na ordem escolhida pelo usuário.
- **Pastas:** as pastas cadastradas.
- **Projects:** os projetos do ecossistema (pastas `Project-*` vizinhas), cada um abrindo o seu inicializador. A lista é descoberta a cada início, e o que o usuário remove não volta.
- Categorias próprias: nome, ícone e itens à escolha.

## Configurações

Abertas pelo ícone da bandeja (duplo clique ou menu), pelo menu da GAIA ou pelo próprio atalho quando todos os favoritos estão desativados.

- **Favoritos:** adicionar, remover, mover e ativar ou desativar itens do anel central.
- **Categorias:** criar, editar e remover categorias, marcando os itens de cada uma.
- **Pastas:** cadastrar pastas por nome e caminho, escolher pelo seletor ou importar de um arquivo.
- **Steam:** ordenar os jogos e reescanear Steam e Menu Iniciar sem reiniciar.
- **Personalizar:** apelido e ícone próprio por item.
- **Preferências:** atalho do menu, com o modo em uso (nativo ou compartilhado) ao lado e a explicação no hover; perfis (criar cópia, renomear, excluir e trocar, cada um com favoritos, categorias e ordem da Steam próprios); ranking automático dos favoritos por uso, mais um botão para ordenar na hora; limite de itens por anel de favoritos e de categoria (3 a 24); pasta dos projetos e pasta de ícones para a categoria Projects; lista dos plugins instalados com a disponibilidade e as capacidades de cada um, e o botão para instalar a integração com a GAIA.
- Pastas, apelidos e ícones valem para todos os perfis.

## Bandeja e avisos

- O ícone da bandeja tem "Abrir menu radial agora", "Configurações..." e "Sair".
- Ligado pela GAIA, o IRIS não mostra ícone próprio: o controle fica no menu da bandeja da GAIA e os avisos vão para a Caixa de Avisos da GAIA, na categoria IRIS, e saem em toast.
- Avisos do dia a dia (app não encontrado, pasta não configurada, erro de plugin) aparecem em balão da bandeja ou na Caixa de Avisos da GAIA e ficam no log.

## Plugins opcionais

- **GAIA:** atalhos para o avatar, funções da assistente e ações do VTube Studio. A categoria só aparece quando a GAIA está no ar.
- **MOIRAI:** categoria Watchlist com os animes acompanhados, quando o MOIRAI está no ar.
- Um plugin pode pôr um item temporário no fim do anel central (ex.: andamento de algo em curso); ele some sozinho e não entra nos favoritos.
- Ação de plugin que demora mais que o prazo declarado gera um aviso e é cancelada.
- O menu principal funciona sem nenhum plugin. Categoria de plugin favoritada com o serviço parado some do anel até ele voltar.

## Canal de comandos

A porta local `8767` aceita `abrir_menu`, `configuracoes` e `ping` de quem está na mesma máquina. A GAIA usa para abrir o menu e as Configurações.
