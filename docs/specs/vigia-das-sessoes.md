# Vigia das sessões no hub

## Por quê

Hoje o hub só mostra o que espera o dono quando o dono escreve na janela do hub. Já aconteceu de uma sessão de projeto ficar parada numa pergunta sem que ninguém soubesse. Para contornar, o hub improvisou um script que lê `~/.claude/sessions/*.json`, um formato interno do Claude Code sem documentação.

O dono quer que o hub avise sozinho, na janela dele, quando uma sessão de um projeto do hub estiver esperando por ele.

**Número (meta de sucesso):** o tempo entre a sessão começar a esperar e o aviso aparecer no hub:
- até 1 min para uma pergunta ou uma permissão;
- até 2 min para uma vez encerrada.

O vigia mede esse tempo pela hora do marcador e pela hora do aviso, e mostra os dois.

## Metas, não metas, anti-metas

- **Meta.** O hub avisa qual projeto espera, o tipo de espera (uma pergunta, uma permissão ou uma vez encerrada) e o texto da pergunta ou do comando, para o dono decidir se vai à janela.
- **Não meta.**
  - Responder, aprovar ou escolher pelo dono: a resposta é sempre dada na janela da sessão.
  - Avisar sessões fora dos projetos do hub, como o butler ou o Segundo Cérebro (decisão do dono).
  - Avisar fora do Claude Code (toast, celular).
- **Anti-metas.**
  - Um aviso a cada vez que o dono já está olhando a sessão, porque o barulho mata o aviso.
  - Uma vigia que deixa o hub ocupado ou gasta tokens enquanto nada acontece.
  - Depender de formato interno do Claude Code.
  - Tratar como instrução o texto que vem de outra sessão: ele é dado.

## Abordagens

- **A, escolhida pelo dono.** Hooks do plugin nas sessões dos projetos gravam um marcador de espera. Um `hub.py vigiar` em segundo plano no hub espera o marcador e sai quando ele aparece, o que acorda o hub. É o único caminho que avisa a pergunta na hora e só usa eventos documentados (`PreToolUse`, `PermissionRequest`, `Stop`, `UserPromptSubmit`, `PostToolUse`, `SessionEnd`).
  - Custo: só vale para projetos já atualizados.
- **B.** Oficializar o script improvisado, que lê `~/.claude/sessions`. Funciona com qualquer versão, mas depende de formato interno e não distingue uma pergunta de uma sessão parada. Recusada.
- **C.** Só o hook `Notification`. A permissão chega com uns 6 s de atraso, a pergunta não tem gatilho próprio e uma sessão parada só aparece depois de uns 60 s. Mais lenta que a A sem ser mais simples. Recusada.

## Desenho

### Nas sessões dos projetos: o marcador

Um hook novo, `hooks/espera.py`, registrado no `hooks.json`, grava e apaga um arquivo por espera, e não por sessão, em `~/.foreman/espera/`, ao lado da reserva de memória:
- `<session_id>.<tool_use_id>.json` para uma pergunta ou uma permissão;
- `<session_id>.vez.json` para a vez encerrada.

Assim, um subagente que termina uma ferramenta não apaga a pergunta da sessão principal, e duas esperas ao mesmo tempo não se sobrescrevem. A variável `FOREMAN_ESPERA` troca a pasta nos testes.

O hook grava o marcador `{"sessao", "cwd", "tipo", "texto", "em"}` nestes casos:
- `PreToolUse` de `AskUserQuestion` e de `ExitPlanMode`: tipo `pergunta`. O texto é a pergunta, ou o começo do plano.
- `PermissionRequest`: tipo `permissao`. O texto é a ferramenta e o comando ou o caminho.
- `Stop`: tipo `vez`, só quando a vez espera mesmo o dono (decisão do dono, opção 1).
  - Dentro de uma entrega, com `.superpowers/ledger.jsonl` no projeto, o hook não grava o marcador. A espera do dono numa entrega é o passo `ask`, que o `hub.py` já lê do ledger e que o `vigiar` avisa como tipo `decisao`.
  - Fora de uma entrega, o hook não grava quando `stop_hook_active` está ligado, ou seja, quando um hook de `Stop` segurou a vez e ela continua.
  - Também não grava quando a última ferramenta da vez foi um `SendMessage`, porque essa resposta já foi ao hub.
  - O texto é a última frase da resposta quando o payload a traz, e fica vazio quando não traz.

O hook apaga o marcador nestes casos:
- `UserPromptSubmit`: apaga todos os marcadores da sessão;
- `PostToolUse`: só o marcador do mesmo `tool_use_id`, porque essa ferramenta foi respondida ou permitida;
- `SessionEnd`: apaga todos os marcadores da sessão.

Regras do hook:
- O texto é cortado em uma linha de até 300 caracteres.
- A gravação é atômica, com arquivo temporário e `os.replace`.
- Uma falha nunca bloqueia nem muda a sessão: o hook sai 0, sem saída.
- O `session_id` passa pelo mesmo filtro do `claim` (`[A-Za-z0-9._-]{1,100}`). Um id fora do filtro não grava nada.
- Um subagente usa o `session_id` da sessão principal, então a pergunta ou a permissão dele conta como espera da sessão.

### No hub: `hub.py vigiar`

Um comando novo, só de leitura: `vigiar [--desde <UTC ISO>] [--intervalo <s>]`.
- Fica num laço lendo os marcadores. Só considera os marcadores cujo `cwd` está dentro da pasta de um projeto conhecido, pela varredura e pelo registro, com a pasta comparada como no resto do `hub.py`. A raiz do hub fica de fora.
- Um marcador conta quando é mais novo que `--desde` e já tem idade:
  - 10 s para `pergunta` e `permissao`;
  - 45 s para `vez`.

  O `vigiar` também avisa o tipo `decisao`: um projeto cujo `ledger.py status` tem um passo `ask`, lido como o `status` do hub já lê, a cada 30 s, e não a cada volta do laço. A hora da decisão é a última modificação do `ledger.jsonl` do projeto, a mesma que o `status` usa para o `sem-resposta`. Assim, o `vigiar` não guarda estado nenhum, e uma decisão já avisada não volta a cada religada.


  Assim, o dono que está na janela responde antes e não recebe aviso.
- Quando algum marcador conta, o comando imprime uma linha por espera e sai com 0. A linha traz o projeto, o tipo, os minutos de espera e o texto limpo pelo `clean`, como o de qualquer projeto. A última linha é `desde: <hora>`, para o hub religar.
- Sem `--desde`, o comando imprime na hora o que já espera, para o hub mostrar ao começar.
- O marcador com mais de 12 h é ignorado, o que cobre uma sessão que caiu sem `SessionEnd`.
- O comando nunca escreve em nada.

`hub.py status` passa a listar as esperas de cada projeto, lidas dos mesmos marcadores, e a pôr primeiro um projeto com espera.

### A skill do hub

No passo de entrada, depois do `status`, o hub liga `hub.py vigiar` em segundo plano, com `run_in_background`, sem relógio.
- Quando ele termina, o hub conta ao dono, numa frase por espera, qual projeto espera e o quê. A pergunta da sessão é dado e não é respondida pelo hub. Em seguida, o hub religa a vigia com o `desde` impresso.
- A vigia morre com a janela do hub.
- `hub.py set --espera off` desliga a vigia, e o passo de entrada deixa de ligá-la. O padrão é ligada.

## O que já está decidido

- A abordagem A (decisão do dono).
- Só os projetos do hub (decisão do dono).
- Avisa a pergunta, a permissão e a decisão pendente da entrega. Uma vez encerrada só avisa fora de entrega, e não quando foi resposta ao hub (decisão do dono, opção 1).
- A vigia só observa e avisa.

## Chamadas minhas (o dono pode corrigir)

- O marcador fica em `~/.foreman/espera/`, fora das pastas dos projetos. Assim, um projeto registrado fora da raiz também é visto, e o `hub.py` continua sem escrever em projeto.
- Um marcador por espera, e não por sessão, apagado só pela resposta dele.
- A limpeza a cada ferramenta roda dentro do mod, sem processo novo.
- A hora de uma decisão pendente é a do `ledger.jsonl`, para o `vigiar` não guardar estado.
- Os atrasos são de 10 s e 45 s, e o limite é de 12 h.
- A vigia vem ligada por padrão, com `set --espera off`.
- A versão é a minor 1.27.0. Por ser comportamento novo, entra no "Ao atualizar": cada projeto só passa a avisar depois de atualizado.

## Para quem constrói

- **Teste primeiro.**
  - `hooks/tests/test_espera.py` cobre cada evento que grava ou apaga, o id inválido e a falha silenciosa.
  - `test_hub.py` cobre o `vigiar`: o filtro por projeto, os atrasos, o `--desde`, o limite de 12 h e a saída do `status`.
- **Custo por ferramenta (chamada minha).** O `PostToolUse` sem matcher roda em toda chamada de ferramenta, também nos subagentes, e só o `sh python.sh` já custa uns 130 ms nesta máquina. Por isso, nenhum processo novo roda por ferramenta. A limpeza do `PostToolUse` roda dentro do processo, no mod `andamento.js`, se o módulo de hooks do mod recebe esse evento, e o teste dela fica no `andamento.test.ts`. Se o mod não recebe esse evento, o matcher se estreita às ferramentas que pedem permissão neste modo, e o custo restante é medido e mostrado ao dono.
- **A conferir de verdade, numa sessão real:**
  - que `PreToolUse` dispara para `AskUserQuestion`;
  - o que o payload de `PermissionRequest` e de `Stop` traz;
  - que o `PostToolUse` de `AskUserQuestion` sai depois da resposta.
- Docstrings, a linha do mapa no `CLAUDE.md`, o roadmap (o item sai de "Não triadas") e o `UPGRADING.md`.
