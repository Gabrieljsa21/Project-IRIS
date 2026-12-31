# IRIS - arquitetura consolidada

Launcher radial pra Windows, extraído do "Menu Radial" que vivia embutido no
processo/Painel da [GAIA](../../Project%20G.A.I.A) (`Project G.A.I.A/assistant`,
`ui/menu_radial_qt.py` + `features/radial_menu/radial_menu.py`). Nasceu de
uma feature de produto da GAIA, mas é desenhado desde o início como
**projeto separado**, com repo próprio - usável sozinho por qualquer pessoa
que só quer um launcher radial, sem a GAIA inteira (voz, Discord, LLM,
avatar), e integrável dentro dela como um plugin a mais.

Este documento registra as decisões tomadas na extração (2026-08) - a
investigação de acoplamento no código-fonte da GAIA que motivou cada corte
listado abaixo.

## Estado atual (2026-08)

Extração inicial completa. Portado e **funcional**: popup radial (geometria,
paginação, busca, drag-to-reorder, ícones customizados, apelidos, cores por
ângulo), persistência (perfis/favoritos/categorias/pastas/recentes/uso),
app launcher genérico (apps fixos + escaneados + manuais, jogos da Steam,
atalhos do Menu Iniciar), monitor de hardware (CPU/RAM/GPU), sistema de
plugins (interface + registry) e uma tela de Configurações própria (a GAIA
nunca teve uma standalone - sempre dependeu do Painel dela, que não foi
portado). Os providers do plugin opcional da GAIA estão **todos
funcionais** (2026-08-21, ver seção própria abaixo) - o trabalho do lado da
GAIA que faltava (endpoints HTTP novos pra Funções da Gaia/Animações do
VTube Studio) foi concluído.

**Anime Tracker mudou de dono (2026-08-24)** - o Assistente de Animes
deixou de ser hospedado pela GAIA (agora processo próprio, [Project MOIRAI](../../Project-MOIRAI))
e o `AnimeTrackerProvider` saiu de `iris_plugin_gaia` pra um pacote novo,
`plugins/iris_plugin_moirai/` (mesmo contrato HTTP de sempre, só a URL base
mudou - ver `TODO.md` de cada pacote). `obter_anime_pasta_downloads` (pasta
de downloads configurável) continua pendente, herdado no pacote novo.

**Anime Tracker: só "Para assistir" + capa como ícone (2026-08-24, mesmo
dia, pedido do usuário)** - a lista de subitens passou a vir de `GET
/anime/para_assistir` (só quem já tem episódio baixado, com `chave`/
`capa_url` junto), não mais `GET /anime/tenho_interesse` (que listava TODO
rastreado, inclusive sem nada baixado ainda - clique morto). Motivou o novo
método opcional `icone_para_subitem` em `ActionProvider` (ver seção "Sistema
de plugins" abaixo) - primeiro provider a usá-lo de verdade.

**Guarda de instância única (2026-08-23)** - `iris/main.py::
_garantir_instancia_unica` reserva a porta 8767 local só pra si (mesmo
padrão de `Project G.A.I.A/assistant/run.py::_garantir_instancia_unica`,
porta 8022 - portado aqui de forma independente, sem importar nada de lá);
se a porta já estiver ocupada, sai na hora com código 1. Passou a importar
de verdade quando a GAIA migrou o próprio Menu Radial pra CONSUMIR o IRIS
(`integrations/iris_bridge.py::garantir_iris_rodando`, checa por processo
via `psutil` e lança `pythonw.exe -m iris.main` se não achar) - sem a
guarda, uma corrida entre essa checagem e um lançamento manual (ou dois
apertos rápidos do hotkey antes do primeiro processo terminar de subir)
podia duplicar processo + ícone de bandeja + hotkey.

## Por que separar

O Menu Radial original tinha 4 pontos de acoplamento reais com a GAIA (não
só "importa o mesmo dicionário de apps" - chamada Python direta no mesmo
processo, API HTTP local, e um import de scraping/automação de terceiro
serviço). Um launcher genérico ("abrir qualquer coisa no PC") não deveria
carregar nenhum desses 4 pontos só pra existir - a decisão foi extrair um
CORE 100% livre de GAIA, e mover os 4 pontos pra um plugin opcional
separado, instalável à parte.

## Os 4 pontos de acoplamento extraídos

Investigados a fundo no código-fonte de `Project G.A.I.A/assistant/ui/
menu_radial_qt.py` antes de qualquer porte. Cada um virou uma classe
`ActionProvider` (`iris/plugins/base.py`) dentro de
`plugins/iris_plugin_gaia/iris_plugin_gaia/providers.py`:

| # | Ponto original | Categoria no popup | Provider | Estado |
|---|---|---|---|---|
| 1 | `_abrir_funcao_gaia` - chamada Python DIRETA em `PainelQt.instancia_atual` (só funciona no MESMO processo) | ⚙️ Funções da Gaia | `FuncoesGaiaProvider` | **Funcional** (2026-08-21) |
| 2 | `_chamar_overlay`/`_ativar_animacao`/`_reagir` - API HTTP local (porta 8765) + `VTubeStudioClient` (websocket direto) | 🖥️ Avatar (Overlay) / 🎭 Animações do VTube Studio | `AvatarOverlayProvider` / `AnimacoesVTSProvider` | **Removido** na 0.9.0, junto com o VTube Studio da GAIA (tag `arquivo-vts`) |
| 3 | `_adicionar_anime_da_area_de_transferencia`/`_assistir_anime_por_titulo` - `anime_tracker` (scraping + qBittorrent) | 🎬 Anime Tracker | `AnimeTrackerProvider` | **Funcional** (2026-08-21); pasta de downloads restaurada via MOIRAI em 2026-09-07 |
| 4 | `brain_store.obter_automacao_apps_habilitada`/`obter_anime_pasta_downloads` - 2 flags lidas do cérebro central da GAIA (~4786 linhas) só pra isso | (kill-switch de automação, sem categoria própria) | `obter_anime_pasta_downloads` fica pendente no plugin (Anime Tracker); o kill-switch foi removido | Removido do core (2026-08-15) |

O ponto #2 (removido na 0.9.0) virou DUAS categorias porque, na origem, elas usam mecanismos
diferentes: Avatar Overlay fala HTTP (fácil de reaproveitar de outro
processo, sem mudar nada do lado da GAIA); Animações fala WebSocket direto
via um cliente Python que só existe dentro do processo da GAIA (não dá pra
importar de outro pacote) - resolvido (2026-08-21) expondo `GET /vts/
expressoes`/`POST /vts/expressao/<nome>` no MESMO servidor HTTP do overlay
(porta 8765), já que `VTubeStudioClient` abre seu próprio websocket a cada
chamada e não precisa de estado compartilhado entre processos.

**Funções da Gaia e Anime Tracker** dependem de estado que só existe no
PROCESSO PRINCIPAL da GAIA (`PainelQt.instancia_atual`) - diferente do
Avatar Overlay, que roda num subprocess próprio. Resolvido (2026-08-21) com
um servidor HTTP NOVO, leve, sempre ativo dentro do processo principal
(`Project G.A.I.A/assistant/integrations/iris_bridge.py`, porta 8766) -
`GET /funcoes` + `POST /funcao` (corpo `{"rotulo": ...}`, evita URL-encoding
de emoji) pra Funções da Gaia; `GET /anime/tenho_interesse` + `POST /anime/
adicionar` + `POST /anime/assistir/<titulo>` pro Anime Tracker (histórico -
Anime Tracker mudou de dono/porta/rotas 3 dias depois, ver nota acima).

O ponto #4 é o único que não virou plugin. "Automação de apps
ligada/desligada" primeiro virou uma flag própria do core (sem depender de
`brain_store`), mas foi **removida por completo em seguida** (2026-08-15,
decisão do usuário) - o flag original na GAIA é o kill-switch que impede a
LLM/agente de abrir/fechar programas sozinha (via `<APP:abrir:alvo>`,
proteção contra ação autônoma indesejada); reaproveitar essa mesma trava pro
clique manual num favorito do popup não fazia sentido no IRIS (o clique já
é intencional, não existe "IA decidindo sozinha" pra proteger num launcher
sem LLM). `obter_anime_pasta_downloads` (a outra metade do ponto #4) é
específico do Anime Tracker - continua pendente junto com esse stub.

## Sistema de plugins

### Capacidades e autorização (2026-09-07)

Cada `ActionProvider` declara as capacidades necessárias entre rede, iniciar processo, ler arquivo, escrever arquivo e controlar janela. O registry valida o manifesto ao registrar o provider e rejeita capacidades desconhecidas ou timeout inválido. A tela de Plugins exibe esse contrato antes do uso.

A execução de uma ação sensível passa por `executar_provider`: sem um callback de confirmação explícita, ela falha fechada. O menu radial fornece essa confirmação visual. Os providers oficiais da GAIA e do MOIRAI já informam suas capacidades; providers antigos sem capacidades continuam compatíveis apenas para ações não sensíveis.

**Regras do framework (0.7.0).** A revisão de 2026-09-07 apontou que o registry só recusava capacidade desconhecida. Agora ele também cobra o resto do contrato:

- Quem declara capacidade de `CAPACIDADES_SENSIVEIS` (abrir processo, gravar arquivo, controlar janela) precisa implementar `confirmacao_para` na própria classe, mesmo devolvendo sempre `None`. O registro recusa o provider que só herda o padrão: a decisão "pede confirmação?" passa a ser explícita. Rede e leitura não entram, porque sozinhas não mudam nada fora do IRIS.
- `tempo_limite_segundos` vale na checagem de disponibilidade (quem passa do prazo conta como indisponível e não segura o popup) e em `rodar_em_segundo_plano`, o jeito de um provider fazer rede ou IO: estourado o prazo, o framework chama `cancelar()` e avisa o usuário (ou só registra no log, com `avisar=False`, para trabalho que o usuário não pediu, como baixar capas). A thread não é morta: Python não interrompe thread, então `cancelar()` é cooperativo.
- `executar` continua na thread da interface, porque provider pode precisar dela (o MOIRAI lê a área de transferência). O trabalho demorado sai por `rodar_em_segundo_plano`.

**Sem item contextual (0.8.0).** A 0.7.0 trouxe `itens_contextuais()`, para um plugin pôr um item temporário no anel central: a forma genérica do indicador de downloads do Menu Radial antigo. Saiu na 0.8.0 sem nunca ter tido usuário. Os downloads do MOIRAI terminam em segundos, então o item apareceria e sumiria antes de ser lido (decisão do usuário, 2026-12-07). Se um plugin precisar disso de verdade, o desenho está no histórico da 0.7.0.

- **`iris/plugins/base.py::ActionProvider`** - interface mínima:
  `id`, `rotulo_categoria`, `esta_disponivel()`, `listar_subitens()`,
  `executar(item)`, `subitens_favoritaveis()` (default `False`),
  `icone_para_subitem(item)` (default `None`, 2026-08-24 - caminho de uma
  imagem própria pra UM subitem específico, ex.: capa de anime do
  `iris_plugin_moirai`; chamado a cada repaint do popup, então precisa
  devolver algo já resolvido de antemão, nunca fazer rede/IO pesado ali).
  O popup (`iris/ui/menu_radial_qt.py`) só conhece essa interface - nunca
  importa um plugin específico. Desde a 0.7.0 também `cancelar()` e
  `rodar_em_segundo_plano(funcao, *args, avisar=True)` (ver "Regras do
  framework" acima).
- **`iris/plugins/registry.py`** - `registrar_provider`/`providers_disponiveis`/
  `provider_por_categoria`, populado por `iris/main.py` no boot (tenta
  `importlib.import_module("iris_plugin_gaia")` + chama `registrar()`; falha
  de import = plugin não instalado, silenciosamente ignorado).
- **`plugins/iris_plugin_gaia/`** - pacote SEPARADO (próprio
  `pyproject.toml`), só quem tem a GAIA instala. Ver o `README.md` dele pro
  estado de cada provider.

## O que NÃO saiu do core (generalizações intencionais)

As 3 constantes sentinela e categorias abaixo já eram genéricas na origem
(sem nenhum acoplamento de GAIA) e continuam no core:

- `ITEM_PASTAS`/`ITEM_RECENTES`/`ITEM_STEAM` (`iris/core/radial_menu.py`) -
  atalhos de pasta, histórico de uso e jogos da Steam são conceitos de
  launcher genérico, não de GAIA.
- Categorias criadas pelo próprio usuário (`obter_categorias()`) - sempre
  foram dado puro, sem nenhuma dependência.

## Config split

`data/menu_radial_config.json` (core) guarda só dado de "launcher":
perfis/favoritos/categorias/pastas/recentes/apelidos/ícones/uso/limites/
automação. Nenhum dado específico de plugin (ex.: reações da Gala no VTube
Studio, que existiam no original) fica aqui - se um plugin precisar de
config própria no futuro, ganha arquivo/namespace separado, carregado só
quando o plugin estiver ativo (nenhum implementado ainda - os providers da
GAIA guardam só estado efêmero em memória).

## Vendorização de `qt_widgets.py`

`iris/ui/qt_widgets.py` é um subconjunto vendorizado de
`Project G.A.I.A/assistant/ui/qt_widgets.py` - só o que a tela de
Configurações (`iris/ui/settings_window.py`) e o bootstrap da
`QApplication` (`iris/main.py`) realmente usam (`ModalBase`, `Switch`,
`CheckboxQuadrado`, `LinhaSelecionavel`, dropdown customizado, spinbox
cápsula, scroll area arrastável, helpers de card/botão/campo). Widgets do
arquivo original usados só por OUTRAS telas do Painel da GAIA (`FlowLayout`
de cards, slider, link clicável) não foram trazidos.

O popup radial em si (`iris/ui/menu_radial_qt.py`) é `QPainter` puro e nunca
usou `qt_widgets.py`, na GAIA ou aqui - só a tela de Configurações usa.

## Tecnologia

- **PySide6** - própria `QApplication` (`iris/main.py`), nunca compartilhada
  com outro processo (diferente do Argus, que roda dentro da mesma
  `QApplication` do Painel quando embutido na GAIA - o IRIS não tem
  "modo embutido", só standalone + plugin opcional via HTTP).
- **`keyboard`** - hotkey global (`Ctrl+Alt+Espaço`, mesma tecla de sempre),
  registrado em `iris/main.py`. Callback roda na thread do hook, marshallado
  pra GUI thread via `Signal` Qt (`IrisApp.menu_radial_solicitado`) - mesmo
  padrão que `run.py`/`ui/qt_painel.py` já usam na GAIA, reimplementado aqui
  de forma independente (sem importar nada de lá).
- **`psutil`/`pywin32`** - app launcher (processos, atalhos do Menu
  Iniciar) e monitor de hardware (CPU/RAM); GPU via `nvidia-smi` (subprocess,
  sem dependência de pip extra).

## Distribuição

- Repo próprio no GitHub pessoal do usuário
  (`github.com/Gabrieljsa21/Project-IRIS`, privado) - não dentro do repo da
  GAIA, que outras pessoas não conseguem acessar.
- `plugins/iris_plugin_gaia/` é um pacote pip separado dentro do MESMO repo
  (monorepo) - decisão consciente: o plugin só faz sentido acompanhando o
  core (mesma versão de `ActionProvider`), e mora fisicamente perto do
  código que ele documenta o acoplamento com.

## Categoria "Anime Tracker" renomeada pra "Watchlist" (2026-08-30)

Pedido do usuário (mesmo dia dos ajustes no ERIS): "No iris,gaia e moirai,
renomeia Anime Tracker para Watchlist". Só existia UM lugar de verdade pra
mudar - `rotulo_categoria` do `AnimeTrackerProvider`
(`plugins/iris_plugin_moirai/iris_plugin_moirai/providers.py`), já que essa
é a única string vista pelo usuário (a GAIA não expõe "Anime Tracker" em
lugar nenhum da própria UI - o modal dela sempre se chamou "🎬 Assistente de
Animes"). `id` (`"moirai_anime_tracker"`) e o nome da classe continuam
iguais de propósito - só o TEXTO exibido mudou, nenhum identificador interno
precisou acompanhar.

**Migração do dado já salvo** (`iris/core/radial_menu.py::_carregar`,
`RENOMEACOES_ROTULO`) - o rótulo antigo vivia salvo em `favoritos`
(posição no círculo) e em `uso` (contagem acumulada de cliques); sem migrar
os 2, a fatia sumiria do popup em silêncio na próxima abertura (o rótulo
salvo não bateria mais com o `rotulo_categoria` renomeado do provider) e o
histórico de uso seria perdido. Aplicado automaticamente no próximo boot do
IRIS - as menções ao nome antigo no restante deste documento (seções
"Estado atual"/"Os 4 pontos de acoplamento extraídos" acima) descrevem o
histórico de como a extração aconteceu EM 2026-08-24, quando o nome ainda
era esse - não foram reescritas.

## Categoria "Projects" (2026-08-30)

Pedido do usuário, mesmo dia: "cria uma categoria Projects, com todos os
projetos q temos para abri-los facilmente" - categoria de USUÁRIO comum
(`iris/core/radial_menu.py::salvar_categoria`), não um `ActionProvider` novo
- abrir uma pasta no Explorer não precisa de nenhuma lógica de plugin
(HTTP/estado externo), é exatamente o mesmo mecanismo que qualquer pasta já
favoritada usa (`_lancar`, ícone "📁"/"📂" + nome cadastrado em `pastas`, ver
`iris/ui/menu_radial_qt.py`).

`garantir_categoria_projetos_padrao()` roda 1x no boot (`iris/main.py::
main`), semeando um atalho de pasta (`pastas`) + a categoria "Projects" +
a entrada nos `favoritos`, um item por projeto irmão do ecossistema (ARGUS/
ECHO/ERIS/HESTIA/IRIS/MOIRAI/PANDORA, mais "Project G.A.I.A" reaproveitando
a pasta que já existia cadastrada) - só cria a pasta que ainda não existe
com aquele nome, e só se o caminho realmente existir no disco (`os.path.
isdir`). Gated por uma flag persistida (`categoria_projetos_criada_v1`) -
diferente das migrações de formato em `_carregar` (que sempre corrigem
shape), isso é um SEED de conteúdo uma única vez: rodar de novo depois que o
usuário já editou/renomeou/apagou a categoria destruiria a edição dele.

## Categoria "Projects" v2: inicializador + ícone oficial, não a pasta (2026-09-01)

Usuário testou a v1 (categoria abrindo a PASTA de cada projeto, ícone "📁"
genérico) e corrigiu: "A categoria Projects era p armazenar o inicializador
de cada projeto, e deveria ter o ícone dele". `garantir_categoria_projetos_
padrao()` ganhou uma 2ª flag (`categoria_projetos_criada_v2`) - continua
rodando 1x, mas agora troca CADA item por um app manual
(`app_launcher.adicionar_app_manual`, mesmo mecanismo já usado pra apontar
um `.exe` à mão na tela de Configurações) apontando pro `.vbs` que sobe o
processo escondido via `pythonw` (o mesmo `iniciar_<projeto>_oculto.vbs`
que qualquer atalho de área de trabalho do ecossistema já usa), e ganha o
ícone oficial do projeto via `definir_icone_customizado_arquivo` (copia de
`E:\Downloads\Icones\<Nome>.png` pra `assets/icones_customizados/`, mesma
fonte usada pro ícone de bandeja do ERIS/LOKI).

**2 exceções continuam abrindo a PASTA** (sem "inicializador" possível):
- **IRIS** - a própria instância mostrando ESSE popup JÁ é o IRIS rodando;
  "lançar" de novo só bateria na trava de instância única (porta 8767) e não
  faria nada visível. Ganha o ícone oficial mesmo assim (útil abrir o
  código-fonte com a identidade visual certa).
- **PANDORA** - biblioteca Python pura (importada pelo ERIS), nunca teve
  processo/entrypoint próprio.

**GAIA vira launcher também** (não fazia parte do "reaproveita a pasta" da
v1 nem tinha `.vbs` catalogado antes) - usa `iniciar_galateia_oculto.vbs` +
ícone PRÓPRIO (`assistant/assets/app_theme.ico`, não vem de `E:\Downloads\
Icones` como os satélites - é o mesmo ícone que o Painel/bandeja da própria
GAIA já usa).

**Sem arte oficial ainda pra ECHO/PANDORA** (não existe arquivo em
`E:\Downloads\Icones` pra nenhum dos 2) - ficam com o emoji padrão até
existir; `icone=None` em `PROJETOS_PADRAO` marca esse caso, não trava nada.

**3 satélites ganharam launcher escondido NOVO nesta mesma mudança** (não
existia nenhum `.bat`/`.vbs` antes) - `iniciar_moirai_oculto.vbs`
(Project-MOIRAI), `iniciar_echo_oculto.vbs` (Project-ECHO),
`iniciar_hestia_oculto.vbs` (Project-HESTIA), mesmo template exato de
`iniciar_iris.bat`/`iniciar_iris_oculto.vbs`. **Diferente de GAIA/ERIS
(que já tinham), esses 3 ainda NÃO redirecionam stdout/stderr pra um
arquivo de log** - rodar escondido via `pythonw` neles hoje descarta
qualquer `print()`/traceback no vazio, mesmo problema que o ERIS teve antes
de ganhar `_RedirecionadorLog` (`eris/main.py`). Não corrigido aqui (fora do
escopo desta mudança - só criar o launcher) - registrado como pendência de
cada projeto (ver `TODO.md` deles).

As pastas que a v1 tinha criado pra ARGUS/ECHO/ERIS/HESTIA/MOIRAI (que
viraram launcher na v2) ficam ÓRFÃS de propósito, não removidas - continuam
existindo em `pastas`, aparecem em "📂 Pastas" se o usuário preferir abrir a
pasta em vez do launcher, só não fazem mais parte da categoria "Projects".

## 0.4.0 (2026-11-09): persistência segura, popup sem disco, atalho nativo, Projects automática

Esta seção vale sobre o que as seções anteriores dizem de `keyboard`,
`_PLUGINS_OPCIONAIS`, `garantir_categoria_projetos_padrao` e
`PROJETOS_PADRAO` (mantidas como histórico).

**Persistência (`iris/core/armazenamento.py`, `iris/core/caminhos.py`).**
Três regras: caminhos ancorados na raiz do repositório (`caminhos.py`);
gravação atômica (temporário +
`os.replace`), com `.bak` da versão anterior nos arquivos que o usuário
edita; e leitura que distingue arquivo AUSENTE de arquivo ILEGÍVEL. Só o
ausente gera o padrão em silêncio. O ilegível é renomeado pra
`.corrompido-<data>`, o `.bak` é restaurado e o usuário é avisado. Motivo: o
`except Exception: pass` antigo transformava um JSON truncado em "primeira
execução" e gravava o padrão por cima. `apps_escaneados.json` é a exceção
(reconstruível: ilegível vira vazio).

Desde a 0.7.0 o `armazenamento.py` é a cópia do componente `json-atomico` da
GAIA (`Project-GAIA/docs/COMPONENTES.md`) e não se edita aqui. O dado do
usuário usa `ler_json_estrito` (o IRIS decide e avisa), o escaneamento usa o
`ler_json` tolerante. Os caminhos saíram para `caminhos.py` para a cópia
ficar idêntica à fonte. O `iris/registro.py` também é cópia marcada
(componente `log`).

**Cache validado pelo disco (`radial_menu._carregar`).** A regra "sem cache"
de 2026-09-06 existia pra edição feita por fora não se perder. Ela continua
valendo, por outro meio: o dict fica em memória e cada chamada compara data
de modificação + tamanho do arquivo; mudou, relê. `leitura_em_lote` é o
atalho pra trechos só de leitura (uma repintura): confere o disco uma vez na
entrada. Não usar em volta de gravações. Medido no Windows: cada `os.stat`
custa cerca de 0,3 ms, por isso nem a versão "só stat" servia dentro do
`paintEvent`.

**Threads.** Trabalho em thread comum (métricas, checagem de plugins) volta
pro widget por `Signal`. O popup tem `WA_DeleteOnClose`; a thread que termina
depois do fechamento recebe `RuntimeError` no `emit` e ignora.

**Disponibilidade de plugins (`plugins/registry.py`).** `providers_
disponiveis()` checa em paralelo e alimenta um cache; `disponiveis_em_cache()`
não toca a rede. O popup abre com o cache e dispara a checagem em segundo
plano. A primeira checagem roda no boot.

**Atalho (`iris/core/atalho.py` + `iris/ui/atalho_global.py`).** Texto
interpretado por função pura (testável). Registro em dois modos: nativo
(`RegisterHotKey`, mensagem `WM_HOTKEY` capturada por
`QAbstractNativeEventFilter`) e compartilhado (gancho da `keyboard`), usado
só quando o Windows recusa a combinação por já pertencer a outro programa.
`RegisterHotKey` é exclusivo por combinação; o gancho não é. Por isso
`keyboard` continua como dependência.

**Plugins por entry points.** Grupo `iris.plugins`; cada entrada aponta pra
função `registrar` do pacote. `_PLUGINS_LEGADOS` em `main.py` cobre pacotes
instalados antes de declararem o entry point.

**Projects automática (`radial_menu.sincronizar_categoria_projetos`).**
Convenção: pasta `Project<separador><Nome>` dentro de `pasta_projetos`
(padrão: a pasta que contém o repositório do IRIS). Inicializador, nesta
ordem: `iniciar_*_oculto.vbs` na raiz ou 1 nível abaixo, `iniciar_*.bat`
(exceto `debug`), `<NOME>.bat`; sem nenhum, o item abre a pasta. O próprio
IRIS sempre abre a pasta. `projetos_conhecidos` guarda o que já foi oferecido
uma vez: só o que não está nessa lista entra na categoria, então remover um
item é definitivo. Config vinda da 0.3.0 (sem a lista) considera conhecidos
os itens que já estão na categoria. Ícone: `<Nome>.<ext>` em
`pasta_icones_projetos` (vazia por padrão), copiado pra
`assets/icones_customizados/`.

**Avisos (`iris/core/avisos.py`).** `avisar_usuario` registra em
o log (`%LOCALAPPDATA%\Ecossistema\IRIS\Logs\`) e mostra balão na bandeja. `print` não é mais usado.

## 0.5.0 (2026-11-13): canal de comandos e modo sem ícone

**Canal (`iris/core/canal.py`).** O `bind` na porta 8767 continua sendo a
trava de instância única, agora seguido de `listen`. Uma thread aceita uma
conexão por vez, lê uma linha e entrega o comando por `Signal` à thread do
Qt (`IrisApp.comando_recebido`). Texto puro, sem HTTP: o único cliente é a
GAIA na mesma máquina e o protocolo cabe numa linha. Só 127.0.0.1.

**Sem ícone (`IRIS_SEM_ICONE_BANDEJA=1`).** Quem liga o IRIS decide: a GAIA
marca a variável e controla o IRIS pela linha IRIS da janela da bandeja dela;
o `.vbs` do IRIS não marca e o ícone aparece. Sem ícone,
`QSystemTrayIcon.showMessage` não tem onde mostrar o balão, então os avisos
vão para a Caixa de Avisos da GAIA (0.6.0): `avisos.enviar_para_gaia` faz
`POST /iris/aviso` na ponte da porta 8766 numa thread à parte, e a GAIA
decide a entrega (categoria IRIS, toast por padrão). A regra do ecossistema é
que toda mensagem passe pela caixa; o cartão flutuante próprio (0.5.0) saiu.
Sem resposta da GAIA, o aviso fica só no log.

**Primeiro plano (`iris/ui/primeiro_plano.py`).** Pelo atalho, o Windows
deixa o IRIS tomar a frente (o Alt está pressionado). Por um comando do
canal, não: o `activateWindow` só piscava a barra de tarefas e o menu ficava
sem teclado, o que quebra Esc, busca e o fechamento ao perder o foco.
`AttachThreadInput` com a thread da janela da frente, `SetForegroundWindow`
e desligar a ligação logo depois resolve sem simular teclas.

## 0.7.0 (2026-12-07): busca global, desenho separado, contrato de plugins

**Busca global.** Antes, digitar só filtrava os anéis abertos: um app fora
dos favoritos e das categorias abertas não aparecia. Agora o anel central,
com busca, mostra os favoritos que batem e depois tudo o que o IRIS conhece
(apps fixos, escaneados e manuais, e pastas), com quem começa pelo texto na
frente (`geometria_radial.resultados_busca`, pura e testada). A lista de apps
é lida na primeira tecla, não na abertura, para o popup continuar abrindo sem
disco. O resultado fica no próprio anel central em vez de num anel novo:
clique, Enter, clique do meio e paginação já funcionavam ali.

**Desenho separado.** `menu_radial_qt.py` passava de 1.180 linhas.
A pintura (`_pintar`, `_desenhar_anel`, `_renderizar_brilho`,
`_resolver_item`, `_path_fatia`, `paintEvent`) e o que só ela usa (cores,
ícones fixos, cache de pixmaps) foram para `desenho_radial.py`, como mixin
`DesenhoRadial`: lê o estado do popup e não o altera, a não ser o cache do
brilho. `capacidade_nivel` e `categoria_favoritavel` moram lá porque o
desenho também as usa e o mixin não pode importar de `menu_radial_qt.py`.

**Testes com Qt.** `testes/testar_popup.py` cria o popup com
`QT_QPA_PLATFORM=offscreen` e exercita clique, clique do meio, Alt+arrastar,
setas, Enter, Esc, Backspace, busca global e a pintura
(`grab()`), com `_lancar` e `_executar_item` trocados por listas: nada abre.

**Componentes.** `iris/registro.py` virou a cópia marcada do componente
`log` e `iris/core/armazenamento.py` a do `json-atomico`; os caminhos saíram
para `iris/core/caminhos.py`. `ler_json_ou` deu lugar ao `ler_json` tolerante
do componente, que agora também guarda o arquivo estragado e tenta o `.bak`
no escaneamento; `ler_json` estrito virou `ler_json_estrito`.

**Atalho visível.** As Configurações mostram o modo do atalho (nativo ou
compartilhado), que antes só aparecia no log, por `modo_atalho()` passado
pelo `IrisApp`.

## 0.8.1 (2026-12-08): nível dos avisos e log v2

**Nível dos avisos.** `avisar_usuario` aceita `nivel` (padrão WARNING), que
vale só para o log. Notícia que não é problema ("Novo(s) em Projects",
"Nenhum favorito ativo") passa `logging.INFO`; antes todo aviso caía em
WARNING e enchia o filtro de ERROR e WARNING do log sem haver erro.

**Log v2.** `iris/registro.py` acompanha o componente `log` v2: linha de
`print` ou stderr com marca de erro sobe para WARNING ou ERROR em vez de
ficar em INFO.

**Teste de prazo.** `testar_disponibilidade_respeita_o_prazo` dava ao
provider rápido o mesmo prazo de 0,1 s do lento e falhava com a máquina
carregada. O rápido ganhou prazo folgado; o teste segue provando que o lento
é largado, porque termina antes da espera dele.

## 0.10.1 (2026-12-26): tudo cabe na largura

`testes/testar_largura.py` abre as Configurações no pior caso (listas cheias,
nomes e caminhos compridos, com e sem plugin) e passa por todas as abas na menor
largura que a janela aceita. Aba nova entra sozinha. O que é corte quem diz é
`testes/largura_qt.py`, cópia do componente `largura-qt`. Texto que vem de fora e
pode não ter espaços (caminho) usa `RotuloElidido`, do `iris/ui/kit_qt.py`.

O menu radial desenha o próprio texto com `QPainter`, que o componente não enxerga:
`desenho_radial.encurtar` limita o nome a duas linhas dentro da fatia, e
`_mostrar_nome_inteiro` abre o balão com o nome completo na fatia em destaque.

## Segurança (0.10.2)

`app_launcher` abre alvo só com `os.startfile` ou lista de argumentos, nunca com `shell=True`. Plugin continua sendo código Python com acesso total ao PC: instalar um plugin é confiar em quem o escreveu.
