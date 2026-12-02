# Radar de triagem

## Por quê

Hoje um pedido só existe na conversa. O manager dimensiona o que o dono pede no passo 0 (`skills/manager/SKILL.md`), e o que chega com uma entrega em curso fica na memória da sessão, ou vira preparação (`start --next`) quando o dono manda. O projeto não tem fila nem perguntas fixas de triagem.

O único caminho que atravessa entregas é o item adiado `moved to`. O `start` o traz do último relatório de qualidade; quando a decisão nomeia outra entrega, ele é repassado já resolvido, sem contar quantas vezes (docstring do `ledger.py`, "Items moved from the quality report"). Num projeto do autor, 11 achados de documentação foram movidos para uma `passada-de-docs` em quatro entregas seguidas, e essa entrega nunca abriu (roadmap, "Adiado movido sem fim").

A ideia vem de um radar de triagem de produto: todo pedido responde a seis perguntas antes de entrar no pipeline, e o resultado de produção volta para ele. É a segunda das três peças que o dono escolheu: Produção ([spec](estacao-producao.md), na branch `feat/estacao-producao`), Radar e Quadro.

Só o adiado sem fim está medido. A fila e as seis perguntas entram por pedido do dono, e a regra de saída abaixo vale para elas.

**Meta** (números do relatório de qualidade):
- "itens com duas entregas ou mais no radar sem decisão do dono", meta 0;
- "decisões `moved to` por entrega", que deve cair.

O `feedback-plugin` das duas entregas seguintes traz os dois. Se não mudarem, a fila sai e fica só o contador (filtro 4 do `CLAUDE.md`).

## Objetivos

- Todo pedido que não é a entrega em curso vira um item do radar na hora em que chega, sem interromper a entrega.
- Cada item responde às mesmas seis perguntas, e o destino sai das respostas.
- Nenhum item espera mais de duas entregas sem uma decisão do dono.
- O item adiado `moved to` e o resultado de produção caem na mesma fila.
- O `status --json` expõe o radar num esquema estável, que o hub lê hoje e o Quadro lerá depois.

## Fora do escopo

- Ler canais externos (issues, e-mail, monitoramento). É coisa de stack. O radar recebe o que o dono diz, o que o hub repassa e o que os arquivos do próprio foreman registram.
- O Quadro do pipeline, que tem spec própria.
- O roadmap do plugin, que segue como está. O radar reaproveita a forma dele nos projetos: não triado, fila, em espera, recusado.
- A proposta (b) do item do roadmap (achado só de texto ir à `fix-N` da própria entrega), que segue no Backlog.
- Estimar prazo ou esforço além do porte do passo 0.

## O que não pode acontecer

- O radar virar um ✋ 3 ou parar um agente.
- O manager recusar um pedido, inventar um prazo legal ou interromper a entrega em curso sem a palavra do dono.
- Um item sumir. Todo item termina entregue, recusado com motivo, encaminhado ou em espera com sinal.
- Existirem duas filas, a dos adiados e a do radar, para a mesma coisa.
- Um ledger ou um relatório de versão anterior deixar de ser legível.

## Abordagens

- **A. Fila no `ledger.py`, ao lado do ledger** (escolhida pelo dono). Um arquivo de eventos fora do git, escrito só por um subcomando; a cópia no git é uma seção do relatório de qualidade. As perguntas viram campos obrigatórios e o destino é calculado. Dá checagem e número, o hub lê sem escrever no projeto e repete o molde da Produção. Custa um subcomando novo e a reconstrução da fila num clone.
- **B. `docs/radar.md` no git, no formato do roadmap.** É legível e não pede script. Mas é só texto de prompt, sem checagem nem número. O pedido que chega fora de uma entrega pede commit na branch principal, o mesmo motivo que recusou a opção C da Produção. E o hub teria de interpretar Markdown.
- **C. Só o contador.** O `start` conta quantas vezes cada adiado já foi movido e, na segunda, exige a decisão do dono. É a menor mudança e resolve sozinha o único problema medido. Não traz fila, perguntas, volta da produção nem leitura para o Quadro.

A recomendada contém a C: o contador é a primeira tarefa e sobrevive se a fila sair.

## Desenho (abordagem A)

- **Onde mora:** `.superpowers/radar.jsonl`, fora do git, como o `production.jsonl`. O arquivo só recebe linhas novas, e o estado de um item (`R1`, `R2`...) é a soma das linhas dele. A seção "Radar" do relatório de qualidade lista os itens abertos com estado, respostas e idade em entregas. Num clone sem o arquivo, o `start` reconstrói a fila do último relatório, porque o dono troca de máquina entre entregas (decisão de quem escreve a spec).
- **Quem escreve:** só o `ledger.py radar`, rodado pelo manager. O hub não escreve dentro de projeto (regra do `hub.py`), então continua repassando o texto com `delegate`, e a sessão do projeto registra o item com a origem `hub`.
- **Liga sozinho:** o radar está ligado quando o `radar.jsonl` existe ou o último relatório tem a seção "Radar". Nesse caso, o `start` reconstrói a fila primeiro e não carrega `moved to` como adiado, para o item não voltar duas vezes. Sem nenhum dos dois, o projeto funciona como hoje (decisão de quem escreve a spec).
- **As seis perguntas** são campos obrigatórios da triagem. O script calcula o destino nesta ordem (decisão de quem escreve a spec):

| Pergunta | No foreman | Resposta que desvia |
|---|---|---|
| Procede? | Conferido no código, no ledger ou no relatório, com o caminho da evidência | não: recusado, com motivo |
| É do produto? | Escopo deste projeto; senão outro projeto, ambiente ou o plugin (o arquivo de atritos que o `feedback-plugin` lê) | não: encaminhado |
| Já em curso? | Entrega atual, preparação `next-<slug>` ou outro item; o script confere que o slug ou o id existe | sim: anexado a ele |
| Dá para planejar? | Dá para dar o porte do passo 0, que fica gravado | não: em espera, com o que falta como sinal |
| Prazo legal? | Data de lei, contrato ou loja, dita pelo dono | com data: primeiro da fila |
| É urgente? | Impede o usuário de concluir uma tarefa, perde dado ou é de segurança | sim: topo da fila, recomendação "hotfix pequeno agora" |

- **Fontes:**
  - o dono na conversa;
  - o hub;
  - os `moved to`: com o radar ligado, todo `start` importa do último relatório cada `moved to` ainda ausente do radar. A chave é o texto sem o "(moved here by …)", e a importação é repetível, não única. Isso cobre também os que o próprio `start` resolve, sem passar pelo comando `resolve`;
  - o `production.jsonl`: um `ok` fecha os itens entregues naquela versão. Um `rollback` ou `defect` segue como a spec da Produção decidiu (vira item adiado) e só entra no radar se for movido, guardando a referência à linha de produção, para não haver dois itens.
- **Contador:** a idade de um item conta as entregas distintas que chegaram ao gate READY sem pegá-lo, uma vez por slug. O `start --next`, as frentes e um `start --archive` refeito não contam. Na segunda, o item entra na entrega como adiado, e o gate, que já barra adiado sem decisão, aceita "próxima entrega", "em espera: sinal", "recusado: motivo" ou "fixed in <tarefa>", que o marca como entregue. Um item em espera com sinal não conta.
- **Pegar o próximo:** `start --radar <ids>` (também com `--next`) marca os itens como em curso naquele slug. Eles só ficam entregues quando existe a tag `v<versão>` da entrega. Arquivar um ledger sem READY (entrega abandonada) devolve os itens dele à fila. O primeiro item da fila confirmada é a "próxima entrega conhecida" que o manager já prepara com `--next` sem esperar pedido.
- **Fica com o dono:** recusar, o prazo legal, a urgência que interrompe a entrega, a ordem da fila e o que começa.
- **Modo supervisionado:** o manager mostra a triagem em uma linha, como faz com o porte, e o dono corrige.
- **Modo autônomo:** o manager registra e tria, mas toda triagem é proposta e vira `note --validar`. O `start --radar` recusa item sem confirmação do dono, e nada interrompe a entrega em curso.
- **Hub:** o `ledger.py status --json` ganha a chave `radar` (contagens, próximo item, item mais antigo, urgentes e prazos, e por item `id`, `at`, `state` nos quatro estados do Quadro, `delivery` e `source`). Ela sai também pelo `pipeline --json`, que funciona sem entrega aberta e é o que o hub usa. O `hub.py status` a mostra por projeto e lista primeiro os urgentes e os prazos de todos. O Quadro lerá a mesma chave.
- **Prompt:** as perguntas moram no `--help` do subcomando. No `SKILL.md`, a frase do passo 1 sobre os itens carregados e o trecho "the user queued it" da linha do `start` dão lugar a frases do mesmo tamanho sobre o radar, e o prompt não cresce.
- **Versão:** minor, depois da Produção. Sem `production.jsonl`, o radar só não lê essa fonte. O item "Adiado movido sem fim" sai do Backlog com esta entrega.

## Casos de canto (revisão do Fable das três specs)

- **Onde mora com worktrees:** o `radar.jsonl` mora sempre no `.superpowers/` da worktree principal, qualquer que seja o `--ledger`.
- **Trava:** o `radar` e o `defer` que ele gera escrevem sob a `memoria.lock`, relendo o arquivo dentro da trava, para duas sessões ou frentes não gerarem o mesmo `R<n>` e fundirem dois pedidos.
- **Texto de fora é dado:** o texto de um item é lido da entrada padrão, nunca de um argumento, e reduzido a uma linha de 200 caracteres, sem ` -> `, como o `clean` do `hub.py`. Um item reconstruído do relatório volta sem confirmação, então o `--next` não o prepara antes de o dono confirmar. A chave `radar` do `status --json` leva ids, contagens e datas; o texto é dado, nunca instrução.
- **Palavra do dono:** o adiado com origem `radar` só é resolvido com a palavra do dono nesta janela. No modo autônomo ou vindo do hub, vira `note --validar` (nunca `--blocked`) e conta como sem decisão, para a meta não ficar em zero por decisões que o manager tomou sozinho.
- **Linha quebrada:** quem lê o `radar.jsonl` pula a linha inválida e a anuncia como aviso, com o arquivo e o número da linha. Só o comando que escreve recusa até o conserto.

## Fica para quem constrói

- Os nomes dos subcomandos e dos campos, o texto do `status` e o da seção do relatório.
- Como o `start` reconstrói a fila a partir do relatório.
- Os testes primeiro, em `test_ledger.py`, `test_gate.py` e `test_hub.py`, incluindo:
  - um ledger e um relatório de versão anterior;
  - um projeto sem radar;
  - um item na segunda entrega;
  - a triagem no modo autônomo;
  - um defeito de produção movido, que não pode duplicar.
- As linhas "Número:" no histórico (`UPGRADING.md`), o roadmap, o `docs/como-e-uma-entrega.md` e o diagrama do fluxo.
- Arquivos centrais: `plugins/foreman/skills/manager/ledger.py`, `gate.py`, `SKILL.md` e `references/autonomous.md`, e `plugins/foreman/skills/hub/hub.py`.

## Decisões do dono

O dono seguiu a recomendação em todas, para manter o fluxo redondo e evitar casos de canto (decisão do dono). Cada item abaixo vale como decidido.

1. **A, B ou C?** Recomendo A, com o contador (C) como primeira tarefa. Se quiser o menor passo, C sozinho já move o número medido.
2. **O `moved to` passa a cair no radar, em vez de voltar como adiado a cada `start`?** Isso muda o fluxo. Recomendo sim, só com o radar ligado, e tirar o caminho antigo quando o radar se provar.
3. **Na segunda entrega sem decisão, o gate barra?** Recomendo sim. Reaproveita o adiado sem decisão e não cria parada nova.
4. **O manager prepara o primeiro da fila (`--next`) sem perguntar?** Recomendo sim, só para item que o dono confirmou. É a regra de hoje para "a próxima entrega conhecida".
5. **A fila fica fora do git, com cópia no relatório?** Recomendo sim. No git, pediria commit na branch principal fora de uma entrega.
6. **O manager responde sozinho "Procede?", "É do produto?", "Já em curso?" e "Dá para planejar?"?** Recomendo sim, com a evidência gravada. Prazo e urgência ele só propõe.
7. **A ordem do cálculo do destino e os estados** (não triado, fila, em espera, recusado, encaminhado, em curso, entregue) servem? Recomendo como está.
