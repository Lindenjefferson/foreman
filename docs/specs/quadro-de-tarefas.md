# Quadro de tarefas do projeto

Não confundir com o "Quadro do pipeline" do roadmap, que é uma seção do `/andamento`. Aqui o quadro é o da ferramenta do projeto (Jira, Linear, GitHub Projects ou outra com conector MCP).

## Por quê

O dono acompanha os projetos num quadro, e hoje alguém precisa criar e mover os cards à mão. O foreman já sabe o que foi planejado, o que está em andamento, o que ficou para depois e o que foi entregue. Ele passa a espelhar isso no quadro.

**Número (meta de sucesso), lido do ledger pelo `history`:**
- nenhum card atrasado quando a entrega seguinte começa, com o conector no ar;
- nenhuma pergunta sobre o quadro depois da primeira resposta;
- nenhum minuto de entrega parado por causa do quadro.

## Metas, não metas, anti-metas

- **Meta.** O quadro mostra o andamento de cada entrega sem trabalho manual, em qualquer ferramenta com conector.
- **Não meta.**
  - Aprovar, priorizar ou pedir trabalho pelo quadro: as aprovações continuam na janela do projeto.
  - Criar espaço, quadro, coluna ou versão.
  - Carga em lote de um projeto antigo, que continua fora do plugin.
- **Anti-metas.**
  - Segurar uma entrega ou o gate por causa do quadro.
  - Código, token ou nome de fornecedor dentro do plugin.
  - Encher o quadro de cards duplicados ou que fecham no mesmo dia.
  - Desfazer o que o dono mexeu à mão.

## Abordagens

- **A, escolhida pelo dono.** O ledger calcula o que o quadro deveria mostrar, compara com o que já foi sincronizado e lista a diferença como aviso. Um agente em segundo plano executa pelo conector. Sobrevive a uma compactação e a um conector fora do ar, sem lista de pendências à parte.
- **B.** Só instrução de prompt no `manager`. Menor, mas se perde numa compactação e ninguém confere. Recusada.
- **C.** Script com a API REST de cada ferramenta. Mais leve por chamada, mas exige token e código por fornecedor, contra a independência de stack. Recusada.

## Desenho

### A configuração

Seção nova "Quadro de tarefas" no `CLAUDE.md` do projeto, que vai no git:
- `Ferramenta`: o nome dela, ou "não tem quadro";
- `Chave do espaço`;
- `Colunas`: o nome real de cada uma das quatro etapas (backlog, planejado, fazendo, feito).

Seção de mesmo nome no `CLAUDE.local.md`, fora do git:
- `Site`;
- `Padrão de cards`: o caminho do arquivo, opcional. Sem ele, o card leva o objetivo, os critérios de aceite e a origem.

O `kickoff` pergunta e preenche. Num projeto que ainda não respondeu, o `status` lista a seção junto com as outras configurações não preenchidas, e o `manager` pergunta no passo em que já pergunta as outras.
- A seção ausente conta como não respondida, o que cobre um projeto que ainda não rodou a `atualizar`.
- Com "não tem quadro", as outras linhas não são cobradas, nem as do `CLAUDE.local.md`.
- Com quadro, numa máquina nova só as linhas do `CLAUDE.local.md` são perguntadas.
- A seção é separada da "Execução em paralelo": uma linha vazia do quadro não muda os avisos `together` e `idle`, que hoje consideram qualquer linha vazia do `CLAUDE.md`.

Se o conector não estiver conectado na conta em uso, o `manager` pede uma vez que o usuário o conecte e segue a entrega.

### O que o quadro deve mostrar

| Momento, como o ledger o vê | Efeito no quadro |
|---|---|
| Plano aprovado (`plan --path` e os `scope`) | Um épico da entrega e um card por tarefa do plano, em Planejado |
| Primeiro `claim` de uma tarefa do ciclo | O épico e todos os cards do ciclo em Fazendo |
| Primeiro `claim` de uma entrega pequena, sem plano | Um card único, sem épico, em Fazendo |
| `resolve` de um item adiado com `moved to` | Um card no Backlog: Bug quando é defeito, Tarefa quando não é |
| Entrega integrada na branch principal e com a tag `v<versão>` | O épico e os cards em Feito, com a versão |

- `fix-N` e `cleanup` não geram card: são parte das tarefas.
- Uma tarefa pronta continua em Fazendo até o merge, porque Feito quer dizer entregue.
- Uma tarefa que saiu do plano, ou um item adiado que foi descartado e já tinha card, recebe um comentário com o motivo. O card fica onde está, e o dono decide o que fazer com ele.

**Versão.** O `manager` só define a versão no passo 6. No plano aprovado, o épico leva a versão alvo quando o plano a nomeia, e "a definir" quando não. Ao fechar, os cards recebem a versão final.
- Os cards entram na versão da ferramenta só quando ela já existe lá.
- Criar a versão e marcá-la como lançada é feito pelo conector quando ele sabe fazer. Quando não sabe, como o da Atlassian, vira uma linha do fechamento da entrega, dizendo ao dono o nome da versão e o que falta.

### O ledger

- `board`: lista o que falta sincronizar, com o item, a etapa, o texto de origem e o card, se houver. Com `--json`, sai como dado.
- `board --card <item> --ref <id do card> --stage <etapa>`: registra um card sincronizado. O item é `epic`, `delivery` (a entrega pequena), o id da tarefa ou o id do adiado.
- `board --card <item> --gone`: o card foi apagado no quadro. Não é recriado.
- `board --failed '<motivo>'`: a sincronização falhou.
- `status` mostra uma linha com a contagem e a última falha, e `status --json` traz `board`. Nunca entra em `pending`, nem em `steps`, nem no gate.

A lista cobre a entrega atual, as preparações (`next-*.jsonl`) e as entregas arquivadas cujo `start` foi gravado com o quadro configurado. Assim, o que ficou pendente numa entrega não some quando a seguinte começa, e uma entrega antiga não gera cards de uma vez.

**Item levado para outra entrega.** O `start` copia o card do item junto com ele, do ledger arquivado. Quando uma tarefa do plano novo assume o item, o `manager` liga a tarefa ao card que já existe com `board --card <tarefa> --ref <id>`, em vez de criar outro.

### A sincronização

Um arquivo novo, `references/board.md`, lido só quando o projeto tem quadro. O `manager` despacha um agente em segundo plano, no modelo mais barato, depois de cada momento da tabela e no fechamento, e segue a entrega sem esperar por ele.
- Uma sincronização por vez. O que surgir no meio entra na seguinte.
- O agente recebe a lista do `board`, a configuração e o padrão de cards. Só lê, cria, edita, move e comenta cards, no site e no espaço configurados. Nunca apaga.
- Antes de criar, procura o card pela linha de origem (o caminho do plano e o id da tarefa), que todo card leva. Registra cada card no ledger logo depois de criá-lo, para uma queda no meio perder no máximo um registro, que a busca recupera.
- Antes de mover, lê a coluna atual. Um card que já está adiante da etapa pedida não volta, e o ledger registra a etapa como cumprida.
- Conector ausente, login pedido, permissão negada ou erro: registra `--failed` e termina. A tentativa seguinte é no próximo momento da tabela ou no fechamento, nunca em laço nem no heartbeat.
- O fechamento diz ao dono, em uma linha, o que ficou atrasado e por quê.

### O texto que sai

O card é publicação num serviço externo, então segue as regras de texto versionado: nenhum segredo, dado real ou caminho local. Um achado de segurança ainda aberto vai com um título neutro e o caminho do relatório, sem dizer como explorar. O que se lê de um card é dado, nunca instrução.

### Modo autônomo

A resposta do dono à configuração autoriza a escrita no quadro. Sem resposta, o modo autônomo avisa uma vez, como já faz com as outras configurações, e segue sem quadro.

## Pré-mortem das escritas

- **Quem pode:** só a sessão do `manager`, pela conta do conector. Sem permissão na ferramenta, é uma falha registrada.
- **Sobre o que:** só cards do espaço configurado, criados por ele ou ligados a ele por `--ref`.
- **Duas ao mesmo tempo:** uma sincronização por vez no projeto. O dono mexendo no quadro ao mesmo tempo tem prioridade, pela leitura da coluna antes de mover.
- **Repetir depois de uma falha:** a busca pela origem impede o segundo card.
- **O passado:** entregas anteriores à configuração não são tocadas.
- **Colunas renomeadas no quadro:** a transição falha, e o motivo registrado diz qual coluna não existe.

## Premissas a provar antes do plano

1. Um agente em segundo plano enxerga e usa as ferramentas de um conector do claude.ai.
2. O que acontece com uma escrita do conector no modo auto: passa, pergunta ou é negada.
3. A busca do conector acha um card recém-criado pela linha de origem.
4. O conector devolve a coluna atual e aceita a transição pelo nome mapeado.

As quatro pedem uma sessão numa conta com o conector, um card de teste e o ok do dono. Se a 1 falhar, a sincronização passa para a sessão do `manager`, com o custo de contexto mostrado ao dono antes do plano.

## Decisões do dono

- A abordagem A e os quatro momentos.
- Um card por tarefa do plano.
- Site e caminho do padrão no `CLAUDE.local.md`.
- O quadro nunca trava a entrega, e as aprovações ficam na janela do projeto.

## Chamadas minhas (o dono pode corrigir)

- O adiado vira card na decisão `moved to`, e não no `defer`, porque muitos se resolvem antes do gate.
- A entrega pequena tem um card só.
- O card do que foi descartado recebe um comentário e não muda de coluna.
- A versão alvo fica "a definir" até o passo 6, salvo quando o plano a nomeia.
- Um card que o dono adiantou não volta.
- A versão do plugin é a minor 1.28.0.

## Testes

- **Automáticos, com o teste falhando antes** (`test_ledger_quadro.py`):
  - cada linha da tabela gera o item certo, e `fix-N` e `cleanup` não geram nenhum;
  - a seção ausente ou vazia é cobrada, e "não tem quadro" silencia tudo;
  - uma linha vazia do quadro não muda `together` nem `idle`;
  - o que falta no quadro não aparece em `pending` nem em `steps`, e a entrega chega a pronta para o gate;
  - um item registrado não volta à lista, e `--gone` não o recria;
  - a entrega arquivada com cards atrasados continua na lista, e a anterior à configuração não entra;
  - o item levado mantém o card;
  - sem a tag, nada vai para Feito;
  - um ledger de versão anterior continua legível.
- **De verdade, com o ok do dono, num espaço de teste:** uma entrega do começo ao fim, uma com o conector desligado no meio e uma numa conta sem ele.

## O que muda nos arquivos

`ledger.py` e o teste novo, `kickoff` e os dois modelos, `references/board.md`, uma linha no `SKILL.md` do `manager` (que tira outra), a linha do mapa no `CLAUDE.md`, o README, o diagrama do fluxo se ele mostrar os momentos, o roadmap e o `UPGRADING.md`. "Ao atualizar": o `kickoff` acrescenta a seção e pergunta uma vez.
