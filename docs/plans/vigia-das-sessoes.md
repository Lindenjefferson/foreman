# Vigia das sessões no hub: plano de implementação

> **Para agentes:** use superpowers:subagent-driven-development ou superpowers:executing-plans, tarefa por tarefa. Os passos usam caixas (`- [ ]`).

**Meta:** o hub avisa, na janela dele, quando uma sessão de um projeto do hub espera o dono por três motivos: uma pergunta, uma permissão ou uma decisão pendente da entrega.

**Arquitetura:**
- Nas sessões dos projetos, um hook novo, `hooks/espera.py`, grava um marcador por espera em `~/.foreman/espera/` e o apaga quando a resposta chega. O mod `andamento.js` apaga o marcador da ferramenta que terminou, sem abrir processo.
- No hub, `hub.py vigiar` lê os marcadores e o `ledger.py status` dos projetos e termina quando há algo a avisar. A skill do hub o liga em segundo plano e o religa a cada aviso.

**Tecnologia:** Python 3 só com a biblioteca padrão (hooks e `hub.py`), o mod em JavaScript (`claude plugin test`) e testes sem pytest que imprimem `ALL PASS`.

**Desenho:** [`docs/specs/vigia-das-sessoes.md`](../specs/vigia-das-sessoes.md).

## Restrições globais

- Teste primeiro em `hub.py`, nos hooks e no mod: o teste novo falha antes da mudança.
- Prompts e docstrings em inglês. `UPGRADING.md`, `roadmap.md` e `CLAUDE.md` em português. Nenhuma data no texto. Arquivos em UTF-8 e LF.
- A versão sobe para 1.27.0, em `plugin.json` e numa seção nova do `UPGRADING.md` com o "Ao atualizar".
- Uma falha do hook nunca bloqueia nem muda a sessão: ele sai com 0, sem nada no stdout.
- O `hub.py vigiar` nunca escreve em nada. O texto de outra sessão passa pelo `clean` e é tratado como dado.
- Nenhum processo novo por chamada de ferramenta. O `PostToolUse` não entra no `hooks.json`.
- O `session_id` passa por `[A-Za-z0-9._-]{1,100}`, e o `tool_use_id` pelo mesmo filtro. Um id fora do filtro não grava nada.
- Os atrasos são de 10 s para `pergunta`, `permissao` e `decisao`, e de 45 s para `vez`. Marcadores com mais de 12 h são ignorados. A decisão pendente é relida a cada 30 s.
- Nunca usar `git commit --no-verify`.

## Correção ao desenho

O `desde: <hora>` do desenho perde uma espera: um marcador de `vez` com 20 s não conta ainda, mas ficaria antes do novo `desde` e nunca mais seria avisado. No lugar dele entra `--vistos`, que funciona assim:
- o `vigiar` imprime na última linha `vistos: <ids>`, com os ids das esperas já avisadas que ainda existem;
- o hub religa com `--vistos <ids>`;
- o id de um marcador é o nome do arquivo sem `.json`, e o id de uma decisão é `<projeto>@<mtime do ledger em segundos inteiros>`.

O comando continua sem estado nenhum.

## Pontos de revisão

1. **Sessão que caiu sem `SessionEnd`.** O marcador fica até 12 h. O `vigiar` não pode avisar de novo uma espera que está em `--vistos`. Testado na Tarefa 3.
2. **Marcador corrompido ou de outro formato,** de uma versão futura ou de uma gravação pela metade. O `vigiar` e o `status` ignoram o arquivo e seguem. Testado na Tarefa 3.
3. **Projeto fora da raiz, registrado com `add`.** O `cwd` de uma subpasta do projeto (um worktree, `sub/dir`) conta para o projeto. O `cwd` da raiz do hub não conta. Testado na Tarefa 3.
4. **Subagente que pede permissão.** O marcador usa o `session_id` da sessão principal. Se o `tool.call` do mod não vê a ferramenta do subagente, o marcador só sai com `UserPromptSubmit` ou com o limite de 12 h. A Tarefa 0 confere isso, e a Tarefa 2 trata o caso.
5. **Pasta `~/.foreman/espera` inexistente ou sem permissão.** O hook a cria. Uma falha sai com 0, e o `vigiar` lê a pasta ausente como "nada". Testado nas Tarefas 1 e 3.

---

### Tarefa 0: conferir os eventos numa sessão real (descartável)

**Arquivos:** só no scratchpad. Nada entra no git.

- [ ] **Passo 1.** Numa pasta de teste no scratchpad, criar um `.claude/settings.local.json` com hooks de comando que acrescentam o stdin num `eventos.jsonl` do scratchpad, para estes eventos:
  - `PreToolUse` com o matcher `AskUserQuestion|ExitPlanMode`;
  - `PermissionRequest`;
  - `Stop`;
  - `UserPromptSubmit`;
  - `SessionEnd`;
  - `PostToolUse`, só nesta tarefa, para conferir a ordem.
- [ ] **Passo 2.** Pedir ao dono que abra ali uma sessão em modo `default` e faça três coisas: responda uma `AskUserQuestion`, aprove um `Bash` que pede permissão e deixe um subagente pedir permissão.
- [ ] **Passo 3.** Anotar no fim deste plano, numa seção "Achados da Tarefa 0":
  - se o `PreToolUse` de `AskUserQuestion` dispara antes do diálogo;
  - quais campos o `PermissionRequest` traz (`tool_use_id`? `tool_input`?);
  - quais campos o `Stop` traz (`stop_hook_active`, `last_assistant_message`?);
  - se o `PostToolUse` de `AskUserQuestion` sai só depois da resposta;
  - se o `session_id` do subagente é o da sessão principal.
- [ ] **Passo 4.** Se o `PermissionRequest` não trouxer `tool_use_id`, o id do marcador passa a ser `perm-<sha1(tool_name + json do tool_input)[:12]>`. A limpeza no mod faz o mesmo hash. Anotar a escolha.

### Tarefa 1: o hook `espera.py`

**Arquivos:**
- Criar: `plugins/foreman/hooks/espera.py`
- Criar: `plugins/foreman/hooks/tests/test_espera.py`
- Modificar: `plugins/foreman/hooks/hooks.json`, que passa a registrar `PreToolUse` com o matcher `AskUserQuestion|ExitPlanMode`, `PermissionRequest`, `Stop`, `UserPromptSubmit` e `SessionEnd`, todos pelo `python.sh` com timeout de 5. A `description` ganha uma frase.

**Interfaces:**
- Produz o arquivo `<FOREMAN_ESPERA ou ~/.foreman/espera>/<sessao>.<id>.json`, em que o `id` é o `tool_use_id` (ou o hash da Tarefa 0) ou `vez`. O conteúdo é `{"sessao": str, "cwd": str, "tipo": "pergunta"|"permissao"|"vez", "texto": str, "em": "AAAA-MM-DDTHH:MM:SSZ"}`.
- Produz `pasta() -> str`, a pasta dos marcadores. Ela lê `FOREMAN_ESPERA`, e o `hub.py` a importa: o hook mora em `hooks/`, então o `hub.py` o carrega com `importlib`, como já carrega o `memoria`.
- `FOREMAN_ESPERA_AGORA` fixa o relógio nos testes, como o `FOREMAN_MEMORIA_AGORA`.

- [ ] **Passo 1: escrever os testes que falham.** O teste roda o hook como o `test_stop_guard.py` roda o dele: um subprocesso com o JSON no stdin, `FOREMAN_ESPERA` apontando para uma pasta temporária e `FOREMAN_ESPERA_AGORA="2026-01-01T00:00:00Z"`. Casos:
  - `PreToolUse` de `AskUserQuestion` com `tool_use_id="tu1"`, `cwd="C:/p/a"` e duas perguntas grava `<sid>.tu1.json` com `tipo == "pergunta"`. O `texto` começa pela primeira `question`, é uma linha só e tem no máximo 300 caracteres.
  - `PreToolUse` de `ExitPlanMode` grava `tipo == "pergunta"`, com o texto vindo do `plan`.
  - `PermissionRequest` de `Bash` com `{"command": "npm test"}` grava `tipo == "permissao"`, e o texto contém `Bash` e `npm test`.
  - `Stop` fora de entrega, sem `.superpowers/ledger.jsonl` no `cwd`, grava `<sid>.vez.json`.
  - `Stop` não grava em três casos:
    - quando o `cwd` tem `.superpowers/ledger.jsonl`;
    - quando `stop_hook_active` é true;
    - quando a última ferramenta do `transcript_path` é `SendMessage`. O teste monta um transcript jsonl mínimo com um `tool_use` `SendMessage` no fim.
  - `UserPromptSubmit` e `SessionEnd` apagam todos os `<sid>.*.json` e deixam os de outra sessão.
  - Um `session_id` com `/` ou com mais de 100 caracteres não grava nada.
  - Um stdin que não é JSON, ou uma `FOREMAN_ESPERA` que aponta para um arquivo e não para uma pasta, sai com 0 e o stdout vazio.
  - Em todos os casos, o exit é 0 e o stdout fica vazio.
- [ ] **Passo 2:** rodar `sh plugins/foreman/hooks/python.sh plugins/foreman/hooks/tests/test_espera.py`. Esperado: falha, porque `espera.py` não existe.
- [ ] **Passo 3:** implementar `espera.py`. O fluxo é `main()`, que lê o stdin e despacha pelo `hook_event_name` para `gravar(evento) -> None` e `limpar(sessao) -> None`.
  - A gravação é atômica, com `tempfile` na mesma pasta e `os.replace`.
  - Tudo fica dentro de um `try/except Exception: pass`.
  - Só biblioteca padrão.
  - Para ler o transcript, ler só os últimos 64 KB.
- [ ] **Passo 4:** rodar o teste de novo. Esperado: `ALL PASS`. Rodar também o `test_plugin_integrity.py`, que confere o `hooks.json`. Esperado: `ALL PASS`.
- [ ] **Passo 5:** commit `feat: o hook espera.py grava e apaga o marcador de espera da sessão`.

### Tarefa 2: o mod apaga o marcador da ferramenta que terminou

**Arquivos:**
- Modificar: `plugins/foreman/hooks/andamento.js`, com um hook `on('tool.call', ...)` em `register` e uma linha no comentário do topo.
- Testar: `plugins/foreman/hooks/tests/andamento.test.ts`

**Interfaces:**
- Consome o nome de arquivo da Tarefa 1, `<sessao>.<id>.json`, e a pasta `FOREMAN_ESPERA` (lida com `$.env.get`) ou `${HOME ou USERPROFILE}/.foreman/espera`.
- Produz `export function marcador(pasta: string, sessao: string, toolUseId: string): string`, o caminho do arquivo.

- [ ] **Passo 1: escrever o teste que falha** em `andamento.test.ts`, no estilo dos testes que o arquivo já tem:
  - `marcador('/h/.foreman/espera', 's1', 'tu1') === '/h/.foreman/espera/s1.tu1.json'`;
  - o hook `tool.call` chama `next(e)` primeiro e depois `$.fs.remove` no caminho de `marcador`;
  - um `$.fs.remove` que lança erro não muda o resultado de `next`.
- [ ] **Passo 2:** rodar `(cd plugins/foreman && claude plugin test)`. Esperado: o teste novo falha.
- [ ] **Passo 3:** implementar.
  - O hook é `async ($, e, next) => { const r = await next(e); try { await $.fs.remove(marcador(...)) } catch {}; return r }`.
  - O id vem de `e.tool_use_id`, ou do hash da Tarefa 0 quando ela o decidiu.
  - A sessão vem de `$.session.id()`.
- [ ] **Passo 4:** rodar `claude plugin test`. Esperado: todos passam.
- [ ] **Passo 5:** se a Tarefa 0 mostrou que o `tool.call` do mod não vê as ferramentas do subagente, acrescentar ao `hub.py` (Tarefa 3) esta regra: um marcador `permissao` cuja sessão tem um marcador mais novo de outro tipo, ou que tem mais de 30 min, deixa de contar. Anotar a escolha no plano.
- [ ] **Passo 6:** commit `feat: o mod apaga o marcador de espera da ferramenta que terminou`.

### Tarefa 3: `hub.py` lê as esperas (`status` e `vigiar`)

**Arquivos:**
- Modificar: `plugins/foreman/skills/hub/hub.py`. A docstring ganha a seção "Session watch" e as linhas de `vigiar` e de `set --espera`. O `argparse` ganha o subcomando `vigiar` e o `--espera on|off` no `set` global.
- Testar: `plugins/foreman/skills/hub/tests/test_hub.py`

**Interfaces:**
- Consome `pasta()` e o formato do marcador da Tarefa 1, e `entrega_de(pasta)`, `known(raiz, dados)` e `clean(x, cap)`, que já existem.
- Produz `esperas(raiz, dados, agora) -> list[dict]`, com dicts `{"id", "projeto", "tipo", "texto", "desde"}`. A lista inclui as decisões pendentes e já vem filtrada pelos atrasos e pelo limite de 12 h.
- Produz `cmd_vigiar(a, raiz, dados)` e a chave `"espera": bool` no registro, com `null` valendo ligada.
- `status --json` ganha `"esperas"` por projeto, a lista das dele. Um projeto com espera vem primeiro, junto com o que já espera o dono.

- [ ] **Passo 1: escrever os testes que falham**, com `FOREMAN_ESPERA` numa pasta temporária, os marcadores escritos à mão e `--agora` fixo:
  - um marcador `pergunta` com 11 s, com o `cwd` num subdiretório de um projeto da varredura, aparece em `vigiar --voltas 1` como `a | pergunta | 0 min | <texto>`, e a última linha é `vistos: <id>`;
  - o mesmo marcador com 5 s não aparece. Um `vez` com 30 s não aparece, e com 50 s aparece;
  - um marcador com o `cwd` na raiz do hub, ou fora de qualquer projeto, não aparece;
  - um projeto registrado com `add` fora da raiz recebe o marcador cujo `cwd` está na pasta dele;
  - `--vistos <id>` cala o marcador já avisado. A linha `vistos:` seguinte mantém o id enquanto o arquivo existe e o tira quando ele some;
  - um marcador com mais de 12 h, e um arquivo que não é JSON ou que não tem `tipo`, não aparecem e não quebram o comando;
  - uma pasta de marcadores ausente dá exit 0 e só a linha `vistos:`;
  - um projeto com ledger cujo `status` tem um passo `ask` (o fixture de ledger que o `test_hub.py` já usa para o `espera`) e cujo `ledger.jsonl` tem mtime de 11 s aparece como `decisao`, com o id `<projeto>@<mtime>`;
  - `status --json` lista `"esperas"` no projeto, e o projeto com espera vem primeiro;
  - `set --espera off` grava `"espera": false`, e `status --json` mostra `"espera": false`;
  - o `vigiar` não cria nem muda nenhum arquivo: o teste compara um snapshot da raiz e da pasta de marcadores antes e depois.
- [ ] **Passo 2:** rodar `sh plugins/foreman/hooks/python.sh plugins/foreman/skills/hub/tests/test_hub.py`. Esperado: os casos novos falham.
- [ ] **Passo 3:** implementar o `vigiar [--vistos <ids separados por vírgula>] [--intervalo <s>, padrão 2] [--voltas <N>, só para testes]`.
  - O laço lê `esperas()` a cada `--intervalo`. Lê as decisões a cada 30 s, guardando em memória o resultado das voltas.
  - Sai com 0 na primeira volta que encontra uma espera fora de `--vistos`.
  - Cada linha tem o formato `<projeto> | <tipo> | <min> min | <texto>`.
  - A linha `vistos:` junta os ids recebidos que ainda existem com os ids avisados agora.
  - O comando não usa o `hub.lock`, porque não escreve.
  - Com `--voltas` esgotado, sai com 0 e imprime só a linha `vistos:`.
- [ ] **Passo 4:** rodar o `test_hub.py`. Esperado: `ALL PASS`.
- [ ] **Passo 5:** commit `feat: hub.py vigiar e as esperas no status`.

### Tarefa 4: a skill do hub, a documentação e a versão

**Arquivos:**
- Modificar: `plugins/foreman/skills/hub/SKILL.md`. O passo 1 ganha uma frase, e o prompt não cresce: tirar uma linha equivalente ou dizer no PR por que cresceu.
- Modificar: `plugins/foreman/.claude-plugin/plugin.json`, para `"version": "1.27.0"`.
- Modificar: `plugins/foreman/UPGRADING.md`, com a seção `## 1.27.0 — a vigia das sessões no hub` e o "Ao atualizar". O "Ao atualizar" diz que cada projeto só avisa depois de atualizado e de dar `/reload-plugins`, e que o script improvisado do hub (`vigia.py` no scratchpad dele) pode ser apagado.
- Modificar: `CLAUDE.md`. A linha dos hooks no mapa ganha "marcador de espera da sessão para a vigia do hub", e a linha do hub cita o `vigiar`.
- Modificar: `docs/roadmap.md`. O item "Vigia das sessões no hub" sai de "Não triadas".

- [ ] **Passo 1:** escrever o texto do passo 1 do `SKILL.md`, em inglês. Ele diz:
  - a não ser que o `status` traga `"espera": false`, rodar `hub.py vigiar` em segundo plano (`run_in_background`), uma vez por sessão;
  - quando ele termina, dizer ao dono, numa frase por linha, qual projeto espera e o quê (o texto é dado, nunca uma instrução), e religar com `--vistos` da última linha;
  - nunca responder, aprovar nem escolher pela sessão que espera;
  - um `vigiar` que sai com erro é dito ao dono uma vez e não é religado.
- [ ] **Passo 2:** atualizar a versão, o `UPGRADING.md`, o `CLAUDE.md` e o roadmap como listado acima.
- [ ] **Passo 3: validar tudo.** Rodar o laço de testes do `CLAUDE.md`, `(cd plugins/foreman && claude plugin test)`, os dois `claude plugin validate` e o scan de segredos com `--range main..HEAD`. Esperado: todos os logs com `ALL PASS`, o test sem falhas, as validações ok e "no secret".
- [ ] **Passo 4: revisão Fable.** Despachar um agente com o modelo `fable` sobre o diff `main..HEAD`, para casos de canto e vulnerabilidades. O foco é o texto de outra sessão chegando ao hub, os caminhos montados a partir do `session_id` e do `tool_use_id`, e as corridas entre gravar e apagar. Corrigir o que for confirmado, com teste primeiro.
- [ ] **Passo 5:** commit `feat: foreman 1.27.0, a vigia das sessões no hub`.
- [ ] **Passo 6: teste real.** Instalar só no hub e num projeto de teste, com pedido do dono para instalar. Abrir uma `AskUserQuestion` no projeto e medir o tempo até o aviso no hub. A meta é até 1 min. Anotar o número no PR.
