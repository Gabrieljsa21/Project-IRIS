<p align="center">
  <img src="assets/logo_iris.png" alt="Iris" width="180">
</p>

# Project IRIS

Menu radial para Windows que abre programas, pastas, sites, atalhos e jogos da Steam com uma tecla global.

## Recursos principais

- menu circular aberto por `Ctrl+Alt+Espaço` (atalho configurável);
- favoritos e categorias editáveis;
- busca por digitação, sem depender de acento, e navegação por setas e Enter;
- suporte a várias páginas e níveis;
- ícone na bandeja;
- sistema de plugins opcionais.

## Origem do nome

IRIS vem de Íris (Ἶρις), deusa grega do arco-íris e mensageira dos deuses. Na mitologia, ela transporta mensagens entre diferentes lugares e entidades. O arco-íris representa seu caminho e funciona como uma ponte entre o céu e a terra.

Essa origem combina com o projeto como meio de navegação e acesso: **Íris → mensageira e ponte → interface → acesso a diferentes funções**. O nome também se liga à íris do olho. Seu formato radial lembra a organização do menu, com o usuário no centro e diferentes caminhos ao redor.

### Identidade visual

A logo mostra Íris como uma figura feminina alada. O espectro de cores faz parte das próprias asas, que formam quase um círculo e lembram caminhos se abrindo em várias direções.

É a logo mais colorida do conjunto, o que facilita seu reconhecimento em tamanho pequeno. A composição transforma arco-íris, movimento e asas em uma ponte visual entre o usuário e os sistemas.

## Requisitos

- Windows;
- Python 3.11 ou mais recente.

## Instalação e uso

```powershell
uv venv
uv pip install -e .
python -m iris.main
```

Na primeira execução, o IRIS cria `data/menu_radial_config.json`. Use o ícone da bandeja para abrir as configurações. `iniciar_iris_oculto.vbs` inicia o menu sem terminal visível. Avisos aparecem em balão da bandeja e ficam no log.

Ligado pela GAIA, o IRIS roda sem ícone próprio na bandeja: o controle fica em Sentinelas → IRIS, no menu da bandeja da GAIA, e os avisos aparecem num cartão perto do relógio.

Para rodar os testes:

```powershell
uv pip install -e ".[dev]"
python -m pytest
```

## Integrações com outros projetos

- **GAIA:** o plugin `iris_plugin_gaia` adiciona atalhos para o avatar, funções da assistente e ações do VTube Studio.
- **MOIRAI:** o plugin `iris_plugin_moirai` adiciona a categoria Watchlist e acesso rápido aos animes acompanhados.
- **Projetos do ecossistema:** a categoria Projects reúne as pastas `Project-*` vizinhas, encontradas sozinhas a cada início, e abre o inicializador de cada uma.

Todas as integrações são opcionais. O menu principal funciona sozinho. Um plugin se registra pelo grupo de entry points `iris.plugins` no próprio `pyproject.toml`.

## Logs

O IRIS grava em `data/iris.log` na raiz do repositório (fora do git), com rotação de 512 KB e dois arquivos de reserva. A pasta ainda não segue `%LOCALAPPDATA%\Ecossistema\IRIS\Logs\`, destino previsto pelo padrão do ecossistema.

## Documentação

- [Funcionalidades](docs/FUNCIONALIDADES.md)
- [Arquitetura](docs/ARQUITETURA.md)
- [Pendências](docs/TODO.md)
- [Histórico de versões](CHANGELOG.md)
- [Instruções para o Claude](CLAUDE.md)
- [Plugin da GAIA](plugins/iris_plugin_gaia/README.md)
- [Plugin do MOIRAI](plugins/iris_plugin_moirai/README.md)
- [Padrão dos projetos do ecossistema](../Project-GAIA/docs/PADRAO_PROJETOS.md)

## Situação atual

O menu, as configurações, o início sem terminal e os plugins opcionais estão em uso.
