# Documentação do projeto

Esta pasta é a documentação viva do código: registra **o que existe e por quê**, para não depender de comentário em classe/função. Regra completa em [`CLAUDE.md`](../CLAUDE.md).

## Índice por módulo

| Doc | Módulo |
|---|---|
| _(criado pelo agente `dev` na primeira tarefa do módulo)_ | — |

## Outras pastas

Só estas, e a pasta própria do projeto que este índice nomear aqui: o `gate.py` recusa o resto de `docs/`.

- `modulos/` — um documento por módulo (`NN-nome.md`), listado no índice acima.
- [`arquitetura.md`](arquitetura.md) — os padrões que todo código segue e o mapa dos módulos; o `dev` lê antes de cada tarefa.
- [`operacao.md`](operacao.md) — publicar, backup e restauração, reverter e onde ler os logs.
- [`novidades.md`](novidades.md) — o que mudou em cada versão, uma linha por mudança visível a quem usa; o `manager` escreve no commit da versão, e o `gate.py` cobra a entrada de cada minor ou major.
- [`discovery/`](discovery/) — achados estruturados das fontes brutas (gerados pelo agente `discovery`).
- `specs/` — uma spec por entrega grande (`<slug>.md`), decidida antes de codar.
- `plans/` — o plano da entrega em curso e os das próximas (`<slug>.md`), o que o `manager` executa e o `gate.py` rastreia (e recusa em outro lugar); o de uma entrega publicada sai no começo da seguinte.
- `mockups/` — um mockup por entrega com tela (`<slug>.html`), feito na rodada de design.

Os três usam o **mesmo slug da entrega**, e cada pasta aparece na primeira entrega que a tem.
- [`quality-reports/`](quality-reports/) — o relatório da última entrega aprovada (gerado pelo `gate.py`, que tira os anteriores).
- [`lessons.md`](lessons.md) — regras curtas aprendidas com erros das entregas, só as que não viraram checagem automática; o `dev` e o `reviewer` leem antes de cada tarefa.

## Diferença em relação à especificação

- Arquivos de especificação (decididos antes de codar) não mudam a cada PR, só quando uma decisão muda.
- `docs/modulos/` documenta o **código real**, atualizado a cada rodada que toca aquele módulo. Se spec e código divergirem, o código manda e o doc do módulo reflete isso (com uma nota se a divergência for intencional).

## Template de cada arquivo de módulo

```markdown
# Módulo N — Nome

**Status**: 📋 planejado | 🚧 em desenvolvimento | ✅ implementado — uma frase do que existe hoje, sem tarefa nem data; o histórico fica no git

**Spec de origem**: <arquivo e seção em `docs/specs/`; nunca o plano, que sai>

## Propósito
## Decisões de design
```

Só o que o código não mostra: o porquê de cada decisão, as restrições e o que foi descartado. Lista de arquivos, fluxo de dados e dependências o código já dá, e uma cópia deles envelhece.
