# Quadro de tarefas do projeto: plano de implementação

> **Para agentes:** use superpowers:subagent-driven-development ou superpowers:executing-plans, tarefa por tarefa. Os passos usam caixas (`- [ ]`).

**Meta:** o foreman mostra o andamento de cada entrega no quadro da ferramenta do projeto, sem trabalho manual e sem nunca segurar a entrega.

**Arquitetura:** um módulo novo, `board.py`, calcula o que o quadro deveria mostrar a partir de um retrato da entrega que o `ledger.py` monta. O `ledger.py` ganha o comando `board`, que lista a diferença e registra o que foi feito. O `manager` despacha um agente do projeto, só com as ferramentas do conector, pelas regras de `references/board.md`.

**Tecnologia:** Python 3 só com a biblioteca padrão, testes sem pytest que imprimem `ALL PASS`, e prompts em Markdown.

**Desenho:** [`docs/specs/quadro-de-tarefas.md`](../specs/quadro-de-tarefas.md).

## Restrições globais

- Teste primeiro: o teste novo falha antes da mudança. Ledgers de versões anteriores continuam legíveis.
- O quadro nunca entra em `pending`, em `steps`, em `ready_for_gate` nem em checagem do `gate.py`.
- O `status` olha só a entrega atual e nunca escreve.
- Nenhum nome de fornecedor em `plugins/`. Os exemplos dos testes usam `mcp__exemplo`.
- Prompts e docstrings em inglês. Moldes do kickoff, `UPGRADING.md`, roadmap e README em português. Sem datas. UTF-8 e LF.
- O `SKILL.md` do `manager` não cresce: a linha que entra tira outra.
- Versão 1.28.0. O hook de commit nunca é pulado.

## Correções ao desenho

- **Aviso separado.** O estado da configuração sai em `status --json` como `board`, e não em `settings.unfilled`. Assim, `together` e `idle` ficam intactos sem mexer no `settings()`.
- **Quem grava o identificador.** O `start` e o comando `board`, nunca o `status`, que é só de leitura.
- **O registro segue o marcador.** Ao levar um adiado, o `start` copia para o ledger novo o marcador, o `bug` e o registro do card (`ref` e etapa). Um registro que chega depois, pelo ledger de origem, é gravado no ledger que hoje é dono do marcador. Assim, o `status` só precisa ler a entrega atual.
- **`--ledger` só na dúvida.** A spec o exige sempre que há mais de um ledger na lista. Aqui, ele é exigido só quando o item existe em mais de um.
- **Adiado levado e ainda sem decisão.** Não gera item, e o card fica onde está até a entrega nova decidir.
- **Falha com motivo de uma lista.** O motivo deixa de ser texto livre, porque viria de um agente que lê cards e passaria pelo shell.
- **Relatório sem caminho de arquivo.** O nome do relatório de qualidade leva o dia em que o gate roda, e o card do adiado sai antes disso. O card aponta para a pasta e a entrega.

## Pontos de revisão

1. **Plano sem `Goal:` ou sem critérios.** O título cai para o id da tarefa, e o card sai sem critérios. Tarefa 1.
2. **Ledger arquivado corrompido.** O `board` o nomeia e segue com os outros. Tarefa 2.
3. **Agente devolve um card de outro item.** Um `--ref` já usado por outro marcador é recusado. Tarefa 2.
4. **`CLAUDE.md` com a seção respondida em outras palavras,** como "Não temos quadro" ou "nenhum". Conta como sem quadro. Tarefa 1.
5. **Comando `board` num projeto sem quadro.** Sai 0, diz que não há quadro e não grava nada. Tarefa 2.
6. **`start --archive` com um arquivado corrompido.** Leva os adiados do mesmo jeito. Tarefa 2.
7. **Arquivo do agente num projeto cujo `.gitignore` já existe.** Não pode sujar a árvore e reprovar o gate. Tarefa 5.

---

### Tarefa 0: provar as duas premissas que faltam (descartável)

Nada entra no git, salvo a seção "Achados da Tarefa 0" no fim deste plano.

- [ ] **Passo 1.** Com o ok do dono, que aprova este passo junto com o plano, pedir ao hub, por `SendMessage`, que use só o card de teste FOREMAN-45, já existente:
  - buscar numa consulta só o marcador dele e um que não existe, pedindo só o status e a descrição;
  - mover de Feito a Backlog e de Backlog direto a Feito.
- [ ] **Passo 2.** Anotar o resultado, com os tokens. Se a busca conjunta falhar, `references/board.md` manda buscar um a um. Se o salto falhar, manda mover etapa por etapa.

### Tarefa 1: `board.py`, a configuração e o que o quadro deve mostrar

**Arquivos:** criar `plugins/foreman/skills/manager/board.py` e `plugins/foreman/skills/manager/tests/test_board.py`.

**Interfaces (produz):**
- `STAGES = ("backlog", "planned", "doing", "done")`
- `config(root) -> dict`: `{"state": "unanswered"|"none"|"on", "unfilled": [{"file", "line"}], "tool", "space", "columns", "types", "site", "server", "standard"}`. Sem `CLAUDE.md`, o estado é `none`. `site`, `server` e `standard` são lidos só do `CLAUDE.local.md`, e um `server` fora de `^mcp__[A-Za-z0-9_-]+$` conta como não preenchido.
- `marker(project, slug, board_id, item) -> str`: `foreman:<project>/<slug>/<board_id>#<item>`.
- `wanted(view, types) -> list[dict]`, com o `types` do `config`: cada item `{"item", "marker", "stage", "type", "title", "text", "version"}`.
- `due(items, recorded) -> list[dict]`: os itens cuja etapa registrada está antes da pedida, com o `ref` quando há. `recorded` é `{marker: {"ref", "stage"}}`.
- `closed(view, types, recorded) -> bool`: nada falta mesmo que a entrega já estivesse publicada. Não roda `git`.

O `view` é um dicionário com: `slug`, `project`, `board_id`, `branch`, `plan` (caminho), `plan_text`, `approved`, `cycles` (`{nome: [tarefas]}`), `started` (ids já despachados), `claimed_before_plan`, `deferred` (`{id, text, decision, bug, marker}`), `sensitive`, `published`, `version`. O `project` é o nome da pasta da worktree principal, a mesma raiz de `memoria_key`.

- [ ] **Passo 1: testes que falham.** Um `check` por afirmação, no formato de `ledger_testlib.py`:
  - `config`: seção ausente e linha `_(...)_` dão `unanswered`; `não tem quadro`, `Não temos quadro` e `nenhum` dão `none`, sem `unfilled`; preenchida dá `on`, com as quatro colunas e os quatro tipos; preenchida com o `CLAUDE.local.md` vazio dá `unanswered` e lista só as linhas dele. Um `Servidor` no `CLAUDE.md` é ignorado, e um com vírgula ou espaço conta como não preenchido.
  - `marker("app", "login", "a1b2c3", "T1") == "foreman:app/login/a1b2c3#T1"`.
  - `wanted`, uma entrega por caso:
    - aprovada sem `cycles`, mesmo com uma tarefa já despachada na preparação: só `epic`, em `planned`;
    - dois ciclos, `T1` despachada no primeiro: `epic`, `T1` e `T2` em `doing`, `T3` em `planned`;
    - `fix-1` e `cleanup` despachadas: nenhum item a mais;
    - sem plano e com `T1` despachada: só `delivery`, em `doing`, tipo `bug` em `fix/x` e `story` em `feat/x`;
    - adiado `moved to proxima: motivo`: `backlog`, tipo `bug` com `bug: True` e `task` sem ele;
    - adiado `fixed in fix-2`: só quando publicada, em `done`, com `"only_existing": True`;
    - adiado `discarded: motivo` ou sem decisão: nenhum item;
    - publicada: tudo em `done`, com a `version`;
    - `types["epic"] == "nenhum"`: nenhum `epic`.
  - Título: o `Goal:` cortado em 120 caracteres; sem `Goal:`, o id. O do épico é o primeiro `# ` do plano, e sem ele o slug.
  - O texto do épico traz a versão gravada, senão a da linha `Versão:` ou `Version:` do plano, senão `Versão: a definir`.
  - Texto da tarefa: o `Goal:`, as linhas de critério `AC-<tarefa>-<n>` e `Origem: <plano>, <tarefa>`.
  - Com `sensitive`, o texto do adiado é só `<id>: ver o relatório da entrega <slug> em docs/quality-reports/`, e o título, `Item adiado <id>`.
  - `due`: `planned` registrado e `doing` pedido entra; `done` registrado e `doing` pedido não entra; `gone` nunca entra; `only_existing` sem `ref` não entra.
  - `closed`: verdadeiro com tudo em `done` ou `gone` e os adiados `moved to` em `backlog`; falso com um card em `doing`.
- [ ] **Passo 2.** Rodar `sh plugins/foreman/hooks/python.sh plugins/foreman/skills/manager/tests/test_board.py`. Esperado: falha por `No module named 'board'`.
- [ ] **Passo 3.** Implementar. O `board.py` não importa o `ledger.py`: recebe tudo pelo `view`. O rótulo da linha é comparado sem acento e sem maiúsculas. `Colunas` e `Tipos` são lidos como pares `etapa=nome` separados por vírgula.
- [ ] **Passo 4.** Rodar de novo. Esperado: `ALL PASS`.
- [ ] **Passo 5.** Commit: `feat: board.py calcula o que o quadro do projeto deve mostrar`.

### Tarefa 2: o comando `board` no ledger

**Arquivos:** modificar `plugins/foreman/skills/manager/ledger.py` (docstring, `preparation_only`, `start`, `defer`, `gate_run`, `status`, o parser), `gate.py` (a chamada do `ledger.py gate`) e `tests/test_gate.py`; criar `tests/test_ledger_quadro.py`.

**Interfaces:**
- Consome: tudo da Tarefa 1.
- Produz:
  - `ledger.py board [--json]`: `{"state", "unfilled", "config", "items", "orphans", "unreadable", "last_failure", "open"}`. `config` traz o que o pedido ao agente precisa: `tool`, `space`, `columns`, `types`, `site`, `server` e `standard`. Cada item da Tarefa 1 ganha `ledger` (caminho absoluto) e `ref`.
  - `ledger.py board --card <item> --stage backlog|planned|doing|done|gone [--ref <id>]`
  - `ledger.py board --drop`, com `--ledger` num arquivado
  - `ledger.py defer --bug`
  - `ledger.py gate --version <x.y.z>`
  - entradas `{"type": "board", ...}` com um destes: `id`, `marker`+`item`+`stage`+`ref`, `dropped`
  - `view_of(entries, ledger) -> dict`

- [ ] **Passo 1: testes que falham.**
  - **Identificador:** com o quadro configurado, o `start` grava `board_id` de 6 caracteres. Respondido depois do `start`, o primeiro `board` o grava, e o segundo não grava outro. O `start --archive` que promove uma preparação mantém o dela. Dois `start` com o mesmo slug têm ids diferentes.
  - **Sem entrega:** num ledger vazio, todo `board` que grava é recusado com `no delivery started`, e um `start` depois dele funciona. O `board` que só lista, numa preparação sem identificador, grava o dela. Com duas entradas `id`, vale a primeira.
  - **Gate:** em `test_gate.py`, um READY num projeto com a linha "Versão" deixa `version` na entrada `gate` do ledger, e sem a linha não deixa.
  - **Sem quadro:** `board` sai 0, imprime `no board` e o ledger não muda.
  - **Registro:** um item registrado em `doing` sai da lista. Um item inexistente, um `--ref` com espaço ou com 61 caracteres e um `--ref` já ligado a outro marcador são recusados com código diferente de zero.
  - **Vários ledgers:** depois de um `start --archive`, o `board` lista os itens do arquivado com o caminho dele. `--card T1` sem `--ledger` é recusado quando `T1` existe em dois, e com ele o registro cai no arquivado. Um arquivado sem `board_id` não aparece. Um arquivado corrompido entra em `unreadable`, e os outros saem. Com ele na pasta, o `start --archive` ainda leva os adiados. Um arquivado fechado não é listado e não roda `git`.
  - **Preparação:** o `board` é aceito num `next-*.jsonl`, e o épico dela sai na lista.
  - **`--drop`:** os itens do arquivado somem. Na entrega atual é recusado.
  - **Publicada:** com `gate --version 1.2.0` e a branch integrada, nada vai para `done` até existir a tag `v1.2.0`. Sem versão gravada, a integração basta, mesmo que o `CLAUDE.md` ganhe a linha "Versão" depois.
  - **Adiado levado:** um `D1` com `moved to` na entrega A vira outro id em B com o mesmo marcador. Sem decisão em B, ninguém o lista. Resolvido em B com outro `moved to`, só B o lista. Um card já registrado em A não aparece como atrasado no `status` de B. Um registro feito com o `--ledger` de A depois do arquivamento cai em B. Passar por uma entrega intermediária não muda o marcador. Com C preparada antes de B começar e promovida depois, C é a dona do adiado que B lhe passou. Dois arquivados com o mesmo texto e marcadores diferentes: marcador novo. O `bug` é mantido.
  - **Órfãos:** uma tarefa com card que saiu do `scope` e um adiado com card descartado aparecem em `orphans`, não em `items`.
  - **`status`:** `status --json` traz `board: {"state", "unfilled", "due", "last_failure"}`, e o texto tem uma linha. Com itens atrasados, `pending`, `steps` e `ready_for_gate` são iguais aos da mesma entrega sem quadro. O `status` não muda o arquivo.
  - **Ledger antigo:** um ledger da 1.27.0, sem `board_id` nem entradas `board`, passa por `status`, `board` e `history`.
- [ ] **Passo 2.** Rodar o teste. Esperado: falha por `invalid choice: 'board'`.
- [ ] **Passo 3.** Implementar.
  - Despachada é toda tarefa com entrada `claim` ou run de `dev`. `claimed_before_plan` é um `claim` anterior à primeira entrada `plan`, sem plano no `start`.
  - Publicada usa `landed()` e `git tag -l v<versão>`.
  - Os arquivados são lidos com tolerância, como no `history`, e não com o `read()`, que encerra o programa na primeira linha inválida. O `start` os lê antes de qualquer escrita.
  - O `start` procura a origem de um adiado levado nos `ledger-*.jsonl` da mesma pasta, pelo texto sem `MOVED_HERE`, copia `marker` e `bug` para a entrada `defer` e o último registro do card para uma entrada `board`. Só adota quando há um marcador distinto.
  - Um marcador presente em vários ledgers pertence ao ledger que começou por último: o `promoted` da entrada `start`, ou o `at` sem ele.
  - Num ledger fora da worktree principal (`memoria.key(project_root(ledger)) != memoria_key(ledger)`), o estado é `elsewhere`, e a linha do `status` diz que quem sincroniza é a sessão que integra. O teste cobre uma worktree.
- [ ] **Passo 4.** Rodar as suítes `test_ledger*.py`, `test_gate.py`, `test_board.py`, as do hub e as dos hooks, que leem o `status --json`. Esperado: `ALL PASS` em todas.
- [ ] **Passo 5.** Commit: `feat: ledger.py board lista e registra os cards do quadro`.

### Tarefa 3: a sincronização em curso, a falha e os números

**Arquivos:** modificar `ledger.py` e `tests/test_ledger_quadro.py`.

**Interfaces (produz):**
- `board --begin`, que imprime um token; `board --end <token> [--tokens <n>]`; `board --failed <motivo> --token <token>`, com o motivo entre `connector`, `login`, `permission`, `rate-limit`, `column`, `duplicate`, `moved-back` e `other`
- arquivo `.superpowers/board-sync.json`: `{"at": <UTC ISO>, "token"}`
- entradas `board` com `tokens` ou `failed`, e `board_late` na entrada `start`
- `history`: `board: {"late", "failed", "tokens"}` por versão

- [ ] **Passo 1: testes que falham.**
  - Um segundo `--begin` é recusado. Depois de `--end`, de `--failed` ou de 15 minutos (arquivo com `at` antigo), é aceito. Continua recusado depois de um `start --archive`. Dois processos ao mesmo tempo: só um passa. Um arquivo corrompido conta como vencido. Dois processos que acham a marca vencida: só um passa. O `--end` com o token de uma marca já tomada por outra sessão é recusado e não apaga a nova.
  - Um motivo fora da lista é recusado. Um `--end` depois da falha a limpa do `status`.
  - `--begin` é recusado em modo autônomo e com a entrega pausada, dizendo o porquê.
  - O `start --archive` grava em `board_late` quantos itens as entregas anteriores deviam, também com um arquivado corrompido na pasta. Em modo autônomo, não conta, porque ali sincronizar é proibido. O `history` soma os três números por versão, e um ledger sem eles soma zero.
- [ ] **Passo 2.** Rodar e ver falhar por argumento desconhecido.
- [ ] **Passo 3.** Implementar. A leitura e a troca da marca acontecem dentro de `memoria.lock`, com um arquivo de trava ao lado dela. É a trava que o `hub.py` já usa, e ela trata o `PermissionError` do Windows.
- [ ] **Passo 4.** Rodar as suítes do ledger. Esperado: `ALL PASS`.
- [ ] **Passo 5.** Commit: `feat: uma sincronizacao do quadro por vez, com falha e custo no ledger`.

### Tarefa 4: a varredura do texto que sai

**Arquivos:** modificar `board.py`, `ledger.py`, `tests/test_board.py` e `tests/test_ledger_quadro.py`.

**Interfaces (produz):** `held(text, root) -> str | None` em `board.py`: `"secret"`, `"owner term"`, `"home path"` ou `None`. O item retido sai do `board` em `held: [{"item", "ledger", "why"}]`, sem o texto.

- [ ] **Passo 1: testes que falham.**
  - Um `Goal:` com uma chave falsa, um com um termo da lista e um com um caminho de home são retidos com o motivo certo. A saída não contém o trecho.
  - Um termo da lista presente só no slug, e portanto só no marcador, não retém nada. O nome da pasta não serve para este teste, porque o scanner já o libera.
  - Sem a lista de termos, só segredo e caminho de home retêm.
  - Um item retido conta como atrasado no `status`, que não carrega o scanner: só o `board` diz quais estão retidos.
- [ ] **Passo 2.** Rodar e ver falhar.
- [ ] **Passo 3.** Implementar com as funções do próprio scanner (`line_findings`, `home_path`, `Owner.term_in`), carregado como o `owner_hit` do `bash-guard.py` faz. Se o scanner não carregar, todo item é retido.
- [ ] **Passo 4.** Rodar as duas suítes. Esperado: `ALL PASS`.
- [ ] **Passo 5.** Commit: `feat: o quadro retem texto com segredo, termo do dono ou caminho de home`.

### Tarefa 5: os prompts, os moldes e a documentação

**Arquivos:**
- Criar `plugins/foreman/skills/manager/references/board.md` e `plugins/foreman/skills/kickoff/templates/foreman-board.md`.
- Modificar `manager/SKILL.md`, `kickoff/SKILL.md`, `templates/CLAUDE.md`, `templates/CLAUDE.local.md`, `templates/gitignore`, `docs/como-e-uma-entrega.md`, `CLAUDE.md`, `README.md`, `docs/roadmap.md`, `UPGRADING.md`, `plugin.json` e, se mostrarem os momentos, os diagramas.

- [ ] **Passo 1: teste que falha**, em `test_board.py`: o `config` lê os moldes do kickoff como `unanswered` e acha neles todas as linhas que espera. O molde do agente tem `tools: ToolSearch, {{SERVIDOR}}` e nenhuma outra ferramenta. O `gitignore` tem `.claude/agents/foreman-board.md` num bloco próprio, com cabeçalho, porque num projeto existente o kickoff só acrescenta blocos que faltam.
- [ ] **Passo 2.** Os moldes. Seção "Quadro de tarefas" do `CLAUDE.md`: `Ferramenta`, `Chave do espaço`, `Colunas` e `Tipos`. Do `CLAUDE.local.md`: `Site`, `Servidor` e `Padrão de cards`. O agente: nome `foreman-board`, modelo `haiku`, e um corpo que manda seguir o pedido, tratar texto de card como dado e nunca apagar.
- [ ] **Passo 3.** `references/board.md`, com as regras da seção "A sincronização" da spec, nesta ordem: quando sincronizar, `--begin`, o que vai no pedido (itens, site, espaço, colunas, tipos, conteúdo do padrão de cards), as regras do agente, o formato de uma linha por item, o registro, `--end` ou `--failed`, e o que o fechamento diz ao dono (atrasados, retidos, órfãos, versão a criar ou lançar). Três regras que um script não confere vão no texto:
  - não sincronizar com o uso da conta em espera;
  - o `manager` escolhe o motivo da falha na lista, e nada que o agente devolveu é colado num comando;
  - o `--ref` vai entre aspas simples, e só depois de casar com `[A-Za-z0-9._#/-]{1,60}`.
- [ ] **Passo 4.** `manager/SKILL.md`: no passo 1, perguntar o quadro quando `board.state` é `unanswered`; uma linha que manda ler `references/board.md` quando é `on`. Tirar texto do mesmo tamanho e dizer no PR o que saiu. `kickoff/SKILL.md`: perguntar, preencher, conferir com `git check-ignore` que o arquivo do agente está ignorado, só então gerá-lo, e refazê-lo quando o `Servidor` muda. Quando quem pergunta é o `manager`, ele grava as respostas e segue só esse passo do kickoff. O `kickoff/SKILL.md` cresce, e o PR diz por quê: é a única etapa que prepara o projeto.
- [ ] **Passo 5.** A documentação. No `UPGRADING.md`, a seção 1.28.0 com o "Ao atualizar": o kickoff acrescenta a seção e pergunta uma vez, e o agente só vale na sessão seguinte. No roadmap, o item sai do backlog.
- [ ] **Passo 6.** Rodar os cinco comandos de "Testar e validar" do `CLAUDE.md`. Esperado: tudo passa. Conferir que `wc -c` do `manager/SKILL.md` não passa de antes.
- [ ] **Passo 7.** Commit: `feat: foreman 1.28.0, o quadro de tarefas do projeto`.

### Tarefa 6: prova de verdade e fechamento

- [ ] **Passo 1.** Com o ok do dono e num espaço que ele escolher, numa sessão com o conector e com o plugin desta branch (`claude --plugin-dir`), rodar uma entrega pequena de mentira num repositório descartável, do plano ao merge com tag. Conferir cada momento da tabela da spec.
- [ ] **Passo 2.** Repetir com o conector desligado no meio e religado depois: a entrega não para, e os cards alcançam o estado certo sem duplicar.
- [ ] **Passo 3.** Rodar `board` nesta conta, sem o conector: a falha é registrada, e a entrega segue.
- [ ] **Passo 4.** Revisão Fable do diff inteiro, uma rodada de correção e os cinco comandos de novo.
- [ ] **Passo 5.** Abrir o PR com o texto anonimizado. Merge, tag e instalação só com pedido do dono.

## Achados da Tarefa 0

O FOREMAN-45 foi apagado antes do teste, que usou um card novo, o FOREMAN-46, também já apagado.

- Uma consulta com dois marcadores unidos por `OR` devolveu só o card certo, com a linha do marcador inteira.
- O salto direto de Backlog a Feito foi aceito duas vezes.
- Não houve pedido de permissão nem negação.
- Custo: 94.962 tokens em 9 chamadas, 29 s.

## Achados da Tarefa 6

Duas entregas de mentira no Jira, do plano ao merge com tag.

- Passaram: Planejado no plano aprovado, Fazendo no primeiro `claim`, Backlog no adiado, Feito no merge, e a volta do modo autônomo, que criou de uma vez os cards atrasados.
- Não foi testado num quadro de verdade: o conector desligado no meio e religado. Sem o conector, os comandos registram a falha e a entrega segue.
- Custo: de 40 a 51 mil tokens por sincronização.
- Corrigido: o adiado com a entrega seguinte escrita em prosa ("moved to a próxima entrega: ...") perdia o card, e o item ganhava um segundo.
- Corrigido: o agente completava o título que terminava em reticências com o texto inteiro, e o Jira o recusou.

## Errata

- O `--ref` aceito começa por letra, dígito ou `#`: o padrão escrito na Tarefa 2 deixava passar um que começa por `-`.
- O registro é feito pelo marcador (`board --card '<marcador>'`), e não por `--ledger` e item: um `start --archive` no meio da sincronização trocava o conteúdo do caminho listado. Achado da revisão final.
