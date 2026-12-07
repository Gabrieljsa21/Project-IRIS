# TODO - Project IRIS

## Pendências do core (podem ser resolvidas só neste repo)

- Alt+arrastar fica bloqueado enquanto houver item contextual de plugin no
  anel central (a conta de "todos os favoritos visíveis" inclui o item
  temporário). Dá para descontar os contextuais na checagem e no salvamento
  (`mousePressEvent` e `mouseReleaseEvent` de `iris/ui/menu_radial_qt.py`).

## Pendências que dependem de outro projeto

- O MOIRAI pode usar `itens_contextuais()` (`iris/plugins/base.py`) para
  mostrar downloads em andamento no anel central, como fazia o Menu Radial
  antigo. Falta uma rota no MOIRAI que diga quantos downloads estão ativos.

## Sem pendência (decisões já resolvidas na extração)

- Config split (core vs. plugin) - ver `ARQUITETURA.md`, seção "Config
  split".
- Automação de apps (kill-switch) - removida por completo (2026-08-15, ver
  `ARQUITETURA.md`, ponto #4) - era o kill-switch de ação autônoma da IA da
  GAIA, sem utilidade real pro clique manual do launcher.
