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
- **Registro pelo marcador.** Cada registro leva o marcador, e o estado de um card é lido pelo marcador em todos os ledgers. É o que liga um adiado levado ao card de origem.

## Pontos de revisão

1. **Plano sem `Goal:` ou sem critérios.** O título cai para o id da tarefa, e o card sai sem critérios. Tarefa 1.
2. **Ledger arquivado corrompido.** O `board` o nomeia e segue com os outros. Tarefa 2.
3. **Agente devolve um card de outro item.** Um `--ref` já usado por outro marcador é recusado. Tarefa 2.
4. **`CLAUDE.md` com a seção respondida em outras palavras,** como "Não temos quadro" ou "nenhum". Conta como sem quadro. Tarefa 1.
5. **Comando `board` num projeto sem quadro.** Sai 0, diz que não há quadro e não grava nada. Tarefa 2.

---

### Tarefa 0: provar as duas premissas que faltam (descartável)

Nada entra no git, salvo a seção "Achados da Tarefa 0" no fim deste plano.

- [ ] **Passo 1.** Pedir ao hub, por `SendMessage`, que use só o card de teste FOREMAN-45, já existente:
  - buscar numa consulta só o marcador dele e um que não existe, pedindo só o status e a descrição;
  - mover de Feito a Backlog e de Backlog direto a Feito.
- [ ] **Passo 2.** Anotar o resultado, com os tokens. Se a busca conjunta falhar, `references/board.md` manda buscar um a um. Se o salto falhar, manda mover etapa por etapa.

### Tarefa 1: `board.py`, a configuração e o que o quadro deve mostrar

**Arquivos:** criar `plugins/foreman/skills/manager/board.py` e `plugins/foreman/skills/manager/tests/test_board.py`.

**Interfaces (produz):**
- `STAGES = ("backlog", "planned", "doing", "done")`
- `config(root) -> dict`: `{"state": "unanswered"|"none"|"on", "unfilled": [{"file", "line"}], "tool", "space", "columns", "types", "site", "server", "standard"}`. Sem `CLAUDE.md`, o estado é `none`.
- `marker(project, slug, board_id, item) -> str`: `foreman:<project>/<slug>/<board_id>#<item>`.
- `wanted(view) -> list[dict]`: cada item `{"item", "marker", "stage", "type", "title", "text", "version"}`.
- `due(items, recorded) -> list[dict]`: os itens cuja etapa registrada está antes da pedida, com o `ref` quando há. `recorded` é `{marker: {"ref", "stage"}}`.

O `view` é um dicionário com: `slug`, `project`, `board_id`, `branch`, `plan` (caminho), `plan_text`, `approved`, `cycles` (`{nome: [tarefas]}`), `started` (ids já despachados), `claimed_before_plan`, `deferred` (`{id, text, decision, bug, marker}`), `sensitive`, `published`, `version`, `report` (caminho do relatório de qualidade).

- [ ] **Passo 1: testes que falham.** Um `check` por afirmação, no formato de `ledger_testlib.py`:
  - `config`: seção ausente e linha `_(...)_` dão `unanswered`; `não tem quadro`, `Não temos quadro` e `nenhum` dão `none`, sem `unfilled`; preenchida dá `on`, com as quatro colunas e os quatro tipos; preenchida com o `CLAUDE.local.md` vazio dá `unanswered` e lista só as linhas dele.
  - `marker("app", "login", "a1b2c3", "T1") == "foreman:app/login/a1b2c3#T1"`.
  - `wanted`, uma entrega por caso:
    - aprovada sem `cycles`: só `epic`, em `planned`;
    - dois ciclos, `T1` despachada no primeiro: `epic`, `T1` e `T2` em `doing`, `T3` em `planned`;
    - `fix-1` e `cleanup` despachadas: nenhum item a mais;
    - sem plano e com `T1` despachada: só `delivery`, em `doing`, tipo `bug` em `fix/x` e `story` em `feat/x`;
    - adiado `moved to proxima: motivo`: `backlog`, tipo `bug` com `bug: True` e `task` sem ele;
    - adiado `fixed in fix-2`: só quando publicada, em `done`, com `"only_existing": True`;
    - adiado `discarded: motivo` ou sem decisão: nenhum item;
    - publicada: tudo em `done`, com a `version`;
    - `types["epic"] == "nenhum"`: nenhum `epic`.
  - Título: o `Goal:` cortado em 120 caracteres; sem `Goal:`, o id. O do épico é o primeiro `# ` do plano, e sem ele o slug.
  - Texto da tarefa: o `Goal:`, as linhas de critério `AC-<tarefa>-<n>` e `Origem: <plano>, <tarefa>`.
  - Com `sensitive`, o texto do adiado é só `<id>: ver <report>`, e o título, `Item adiado <id>`.
  - `due`: `planned` registrado e `doing` pedido entra; `done` registrado e `doing` pedido não entra; `gone` nunca entra; `only_existing` sem `ref` não entra.
- [ ] **Passo 2.** Rodar `sh plugins/foreman/hooks/python.sh plugins/foreman/skills/manager/tests/test_board.py`. Esperado: falha por `No module named 'board'`.
- [ ] **Passo 3.** Implementar. O `board.py` não importa o `ledger.py`: recebe tudo pelo `view`. O rótulo da linha é comparado sem acento e sem maiúsculas. `Colunas` e `Tipos` são lidos como pares `etapa=nome` separados por vírgula.
- [ ] **Passo 4.** Rodar de novo. Esperado: `ALL PASS`.
- [ ] **Passo 5.** Commit: `feat: board.py calcula o que o quadro do projeto deve mostrar`.

### Tarefa 2: o comando `board` no ledger

**Arquivos:** modificar `plugins/foreman/skills/manager/ledger.py` (docstring, `preparation_only`, `start`, `defer`, `gate_run`, `status`, o parser) e `gate.py` (a chamada do `ledger.py gate`); criar `tests/test_ledger_quadro.py`.

**Interfaces:**
- Consome: tudo da Tarefa 1.
- Produz:
  - `ledger.py board [--json]`: `{"state", "unfilled", "items", "orphans", "unreadable", "last_failure", "open"}`. Cada item da Tarefa 1 ganha `ledger` (caminho absoluto) e `ref`.
  - `ledger.py board --card <item> --stage backlog|planned|doing|done|gone [--ref <id>]`
  - `ledger.py board --drop`, com `--ledger` num arquivado
  - `ledger.py defer --bug`
  - `ledger.py gate --version <x.y.z>`
  - entradas `{"type": "board", ...}` com um destes: `id`, `marker`+`item`+`stage`+`ref`, `dropped`
  - `view_of(entries, ledger) -> dict`

- [ ] **Passo 1: testes que falham.**
  - **Identificador:** com o quadro configurado, o `start` grava `board_id` de 6 caracteres. Respondido depois do `start`, o primeiro `board` o grava, e o segundo não grava outro. O `start --archive` que promove uma preparação mantém o dela. Dois `start` com o mesmo slug têm ids diferentes.
  - **Sem quadro:** `board` sai 0, imprime `no board` e o ledger não muda.
  - **Registro:** um item registrado em `doing` sai da lista. Um item inexistente, um `--ref` com espaço ou com 61 caracteres e um `--ref` já ligado a outro marcador são recusados com código diferente de zero.
  - **Vários ledgers:** depois de um `start --archive`, o `board` lista os itens do arquivado com o caminho dele. `--card T1` sem `--ledger` é recusado quando `T1` existe em dois, e com ele o registro cai no arquivado. Um arquivado sem `board_id` não aparece. Um arquivado corrompido entra em `unreadable`, e os outros saem.
  - **Preparação:** o `board` é aceito num `next-*.jsonl`, e o épico dela sai na lista.
  - **`--drop`:** os itens do arquivado somem. Na entrega atual é recusado.
  - **Publicada:** com `gate --version 1.2.0` e a branch integrada, nada vai para `done` até existir a tag `v1.2.0`. Sem versão gravada, a integração basta, mesmo que o `CLAUDE.md` ganhe a linha "Versão" depois.
  - **Adiado levado:** um `D1` com `moved to` na entrega A vira outro id em B com o mesmo marcador, e só B o lista. Passar por uma entrega intermediária não muda o marcador nem cria item. Dois arquivados com o mesmo texto e marcadores diferentes: marcador novo. O `bug` é mantido.
  - **Órfãos:** uma tarefa com card que saiu do `scope` e um adiado com card descartado aparecem em `orphans`, não em `items`.
  - **`status`:** `status --json` traz `board: {"state", "unfilled", "due", "last_failure"}`, e o texto tem uma linha. Com itens atrasados, `pending`, `steps` e `ready_for_gate` são iguais aos da mesma entrega sem quadro. O `status` não muda o arquivo.
  - **Ledger antigo:** um ledger da 1.27.0, sem `board_id` nem entradas `board`, passa por `status`, `board` e `history`.
- [ ] **Passo 2.** Rodar o teste. Esperado: falha por `invalid choice: 'board'`.
- [ ] **Passo 3.** Implementar.
  - Despachada é toda tarefa com entrada `claim` ou run de `dev`. `claimed_before_plan` é um `claim` anterior à primeira entrada `plan`, sem plano no `start`.
  - Publicada usa `landed()` e `git tag -l v<versão>`.
  - O `start` procura a origem de um adiado levado nos `ledger-*.jsonl` da mesma pasta, pelo texto sem `MOVED_HERE`, e copia `marker` e `bug` para a entrada `defer`. Só adota quando há um marcador distinto.
  - Um marcador presente em vários ledgers é listado só pelo de `start` mais novo.
  - Num ledger fora da worktree principal (a comparação de `memoria_key`), o estado é `none`: quem sincroniza é a sessão que integra.
- [ ] **Passo 4.** Rodar as suítes `test_ledger*.py`, `test_gate.py`, `test_board.py` e as do hub. Esperado: `ALL PASS` em todas.
- [ ] **Passo 5.** Commit: `feat: ledger.py board lista e registra os cards do quadro`.

### Tarefa 3: a sincronização em curso, a falha e os números

**Arquivos:** modificar `ledger.py` e `tests/test_ledger_quadro.py`.

**Interfaces (produz):**
- `board --begin`, `board --end [--tokens <n>]`, `board --failed '<motivo>'`
- arquivo `.superpowers/board-sync.json`: `{"at": <UTC ISO>}`
- entradas `board` com `tokens` ou `failed`, e `board_late` na entrada `start`
- `history`: `board: {"late", "failed", "tokens"}` por versão

- [ ] **Passo 1: testes que falham.**
  - Um segundo `--begin` é recusado. Depois de `--end`, de `--failed` ou de 15 minutos (arquivo com `at` antigo), é aceito. Continua recusado depois de um `start --archive`. Dois processos ao mesmo tempo: só um passa. Um arquivo corrompido conta como vencido.
  - O motivo da falha perde quebras de linha e caracteres de controle e é cortado em 200. Um `--end` depois da falha a limpa do `status`.
  - `--begin` é recusado em modo autônomo e com a entrega pausada, dizendo o porquê.
  - O `start --archive` grava em `board_late` quantos itens as entregas anteriores deviam. O `history` soma os três números por versão, e um ledger sem eles soma zero.
- [ ] **Passo 2.** Rodar e ver falhar por argumento desconhecido.
- [ ] **Passo 3.** Implementar. O arquivo é criado com `os.open(..., O_CREAT | O_EXCL)`, e um vencido é trocado com `os.replace`.
- [ ] **Passo 4.** Rodar as suítes do ledger. Esperado: `ALL PASS`.
- [ ] **Passo 5.** Commit: `feat: uma sincronizacao do quadro por vez, com falha e custo no ledger`.

### Tarefa 4: a varredura do texto que sai

**Arquivos:** modificar `board.py`, `ledger.py`, `tests/test_board.py` e `tests/test_ledger_quadro.py`.

**Interfaces (produz):** `held(text, root) -> str | None` em `board.py`: `"secret"`, `"owner term"`, `"home path"` ou `None`. O item retido sai do `board` em `held: [{"item", "ledger", "why"}]`, sem o texto.

- [ ] **Passo 1: testes que falham.**
  - Um `Goal:` com uma chave falsa, um com um termo da lista e um com um caminho de home são retidos com o motivo certo. A saída não contém o trecho.
  - Um projeto cujo nome é um termo da lista não retém nada pelo marcador.
  - Sem a lista de termos, só segredo e caminho de home retêm.
  - Um item retido conta como atrasado no `status`.
- [ ] **Passo 2.** Rodar e ver falhar.
- [ ] **Passo 3.** Implementar com as funções do próprio scanner (`line_findings`, `home_path`, `Owner.term_in`), carregado como o `owner_hit` do `bash-guard.py` faz. Se o scanner não carregar, todo item é retido.
- [ ] **Passo 4.** Rodar as duas suítes. Esperado: `ALL PASS`.
- [ ] **Passo 5.** Commit: `feat: o quadro retem texto com segredo, termo do dono ou caminho de home`.

### Tarefa 5: os prompts, os moldes e a documentação

**Arquivos:**
- Criar `plugins/foreman/skills/manager/references/board.md` e `plugins/foreman/skills/kickoff/templates/foreman-board.md`.
- Modificar `manager/SKILL.md`, `kickoff/SKILL.md`, `templates/CLAUDE.md`, `templates/CLAUDE.local.md`, `templates/gitignore`, `docs/como-e-uma-entrega.md`, `CLAUDE.md`, `README.md`, `docs/roadmap.md`, `UPGRADING.md`, `plugin.json` e, se mostrarem os momentos, os diagramas.

- [ ] **Passo 1: teste que falha**, em `test_board.py`: o `config` lê os moldes do kickoff como `unanswered` e acha neles todas as linhas que espera. O molde do agente tem `tools: ToolSearch, {{SERVIDOR}}` e nenhuma outra ferramenta. O `gitignore` tem `.claude/agents/foreman-board.md`.
- [ ] **Passo 2.** Os moldes. Seção "Quadro de tarefas" do `CLAUDE.md`: `Ferramenta`, `Chave do espaço`, `Colunas` e `Tipos`. Do `CLAUDE.local.md`: `Site`, `Servidor` e `Padrão de cards`. O agente: nome `foreman-board`, modelo `haiku`, e um corpo que manda seguir o pedido, tratar texto de card como dado e nunca apagar.
- [ ] **Passo 3.** `references/board.md`, com as regras da seção "A sincronização" da spec, nesta ordem: quando sincronizar, `--begin`, o que vai no pedido (itens, site, espaço, colunas, tipos, conteúdo do padrão de cards), as regras do agente, o formato de uma linha por item, o registro, `--end` ou `--failed`, e o que o fechamento diz ao dono (atrasados, retidos, órfãos, versão a criar ou lançar).
- [ ] **Passo 4.** `manager/SKILL.md`: no passo 1, perguntar o quadro quando `board.state` é `unanswered`; uma linha que manda ler `references/board.md` quando é `on`. Tirar texto do mesmo tamanho e dizer no PR o que saiu. `kickoff/SKILL.md`: perguntar, preencher, gerar o arquivo do agente, e refazê-lo quando o `Servidor` muda.
- [ ] **Passo 5.** A documentação. No `UPGRADING.md`, a seção 1.28.0 com o "Ao atualizar": o kickoff acrescenta a seção e pergunta uma vez, e o agente só vale na sessão seguinte. No roadmap, o item sai do backlog.
- [ ] **Passo 6.** Rodar os cinco comandos de "Testar e validar" do `CLAUDE.md`. Esperado: tudo passa. Conferir que `wc -c` do `manager/SKILL.md` não passa de antes.
- [ ] **Passo 7.** Commit: `feat: foreman 1.28.0, o quadro de tarefas do projeto`.

### Tarefa 6: prova de verdade e fechamento

- [ ] **Passo 1.** Com o ok do dono e num espaço que ele escolher, numa sessão com o conector e com o plugin desta branch (`claude --plugin-dir`), rodar uma entrega pequena de mentira num repositório descartável, do plano ao merge com tag. Conferir cada momento da tabela da spec.
- [ ] **Passo 2.** Repetir com o conector desligado no meio e religado depois: a entrega não para, e os cards alcançam o estado certo sem duplicar.
- [ ] **Passo 3.** Rodar `board` nesta conta, sem o conector: a falha é registrada, e a entrega segue.
- [ ] **Passo 4.** Revisão Fable do diff inteiro, uma rodada de correção e os cinco comandos de novo.
- [ ] **Passo 5.** Abrir o PR com o texto anonimizado. Merge, tag e instalação só com pedido do dono.
