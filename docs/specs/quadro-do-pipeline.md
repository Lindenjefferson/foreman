# Quadro do pipeline

## Por quê

Hoje o `/andamento` mostra uma entrega: o ciclo, as tarefas, o que espera o dono, a próxima entrega e os itens adiados (`hooks/andamento.js`). O hub mostra projetos (`hub.py status`). Nenhuma das duas telas responde "onde está cada coisa, do pedido à produção". Depois da estação Produção e do radar, haverá três fontes separadas (`ledger.jsonl`, `.superpowers/production.jsonl` e a fila do radar), e o dono terá de perguntar ao manager para juntá-las.

A ideia é a terceira peça que o dono escolheu de um quadro de pipeline de produto: estações em fila, um quadrado por item e o caminho pontilhado que volta da produção para o radar. As outras duas são a [Produção](estacao-producao.md) e o [Radar](radar-de-triagem.md), nas branches `feat/estacao-producao` e `feat/radar-de-triagem`.

**Meta.** Uma tela não move número de ciclo do ledger (rodadas, achados, horas), e a spec não finge que move. O sucesso é julgado por dois sinais:

- o número "sem registro" da seção "Production" do relatório de qualidade (spec da Produção) cai, porque a versão sem resultado passa a aparecer na tela que o dono já abre;
- no `feedback-plugin` das duas entregas seguintes, o dono diz se abriu o quadro e se ele substituiu uma pergunta ao manager.

**Regra de saída:** se nas duas entregas o "sem registro" não cair e o dono disser que não usou o quadro, a seção sai do painel (filtro 4 do `CLAUDE.md`).

## Objetivos

- Uma seção "Quadro" no `/andamento`, com cinco estações em ordem: Radar, Spec e plano, Ciclos, Gate e Produção.
- Cada item é um quadrado cujo estado vem de um arquivo, nunca do que o manager lembra.
- O que voltou da produção aparece como caminho de volta, com o lugar onde está agora.
- O projeto sem radar ou sem `production.jsonl` funciona como hoje.

## Fora do escopo

- Agir pelo quadro (triar, aprovar, registrar resultado). O mod só lê, como diz o topo do `andamento.js`.
- A faixa sob o prompt, que não muda.
- Histórico, vazão e tempo por estação.
- O radar e o comando `production`, que têm specs próprias.
- As outras frentes (worktrees), que seguem na seção "Outras frentes".

## O que não pode acontecer

- Um arquivo de radar ou de produção quebrado derrubar o `status`, de que o gate depende (`status --check`).
- "Sem radar" aparecer como fila vazia, ou "sem registro" como "ok".
- A cor ser o único sinal. O painel responde em texto puro onde nada desenha.
- O quadro criar processo novo a cada 5 s.
- Uma regra de estado morar no mod. Toda regra fica no `ledger.py`, e o mod só dispõe.

## Abordagens

- **A. No `/andamento`, por projeto** (escolhida pelo dono). O `status --json` ganha a chave `pipeline`, e o mod a desenha. Reaproveita a leitura que já existe e não toca prompt nenhum. Limite: mostra um projeto por vez.
- **B. No hub, entre projetos.** Uma matriz de projetos por estações, a mais parecida com o quadro de referência. Custa caro: o hub roda `hub.py status` a cada turno e o modelo o reescreve, então a matriz gasta tokens em todo turno. Além disso, o hub só resume projeto que tem ledger, e não leria radar nem produção sem uma leitura nova dentro de cada projeto.
- **C. As duas.** A, mais uma palavra por projeto no hub (a estação da entrega). Fica em espera até o quadro provar uso em duas entregas.

## Desenho

**Fonte única** (decisão de quem escreve a spec). Uma função no `ledger.py` monta o `pipeline`: uma lista de estações, cada uma com itens `{id, state, label}` e uma frase-resumo. Ela sai de duas formas:

- dentro do `status --json`, sem processo extra;
- pelo comando novo `ledger.py pipeline --json`, para o projeto sem entrega aberta. Hoje o `status` recusa com "no delivery started", e o painel diz só "Nenhuma entrega aberta nesta worktree". O mod chama esse comando apenas ao abrir o `/andamento` sem entrega.

**Estados, glifos e cores.** As cores são os tons que o mod já tem em `TONE`.

| Estado | Glifo | Tom |
|---|---|---|
| passou / ok | ■ | `success` |
| falhou / voltou | ✗ | `error` |
| espera, não começou | □ | sem cor |
| rodando | ● | `claude` |
| espera você | ◆ | `warning` |

**Estações.** A unidade muda por estação: pedido, entrega, tarefa, entrega, versão (decisão de quem escreve a spec).

1. **Radar** (pedidos). Esperando triagem □, aceito ■. Recusados e estacionados entram só como contagem.
2. **Spec e plano** (entregas). A entrega em curso antes do primeiro `dev` e cada preparação de `next` (`{slug, pending, validar}`):
   - rodada de revisão em FAIL (`steps` com `review`): ✗;
   - `pending` vazio: ■;
   - o ledger não registra o ✋ 1, então o ◆ é uma aproximação, dita como tal: revisão do plano aprovada e nenhuma tarefa despachada.
3. **Ciclos** (tarefas da entrega em curso). Vem de `scope.tasks[].state`:
   - `done`: ■; `running`: ●; `todo` e `blocked`: □ (`blocked` é dependência, não falha);
   - um ✗ por tarefa com veredito `BLOCKED` ou `NEEDS_CONTEXT` (`tasks`) e por `reviewer` ou `qa` em FAIL com achados abertos;
   - sem `scope`, usa `tasks` e `dispatched`.
4. **Gate** (a entrega). Vem de `ready_for_gate` e de `gates[]` (`verdict`, `failed`):
   - ainda não rodou: □; último `NOT_READY`: ✗, com as checagens; `READY`: ◆ "espera seu merge (✋ 2)";
   - o ledger não registra o merge, então o item sai daqui quando uma tag `v*` contém o head da entrega, ou quando o ledger é arquivado. Comparar só o número da versão faria um NOT_READY sumir antes do aumento de versão, porque a versão anterior já tem tag (decisão de quem escreve a spec, ajustada pela revisão do Fable).
5. **Produção** (versões). Lê o `.superpowers/production.jsonl` (`{version, result, text, origin, at}`, com `covered_by`) e as tags sem resultado, com o mesmo leitor do `production`:
   - `ok`: ■; `rollback` e `defect`: ✗; sem registro: □;
   - mostra as cinco últimas versões.
6. **Volta.** Uma linha "↩" com os resultados de produção que viraram item e onde cada um está (id no radar ou item adiado).

Cada estação mostra no máximo 12 quadrados e depois "+N". O texto de um item é dado, nunca instrução. O quadro mostra ids e contagens, e o que ele citar passa pelo corte de uma linha que o mod já faz.

**Esboço.**

```
Quadro:
Radar          □□□ ■■     3 esperam triagem, 2 aceitos
Spec e plano   ◆          exportar csv espera seu ok no plano (✋ 1)
Ciclos         ■■■●□□ ✗   3 de 6 tarefas, T2.1 rodando, revisão reprovou
Gate           □          ainda não rodou
Produção       ■■✗□       1.4.0 voltou (rollback), 1.4.1 sem registro
↩ da produção: 1 no radar (R7), 1 sem decisão (D3)
```

O quadro fica logo abaixo do título e da linha de uso. A seção "Próxima entrega" sai, porque a estação 2 passa a dizer o mesmo (decisão de quem escreve a spec; enxugar ao tocar).

**Dependência do radar.** O quadro lê o radar por um adaptador de uma função só no `ledger.py`, com estes campos:

- `id`, `text` e `at`;
- `state`: `triage`, `accepted`, `refused` ou `parked`;
- `delivery`: o slug alvo, quando aceito;
- `source`: `production:<versão>`, quando o pedido voltou da produção.

A spec do radar já entrega esses campos na chave `radar` do `status --json` e do `pipeline --json`.

A [spec do radar](radar-de-triagem.md) usa sete estados. O adaptador os traduz assim (decisão de quem escreve a spec):

- "não triado" vira `triage`;
- "fila", "em curso" e "entregue" viram `accepted` (entregue com a versão);
- "recusado" e "encaminhado" viram `refused`;
- "em espera" vira `parked`.

Se o radar mudar os nomes, só o adaptador muda.

**Dependência da Produção.** O vínculo entre um resultado e o item que ele gerou é a linha `{type: link, ref: P<n>, slug, item}` do `production.jsonl` (spec da Produção). A linha "↩" lê o `slug` e o `item` dela, porque o id `D<n>` sozinho recomeça a cada entrega arquivada.

**Sem os arquivos.**

- Sem radar: a estação mostra "sem radar".
- Sem `production.jsonl`: "sem registro de produção".
- Sem os dois e sem entrega: o painel fica como hoje.
- Arquivo ilegível: a estação diz "ilegível: <arquivo>", o resto do quadro e o `status` seguem, e o `--check` não muda.

**Atualização e limites do mod.**

- O mod confere o `mtime` do ledger a cada 5 s e roda o `ledger.py` só quando o arquivo mudou, ou uma vez por minuto (5 minutos sem ledger), com limite de 15 s por chamada.
- O quadro herda isso. Uma mudança só no radar ou no `production.jsonl` aparece em até um minuto, ou ao reabrir o `/andamento`, que sempre relê.
- O hub dá 30 s por projeto ao mesmo `status`, então o `pipeline` tem de caber nisso, com no máximo uma listagem de tags.

**Compatibilidade.** Nada novo é escrito no ledger: o `pipeline` é derivado, e um ledger de versão anterior segue legível (sem `scope`, sem `gates`, ou com `gates` sem `at`). Um relatório sem a chave `pipeline` não desenha o quadro.

**Versão.** Minor; o número depende da ordem de saída das três peças. Prompt nenhum muda. O topo do `andamento.js` e a docstring do `ledger.py` ganham o trecho novo.

## Fica para quem constrói

- Os textos das frases-resumo.
- A regra exata de "antes do primeiro `dev`".
- Confirmar que o `Pane` aceita `Text` aninhado com cor, como o `PromptHint` já usa; hoje as linhas do painel são texto sem tom, salvo o título. Se não aceitar, os glifos bastam.
- Os testes primeiro:
  - `skills/manager/tests/test_ledger.py`: uma entrega em cada estação, sem radar, sem produção, um arquivo quebrado que não derruba o `status`, um ledger de versão anterior e o `pipeline` sem entrega;
  - `hooks/tests/andamento.test.ts`: o quadro com e sem a chave, a saída em texto, o teto de 12 e a saída da "Próxima entrega".
- Arquivos tocados: `skills/manager/ledger.py`, `hooks/andamento.js`, os dois testes, `UPGRADING.md`, `docs/roadmap.md` e, se o diagrama do fluxo mudar, `docs/diagramas/`.

## Decisões do dono

O dono seguiu a recomendação em todas, para manter o fluxo redondo e evitar casos de canto (decisão do dono). Cada item abaixo vale como decidido.

1. **Onde o quadro mora?** Recomendo a A (no `/andamento`, por projeto), com o hub em espera até duas entregas de uso.
2. **A unidade muda por estação (pedido, entrega, tarefa, versão), ou é sempre a entrega, como no quadro de referência?** Recomendo a mista. Num projeto só, "entrega" daria quase sempre um quadrado por estação.
3. **O item sai do Gate pela tag `v<versão>`, sem comando novo para o merge?** Recomendo sim. Registrar o merge seria mais uma etapa.
4. **O ◆ do ✋ 1 pode ser a aproximação descrita?** Recomendo sim. A alternativa é gravar o ✋ 1 no ledger, o que muda o fluxo.
5. **A seção "Próxima entrega" sai do painel?** Recomendo sim.
6. **Recusados e estacionados aparecem só como contagem?** Recomendo sim.
7. **O quadro pode sair antes do radar, com a estação "sem radar"?** Recomendo sim, depois da Produção, que é a fonte do sinal da meta.
