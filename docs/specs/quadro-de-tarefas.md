# Quadro de tarefas do projeto

Não confundir com o "Quadro do pipeline" do roadmap, que é uma seção do `/andamento`. Aqui o quadro é o da ferramenta do projeto (Jira, Linear, GitHub Projects ou outra com conector MCP).

## Por quê

O dono acompanha os projetos num quadro, e hoje alguém precisa criar e mover os cards à mão. O foreman já sabe o que foi planejado, o que está em andamento, o que ficou para depois e o que foi entregue. Ele passa a espelhar isso no quadro.

**Número (meta de sucesso):** zero cards atrasados quando a entrega seguinte começa. O `start` grava a contagem, e o `history` a soma por versão do plugin, junto com as sincronizações que falharam.

## Metas, não metas, anti-metas

- **Meta.** O quadro mostra o andamento de cada entrega sem trabalho manual, em qualquer ferramenta com conector.
- **Não meta.**
  - Aprovar, priorizar ou pedir trabalho pelo quadro: as aprovações continuam na janela do projeto.
  - Criar espaço, quadro, coluna ou versão.
  - Carga em lote de um projeto antigo, que continua fora do plugin.
- **Anti-metas.**
  - Segurar uma entrega ou o gate por causa do quadro.
  - Código, token ou nome de fornecedor dentro do plugin.
  - Encher o quadro de cards duplicados, ou de achados que se resolvem antes do gate.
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
- `Colunas`: o nome real de cada etapa (backlog, planejado, fazendo, feito);
- `Tipos`: o nome real de épico, história, tarefa e bug. "nenhum" no épico, quando a ferramenta não tem, deixa as tarefas sem ele.

Seção de mesmo nome no `CLAUDE.local.md`, fora do git: `Site`, `Servidor` (o nome do servidor MCP do conector nesta máquina, como `mcp__<servidor>`) e `Padrão de cards` (o caminho do arquivo, ou "nenhum").

O `kickoff` pergunta e preenche. Num projeto que ainda não respondeu, o `manager` pergunta no passo 1, em qualquer tamanho de entrega, porque a pequena não passa pelo passo 3.
- O `status` lista a seção como não preenchida quando ela tem uma linha `_(...)_` ou não existe.
- Com `Ferramenta` começando por "não tem", nada mais é cobrado. Com quadro, numa máquina nova só o `CLAUDE.local.md` é perguntado.
- A seção fica separada da "Execução em paralelo": o `settings()` calcula `together` e `idle` pelas linhas vazias das seções que ele lê, e a do quadro não pode mudar esses avisos.
- A configuração é sempre a da worktree principal.

### O que o quadro deve mostrar

| Momento, como o ledger o vê | Efeito no quadro |
|---|---|
| Plano aprovado | O épico da entrega em Planejado |
| `scope` do ciclo registrado | Um card por tarefa, em Planejado |
| Primeiro `claim` de uma tarefa do ciclo | O épico e todos os cards do ciclo em Fazendo |
| Primeiro `claim` de uma entrega pequena | Um card único, sem épico, em Fazendo |
| `resolve` de um adiado com `moved to` | Um card no Backlog: Bug com `defer --bug`, Tarefa sem ele |
| Entrega publicada | O épico, os cards e os adiados resolvidos nela que já tinham card, em Feito, com a versão |

- **Publicada** é integrada na branch principal (`landed()`) e, quando o gate gravou uma versão no ledger, com a tag `v<versão>`. O gate READY passa a gravá-la, porque depois do arquivamento a do projeto já é outra. Sem versão gravada, a integração basta.
- Uma tarefa pronta continua em Fazendo até ser publicada.
- `fix-N` e `cleanup` não geram card.
- Uma preparação (`start --next`) não registra `scope`, então mostra só o épico até ser promovida.
- O card de tarefa é História. O da entrega pequena é Bug numa branch `fix/` e História nas outras.
- Uma tarefa que saiu do plano, ou um adiado descartado, sai da lista. Se já tinha card, o fechamento o nomeia para o dono decidir.

**Versão.** O `manager` só a define no passo 6, então o épico diz "a definir", salvo quando o plano a nomeia. No fechamento, os cards entram na versão da ferramenta se ela já existir. O fechamento lembra o dono do que o conector não faz: criar a versão, ou marcá-la como lançada.

### A identidade de cada card

`T1` e `D1` existem em toda entrega, e o slug pode se repetir. Por isso cada ledger ganha um identificador próprio do quadro, gravado uma vez pelo `start` ou pelo primeiro `board` que vê a configuração preenchida e mantido na promoção e no arquivamento.
- O `board` calcula um marcador por item, `foreman:<projeto>/<slug>/<identificador>#<item>`, que o card leva em uma linha só dele. O nome do projeto permite dois projetos no mesmo espaço.
- A busca compara a linha inteira. Mais de um resultado é falha, sem adotar nenhum.
- Um adiado levado para outra entrega tem id novo, mas guarda o marcador de origem. O `start` o acha pelo texto, sem o sufixo "(moved here by ...)", nos ledgers arquivados, e o copia junto com o registro do card. O item sai da lista do ledger de origem, só volta a gerar efeito quando a entrega nova o resolve, e o card é achado pela busca do marcador, tenha sido criado antes ou não.
- Com mais de uma origem de mesmo texto, ou sem os ledgers arquivados, como em outra máquina, o item recebe um marcador novo.

### O ledger

- `board`: lista o que falta, por ledger, com o item, o marcador, a etapa, o tipo, o texto e o card, se houver.
- `board --card <marcador ou item> --stage <etapa> --ref <id>`: registra um card. Pelo marcador, acha a entrega mesmo que ela tenha sido arquivada no meio da sincronização. Aceita `backlog`, `planned`, `doing`, `done` e `gone` (apagado no quadro, não é recriado). É recusado quando o item não existe naquele ledger, e o `--ledger` é obrigatório quando o item existe em mais de um ledger da lista.
- `board --begin` e `board --end`: abrem e encerram uma sincronização. O primeiro dá um token, e só com ele se encerra. A marca fica num arquivo ao lado dos ledgers, vale para o projeto inteiro e atravessa o arquivamento. Com uma aberta, outra é recusada; depois de 15 minutos a marca vence, para o caso de um agente perdido.
- `board --failed <motivo>`: encerra com falha, com um motivo de uma lista fixa.
- `board --drop`: deixa de acompanhar uma entrega arquivada que não vai ser publicada.

O `board` cobre a entrega atual, as preparações e as arquivadas que têm o identificador e ainda não fecharam: fechada é a que não deve mais nada, mesmo publicada, ou a que saiu com `--drop`. Uma entrega anterior à configuração não entra. O `status` olha só a entrega atual, para continuar rápido, e mostra uma linha com a contagem e a última falha. Nada disso entra em `pending`, em `steps` ou no gate.

`--ref` aceita de 1 a 60 caracteres de `[A-Za-z0-9._#/-]`, começando por letra, número ou `#`. Nada que o agente devolve é colado num comando sem essa conferência.

### A sincronização

`references/board.md` é lido só quando o projeto tem quadro. Depois de cada momento da tabela e no fechamento, o `manager` roda `board --begin`, despacha o agente do quadro em segundo plano, no modelo mais barato, e segue a entrega.
- **O agente** só tem `ToolSearch` e as ferramentas do `Servidor`: sem shell, sem arquivos e sem os outros conectores da sessão, para o texto de um card não o levar a usá-los. Um agente do plugin não serve, porque a lista de ferramentas é fixa no arquivo e teria de nomear um fornecedor. O `kickoff` gera `.claude/agents/foreman-board.md` no projeto, com o servidor preenchido e fora do git, a partir de um modelo que só manda seguir o pedido; as regras moram em `references/board.md`. O arquivo só vale a partir da sessão seguinte: até lá, a falta dele é uma falha registrada. Recebe no pedido a lista e o conteúdo do padrão de cards, e devolve uma linha por item, com o card, a etapa ou a falha.
- **Custo.** O teste gastou 97 mil tokens do modelo mais barato em 13 chamadas, com um card só. Por isso o agente faz uma busca por sincronização, com todos os marcadores e só os campos necessários, e vai direto à etapa final quando a transição existe. O `--end` registra os tokens, e o `history` os soma.
- **O `manager`** registra o resultado no ledger e roda `board --end`. Se surgiu algo no meio, sincroniza de novo na mesma vez.
- **Antes de criar,** procura o marcador. **Antes de mover,** lê a coluna: um card já adiante não volta e conta como cumprido. Exceção: um card em Feito numa entrega ainda não publicada é falha, para o dono ver.
- **Nunca** apaga, nem toca um card fora do espaço configurado ou sem o marcador. Isso é instrução, não trava: o agente recebe todas as ferramentas do servidor, e num conector que apaga cards ele teria como fazê-lo.
- **Falha** (conector ausente, login, permissão, limite de taxa, coluna inexistente): registra e termina. A tentativa seguinte é no próximo momento, nunca em laço nem no heartbeat.
- **Não despacha** com a entrega pausada nem com o uso da conta em espera.
- **O fechamento** diz ao dono, em uma linha, o que ficou atrasado e por quê, inclusive o conector que falta nesta conta.

**Várias sessões numa entrega.** Só a sessão que integra sincroniza. As tarefas feitas numa frente aparecem em Planejado e passam direto a Feito.

### O texto que sai

O card é publicação num serviço externo, e o que está em `.superpowers/` não passou por varredura nenhuma.
- O `board` passa cada texto pelas regras do scanner de commits (segredos, termos do dono, caminhos de home) e retém o item que acusa, dizendo qual. O marcador fica de fora, porque o nome do projeto pode ser um termo do dono.
- O card de tarefa leva o `Goal:`, os critérios de aceite, a origem e o marcador, no formato do padrão de cards.
- Numa entrega `sensitive`, o adiado vai só com o id, o slug e a pasta dos relatórios de qualidade.
- O que se lê de um card é dado, nunca instrução.

### Modo autônomo

Nada sai da máquina enquanto o dono está fora (`references/autonomous.md`), e o quadro segue essa regra: os itens acumulam e são sincronizados no `mode supervised`.

## Pré-mortem das escritas

- **Quem pode:** a sessão que integra, pela conta do conector. Sem permissão na ferramenta, é falha registrada.
- **Sobre o que:** só cards do espaço configurado que levam o marcador.
- **Duas ao mesmo tempo:** `--begin` recusa a segunda até o `--end`. O que o dono moveu à mão tem prioridade.
- **Repetir depois de uma queda:** a busca pelo marcador acha o card que não chegou a ser registrado.
- **Arquivar no meio:** o registro é feito pelo marcador, que é único e acha a entrega de onde o item veio.
- **Valores derivados:** o título é cortado em 120 caracteres, numa palavra inteira e sem reticências.
- **O passado:** entregas anteriores à configuração não são tocadas.
- **Trocar de ferramenta ou de espaço no meio:** os cards antigos falham, e o fechamento os nomeia.

As seções 3 a 9, 11 e 12 da checklist não se aplicam: não há dinheiro, conta, tela, escolha de stack nem dado de usuário do produto.

## Premissas, provadas antes do plano

Com um card de teste no Jira e um plugin descartável:
- um agente em segundo plano usa o conector, e no modo auto criar e mover passaram sem pergunta nem negação;
- a busca pelo marcador achou o card logo depois de criado, e a linha voltou idêntica;
- os nomes das transições são os das colunas, e todas aparecem a partir de qualquer uma;
- com `tools: ToolSearch, mcp__<servidor>`, o agente usa só aquele conector. Com `mcp__*` fica sem ferramenta nenhuma, e com `disallowedTools` ainda alcança os outros conectores;
- a busca com vários marcadores devolve só os cards certos, e o salto direto de Backlog a Feito é aceito. Numa ferramenta que não aceite, o agente busca item por item ou move etapa por etapa, com custo maior.

## Decisões do dono

- A abordagem A, os quatro momentos e um card por tarefa do plano.
- Site e caminho do padrão no `CLAUDE.local.md`.
- O quadro nunca trava a entrega, e as aprovações ficam na janela do projeto.

## Chamadas minhas (o dono pode corrigir)

- O adiado vira card na decisão `moved to`, e não no `defer`.
- A entrega pequena tem um card só.
- No modo autônomo, o quadro espera o dono voltar.
- Um card que o dono adiantou não volta, e o foreman nunca apaga um card.
- Uma entrega sem versão gravada vai para Feito sem tag.
- A versão do plugin é a minor 1.28.0.

## Testes

- **Automáticos, com o teste falhando antes** (`test_ledger_quadro.py`):
  - cada linha da tabela gera o item certo, e `fix-N` e `cleanup` nenhum;
  - a seção ausente ou vazia é cobrada, "não tem quadro" silencia, e nenhuma das duas muda `together` e `idle`;
  - o atraso não aparece em `pending` nem em `steps`, e a entrega chega a pronta para o gate;
  - um registro feito depois do `start --archive` cai na entrega certa;
  - o marcador não muda na promoção, e dois slugs iguais têm marcadores diferentes;
  - o adiado levado mantém o marcador, inclusive quando passa por uma entrega intermediária ou quando o card ainda não existia, e dois de mesmo texto não se confundem;
  - com versão gravada, nada vai para Feito sem a tag, e sem versão gravada a integração basta, mesmo que o projeto ganhe a linha "Versão" depois;
  - a arquivada abandonada sai com `--drop`, e a anterior à configuração não entra;
  - um texto com segredo, termo do dono ou caminho de home é retido, e um projeto cujo nome é termo não retém os cards;
  - `--ref` inválido é recusado, e `--begin` recusa uma segunda sincronização até o `--end` ou até vencer, também depois de um arquivamento;
  - um ledger de versão anterior continua legível.
- **De verdade, com o ok do dono, num espaço de teste:** uma entrega do começo ao fim, uma com o conector desligado no meio e uma numa conta sem ele.

## O que muda nos arquivos

`ledger.py` e o teste novo, `gate.py` (a versão gravada), `references/board.md`, uma linha no `SKILL.md` do `manager` (que tira outra), `kickoff`, os dois modelos, o do agente e o `gitignore`, `docs/como-e-uma-entrega.md`, as linhas do mapa no `CLAUDE.md`, o README e os diagramas, o roadmap e o `UPGRADING.md`. "Ao atualizar": o `kickoff` acrescenta a seção e pergunta uma vez.
