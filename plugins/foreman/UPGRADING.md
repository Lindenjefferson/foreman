# Histórico do plugin `foreman`

O que cada versão entregou e o que muda para quem atualiza. O arquivo vai junto com cada versão instalada: a skill `atualizar` lê o **Ao atualizar** de cada versão pulada, da mais antiga para a mais nova. Termine a entrega em andamento, ou pause-a, antes de atualizar o plugin (a skill `atualizar` confere). As ideias que ainda não viraram versão estão no [roadmap](../../docs/roadmap.md); o que é major, minor e patch, no [`CLAUDE.md`](../../CLAUDE.md#versão-e-release).

O fluxo nasceu inspirado no [ECC](https://github.com/affaan-m/ecc) (o pipeline `orch-*`, o `code-reviewer` e o `verification-loop`), em versão enxuta.

## 1.29.1 — os cards mantêm o título do plano publicado

- **O quadro perdia os títulos de uma entrega já publicada** (defeito, achado num app do autor, foreman 1.29.0): o plano publicado sai do repositório, e o `ledger.py board` só o lia do disco; numa sincronização atrasada, os cards iam com o título "T1" e o épico com o slug, sem critérios. Agora o plano de uma entrega que passou pelo gate vem da tag da versão, depois do disco e, sem os dois, do commit da última execução. A tag vem primeiro porque uma entrega posterior pode escrever outro plano no mesmo caminho. Número: cards com só o id da tarefa ou o slug no título quando o plano tem título (meta 0).

**Ao atualizar:** nada muda. Um projeto que parou de sincronizar o quadro por causa desses títulos pode voltar.

## 1.29.0 — a documentação diz o que existe hoje

- **Planos e relatórios não se acumulam mais** (melhoria, decisão do dono): cada entrega deixava um plano e um relatório a mais (um projeto do autor chegou a 60 e 71), e nada os tirava. Agora fica só o relatório da última entrega: o `gate.py --report` tira, no mesmo commit, os que o `start` da entrega já tinha lido (ele os registra no ledger). O `ledger.py start` lista os planos das entregas publicadas (os que têm relatório com o mesmo slug) e quem os cita, e o `manager` os apaga no primeiro commit da branch; um plano de entrega futura fica. O que saiu continua no commit de cada versão. Número: relatórios e planos publicados por projeto depois do merge (meta 1 de cada).
- **Os adiados de uma entrega paralela não se perdem**: o `start` lia só o relatório mais novo, e o que uma entrega paralela tinha adiado ficava num relatório que ninguém lia. Agora ele lê também cada relatório que a base do mais novo não tinha, e o gate não apaga um relatório que nenhum `start` leu. Número: itens adiados sem decisão num relatório apagado (meta 0).
- **Documento sem marca do que saiu** (melhoria, decisão do dono): o molde do `CLAUDE.md` ganha a regra, no lugar da linha dos relatórios, e o gate avisa a cada linha nova do tipo "removido em <data>" ou "está no histórico do git" (fora de `docs/novidades.md`). Número: avisos desses por entrega (meta 0).

**Ao atualizar:** com o ok do dono, numa branch de documentação:
- Apagar de `docs/quality-reports/` todos os relatórios menos o último, conferindo antes que nenhum adiado dos outros ficou sem decisão. Sem esta limpeza, o gate da primeira entrega começada na 1.29.0 os apaga; numa entrega começada antes, ele não toca neles.
- Apagar de `docs/plans/` os planos das entregas publicadas, depois de levar para `docs/modulos/` ou `docs/arquitetura.md` o que ainda vale e só está neles. Procurar antes quem os cita (`git grep plans/`): um teste do projeto que lê um plano muda primeiro, e um link passa a apontar para a spec ou some.
- No `CLAUDE.md`, trocar a linha "Cada entrega aprovada pelo `gate.py` gera um relatório" pela nova do molde; no `docs/README.md`, as linhas de `plans/`, de `quality-reports/` e do **Status**.
- Tirar dos documentos as marcas do que saiu e os cadernos do que foi feito, deixando o estado atual.

## 1.28.4 — sem cobrar o heartbeat quando nada anda sem o dono

- **O `status` cobrava o heartbeat com o gate READY** (defeito, achado num projeto do autor, foreman 1.28.3, modo autônomo): o `references/autonomous.md` manda apagar o heartbeat quando nada mais anda sem o usuário, mas o `status`, e com ele o hook de início de sessão, seguia dizendo "no tick for 249 min in autonomous mode … create it if it is gone". Agora, sem nada em voo e sem nada pendente (gate READY, aprovação 2), o `status` não pede heartbeat, como já não pedia na pausa, depois de uma nota VALIDAR e diante da varredura de segurança. Número: avisos de heartbeat com o gate READY e nada em voo (meta 0).

**Ao atualizar:** nada muda.

## 1.28.3 — revisão e qa esperam as tarefas do ciclo

- **O `status` pedia reviewer e qa no meio do ciclo** (defeito, achado num projeto do autor, foreman 1.28.2, modo autônomo e uma tarefa de cada vez): com parte das tarefas do ciclo integradas, outra em voo e outras ainda por começar, o `status` dava "reviewer has not reviewed the latest changes", e o `stop-guard.py` recusava cada fim de vez (cinco seguidas) pedindo reviewer e qa, que o passo 4.2 roda uma vez só, depois das tarefas do ciclo. O `cycle_state` só olhava as execuções do ciclo, sem os claims em voo nem o `scope`. Agora, enquanto uma tarefa do ciclo está em voo, ou uma do `scope` do ciclo não começou, reviewer e qa não são passo; sem nenhuma em voo, as que não começaram viram o passo `{"step": "dev", "tasks": [...]}`, que a linha de andamento mostra. Número: fins de vez recusados pelo `stop-guard.py` com um `dev` do ciclo em voo (meta 0).

**Ao atualizar:** nada muda. O contorno usado à espera do conserto foi encerrar a vez mesmo com o aviso do `stop-guard.py`; ele não deixa rastro no projeto.

## 1.28.2 — a medida do agente começa na primeira mensagem

- **`add --from-agent` contava horas antes do despacho** (defeito, achado pela vigia em três projetos do autor, foreman 1.27.0 e 1.28.1): desde 15/12, a transcrição de um subagente abre com uma linha `attachment` carimbada no começo da sessão do manager, e o `transcript_measure` media do primeiro carimbo de qualquer linha. Uma tarefa de uns 26 min ficou com 11 473 s, e uma entrega somou 31,9 h de agentes para no máximo 7,2 h. Agora a medida começa na primeira linha com mensagem. Número: horas por agente do `history` contra o relógio da entrega (aquela tarefa passa a 1 536 s).

**Ao atualizar:** nada muda. As horas gravadas desde 15/12 pela 1.27.0 e pela 1.28.1 continuam infladas no ledger e no `history`: não comparar essas versões por horas.

## 1.28.1 — a versão da aprovação permanente e a linha de interface sem comando

- **`approve --until` aceitava uma versão inválida** (defeito, achado pela revisão da 1.28.0): `approve --until abc` gravava "standing approval up to vabc", e `2` ou `1.30` também passavam; com uma dessas, o `bash-guard.py` liberava no modo autônomo a publicação de uma entrega com o gate READY que o dono não tinha aprovado. O `ledger.py` definia `version_key` duas vezes, e a do `history` escondia a que confere o `x.y.z`. Agora as duas têm nomes diferentes, uma aprovação gravada sem `x.y.z` não aprova nada, uma versão absurda não derruba mais o guard (que, derrubado, deixava passar), e o teste de integridade recusa um script que defina a mesma função duas vezes. Número: aprovações permanentes sem `x.y.z` aceitas (meta 0).
- **"não se aplica" em "Verificação de interface" pedia um `qa --interface`** (defeito, visto na prova da 1.28.0): o `status` contava qualquer texto da linha como comando, e o gate só conta o que vem entre crases. Agora o `status` também só conta o que vem entre crases. Número: `qa --interface` pedidos por projeto sem comando de interface (meta 0).

**Ao atualizar:** um comando de "Verificação de interface" escrito sem crases deixa de ser exigido também pelo `status`, como já era no gate: pôr as crases. Um projeto que voltou a linha ao texto do molde para escapar do pedido pode escrever que não se aplica. Uma aprovação permanente gravada sem `x.y.z` precisa ser dada de novo.

## 1.28.0 — o quadro de tarefas do projeto

- **O foreman mantém os cards da entrega no quadro do projeto** (melhoria, decisão do dono, abordagem A do desenho `docs/specs/quadro-de-tarefas.md` do repositório): os cards eram criados e movidos à mão. Agora o `ledger.py board` calcula o que o quadro deveria mostrar e lista o que falta, e um agente em segundo plano, gerado em cada projeto só com as ferramentas do conector, cria e move os cards:
  - plano aprovado: o épico e um card por tarefa, em Planejado;
  - primeira tarefa de um ciclo despachada: os cards do ciclo em Fazendo; uma entrega pequena tem um card só;
  - adiado para outra entrega: um card no Backlog, Bug com `defer --bug`, e o mesmo card segue o item de entrega em entrega;
  - entrega integrada e com a tag: tudo em Feito, com a versão, que o gate passa a gravar no ledger.

  O quadro nunca entra nas pendências, nos passos nem no gate. Uma falha do conector fica registrada, e a sincronização seguinte faz o que ficou. Um card só é tocado quando leva a linha de marcador da entrega, e um texto com segredo, termo do dono ou caminho de home fica retido. Nada sai no modo autônomo. Número: cards atrasados quando a entrega seguinte começa (meta 0), que o `history` soma com as falhas e os tokens.

O prompt do kickoff cresceu um item, o que pergunta pelo quadro e gera o agente, porque é o único passo que prepara o projeto. O do manager não cresceu: saíram a explicação do heartbeat e o detalhe das linhas não preenchidas, que o próprio `status` já diz.

**Ao atualizar:** o kickoff acrescenta a seção "Quadro de tarefas" ao `CLAUDE.md` e ao `CLAUDE.local.md`, o arquivo do agente ao `.gitignore`, e pergunta uma vez se o projeto tem quadro; "não tem quadro" encerra o assunto. Com quadro, o agente `foreman-board` só vale na sessão seguinte à que o gerou. As entregas arquivadas antes disso não viram cards. Um projeto que mandava o manager mexer no quadro por uma linha do `CLAUDE.md` ou de `docs/lessons.md` pode tirá-la.

## 1.27.0 — a vigia das sessões no hub

- **O hub avisa quando uma sessão de projeto espera o dono** (melhoria, decisão do dono, abordagem A do desenho `docs/specs/vigia-das-sessoes.md` do repositório): o hub só mostrava o que esperava o dono quando ele escrevia, e uma sessão ficou parada numa pergunta sem aviso. Agora o hook novo `espera.py` grava, nas sessões dos projetos, um marcador por espera em `~/.foreman/espera/`:
  - uma pergunta (`AskUserQuestion`, `ExitPlanMode`), na hora;
  - uma permissão (`PermissionRequest`);
  - uma vez encerrada fora de entrega, que não foi resposta ao hub.

  O marcador sai com a resposta do dono (`UserPromptSubmit`), com o fim da sessão e, no mod `andamento.js`, quando a ferramenta respondida termina. A decisão pendente da entrega vem do ledger. No hub, `hub.py esperas` roda em segundo plano, só lendo, e termina quando uma espera passa de 10 s (pergunta, permissão, decisão) ou 45 s (vez encerrada). A skill do hub conta ao dono e religa com `--vistos`. O `status` lista as esperas de cada projeto. `hub.py set --esperas off` desliga a vigia. Número: minutos entre a sessão começar a esperar e o aviso no hub (meta: até 1 min para pergunta e permissão).
- **Exceção à regra de só leitura do mod** (decisão do dono): o `andamento.js` ganha um hook `tool.call` que passa a chamada sem mudar nada e só remove marcadores da pasta de espera. O teste de integridade trava exatamente essa forma. Um hook Python por ferramenta custaria uns 130 ms por chamada.

O lote passou por uma revisão Fable, que achou e esta versão já corrige:
- uma espera repetida da mesma sessão nunca era avisada de novo (o id agora leva a hora do marcador, e o que deixa de esperar sai dos vistos);
- a vez encerrada calada em qualquer projeto que já teve entrega (agora só enquanto a entrega corre, pelo ledger);
- a resposta ao hub seguida de texto avisada como espera;
- o marcador de vez que sobrava quando outro hook segurava a vez;
- o marcador que sobrava quando a chamada da ferramenta falhava;
- a decisão avisada de novo a cada escrita no ledger;
- o laço que reexecutava o `espera.py` e rodava o `ledger.py` em série a cada 30 s (agora só quando o ledger muda);
- o registro lido uma vez só;
- o `--intervalo` inválido;
- um teste de integridade que travava a grafia, e não o comportamento, do hook do mod.

O prompt da skill do hub cresceu uma linha, a do passo que liga a vigia, que é comportamento novo.

**Ao atualizar:** cada projeto só passa a avisar depois de atualizado e de um `/reload-plugins` na janela dele; um projeto numa versão anterior não grava marcador e fica fora da vigia. O hub que tinha um script improvisado de vigia em segundo plano (que lia `~/.claude/sessions`) pode pará-lo e apagá-lo: o `hub.py esperas` o substitui.
## 1.26.2 — o `fix-N` que voltou bloqueado é retomado pelo mesmo achado

- **Um `fix-N` BLOCKED fechava o FAIL que ele não consertou** (defeito, uma API do autor, foreman 1.26.1): o `reviewer` deu FAIL, o `fix-1` voltou BLOCKED sem commit, e o `claim --task fix-1 --why finding` de novo foi recusado com "no reviewer or qa FAIL is open". O projeto seguiu com `--why user`. Agora um `fix-N` BLOCKED ou NEEDS_CONTEXT não responde ao FAIL. O `claim --why finding` é aceito enquanto um FAIL do `reviewer` ou do `qa` não tiver um `fix-N` ou `cleanup` concluído depois dele, com o mesmo id ou outro, também quando uma tarefa BLOCKED esconde o passo de conserto. O `waive` deixa de ser recusado por um `dev` que voltou sem concluir. Número: `claim --why finding` recusados com FAIL aberto (meta 0).
- **"n/a" no `Interface run:` não é `--interface-skipped`** (defeito do texto, mesma API): o manager gravou com a marca quatro tarefas sem tela nem rota, e o `status` pediu um `qa --interface` a mais. A skill do manager diz agora que só "not run here" leva a marca. Segundo caso da família do item de backlog "Conserto só de documentação pede `qa --interface`". Número: `qa --interface` pedidos por tarefa sem tela (meta 0).

O prompt do manager cresceu meia linha, a regra do "n/a", que é a correção de uma leitura errada da linha existente.

O lote passou por uma revisão Fable, que achou um `claim --why finding` aceito sobre um FAIL já respondido por um `fix-N` concluído e três casos da mesma família (outro id, tarefa BLOCKED escondendo o FAIL, `waive` recusado); todos corrigidos com teste.

**Ao atualizar:** os ciclos já fechados não mudam. Num ciclo aberto com um FAIL seguido de um `fix-N` BLOCKED, o FAIL volta a aparecer no `status`, nos bloqueios do `qa` completo e no `waive`. Uma entrega que retomou um `fix-N` bloqueado com `--why user` à espera disto segue como está; a próxima usa `--why finding`.

## 1.26.1 — a conta antes de abrir pelo hub, o FAIL do `reviewer` que não fecha com o PASS de outra tarefa, o `newcomer` e o `--after-full` no `status`

- **O hub abriu uma sessão sem perguntar a conta** (defeito, relatado pelo dono pelo hub, foreman 1.26.0): numa pasta que o `hub.py` não conhecia, o hub chamou o abridor de contas da máquina direto, e depois repetiu o atalho onde o `hub.py abrir` teria recusado com `conta-needed`; a sessão abriu na conta errada e foi reaberta. Agora o `bash-guard.py`, numa sessão de hub, pergunta antes de rodar o script do abridor da máquina (o do `foreman-abrir.json`), com a conta do comando à vista, e aponta o `hub.py abrir`; ler o arquivo do script passa; a skill do hub diz que uma pasta desconhecida entra com `hub.py add` e que a conta é perguntada à parte, com a lista, nunca sugerida dentro de outra pergunta. Número: sessões abertas pelo hub na conta errada (meta 0).
- **`status` dizia "ready for gate" sem o `newcomer`** (defeito, um app do autor, foreman 1.24.2): numa minor, o gate deu NOT READY só em Newcomer, uma rodada do gate a mais (~10 min). Com o ciclo fechado e nada mais pendente, o `status` roda a mesma checagem Newcomer do gate, na árvore da entrega, e a mostra como passo `newcomer`; uma entrega já integrada não a pede, e um `CLAUDE.md` que o gate recusa fica para o gate dizer. Número: gates NOT READY só por Newcomer (meta 0).
- **Re-run de `qa` depois do `qa` completo pedido sem o `--after-full`** (defeito, uma API do autor, foreman 1.26.0): o `status` pedia "qa --interface" e o gate só lê um re-run marcado `--after-full`, então deu NOT READY em Full suite, um gate inteiro à toa. Com um `qa --full` em qualquer ciclo da entrega, como o gate o lê, o pedido do re-run diz `--after-full` e o passo traz `after_full`. Número: gates NOT READY só por Full suite com um re-run registrado (meta 0).
- **Um PASS do `reviewer` fechava o FAIL de outra tarefa** (defeito, um site do autor, foreman 1.26.0, decisão do dono): o FAIL na T3.2 seguido de um PASS na T3.3 sumia do `status`, e um Important aberto podia chegar ao gate; o `claim fix-3 --why finding` foi recusado. Agora um FAIL do `reviewer` gravado a partir da 1.26.1 só fecha com um `fix-N` ou `cleanup` depois dele, ou com uma revisão do mesmo head (um re-review, uma dispensa); o `status`, os bloqueios do `qa` completo, o "ask the user" depois de uma rodada e o `waive` leem esse FAIL aberto, e uma dispensa sob um PASS posterior guarda o head desse PASS. Um FAIL de versão anterior segue a leitura antiga, então ledgers arquivados e entregas em curso agrupam os ciclos como antes. Número: `claim --why finding` recusados com FAIL aberto (meta 0).
- **`powershell -ExecutionPolicy Bypass` escondia o comando do `bash-guard.py`** (defeito, achado pela revisão do Fable): o valor de uma opção do `powershell.exe` (`-ExecutionPolicy`, `-WindowStyle`, `-ep` e afins) era lido como o comando, então `powershell -ExecutionPolicy Bypass -Command 'git commit --no-verify'` passava sem a negação, e o abridor de contas da máquina, que roda assim, escapava da pergunta acima. Agora o valor dessas opções é pulado. Número: comandos de outro shell que o guard não lê (meta 0).
- **Linha `Versão` vazia derrubava o gate e o `status`** (defeito, mesma revisão): ``- Versão: ` ` `` dava `IndexError`; agora conta como linha ausente, como um comando vazio.
- **`gate.py --criteria T1.1` não achava `AC-T1.1-3`** (defeito, um site do autor, foreman 1.26.0): o id da tarefa com ponto agora se parte como o com hífen, sem tomar os critérios de T11 nem de T1.2. Número: `--criteria` rodados com o id reescrito (meta 0).

Revisão do Fable, em duas rodadas: o guard negava também ler o arquivo do script e tomava um interpretador do molde (`python.exe`) pelo abridor, e passou a perguntar só quando o script roda; o `newcomer` lia a pasta do ledger em vez da árvore da entrega e caía num `CLAUDE.md` com a linha Versão vazia; o `--after-full` não via um `qa --full` de ciclo anterior. No defeito do PASS do `reviewer`, a primeira correção (qualquer FAIL sem `dev` depois) travava o re-review do mesmo head e reagrupava ledgers antigos, e saiu; a que entrou fecha pelo head, vale só para FAILs gravados a partir desta versão, e a revisão seguinte pegou o `waive` aceitando dispensar um FAIL já consertado e a dispensa sob um PASS gravando o head velho.

O prompt da skill do hub trocou uma frase por duas (a pasta desconhecida e a pergunta da conta à parte): a primeira virou também checagem no `bash-guard.py`; a segunda é sobre como perguntar ao dono, o que um script não confere.

**Ao atualizar:** nada a fazer no projeto. Dois casos raros que fechavam o ciclo passam a pedir um `fix-N` ou um `waive`: um re-review que dá PASS num head diferente do FAIL sem `dev` no meio, e um conserto registrado com o id da tarefa em vez de `fix-N`. Um plano que reescreveu ids com ponto para rodar `--criteria` (`T1-1` no lugar de `T1.1`) pode voltar ao formato do plano.

## 1.26.0 — heartbeat em qualquer modo, fim da vez com revisão ou `qa` por despachar e a pergunta do modo

- **Entrega parada horas com um `dev` mudo** (defeito, achado pela vigia num projeto do autor, foreman 1.25.0, decisão do dono): fora do modo autônomo não havia heartbeat; um `dev` ficou esperando um laço dele mesmo que nunca terminava, o manager encerrou a vez com a tarefa "rodando" e nada andou por umas 5 h, até o dono perguntar. O heartbeat de 15 min passa a valer em qualquer modo enquanto há agente rodando e a vez termina sem esperar o dono (a regra saiu do `autonomous.md` para o `SKILL.md` do manager), e o `stop-guard.py` segura o fim da vez com `dev` em voo e nenhum tick nos últimos 35 min (dois batimentos, porque o job só dispara entre uma vez e outra). Número: horas entre o fim do trabalho de um agente e o `add` dele (meta: no máximo um heartbeat).
- **Fim da vez com revisão ou `qa` do ciclo por despachar** (defeito, mesma entrega): o `status` pedia um `qa` de interface, o manager leu só a última linha do `add` e encerrou a vez; o `stop-guard.py` só olhava tarefas prontas. Agora ele também segura a vez quando o ciclo espera o `reviewer` ou o `qa`, sem conserto devido antes, e a transcrição da sessão não mostra despacho desse agente depois do último run dele no ledger. Número: minutos entre o passo de `reviewer` ou `qa` aparecer no `status` e o despacho.
- **O modo é perguntado a cada entrega** (melhoria, decisão do dono): ao começar uma entrega, o manager pergunta se ela roda no modo autônomo, com o autônomo como opção recomendada, salvo quando o pedido já diz o modo. Número: entregas em modo autônomo por versão.

Revisão do Fable: seis casos do `stop-guard.py` corrigidos antes do commit (o `reviewer` que reporta antes do `qa` ainda rodando, o despacho na mesma mensagem do `add`, o tick atrasado por uma vez longa, a noite encerrada, a transcrição maior que a janela lida e a entrega já integrada).

O prompt do manager cresceu uma linha (a regra do heartbeat, que saiu do `autonomous.md`, onde ficou só o que é do modo) e uma frase no passo 1 (a pergunta do modo): nenhuma das duas um script confere sozinho, porque o job vive na sessão e a pergunta é ao dono; o que dava para conferir virou checagem no `stop-guard.py`.

**Ao atualizar:** nada a fazer no projeto. Uma entrega em andamento no modo supervisionado ganha o heartbeat na primeira vez que a sessão encerrar a vez com um `dev` rodando. Quem criou à mão um job de heartbeat fora do modo autônomo pode mantê-lo: é o mesmo.

## 1.25.0 — entrega integrada, métricas por versão e a suíte do ledger em paralelo

- **`status` de uma entrega já integrada pedia o gate** (defeito, um projeto do autor, foreman 1.23.1, decisão do dono): com a branch da entrega já na principal, o `status` dizia "next step: the gate" e listava uns 100 arquivos "mudados depois do qa completo", que eram só o que a principal recebeu depois. Agora, com o último gate READY e nenhum run depois dele, e a ponta da branch da entrega na branch de base (a do `start --base`, senão a padrão do remoto, senão `main`), local ou no `origin`, ou a branch apagada depois de um squash, o `status` dá `integrated` e abre com "start the next delivery", e o painel do mod diz "integrada em main". Uma entrega feita na própria branch de base nunca conta como integrada. E o `after_full_qa` passa a comparar o `qa` completo com o head da entrega, não com o da pasta do ledger, que pode estar na principal. Número: entregas integradas com o passo do gate ainda aberto (meta 0).
- **Ninguém comparava o número de uma regra entre entregas** (melhoria, decisão do dono): cada `start` e cada run gravam a versão do plugin (`plugin`), e o `ledger.py history [pastas ou ledgers]` soma por versão as entregas arquivadas (`ledger-*.jsonl`; a atual só quando o arquivo é dado): entregas, ciclos, rodadas de correção e achados por origem por ciclo, horas por agente e tokens. O `feedback-plugin` põe esses números ao lado dos da entrega, e a vigia os lê contra o "Número:" da versão quando uma entrega fecha. Número: regras com número comparado em duas entregas.
- **Suíte do `ledger.py` lenta demais para o teste primeiro** (melhoria, só no repositório, decisão do dono): o `test_ledger.py` levava mais de 10 min, acima do teto de um comando. Agora são seis `test_ledger*.py` por área, com o comum em `ledger_testlib.py`, e o laço do `CLAUDE.md` roda todos os arquivos em paralelo: a suíte inteira leva uns 5 min, e a de uma área, de 1 a 3. Número: minutos por rodada de teste do ledger (eram mais de 10).
- **Agente retomado sem run no meio contava as esperas** (defeito, achado pela vigia num app do autor, foreman 1.24.2): um dev entregou dois relatórios parciais e esperou o dono entre eles, e o manager o retomou sem `add` no meio; o `add --from-agent` mediu do primeiro ao último registro e gravou 11 868 s para uns 9 min de trabalho. Agora a medida tira cada espera pelo coordenador, de um `SubagentHandback` ou de um turno encerrado até a mensagem seguinte dele; a espera por uma tarefa do próprio agente em segundo plano continua contando. Número: horas por agente das tarefas retomadas sem `add` no meio (aquela passa de 3,3 h a 511 s).
- **Revisão registrada antes do `add` do dev ainda bloqueava o `qa` completo** (defeito, achado pela vigia, foreman 1.24.2): o próximo passo do `status` aceitava a revisão da ponta do dev registrada antes do `add` dele, mas a lista do que vem antes do `qa` completo dizia "the reviewer has not PASSed after the latest dev run". As duas checagens agora usam a mesma regra. Número: rodadas de reviewer à toa antes do `qa` completo (meta 0).

Revisão do Fable: cinco casos do `integrated` (entrega na própria base, gate READY antigo, commit depois do merge, squash, merge só no remoto) e quatro do `history` (entrega sem run, a atual somada a si mesma, versão que não é texto, pasta ilegível), e três da medida sem as esperas (a notificação de uma tarefa do próprio agente, a retomada que começa numa linha sem mensagem, a linha escrita fora de ordem), cada um com teste.

O prompt cresceu uma linha na vigia (ler o `history` quando uma entrega fecha), porque o comando é novo; no `feedback-plugin`, a linha das métricas troca o ledger da entrega anterior pelo `history`.

**Ao atualizar:** nada muda. As entregas de antes desta versão aparecem no `history` como `unknown`, porque não gravavam a versão.

## 1.24.2 — o aviso de disco lembra que o disco é da máquina

- **Aviso de disco culpava o projeto pelo que outro gastou** (defeito, decisão do dono; dois projetos do autor no mesmo disco, foreman 1.23.1): o espaço livre de um site caiu 23 GB numa tarde sem nenhuma execução dele, enquanto um app no mesmo disco fazia builds de publicação. O aviso mandava procurar o que a verificação do próprio site gravava fora da worktree. Agora ele diz que o espaço livre é o da máquina, para conferir antes se outro projeto cresceu, e nomeia entre eles os que têm reserva de memória ativa (um sem reserva também pode crescer). Número: horas gastas procurando no projeto errado depois de um aviso de disco (meta 0).

**Ao atualizar:** nada muda.

## 1.24.1 — o aviso do heartbeat aponta o prompt do job

- **Heartbeat sem `--tick` passava por vivo** (defeito, pelo relato de um app do autor, foreman 1.23.1): o job de heartbeat existia, mas o prompt dele rodava `status` sem `--tick`, e o ledger ficou mais de 13 h sem tick no modo autônomo. O aviso do `status` mandava conferir o job no `CronList`, que o mostrava vivo, e a causa só apareceu lendo o prompt. Agora o aviso pede também para conferir se o prompt do job roda `status --tick` e, se não rodar, apagar o job (`CronDelete`) e criá-lo de novo. Número: horas sem tick no modo autônomo com o job vivo (meta 0).

**Ao atualizar:** nada muda.

## 1.24.0 — o hub abre cada projeto numa conta e oferece a vigia do plugin

Pedidos do dono, depois de um dia em que só uma sessão do foreman olhando os projetos pegou a medida em dobro da 1.23.1 e um heartbeat parado.

- **Contas no hub, se a máquina tiver um abridor de contas** (melhoria, decisão do dono): uma ferramenta de contas, como o account-switcher 1.3.0 ou mais novo, grava `~/.claude/foreman-abrir.json` com o comando que abre uma sessão numa conta e a lista de contas. O `hub.py status` lista essas contas, e o `abrir` usa esse comando depois do do projeto e do global. Sem conta, recusa com `conta-needed`, e o hub pergunta qual e a guarda no projeto; o `--conta` escolhe a conta de uma abertura. Sem o arquivo, nada muda: a sessão abre na própria conta. O hub não conhece nenhuma ferramenta por dentro. Número: sessões de projeto abertas na conta errada (meta 0).
- **Vigia do plugin a partir do hub** (melhoria, decisão do dono): quando a pasta-raiz tem o repositório do foreman, o `status` o nomeia em `vigia`, e o hub oferece abrir ali uma sessão (`abrir --vigia`; um não grava `set --vigia off`) que roda a skill `vigiar-projetos` do repositório a cada hora. Ela lê os ledgers e o status de cada projeto e aponta erro de script, medida inflada e alarme novo. A skill fica no repositório e não vai com o plugin. Número: defeitos do plugin achados pela vigia antes do `feedback-plugin` da entrega.
- **Tabela de andamento a cada heartbeat** (melhoria, pedido do dono): no modo autônomo, a tabela do que foi feito, do que roda e do que vem, com a estimativa, aparece também a cada heartbeat, não só depois do `add` de cada tarefa.

O prompt cresceu: duas frases na skill do hub (oferecer a vigia e perguntar a conta) e meia linha no manager, porque o comportamento é novo e não substitui nenhuma regra.

**Ao atualizar:** nada muda num projeto. No hub, com o `~/.claude/foreman-abrir.json` presente, abrir um projeto sem conta registrada passa a pedir a conta; `hub.py set --projeto <nome> --conta <conta>` a registra. Um `set --abrir` global que o hub usava para abrir numa conta pode sair, se o arquivo da máquina fizer o mesmo.

## 1.23.1 — o agente retomado medido uma vez

- **Agente retomado conta de novo o tempo das execuções anteriores** (defeito): o `add --from-agent` media do primeiro ao último registro do transcript, então cada retomada do mesmo agente contava outra vez as execuções anteriores e a pausa entre elas. Num projeto do autor (foreman 1.22.0), uma tarefa pausada duas vezes somou cerca de 12 h no ledger para uns 35 min de trabalho. O run passa a guardar `from_agent` e `measured_to` (o último registro que mediu), e o `add` seguinte do mesmo agente mede o tempo e os tokens só do que veio depois desse registro; um `add` repetido sem retomada fica sem medida, em vez de repetir a anterior. Número: horas por agente e `median_task_seconds` das tarefas retomadas.

**Ao atualizar:** nada muda. Um ledger anterior segue legível; os runs dele, sem `from_agent`, ficam com a medida que tinham.

## 1.23.0 — o conserto de arquivo global visto no aparelho

Pelo pedido de um app do autor (foreman 1.21.0): depois do `qa` completo, quatro `fix-N` seguidas mexeram no layout de um componente compartilhado, com testes de estilo verdes. Cada tentativa só chegou ao aparelho no `qa` seguinte, três vezes, cerca de 1 h 30 cada.

- **Conserto de arquivo global roda a interface no `dev`** (melhoria, decisão do dono): com "Interface no qa final: sim", a `fix-N` que muda um arquivo da linha "Arquivos globais" roda, no próprio `dev`, os fluxos que falharam, no formato em que falharam, ou 2 ou 3 do que mudou quando nenhum falhou, como a tarefa `Global:`. O `add` dessa `fix-N` é recusado sem `--interface-ran` ou `--interface-skipped`. O `reviewer` marca como Important o teste que passaria sem a mudança que diz provar, como um estilo igual ao padrão da plataforma ou um critério de layout conferido onde nenhum layout roda. Número: rodadas de `qa` no aparelho depois do `qa` completo por defeito de layout (meta: 1).
- **Depois do `qa` completo, todo Minor é adiado** (melhoria, decisão do dono): o passo 6 já adiava os Minors do `qa` completo. Agora vale também para os do `reviewer` de uma `fix-N` posterior, mesmo num arquivo que o conserto muda. Na entrega medida, um Minor de caso raro consertado no fim quebrou um caso comum. Número: `fix-N` nascidas de um Minor depois do `qa` completo (meta 0).

O prompt cresceu duas orações (no `dev` e no `reviewer`). O passo 4.2 do manager perdeu a repetição da regra da tarefa `Global:`, que já está no `dev`.

**Ao atualizar:** com "Interface no qa final: sim" e uma linha "Arquivos globais", o manager passa a dar `--interface-ran` ou `--interface-skipped` no `add` de cada `fix-N` que muda um arquivo global. Um ledger anterior segue legível. Contorno que sai, se o projeto o tiver: uma regra no `CLAUDE.md` ou no `docs/lessons.md` que mande o `dev` de um conserto de componente compartilhado rodar o aparelho, ou que adie Minor de layout depois do `qa` final.

## 1.22.0 — o tipo como ponto de partida, a interface medida

Pela análise do Fable sobre os quatro projetos mais avançados do autor e as ideias de projeto do dono, com as boas práticas de cada tipo pesquisadas em fontes primárias (Fowler, Feathers, OWASP ASVS e MASVS, documentação do Android, Playwright, clig.dev, dbt). O tipo não prevê o custo: três apps Android vão de 2,4 a 47,5 min por passada completa e de 0,40 a 0,78 `fix-N` por tarefa, e o site custa quase o mesmo que o app mais caro. Por isso o tipo não vira chave de comportamento: as fatias de `checklists/` dizem o que conferir, e as linhas de projeto decididas por número dizem quando rodar a camada cara.

- **O ledger grava o resultado da interface do `dev`** (melhoria): `add --agent dev --interface-ran <duração> [--interface-caught]` registra quanto tempo o `dev` rodou os fluxos da tarefa e se pegou uma falha do produto, e o `status --json` dá `metrics.interface_dev` (`ran`, `caught`, `seconds`, `skipped`, `unreported`). A linha "Interface no qa final" de cada projeto passa a ser conferida a cada `feedback-plugin`, em vez de garimpada nas transcrições: o número que decidiu a linha num app do autor não se reproduziu (17 de 137 contra até 74 de 154, conforme o critério de falha). Número: `interface_dev.caught` / `ran` por entrega, e as `fix-N` depois do `qa` final nos projetos com a linha.
- **Linha `Tipo:` no `CLAUDE.md` do projeto** (melhoria, decisão do dono): o kickoff a preenche com o que o produto é, em palavras, e a partir dela propõe as fatias e a linha "Interface no qa final"; o usuário confirma, e dali em diante decidem as fatias e as linhas, nunca o tipo. Número: achados de origem `plan` ou `assumption` sobre algo que uma fatia não lida teria coberto.
- **Código que o projeto não escreveu** (melhoria, decisão do dono, antes de um caso medido, pelo rumo a entregas com clientes; cinco das sete ideias de projeto do dono partem de código pronto): o `discovery` registra a linha de base de testes no commit de partida (áreas com teste, sem teste, o comando), e o checklist da spec pergunta qual comportamento não pode mudar e qual teste de caracterização o fixa, numa primeira tarefa que só põe teste (Feathers). Número: rodadas e achados `assumption` na primeira entrega sobre código de terceiro.

Medido e não entregue: "falha achada só na camada lenta ganha teste na camada rápida" como regra geral. Nos relatórios FAIL do `qa` completo, a camada rápida veria 95% dos achados de produto no app, mas 43% no site (3 de 7), abaixo da metade combinada; segue na fatia `device-and-lifecycle.md`. Nos dois, o próprio fluxo de teste errado (seletor, texto, espera) deu 10 de 24 e 13 de 39 achados.

**Ao atualizar:** o manager passa a dar `--interface-ran` ou `--interface-skipped` no `add` de cada `dev` que mexe em tela; um ledger anterior segue legível, e as execuções dele contam como `unreported`. O kickoff de um projeto existente acrescenta a linha `Tipo:` como lacuna a preencher.

## 1.21.0 — menos rodadas de correção

Pela medição de um mês de entregas em quatro projetos do autor (ledgers e transcrições, conferida por uma revisão do Fable): as rodadas `fix-N` somaram cerca de 105 h de `dev`, 35% do tempo dele, e mais da metade abriu sem FAIL antes. A suíte inteira que o manager roda por tarefa custou só 2,4 h e pegou falhas reais, e fica.

- **A contagem da suíte inteira não se compara com a do `dev`** (defeito): o passo 4.1 invalidava o relatório cujas contagens diferiam da suíte inteira, mas a linha `Tests:` do `dev` conta só os testes afetados, então nunca batia. O manager passava a pedir a suíte inteira no brief, cerca de 27 h de `dev` no mês. Agora a suíte do manager confere só falha, e nenhum brief pede a suíte inteira. Número: horas de `dev` por tarefa.
- **Rodada de correção só com FAIL aberto** (melhoria): o `claim` de uma `fix-N` pede `--why finding|gate|red|user|finishing|lesson` e recusa `finding` quando o ciclo não tem FAIL do `reviewer` ou do `qa` em aberto; os Minors esperam a `fix-N` de acabamento do passo 5. Número: `fix-N` por tarefa e `fix-N` sem FAIL (167 no mês medido).
- **Repensar no segundo FAIL** (melhoria, decisão do dono): 13 rodadas da medição consertaram o próprio conserto, e uma tarefa levou seis. Do segundo FAIL do mesmo agente num ciclo em diante, o passo `fix` do `status` traz `rethink`: o `dev` lista os estados que o código trata e o teste de cada um antes de mudar a abordagem, em vez de aplicar de novo o "Fix" de uma linha. Substitui o teto de rodadas no modo autônomo do roadmap: o teto pegaria só duas cadeias. Número: rodadas por tarefa.
- **Teste de tela que o `dev` não rodou é cobrado no ciclo** (melhoria, decisão do dono): 30 de 106 rodadas classificadas vieram de fluxo de tela escrito sem rodar, achado horas depois. O `add --agent dev --interface-skipped` marca a tarefa, e o ciclo só fecha com um `qa --interface` depois dela, que o manager despacha assim que a onda entra. Número: `qa` FAIL por ciclo.
- **Opção "Interface no qa final"** (melhoria, pedido de um app do autor, decisão do dono): a linha `- Interface no qa final: sim` em "Comandos" faz o `dev` e o `qa` do ciclo não rodarem a interface, salvo o `dev` de uma tarefa `Global:` (2 ou 3 fluxos do que ela mudou), e só o `qa` final roda a suíte inteira; nenhum ciclo pede `--interface`. Serve ao projeto em que cada passada custa caro (emulador) e o `dev` raramente pega falha de tela: no app medido, 17 de 137; num site do autor, 152 de 280, onde a linha não vale a pena. Número: horas de `dev` em interface e `qa` FAIL no `qa` final.

- **Fatia de checklist para produto instalado** (melhoria, pedido do dono, pela avaliação do Fable): em vez de módulos por tipo de projeto, que o tipo não prevê (três apps Android vão de 3 a 46 min por passada de tela), uma fatia ligada por propriedade, `checklists/device-and-lifecycle.md`, para o produto que roda sob um sistema que o suspende, mata ou cobre. Traz o que se repetiu em projetos de stacks diferentes: processo morto, volta do segundo plano e reinício (nos três apps), controle coberto pelo teclado ou pela fonte maior, e teste na camada rápida para a falha que só o aparelho mostrou (dois apps). O checklist da spec pergunta o estado de cada tela depois da interrupção. Módulos de API, CLI, desktop e embarcado esperam o primeiro projeto desse tipo; um campo "Tipo" como chave de comportamento foi recusado. Número: horas de `dev` em `fix-N` e achados `execution` do `qa` por ciclo nos apps.
- **Emulador e dispositivo nos agentes** (melhoria; estava em espera, voltou no segundo projeto): `agents-shared.md` diz ligar a frio, um por vez, esperar assentar depois do boot, rodar os comandos pesados em sequência e desligar no fim. Número: `qa` de interface que cai por ambiente.

O prompt cresceu: as regras novas são do `ledger.py`, mas o manager e o `dev` precisam saber do `--why`, do `rethink` e da opção; nenhuma linha antiga ficou sem uso.

**Ao atualizar:** o manager passa a dar `--why` no `claim` de cada `fix-N`; uma entrega em andamento segue, porque o `claim` antigo continua legível. Contorno que sai, se o projeto o tiver: uma regra no `CLAUDE.md` que tira do `dev` o teste de tela (por exemplo "o dev roda no aparelho só na tarefa `Global:`"); troque-a pela linha "Interface no qa final: sim" em "Comandos".

## 1.20.0 — andamento em palavras, com a fila

- **O painel `/andamento` fala a língua do dono** (melhoria; pedido do dono, que achou o painel técnico demais): saem a tabela Agente/Veredito/Tokens e as severidades em inglês. Entram:
  - uma tabela dos ciclos do plano (Ciclo, Tarefas, Estado: "✓ feito", "● rodando T1 (1 de 6 feitas)", "não começou"), no formato que uma sessão de projeto já usava ao responder ao dono;
  - "Feito neste ciclo" em frases ("dev terminou a T2", "revisão reprovou, com 2 problemas abertos");
  - os ciclos anteriores em palavras ("1 problema importante e 2 menores").
  Os vereditos viram verbos também na faixa ("dev de novo na limpeza (travou)").
- **A fila no `/andamento`** (melhoria; mesmo pedido): o painel passa a mostrar o que antes só a sessão sabia dizer:
  - "Esperando você" junta os VALIDAR (também os da próxima entrega) e as perguntas do manager;
  - "Próxima entrega" mostra a que está em preparo;
  - "Depois desta entrega" agrupa os itens adiados pela entrega para onde foram movidos (decisão "moved to <slug>: …"), com os sem destino em "sem entrega ainda", cada um numa linha.
  Tudo vem do `ledger.py status --json`, que não muda; o que só a sessão sabe (uma pendência fora do ledger) entra quando ela a registra como `defer` ou VALIDAR. Número: perguntas do dono "lista a fila" ou "como está" à sessão (deve cair).

**Ao atualizar:** nada muda.

## 1.19.0 — pausa que não esconde trabalho e limpeza pela revisão do Fable

- **Entrega pausada que segue trabalhando por fora** (melhoria; um app do autor): a entrega ficou em `pause` por uma semana, enquanto a branch dela ganhou 21 commits sem `resume`, `claim` nem `add`; o `status` continuava a dizer "paused", e o relógio contou esses dias como pausa. Agora o `pause` grava o head da entrega, o `status` de uma entrega pausada diz quantos commits a branch ganhou desde então, sem registro, e manda retomar e registrá-los como `fix-N`; o `note` numa entrega pausada lembra o `resume`. Número: commits sem registro durante uma pausa (deve ir a zero).
- **`resolve` de um item VALIDAR aponta o `validate`** (melhoria; mesmo app): `resolve --id V25` dizia só "no deferred item V25"; agora diz que o `validate --id V25` é quem responde um VALIDAR.

Limpeza, pela revisão do Fable contra a nota de boas práticas do dono e contra o que o plugin não usa. Não achou código morto: todas as 522 definições têm referência, e os ledgers reais usam todos os subcomandos.

- **Gatilho repetido nos `references/`** (melhoria): a linha "Read when…" do topo de `autonomous.md`, `parallel.md`, `pause.md`, `screens.md`, `security.md` e `sessions.md` repetia o gatilho que o `SKILL.md` do manager já dá na linha que aponta para cada um. Saiu dos seis; a releitura do `parallel.md` depois de uma compactação continua no `SKILL.md`.
- **Frase repetida no `dev`** (melhoria): "nenhum tratamento para um caso que nenhum chamador produz" estava no escopo e no passo Refactor do `agents/dev.md`. Ficou só no Refactor, com a ressalva do que os checklists exigem.
- **Diagrama de arquitetura do repositório** (defeito): `docs/arquitetura.md` e `docs/diagramas/` estavam fora do mapa do `CLAUDE.md` e não mostravam nada da 1.17 nem da 1.18. Saíram (decisão do dono); o README aponta para "Como as peças se encaixam", no `CLAUDE.md`. O `docs/arquitetura.md` que o gate exige dos projetos não muda.
- Ficaram, com o motivo: `start --plan`, que grava o plano sem marcá-lo como aprovado (o `plan --path` marca), e não faz o mesmo que ele; `gate.py --cmd`, `FOREMAN_MEMORIA_*` e `CLAUDE_FOREMAN_HOME`, que servem aos testes; `approve --revoke`, o único jeito de desfazer a aprovação permanente.

**Ao atualizar:** uma pausa gravada antes desta versão não tem head, e o `status` não conta commits por cima dela; a próxima pausa já conta.

## 1.18.0 — boas práticas do dono

Pela nota de boas práticas do dono, conferida contra os ledgers dos projetos (decisão do dono: entram mesmo sem um caso nos ledgers).

- **O fim da vez com tarefa pronta vira checagem** (melhoria): um hook `Stop` (`hooks/stop-guard.py`) roda `ledger.py status --json` (0,7 s num ledger real) e, com tarefa pronta e não despachada (o `idle` do `status`), sem pausa, sem passo `ask` e sem espera de uso, faz a vez seguir, dizendo quais despachar. Uma vez por parada (`stop_hook_active`), para não prender quem tem motivo para parar; o ledger não sabe qual sessão é o manager, então o texto diz à sessão que não conduz a entrega, ou a quem o usuário pediu para parar, que encerre. Número: vezes encerradas com tarefa pronta por mais de uma hora (meta 0).
- **O `reviewer` só lê** (melhoria): o `bash-guard.py` nega ao agente `reviewer` (pelo `agent_type` do hook) os mesmos passos que nega à sessão de hub: git que não só lê, `ledger.py` que não seja `status`, o `gate.py`. Um script que escreve por dentro ainda passa. Número: runs do `reviewer` com a árvore mudada (meta 0).
- **Kickoff com um `AGENTS.md`** (melhoria): o `CLAUDE.md` o importa (`@AGENTS.md`); num `CLAUDE.md` existente, só o import entra. Número: projetos com regras em `AGENTS.md` e `CLAUDE.md` sem import (meta 0).
- **Doc de módulo só com o que o código não mostra** (melhoria): o molde fica com Status, Propósito e Decisões de design; saem Arquivos-chave, Fluxo de dados e Dependências, que o código já dá e que envelheciam (3 achados de doc de módulo desatualizada nos ledgers). O `dev` atualiza o doc quando muda o propósito, uma decisão ou o Status. Número: achados de doc de módulo desatualizada (meta 0).

**Ao atualizar:** a skill `atualizar` traz a linha nova da documentação ao `CLAUDE.md` do projeto e propõe tirar as seções Arquivos-chave, Fluxo de dados e Dependências dos `docs/modulos/` existentes (escritas pela IA; o que o dono escreveu vai para a aprovação dele). Nada mais muda: o hook `Stop` e a guarda do `reviewer` valem depois do `/reload-plugins`.

## 1.17.1 — o comando do `footprint` no shell do gate, e dois defeitos do backlog

- **O `Comando:` do `footprint` roda como o `gate.py` roda os comandos do projeto** (defeito; um app do autor, foreman 1.17.0): no Windows ele rodava no cmd.exe, e um comando escrito para o Git Bash, como pede o `CLAUDE.md` dos projetos, falhava com "exit 1" e saída vazia (aspas simples, `grep` fora do PATH). Agora roda no mesmo Git Bash do gate, depois do prefixo "Ambiente dos comandos" do `CLAUDE.local.md`. Número: comandos do `footprint` reescritos para o cmd.exe (meta 0).
- **Claim de uma sessão que caiu** (defeito; um app do autor, foreman 1.15.0): com o claim aberto há 90 min, o `status` mandava pedir relatório parcial por SendMessage, impossível com o agente morto junto da sessão. Agora a mesma linha diz que, se o `ListAgents` não lista mais o agente, vale a regra do `SKILL.md` (commits na branch, `add`; na worktree, integrar; sem commits, `release`). Número: claims abertas de agente morto (meta 0).
- **Varredura de segurança com a entrega numa worktree fora da pasta da sessão** (defeito; um projeto do autor, foreman 1.16.6): o `references/security.md` agora diz que a skill `claude-security` recusa esse caminho sem `CLAUDE_SECURITY_ROOT_ELSEWHERE=1` e que a pasta do relatório nasce na pasta da sessão. Número: varreduras recusadas pelo caminho (meta 0).

**Ao atualizar:** nada muda. Saem os contornos de escrever o `Comando:` para o cmd.exe (aspas duplas, `findstr`); o comando assim escrito segue funcionando quando também vale no bash.

## 1.17.0 — o que o projeto deixa na máquina

- **A lista do que o projeto deixa na máquina, medida sem varrer o disco** (melhoria; pedido do dono, por um app do autor, foreman 1.16.7): o disco perdeu cerca de 50 GB em 10 dias, e o aviso de disco do `status` disparou várias vezes dizendo só "look for what verification writes outside"; a origem (snapshots de emuladores nunca lidos, pilhas de contêiner de entregas encerradas, clones de build) só apareceu com uma varredura do disco inteiro, de 3 a 10 min. Agora o `CLAUDE.local.md` ganha a seção "O que o projeto deixa na máquina", com um caminho ou glob por linha e, para o que não é caminho, um comando do projeto que imprime nome e tamanho; o `ledger.py footprint` mede só isso, e o aviso de disco do `status` manda rodá-lo, mostrar a lista ao dono e apagar só com o aval dele (decisão do dono: no aviso e a pedido, não em toda entrega). O `status` não mede, para seguir rápido no hook de início de sessão e no mod. Sem a seção, o aviso diz onde declará-la. Número: GB que só uma varredura do disco achou (meta 0).

**Ao atualizar:** a skill `atualizar` acrescenta a seção nova ao `CLAUDE.local.md`, com os campos a preencher; até ela ser preenchida, nada muda além de uma frase a mais no aviso de disco. Sai o contorno de rodar a `liberar-espaco` para achar o que o projeto ocupa.

## 1.16.7 — head da entrega pela branch e uso por sessão

- **O head da entrega vem da branch que o `start` gravou** (defeito; um projeto do autor, foreman 1.16.0 a 1.16.6, decisão do dono): com o ledger na pasta principal, de volta à `main`, e a branch da entrega numa worktree, o `add`, o `claim` e o `status` liam o HEAD da `main` como head da entrega ("delivery head is now <main>"), e as worktrees de tarefa já integradas não apareciam como sobra. Agora o `start` grava a branch em que roda (quando não é a `--base`), e o head da entrega é o dessa branch; ledger sem branch gravada, ou com a branch apagada, segue lendo o HEAD da pasta do ledger. Número: runs com o head da `main` numa entrega em worktree (meta 0).
- **O uso da conta é gravado por sessão** (defeito; um app do autor, foreman 1.16.5, decisão do dono): duas contas no mesmo projeto gravavam o mesmo `usage.json`, e o `status` de uma sessão podia mostrar a semana da outra conta. Agora o mod grava `usage-<id da sessão>.json`, e o `ledger.py` lê o da própria sessão (`CLAUDE_CODE_SESSION_ID`), ou o `usage.json` quando ele não existe. Número: sessões com o uso de outra conta no `status` (meta 0).

**Ao atualizar:** nada muda. Uma entrega já começada não tem a branch gravada e segue lendo o HEAD da pasta do ledger até o próximo `start`. O `usage.json` antigo fica na pasta do ledger até a primeira gravação do mod novo e pode ser apagado depois dela. Sai o contorno de conferir o uso com `cc -l` com duas contas abertas no mesmo projeto.

## 1.16.6 — correções da vigia noturna

Defeitos vistos com dois projetos do autor no modo autônomo, numa noite.

- **`Touches:` em prosa não vira recurso** (defeito): uma linha como "`a.ts` (só leitura), o resto do módulo" fazia a frase virar um nome de recurso, e duas tarefas sem arquivo em comum colidiam no `claim`. Agora, num trecho com caminhos entre crases, só os caminhos contam. Número: colisões falsas no `claim` (meta 0).
- **O `add` diz o ciclo da própria run** (defeito): com uma run retida para o ciclo seguinte, o `add` que fechava o ciclo dizia o número do ciclo novo. Número: ciclos errados no texto do `add` (meta 0).
- **`gate.py --criteria <tarefa>` avisa só dos ids citados daquela tarefa** (defeito; a docstring já dizia isso): o aviso repetia os ids citados e não definidos do plano inteiro. Número: avisos de ids de outras tarefas (meta 0).
- **Uma pasta que guarda uma worktree não é sobra** (defeito): o `status` listava como sobra a pasta que contém as worktrees de um script do projeto e mandava parar os processos dela, com essas worktrees em uso. Número: sobras que contêm uma worktree viva (meta 0).
- **A margem de uso só conta o salto da mesma janela** (defeito): com duas contas no mesmo projeto, o salto de 8% para 55% entre o uso de uma e o da outra virava o custo de uma run, e o `status` mandava esperar 90 horas. Agora o `add` grava quando cada janela reinicia, e só contam os saltos entre runs da mesma janela. Ledgers antigos seguem legíveis: as runs gravadas antes da 1.16.6 só se comparam entre si, e um salto antigo sai da margem depois de cinco saltos novos. Número: esperas de uso sem consumo real (meta 0).
- **O `status` não pede o heartbeat de uma entrega parada à espera do dono** (defeito): o `autonomous.md` manda apagar o heartbeat quando nada anda sem o dono, e o `status` seguia dizendo "no tick for N min" e mandando recriá-lo. Agora o aviso some depois de uma nota `--validar` mais nova que o último tick, sem nada em voo, e enquanto a varredura de segurança, que espera o dono, é um passo. Número: avisos de heartbeat numa entrega parada para o dono (meta 0).

**Ao atualizar:** nada muda. Contornos que saem, se a sessão os tiver: escrever o `Touches:` só com caminhos; ignorar o aviso de ids citados do `gate.py --criteria`, a sobra de uma pasta com worktrees (como a das partes de um e2e) e a espera de uso que não veio de consumo; recriar o heartbeat numa entrega parada para o dono.

## 1.16.5 — `qa` e merge na worktree da entrega

- **O `qa` que testou o tip do dev não fica stale** (defeito): num projeto do autor, com a entrega numa worktree própria e o ledger na pasta principal, a run do dev de uma `fix-N` gravava como head o da `main`, que tinha andado; o `qa` que testou o commit da `fix-N` saía stale e o `status` pedia o `qa` de novo. Agora o `qa` só é stale quando nem o head nem o tip da última run do dev estão no commit testado. Número: `qa` stale sobre o tip do dev (meta 0).
- **`git merge` na worktree da entrega passa no modo autônomo** (defeito; mesmo projeto, foreman 1.16.0): `cd <worktree da entrega>; git merge --ff-only <tarefa>` era negado como merge na branch principal, porque o passo era lido também na pasta da sessão. Agora, depois de um `cd` absoluto para uma pasta que existe dentro de um repositório, numa cadeia só de `&&` e `;`, o passo é lido só nessa pasta; com `||`, pipe, subshell ou outro `cd` incerto, segue lido nas duas. Número: merges negados na worktree da entrega (meta 0).

**Ao atualizar:** nada muda. Contornos que saem, se a sessão os tiver: o `cherry-pick` no lugar do `git merge` na worktree da entrega; registrar de novo o `qa` que saiu stale sobre o tip da `fix-N`.

## 1.16.4 — frente não é sobra

- **O `status` de uma frente não lista a worktree e a branch dela como sobras** (defeito): num projeto do autor, com o ledger na worktree da entrega, o `status` pedia `git worktree remove` da própria worktree e `git branch -d` da própria branch assim que o head dela estava integrado, e a entrega não chegava ao gate. Agora a worktree do ledger e a branch dela contam como trabalho em andamento. Número: sobras que são a frente do próprio ledger (meta 0).

**Ao atualizar:** nada muda. Sai o contorno de copiar o ledger da frente para a pasta principal para chegar ao gate.

## 1.16.3 — worktree da entrega com claims fechados

- **O `add --full` lê a worktree da entrega mesmo depois de uma `fix-N` rodar nela** (defeito): num projeto do autor, os claims das `fix-N` nomeavam a própria worktree da entrega, e a 1.16.2 tratava toda worktree já nomeada por um claim como worktree de tarefa, voltando a ler a `main` e a recusar a suíte inteira. Agora só contam os claims em voo e os das entregas em preparação. Número: recusas do `--full` com "not in this history" numa entrega em worktree (meta 0).

**Ao atualizar:** nada muda. Sai o contorno de registrar a suíte inteira ou a reverificação sem `--full`/`--after-full`, com uma nota.

## 1.16.2 — `qa` com várias cópias e entrega numa worktree

- **O `add` de um `qa` libera todas as reservas das cópias dele** (defeito): os dois projetos do autor rotularam as cópias do `qa` como `qa-ciclo6` e `qa-full-1` a `qa-full-api`, e o `add` só liberava o rótulo `qa`; a reserva de um `qa` já terminado seguia renovada pelos comandos do projeto, segurando 4 GB do outro. Agora o `add` do `qa` libera `qa`, `qa-<n>` e `qa:<n>`, menos um rótulo que seja id de tarefa do ledger. Número: reservas de `qa` vivas depois do `add` dele (meta 0).
- **O `add --full` confere a entrega na worktree de onde é chamado** (defeito): num projeto do autor, a branch da entrega mora numa worktree e o ledger na pasta principal; o `add --full`, rodado na worktree da entrega, conferia o Reviewed e a Version na pasta principal (na `main`) e recusava a suíte inteira com "reviewed head ... is not in this history". Agora as duas checagens leem a worktree onde o comando roda quando o ledger é o da pasta principal e ela é do mesmo repositório e não é a worktree de uma tarefa; o ledger de uma frente segue lido na frente.

**Ao atualizar:** nada muda. Contornos que saem, se a sessão os tiver: rodar `liberar` para cada cópia do `qa`, ou usar só o rótulo `qa` puro; registrar a suíte inteira sem `--full`, com uma nota, quando a entrega mora numa worktree (rode o `add --full` e o `gate.py` de dentro da worktree da entrega).

## 1.16.1 — fila de memória por rótulo e revisão antes do add

- **Um projeto que segura uma reserva espera a vez para um trabalho novo** (defeito): o conserto do travamento na 1.16.0 isentava da fila todo projeto que já segurava qualquer reserva, então um app do autor, segurando a do `qa`, reservaria cópias novas à frente do pedido de um projeto de prioridade maior. A isenção vale agora só para a `manager:<tarefa>` de uma tarefa que o projeto já segura, a suíte que confere o relatório dela, porque sem ela a tarefa nunca liberaria a memória. Número: reservas novas concedidas com um pedido de prioridade maior na fila (meta 0). A decisão é rótulo por rótulo: num pedido misto, a `manager:<tarefa>` sai na hora e o trabalho novo segue na fila, sem perder o lugar.
- **A revisão do próprio commit do dev, gravada antes do `add` dele, vale** (defeito): num app do autor, o `reviewer` revisou o range da worktree da `fix-4` e foi gravado enquanto a suíte ainda conferia o commit; depois do `add` do dev, o `status` pediu a revisão de novo, e o registro repetido caiu no ciclo seguinte como revisão de outra tarefa. Agora, no ciclo aberto, a revisão cujo head é o `tip` de cada run do dev gravada depois dela conta para essas runs; vale para a rodada de correção (`fix-N`), que fica no ciclo aberto. Uma tarefa nova que abre o ciclo seguinte ainda precisa da revisão gravada depois do `add` dela.
- **A `reason` do `capacity --rotulo` mostra a conta com as reservas dos outros projetos** (defeito): num projeto do autor, o `capacity` reservou um rótulo de quatro e dizia "3 parallel copies fit", porque o texto mostrava a memória livre sem o desconto dos 8 GB que outro projeto reservava; a conta estava certa e o texto não. Agora a `reason` parte da memória que sobra para o projeto.
- **O `add` de uma revisão diz a rodada certa** (defeito): o PASS que fecha o laço da spec ou do plano dizia "round 0", porque a conta recomeça depois de um PASS; agora diz a rodada dele.

**Ao atualizar:** nada muda. Contornos que saem, se a sessão os tiver: gravar de novo, depois do `add` de uma `fix-N`, a revisão do `reviewer` sobre o tip dela, só para a ordem do ledger; ler os "pedidos" do `memoria.json` antes de cada `capacity --rotulo` e não reservar nada novo com um pedido de outro projeto na fila.

## 1.16.0 — memória mediada entre os projetos da máquina

- **Os projetos da mesma máquina reservam a memória antes do trabalho pesado** (melhoria, decisão do dono): duas entregas não se enxergavam, e o `capacity` lia a memória livre só no despacho; um app do autor teve a suíte inteira parada três vezes num dia enquanto outro projeto rodava a dele, com workers órfãos de até 8 GB e a entrega pausada. Agora o `capacity --rotulo` reserva o pico de cada cópia num arquivo da máquina (`~/.foreman/memoria.json`, regras na docstring de `memoria.py`), a conta de qualquer projeto desconta as reservas dos outros, e quem chega depois espera a vez com `--esperar`, na ordem da prioridade que o dono define no hub (`hub.py set --prioridade`). O `add` e o `release` liberam a reserva da tarefa, o `liberar` a da suíte do manager, e uma reserva sem renovação some em 2 h; o `hub.py status` mostra quem ocupa e quem espera, e o `hub.py liberar` solta a de uma sessão que caiu. O prompt do manager cresceu uma frase no passo 4.1: é o comportamento novo, e a regra antiga do `capacity` ficou dentro dela. Número: paradas por memória com outro projeto rodando, por entrega (meta 0).

**Ao atualizar:** nada quebra; os ledgers não mudam. A mediação vale entre os projetos já atualizados: um projeto numa versão anterior não reserva, e o `hub.py status` já avisa a versão diferente. Contornos que saem, se o projeto os tiver: a regra de não rodar a suíte inteira enquanto outro projeto roda a dele, ou de combinar a vez por mensagem entre as sessões.

## 1.15.0 — contorno do projeto removido na atualização

PR #22.

- **A atualização procura o contorno que o conserto tornou desnecessário** (melhoria, decisão do dono): um projeto resolve um atrito por conta própria antes de o plugin consertá-lo, com uma lição, uma linha no `CLAUDE.md` ou um passo que o manager repete, e depois do conserto esse contorno ficava como regra morta. O "Ao atualizar" de cada versão passa a nomear o contorno, e a skill `atualizar` o procura no projeto e propõe removê-lo na mesma lista das decisões; nada sai sem o sim do dono. O prompt da `atualizar` cresceu cerca de 40 palavras: é comportamento novo, e nenhuma frase dela ficou redundante. Número: contornos de versões já entregues ainda presentes nos projetos (meta 0).

**Ao atualizar:** nada muda.

## 1.14.3 — `claim` e `add` do `qa` sem atrito de formato

PR #21.

- **Uma nota entre parênteses no `Touches:` não é arquivo** (defeito): duas tarefas com "(novo)" ao lado de um arquivo novo colidiam no `claim` por "(novo)", e uma delas esperou a outra cerca de 17 min sem dividir arquivo nenhum num projeto do autor. Os parênteses depois de um espaço saem; os de dentro de um caminho (um grupo de rotas, `app/(tabs)/x.tsx`) ficam. Número: colisões falsas por entrega (meta 0).
- **O plano de uma preparação é lido na worktree dela** (defeito): com `plan --path` relativo numa entrega em preparação (`start --next --worktree`), o `claim` procurava o plano só na worktree principal e respondia que a tarefa não tinha linha `Touches:`, quando o arquivo é que não foi achado. Agora o caminho relativo é procurado também na worktree registrada, e, sem plano achado, o `claim` diz isso e pede o caminho absoluto.
- **`ports:` na linha logo abaixo de `Processes:`** (melhoria): o `add` do `qa` recusava o relatório que trazia as portas na linha seguinte, e o manager de um projeto do autor teve de editar uma cópia à mão. A informação está lá; o `add` passa a lê-la, e a porta que ainda aceita conexão continua barrando.

**Ao atualizar:** nada quebra. Contornos que saem, se o projeto os tiver: o caminho absoluto no `plan --path` de uma preparação; a regra de evitar nota entre parênteses no `Touches:`; a regra de escrever `ports:` na mesma linha de `Processes:`, ou de editar à mão a cópia do relatório do `qa` antes do `add`.

## 1.14.2 — dois-pontos no parêntese do rótulo

PR #20.

- **Os rótulos do `CLAUDE.md` aceitam dois-pontos dentro do parêntese** (`- Arquivos globais (o que toda tela herda: tema): ...`). Antes o `gate.py` e o `ledger.py` cortavam o rótulo no primeiro dois-pontos e ignoravam a linha em silêncio: "Arquivos globais" deixava de dispensar a suíte inteira, e o mesmo valia para os comandos, o "Tempo máximo", o "Ambiente dos comandos" e a "Verificação de interface". Um projeto do autor precisou de um commit só para tirar o dois-pontos.

**Ao atualizar:** nada muda. Uma linha com dois-pontos no parêntese passa a ser lida.

## 1.14.1 — critério em item de checklist

PR #19.

- **O `gate.py` reconhece o critério que abre um item de checklist** (`- [ ] **AC-T3-2**`, `- [x] AC-T3-2`). Antes ele virava "cited, never defined" e saía do rastreio dos critérios sem teste quando o plano misturava as duas formas, e um projeto do autor precisou de um commit só para tirar as caixas do plano.

**Ao atualizar:** nada muda. Um plano escrito como checklist passa a ter esses critérios rastreados; os que não tiverem teste aparecem no `Criteria`.

## 1.14.0 — texto publicado conferido, documentação conferida na atualização, ledger mais claro

PR #18.

- **Texto publicado pelo `gh` passa pela lista de termos** (melhoria, decisão do dono): um comentário de PR público trouxe nomes internos de um projeto e teve de ser apagado; o `pre-commit` só lê o que entra no git. O `bash-guard.py` nega um `gh pr`, `gh issue` ou `gh release` cujo título, corpo ou notas (ou o arquivo de `--body-file`), ou um `gh api` cujo campo de texto, tenha um termo do dono ou um caminho de home, pelas regras do scanner, sem imprimir o termo; um valor que o shell monta (`$( )`, heredoc, here-string, variável) é lido do comando inteiro, e um arquivo que ninguém consegue ler daqui é negado. Pela revisão do Fable. A skill `anonimizar` passa a ler também o texto do host (PRs, issues, releases e comentários) e a julgar além da lista o que um estranho aprende sobre o dono e os outros projetos dele; o que o dono confirmar vira termo. Número: comentários ou PRs apagados por vazamento (meta 0).
- **`gate.py --docs` na atualização** (melhoria): a checagem `Docs` do gate barrou só no fim de uma entrega 6 docs de módulo fora do lugar, que o kickoff comparou pelo sentido (custou um `fix`, uma revisão e um `qa --full`). O `gate.py --docs` roda só essa checagem contra a árvore, e a skill `atualizar` o roda e conserta o que ele mostra antes da próxima entrega. Número: reprovações do gate por estrutura anterior à entrega (meta 0).
- **`Isolates:` fora do `Touches:`** (melhoria; duas vezes num projeto): "Sem banco." ou "Pilha: cópia própria." no `Touches:` faziam tarefas independentes colidirem no `claim`. O plano põe o que a tarefa isola em `Isolates:`, que o `claim` não lê. Número: colisões falsas por entrega (meta 0).
- **"Verificação de interface" vale a partir do ciclo em que a linha entra** (melhoria): criada no meio da entrega, a linha reabria o ciclo 1 já fechado e abria um ciclo sem diff. O primeiro `add` que vê a linha grava a marca no ledger, e a cobrança vale só para o ciclo aberto nesse momento. Número: ciclos reabertos ou sem diff (meta 0).
- **`status` em texto abre com o próximo passo** (melhoria): numa entrega pausada, o `status` tinha 89 linhas. Agora a primeira linha é `next step:`, e as runs retidas e os deferidos sem decisão viram uma linha cada, com a contagem; o texto de cada deferido fica no `--json`, que não mudou. Número: linhas do `status` numa entrega pausada.

**Ao atualizar:** nada quebra; ledgers antigos seguem legíveis. Um ledger começado antes desta versão segue contando a linha "Verificação de interface" desde o início, como antes; só as entregas começadas nesta versão ganham a regra nova. No plano, o que a tarefa isola sai do `Touches:` e vai para `Isolates:`. Rode o `gate.py --docs` uma vez em cada projeto (a skill `atualizar` já o faz).

## 1.13.0 — suíte inteira do `qa` enxuta

PR #17.

- **A execução completa roda o comportamento só nos "Formatos do ciclo"** (melhoria, decisão do dono): num app, o `qa` da suíte inteira rodava 44 fluxos em 2 larguras e 3 modos, 6 passadas de 2 h 10 a 2 h 54 (~15 h), e um `qa` final de 23.757 s terminou em FAIL. Tema e largura mudam a aparência, não o comportamento. Agora a suíte de interface roda inteira nos "Formatos do ciclo" (o caso mais restritivo); os outros formatos, temas e ajustes entram só nas capturas e na gravação do fluxo principal. Pela revisão do Fable: uma entrega com tarefa `Global:` roda a suíte inteira em cada um, um teste cujo critério nomeia formato, tema ou ajuste roda nele, e uma suíte interrompida não entra com `--full`. Número: segundos do `qa --full` por entrega (meta no app: abaixo de 2 h).
- **Conserto depois do `qa` completo reverificado só no que ele toca** (melhoria, decisão do dono): o passo 6 repetia a execução completa depois de cada Critical ou Important, o que dobrava o custo. Com a linha opcional "Arquivos globais" no "Comandos", depois do PASS do `reviewer` sobre o conserto (que nomeia os fluxos tocados) o `qa` roda os fluxos que falharam e esses, nos formatos onde falharam, e entra com `add --after-full`, recusado sem um `--full` antes ou com `full_qa_blockers`. O `full_suite` do `gate.py` aceita o `--full` mais o último `--after-full` em PASS quando nada mudou depois dele, nenhum arquivo dos globs mudou desde o `--full` (rename conta pelos dois nomes, e mudar o "Comandos" conta como global, para a linha não se estreitar no meio), não entrou merge, e avisa o glob que não casa nenhum arquivo; sem a linha, como antes. O `status` mede o que mudou a partir da última reexecução em PASS. O intervalo é sempre o do `--full` até o head (cumulativo, revisão do Fable). Número: segundos de `qa` depois do primeiro `--full` por entrega.

**Ao atualizar:** nada quebra; ledgers antigos seguem legíveis. Para ganhar a reexecução parcial, acrescente ao "Comandos" do `CLAUDE.md` de cada projeto com tela a linha "Arquivos globais" com os globs do que toda tela herda (tema, navegação, configuração); sem ela, o gate segue pedindo a execução completa de novo. Confira que "Formatos do ciclo" nomeia o caso mais restritivo (a menor tela) e que "Formatos de tela" lista os temas e ajustes que as capturas cobrem.

## 1.12.0 — hub: uma sessão que delega a vários projetos

PR #16.

- **Foreman Hub** (melhoria, decisão do dono): com três projetos ativos, o dono mantinha uma aba por projeto e entrava em cada uma para pedir e aprovar. A skill `hub` e o `hub.py` (`init`, `status`, `add`, `set`, `remove`, `delegate`, `abrir`, `claim`) listam os projetos com o plugin sob uma pasta-raiz, repassam pedidos por `SendMessage`, abrem a sessão que falta (por padrão `wt.exe` no Windows e `Start-Process`, com `-n <nome>`; ou o comando `abrir` do registro) e mostram o que espera o dono lendo o `ledger.py status --json` de cada projeto. O `session-start.py` reconhece a pasta do hub e assume a posse da sessão; o `bash-guard.py` deixa a sessão de hub só com git de leitura, sem escrever no ledger, rodar o gate ou o kickoff nem fazer merge de PR, também de dentro de um projeto abaixo da raiz que traga um `hub.json` solto, e, depois de assumido, só o dono escreve no registro. Uma mensagem de hub é repasse, nunca o usuário: não traz aprovação e só liga o modo autônomo, nunca o desliga. O prompt do manager cresceu cerca de 37 palavras líquidas (a regra do repasse do hub, na regra do `PushNotification`), com uma oração retirada. Número: janelas de projeto que o dono visita por entrega delegada (meta 0 para começar e acompanhar; uma visita por aprovação) e a espera nas aprovações pelos horários do ledger, que não sobe; rodadas por ciclo não mudam. Spec em [`docs/specs/foreman-hub.md`](../../docs/specs/foreman-hub.md), plano em [`docs/plans/foreman-hub.md`](../../docs/plans/foreman-hub.md).
- **Merge na principal pergunta no modo supervisionado ou sem ledger** (melhoria, decisão do dono): as sessões abrem em `--permission-mode auto`, onde nada segurava o `git merge` na principal nem o merge de PR ou MR; o `bash-guard.py` passa a devolver `ask` para eles, como já fazia com o push. Número: merges na principal sem pergunta no modo supervisionado (meta 0).
- **`bash-guard` mais completo em toda sessão** (melhoria, decisão do dono, do VALIDAR da T8): `git -C <pasta>`, `--git-dir`, `GIT_DIR=` e `cd <abs> && git merge|push` são julgados no repositório daquela pasta (a pasta seguida por `cd` é julgada ali e na pasta da sessão, vale a resposta mais severa); o que vai dentro de outro shell é lido nas duas ferramentas (`cmd /c`, `powershell -Command` e `pwsh -c` pelo Bash; `bash -c`, `sh -c` e a forma posicional do `Start-Process` pelo PowerShell); `git -c alias.*` é negado, porque pode esconder o subcomando e pular o `pre-commit`; `git --attr-source <v>` é lido como opção com valor; um script só conta quando roda (`cat ledger.py start` deixa de perguntar), inclusive `python -m` e os lançadores `uv`, `poetry`, `pipenv`, `hatch` e `pdm run`. O que ainda falta está no [roadmap](../../docs/roadmap.md).
- **A suíte completa roda uma vez por entrega, só no passo 6, depois do PASS do `reviewer`** (melhoria, decisão do dono): qualquer commit depois do `qa` completo faz o gate pedi-lo de novo (`after_full_qa`), e numa entrega de vários ciclos a suíte rodava duas vezes por desenho: no `--full` do último ciclo e de novo no passo 6, porque o commit de versão, a `fix-N` de acabamento e o `cleanup` vêm depois dele (1h46 de `qa` num site, 2 × 53 min). O último ciclo passa a ter um `qa` comum de ciclo; o `qa` completo roda uma vez, no head final, depois do commit de versão, da `fix-N` de acabamento, do `cleanup` e do PASS do `reviewer` sobre o último commit, e captura cada tela nova ou alterada da entrega em todos os formatos, para a revisão visual do passo 7 e a revisão de design antes do `add`. Em toda entrega, não só na de um ciclo, o `ledger.py` recusa `add --full` enquanto faltar algo (o PASS do `reviewer` depois da última run do `dev` e sem commit depois dele fora do que a checagem Reviewed do gate isenta, a versão, o `cleanup` e os itens adiados sem decisão), e o `status` lista isso em `full_qa_blockers` quando o plano não tem mais tarefa (a linha impressa deixa de fora os itens adiados, que o `status` já lista). Risco aceito: um defeito visível só num formato fora dos formatos do ciclo pode aparecer só no fim. Número: suítes cheias por entrega (meta 1).
- **`qa` de captura no passo 6** (melhoria, decisão do dono): numa entrega com telas e sem `qa` completo (o gate roda a suíte de interface, ou não há linha "Verificação de interface"), a revisão visual do passo 7 não tinha de onde tirar as capturas em todos os formatos. O passo 6 despacha então um `qa` de captura no head final, depois do PASS do `reviewer`: só as telas novas ou alteradas da entrega, em todos os formatos e temas, e a gravação do fluxo principal, com a revisão de design antes do `add`, registrado sem `--full` e sem a suíte de interface inteira. Número: revisões visuais sem capturas em todos os formatos (meta 0).
- **O `dev` roda os fluxos de interface que escreveu** (melhoria, decisão do dono): num app, quatro falhas do `qa` de um ciclo (4,8 h, relatado pelo app) eram fluxos de interface nunca rodados. O relatório do `dev` ganha `Interface run:` com o resultado citado de cada teste ou fluxo de interface novo ou alterado, rodado nos caminhos que ele toca, ou `not run here: <motivo>` (DONE_WITH_CONCERNS, como numa máquina sem navegador); sem a linha o manager devolve a tarefa, como faz sem `Mutation evidence:`. Número: falhas do `qa` num fluxo que nunca rodou (meta 0).
- **Formatos do ciclo** (melhoria, decisão do dono): o `qa` de cada ciclo repetia todos os formatos de tela. A linha opcional "Formatos do ciclo" do `CLAUDE.md` do projeto lista os formatos (e ajustes, como uma fonte maior) que o `qa` do ciclo usa; sem ela, vale o primeiro de "Formatos de tela". A matriz completa, com todos os formatos e temas, roda só no `qa` completo do passo 6 (`--full`); a rodada de design e a revisão visual do passo 7 mantêm todos os formatos. Número: tempo do `qa` por ciclo em projetos com vários formatos. As mudanças de verificação desta versão crescem os prompts em palavras líquidas: manager +95, `dev` +29, `qa` +27, `references/screens.md` +17 e o molde do `CLAUDE.md` +59 (a linha opcional nova); cada uma é comportamento novo, e as orações que ficaram redundantes saíram, e o tempo de verificação é o que mais pesa no relógio da entrega.
- **Laço de testes** (decisão do dono): `plugins/foreman/skills/*/tests/test_*.py` no lugar da pasta do manager, em `CLAUDE.md`, `CONTRIBUTING.md` e na permissão de `.claude/settings.json`.

**Ao atualizar:** quem quer o hub instala o plugin na pasta-raiz dos projetos e chama `/foreman:hub`. No modo supervisionado ou sem ledger (inclusive o merge `--no-ff` de uma branch `docs/`), o merge na branch principal e o merge de PR passam a perguntar antes, como o push já perguntava. Em toda sessão, não só no hub: `git -C <pasta>`, `--git-dir`, `GIT_DIR=` e `cd <abs> && git merge|push` são julgados na pasta de destino; os comandos dentro de `cmd /c`, `powershell -Command`, `pwsh -c`, `bash -c`, `sh -c` e `Start-Process` são lidos; `git -c alias.*` é negado; e um script só é lido como comando quando roda. O último ciclo deixa de rodar `--full`: a suíte completa roda só no passo 6, e o ledger recusa `add --full`, em toda entrega, antes do PASS do `reviewer` sobre o último commit, da versão e do `cleanup`. Um `qa --full` de último ciclo da 1.11 que ainda roda na hora da atualização tem o `add --full` recusado: registre-o sem `--full`, como o `qa` do ciclo. Numa entrega em curso que já rodou o `--full` no último ciclo, o manager não o refaz por isso: o gate aceita esse `qa` enquanto nada fora de `docs/` mudar depois dele; quando mudou (o commit de versão, por exemplo), o manager despacha o `qa` completo de novo no passo 6, assim que o `status` não listar `full_qa_blockers`. O relatório do `dev` pede `Interface run:` (tarefas em curso sem a linha voltam ao `dev`). Projetos com vários formatos de tela podem preencher "Formatos do ciclo" no `CLAUDE.md`; sem a linha, o `qa` de cada ciclo usa só o primeiro formato. Uma entrega com telas cujo gate já roda a suíte de interface ganha uma rodada nova de `qa` no passo 6, a de captura, sem `--full`. O `status` lista `full_qa_blockers` só quando não resta ciclo no plano. Na pasta do hub, o hook do início da sessão não mostra mais o `hub.py status`: a skill `hub` o roda no primeiro passo.

## 1.11.0 — dependência declarada no lugar da família

Da lista de termos da 1.10.0 e da linha `familia` da 1.10.1.

- **Dependência declarada no repositório** (melhoria, decisão do dono): depender de outro projeto é legítimo e pode ser citado; citar o que não faz sentido para o projeto, não. A regra barrava pelo nome os projetos do dono, com a exceção `familia` morando no arquivo privado de termos, invisível para quem clona: o leitor não via de que o projeto dependia. Os defeitos reais eram um teste que lia `../<repositório vizinho>`, uma seção que só servia a outro projeto e caminhos para dentro de outro repositório; o nome era o sintoma, e foram duas exceções em duas versões (a ferramenta de desenvolvimento e a família). Agora o molde do `CLAUDE.md` ganha em "Comandos" a linha "Depende de" (cada sistema externo, o que se usa dele e a versão ou o contrato), que o kickoff preenche pelos arquivos do projeto; o scanner ignora, naquele repositório, o termo da lista que aparece nessa linha (a do `CLAUDE.md` da árvore no `--pre-commit` e a do HEAD no `--range`), e a linha `familia` deixa de liberar e vira um aviso; o gate avisa quando a linha muda contra a base, para declarar tudo não virar brecha silenciosa, e a nova checagem Standalone barra o `../` que sai do repositório nos arquivos de teste declarados e nos comandos de "Comandos" (`../_temp/`, a pasta das worktrees do plugin, continua de fora), que segue como aviso no resto; a `anonimizar` mantém a dependência declarada e tira a menção não declarada. Número: entradas de nomes de projeto no `.foreman-secrets-allow`; gates NOT READY por um termo de projeto; menções achadas pela `anonimizar` continuam 0 (se subirem em duas entregas, a regra do nome volta).

**Ao atualizar:** acrescente a linha "Depende de" ao `CLAUDE.md` de cada projeto (o kickoff a acrescenta como as outras linhas do molde) e passe cada linha `familia` do `~/.foreman-terms` para o "Depende de" dos projetos dela; nesta versão a linha `familia` ainda é reconhecida, sem efeito e com um aviso; na seguinte, o reconhecimento e o aviso saem. Um `../` que sai do repositório num arquivo de teste declarado ou num comando de "Comandos" passa a reprovar o gate.

## 1.10.1 — projetos do mesmo produto se citam

Da lista de termos da 1.10.0, montada para os projetos do autor.

- **Projetos do mesmo produto barrados um pelo outro** (defeito, pedido do dono): a lista `foreman.terms` só ignorava o termo igual ao nome da própria pasta, e o app de um produto cita o web dele dezenas de vezes (83 num projeto do autor), porque é a dependência e o nome do produto. Com o nome do web na lista, todo commit do app que o citasse seria barrado; sem ele, nenhum outro projeto era barrado ao citá-lo. A regra não tinha como ser seguida. Agora uma linha `familia <pasta> <pasta>...` junta as pastas de um produto: dentro de qualquer uma delas, os nomes da família são ignorados, e fora delas continuam barrados. Número: termos tirados da lista porque barravam um projeto do mesmo produto (meta 0).

**Ao atualizar:** nada muda; quem tem projetos do mesmo produto acrescenta a linha `familia` à lista.

## 1.10.0 — de projeto de casa a entrega para cliente

Os projetos começaram como projetos de casa; o foreman passa a trabalhar como numa entrega para cliente: cada entrega já sai anônima, limpa, com README e documentação no padrão e sem depender de outro repositório, em vez de uma limpeza no fim. Da auditoria de quatro projetos do autor, todos "razoáveis": a limpeza tardia custou reescrita de histórico, force push e várias rodadas de documentação.

- **Termos do dono e caminhos de home barrados a cada commit** (melhoria, pedido do dono): o nome do dono, e-mails e caminhos `C:\Users\<nome>\` só apareceram na `anonimizar`, depois do push. Agora os termos moram num arquivo fora de qualquer repositório, apontado por `git config --global foreman.terms` (o kickoff pergunta uma vez por máquina); o `pre-commit` barra a linha adicionada com um termo ou com um caminho absoluto de home, sem mostrar o termo, e libera pela mesma allowlist dos segredos; sem a lista, só o caminho de home vale. Número: termos do dono achados pela `anonimizar` num projeto criado com a lista (meta 0).
- **Autor e mensagem dos commits conferidos** (melhoria, pedido do dono): um e-mail de autor antigo exigiu `git filter-repo` e force push. Com linhas `autor <e-mail>` na lista, o `pre-commit` recusa outro autor e o gate (pelo `--range` do scanner) recusa autor, committer ou mensagem com termo na branch. Número: reescritas de histórico por autor ou mensagem (meta 0).
- **README no padrão** (melhoria, pedido do dono): os READMEs estavam fora do padrão. O molde ganha, nesta ordem, descrição, imagem (num produto com tela), Estado, Começo rápido, Como usar, Como funciona, Vocabulário (só os termos do README), O que sai da máquina, Documentação (com as novidades e o contato ou "sem suporte"), Para onde vai e Licença. O gate barra o README da raiz com marcador `_(...)_` quando já há módulo, sem uma seção do molde (lida do próprio molde), com a versão que a base tinha ou, num produto com tela, sem imagem de um arquivo versionado. Número: entregas NOT READY por README (meta 0 a partir da segunda entrega de cada projeto).
- **Status do módulo é o que existe hoje** (melhoria, pedido do dono): o **Status** virou log de tarefas. O molde diz uma frase do que existe hoje, e o gate barra id de tarefa, data ou mais de 200 caracteres; o doc do módulo deixa de pedir "classes e funções principais". Número: Status barrados pelo gate por entrega.
- **Uma fonte por assunto entre README, `CLAUDE.md` e operação** (melhoria, pedido do dono): o gate barra uma linha longa repetida entre eles. Número: linhas copiadas barradas por entrega.
- **Projeto que precisa de outro repositório** (melhoria, pedido do dono): uma suíte de testes dependia de um repositório privado vizinho. O gate avisa cada caminho relativo `../` que sai do repositório, e o `reviewer` cobra testes que não precisam de nada fora dele. Número: avisos de caminho para fora por entrega (meta 0).
- **Novidades para quem usa** (melhoria, pedido do dono): `docs/novidades.md`, uma linha por mudança visível, escrita pelo manager no commit da versão; o gate barra um minor ou major sem a entrada. Número: versões minor ou major sem nota para quem usa (meta 0).
- **`newcomer` no fechamento** (melhoria, pedido do dono): a leitura de quem nunca viu o repositório só vinha na `anonimizar`. Agora roda em paralelo com o `reviewer` final quando a versão sobe minor ou major ou a entrega muda o README ou "Preparar uma máquina"; o relatório dele traz `Verdict:`, o ledger o aceita e o gate cobra a leitura e, num FAIL, a correção depois dela. Número: achados `blocking` do `newcomer` por entrega.
- **A `anonimizar` fica para o legado** (melhoria, pedido do dono): com a lista de termos ela completa a lista em vez de perguntar do zero e cuida dos arquivos antigos e do histórico; o molde do `docs/operacao.md` só a pede antes do primeiro push numa máquina sem a lista ou num projeto anterior a ela.
- **Primeiro uso sem dados** (melhoria, pedido do dono): o spec checklist pergunta o que uma pessoa nova vê sem dados e onde aprende os termos do produto.
- **`qa` de ciclo intermediário sem a suíte de interface inteira** (melhoria, decisão do dono): num projeto do autor o `qa --full` somou 957 min contra 1051 min de `dev`, com mediana de 53 min por suíte inteira, e entregas pequenas pagaram duas suítes inteiras (troca-de-senha: 15 min de `dev` e 77 min de suíte inteira). Agora o `qa` de um ciclo roda a linha Testes inteira e a interface das telas que o ciclo tocou; o do último ciclo de várias e o do head final rodam a suíte inteira, e a checagem Full suite do gate não muda. Em troca, a tarefa que o plano marca `Global:` (escala, tema, token, componente compartilhado, helper de teste) roda a suíte de interface inteira na própria tarefa, e o `reviewer` confere a marca no plano; isso entrega o item "Mudança de escala global roda a suíte de interface inteira na própria tarefa" do backlog. Número: `qa --full` por entrega (meta 1, mais 1 por correção bloqueante) e minutos de `qa` sobre minutos de `dev`. Sai se as rodadas de correção no último ciclo subirem em duas entregas.
- **A suíte inteira roda uma vez numa entrega de um ciclo** (melhoria, decisão do dono): o `status` lista em `full_qa_blockers` o que falta antes dela (a versão como o gate a quer, a limpeza feita ou anotada como pulada, os itens adiados decididos) e o `add --full` é recusado enquanto falta algo. Número: suítes inteiras por entrega de um ciclo (meta 1).

**Ao atualizar:** os projetos existentes reprovam no gate, na próxima entrega, até o README e a documentação estarem no padrão: reordene o README, acrescente "Como usar" e, com tela, a imagem; tire tarefas e datas do **Status** dos módulos; e crie `docs/novidades.md` na próxima versão minor. Crie a lista de termos do dono (o kickoff pergunta) e rode o kickoff para acrescentar as linhas novas dos moldes.

## 1.9.0 — cada projeto se sustenta sozinho

Da rodada da `anonimizar` num projeto do autor.

- **A `anonimizar` tira as menções a outros projetos do dono** (melhoria, pedido do dono): o passo 3 trocava cada termo por um nome genérico, e um outro projeto do dono, citado 18 vezes, virou "o app de dados do carro", com uma seção inteira que só servia a ele e um caminho para dentro do repositório dele, que o leitor de fora não segue. Agora a menção sai e a frase é reescrita para se sustentar sozinha (o fato fica, a origem sai), o que só serve ao outro projeto sai com o sim do usuário, e o passo 5 enxuga tudo o que o projeto não precisa. O molde do `CLAUDE.md` ganha a regra em "Documentação": documento, plano e relatório não citam outros projetos do dono, e o que só serve a outro projeto mora lá. Número: menções a outros projetos do dono que sobram depois de uma rodada da `anonimizar` (meta 0).

**Ao atualizar:** nada muda; o kickoff traz a linha nova do molde.

## 1.8.0 — a correção espera o `qa` que roda na mesma árvore

Da noite autônoma da entrega obd-bluetooth de um projeto do autor.

- **Correção despachada com o `qa` ainda rodando** (defeito): o passo 4.3 mandava despachar o `fix-N` assim que o `reviewer` ou o `qa` desse FAIL, sem esperar o outro; num projeto sem worktree por cópia, o `dev` commitaria por baixo do build e do emulador do `qa`, contra a premissa "nenhum agente parado", que exclui o recurso que não se isola. Agora a correção espera o relatório do `qa` que verifica na árvore em que ela commitaria. Número: `fix-N` commitado com um `qa` em voo na mesma árvore (meta 0).
- **Revisão de design registrada sem reescrever o relatório do `qa`** (defeito): o `references/screens.md` mandava anexar os achados ao relatório do `qa` antes do `add`, mas o arquivo só nascia no `add --from-agent`, com o `Verdict:` do agente, e o `ledger.py` recusava `--report` junto de `--from-agent`; o manager transcreveu à mão o relatório com `Verdict: FAIL` e perdeu o texto original e a medição pelo transcript. Agora os dois vão juntos: a revisão de design fica num arquivo do manager ao lado do relatório do `qa`, que o run guarda, e o relatório do agente continua salvo e medido pelo transcript. Número: relatórios do `qa` reescritos à mão pela revisão de design (meta 0).
- **Rótulos literais no relatório do `qa`** (melhoria): o `add` recusou quatro relatórios em que o `qa` traduziu um rótulo ou escreveu uma frase depois de `ports:`. O `agents/qa.md` diz agora que os rótulos ficam literais e que `ports:` traz os números ou `none` antes de qualquer explicação. Número: relatórios do `qa` recusados pelo formato de um rótulo (meta 0).
- **Escrita reenviada no pré-mortem** (melhoria): uma fila de nova tentativa gravou em dobro e custou uma segunda rodada de correção. A pergunta "Each failure" do `templates/spec-checklist.md` pergunta agora se a operação, reenviada depois de uma falha ou de um reinício, grava uma vez só. Número: rodadas de correção por escrita duplicada em nova tentativa.
- **Verificação de interface por tela enquanto o `dev` ajusta** (melhoria, decisão do dono): um `fix-N` de revisão de design levou 107 min, contra 40 a 74 das tarefas, porque cada ajuste visual rodava a verificação de interface inteira (cerca de 13 min). O `agents/dev.md` diz agora que, ao ajustar, roda só as cenas das telas tocadas, e a verificação inteira uma vez antes do relatório. Os Minors continuam no mesmo `fix-N`. Número: minutos do `fix-N` de revisão de design acima da mediana das tarefas.
- **`anonimizar` antes do primeiro push para qualquer remoto** (melhoria, pedido do dono): o molde do `docs/operacao.md` lembrava a skill só antes de tornar o repositório público; um repositório criado privado ficava sem o lembrete, e um privado pode virar público com o histórico junto. Agora a linha vale para o primeiro push a qualquer remoto. Número: repositórios com remoto sem rodada da `anonimizar` antes do primeiro push.

**Ao atualizar:** nada muda.

## 1.7.0 — documentação depois do `qa` da suíte inteira não pede a suíte de novo

Das entregas barra-faixa-no-meio e cartao-segue-a-fonte de um projeto do autor.

- **Documentação depois do `qa --full`** (melhoria, decisão do dono): um commit só em `docs/` depois do último `qa --full` pedia a suíte inteira de novo na checagem Full suite do gate, e o `status` o apontava; foram três `qa --full` a mais em duas entregas, um deles com o emulador. Agora o que muda em `docs/` depois dele não conta. O gate continua rodando a linha Testes por conta própria. Número: `qa --full` repetidos só por documentação (meta 0).

- **Push barrado com a aprovação permanente** (defeito): em modo autônomo, com `approve --until 0.8.0` e o gate READY em v0.8.0, o `bash-guard.py` recusou o `git push origin main` porque a sessão estava numa subpasta do repositório: os caminhos de `docs/quality-reports/` eram lidos a partir dela, e o relatório não era achado. O merge local passa pela mesma conferência e caía no mesmo erro numa subpasta. Agora a conferência da aprovação roda a partir da raiz do repositório. Número: publicações cobertas pela aprovação permanente e barradas pelo hook (meta 0).
- **Tarefas que só dividem o doc de módulo** (defeito): o `references/parallel.md` despacha juntas as tarefas cujo `Touches:` só se cruza em docs de módulo, mas o `claim` as recusava; a T3 e a T4 esperaram a T2 por `docs/modulos/02-*.md`. Agora um doc de módulo (`docs/modulos/NN-*.md`) não cruza com nada no `claim`, na lista das tarefas que podem rodar juntas e na preparação da próxima entrega; o manager junta o doc na integração, como o `parallel.md` já diz. Número: tarefas serializadas só por um doc de módulo (meta 0).

**Ao atualizar:** nada muda.

## 1.6.2 — `Touches:` com a lista em sub-itens

Da entrega barra-faixa-no-meio de um projeto do autor.

- **`Touches:` em negrito com os caminhos em sub-itens** (defeito): `- **Touches:**` seguido de um sub-item por arquivo era lido como `*`, o asterisco que fecha o negrito, e o `claim` via colisão com tudo; duas tarefas independentes rodaram uma depois da outra. Agora um rótulo sem valor na própria linha (`Touches:`, `Depends on:`, `Goal:`) toma os sub-itens recuados logo abaixo dele: os caminhos entre crases de cada um, ou o sub-item inteiro quando ele não tem nenhum. Número: tarefas serializadas por um `Touches:` mal lido (meta 0).

**Ao atualizar:** nada muda.

## 1.6.1 — juntar ciclos do plano solta as execuções já retidas

Da entrega app-f1b de um projeto do autor.

- **Ciclos juntados no `scope`** (defeito): com o aval do dono para juntar os Ciclos 2 a 4 num QA só, o manager regravou o `scope` do Ciclo 2 com as tarefas dos três e removeu os outros dois, mas as execuções de `dev` já gravadas como retidas para os Ciclos 3 e 4 continuavam "held for plan cycle", porque o `ledger.py` lia o ciclo gravado em cada execução, não o `scope` atual. Agora o `scope` atual decide: uma execução retida cujo ciclo foi juntado ao aberto entra nele. Número: execuções retidas para um ciclo que não existe mais no `scope` (meta 0).

**Ao atualizar:** nada muda.

## 1.6.0 — a revisão de design confere primeiro as escalas globais

Da entrega app-f1b de um projeto do autor (PR #7).

- **Escalas globais antes das telas** (melhoria): a escala de texto do app ficou menor que a do mock (base 14 contra 16) desde a primeira entrega com tela, passou pela revisão de design do Ciclo 1 e só apareceu no Ciclo 2, quando todas as telas já entregues tinham de ser corrigidas e recapturadas. Agora cada revisão de design (`references/screens.md`) mede primeiro, numa captura, o tamanho do texto base, a unidade de espaçamento e a densidade contra o mock, e só então compara as telas. Número: achados de escala global depois do primeiro ciclo com tela, por projeto (meta 0).

**Ao atualizar:** nada muda.

## 1.5.0 — a conferência do relatório roda a suíte inteira, e o `claim` recusa o mesmo arquivo em paralelo

Da entrega app-f1b de um projeto do autor (PR #6).

- **A conferência do relatório roda a linha "Testes"** (melhoria): antes de integrar, o manager rodava os "Testes afetados", na prática os testes que o `dev` nomeou. Numa entrega, três tipos de teste quebraram sem ninguém ver (o de outra tela que a tarefa tocou, os que leem o repositório inteiro e os de telas que só a árvore de rotas carrega), e um deles custou a rodada de correção fix-2. O projeto empilhou três regras próprias para escolher os testes. Agora a conferência roda a suíte rápida inteira, a linha "Testes"; o `dev` continua com os "Testes afetados" enquanto trabalha. Número: testes quebrados que chegam ao `qa` por tarefa integrada (meta 0).
- **O `claim` recusa uma tarefa cujo `Touches:` cruza com o de uma tarefa em andamento** (melhoria; estava em espera, voltou na segunda ocorrência): o manager despachou duas vezes, de propósito, duas tarefas que mudam o mesmo arquivo, contra a regra de `references/parallel.md`. Agora o `claim` recusa e nomeia o cruzamento; sem plano ou sem `Touches:` de um dos lados (uma tarefa `fix-N`, ou um `Touches:` que só a Errata muda), passa como antes. Número: tarefas com arquivo em comum rodando juntas, por entrega (meta 0).

**Ao atualizar:** nada muda.

## 1.4.0 — itens adiados sem cópias, e a ação aprovada que o modo auto bloqueia espera o dono

Das entregas de um projeto do autor (PR #5).

- **Cópias de um item adiado entram uma vez** (melhoria): quatro itens chegavam em três cópias iguais a cada `start` (D1=D9=D15, D2=D10=D16, D3=D11=D20, D6=D13=D22), em cinco entregas seguidas, e cada cópia pedia uma decisão antes do gate. Agora o `start` junta os itens movidos com o mesmo texto, sem o "(moved here by ...)", e fica com o primeiro. Número: itens adiados repetidos por entrega (meta 0).
- **Ação aprovada que o modo de permissão recusa** (melhoria, decisão do dono): merge, push, deploy ou atualização do plugin aprovados e recusados pelo modo auto não são repetidos nem reformulados. O manager grava `note --text <para quê> --blocked <comando exato>`, um item VALIDAR com o comando e a recomendação "the user runs it", manda o aviso com o comando e segue no que não depende dele. O `ledger.py` recusa o mesmo comando de novo enquanto o item espera, e o relatório de qualidade mostra o comando junto do item. O heartbeat continua pedindo só o `status`, sem nomear a ação. Número: ações bloqueadas repetidas por entrega (meta 0).

**Ao atualizar:** nada muda.

## 1.3.1 — `--criteria` acha os critérios de uma tarefa com hífen no id

Da entrega app-f1b de um projeto do autor (PR #4).

- **`gate.py --criteria <tarefa>` com hífen no id da tarefa** (defeito): para uma tarefa `F1B-3`, o plano escreve `AC-F1B-3-1`, como o manager manda (`AC-<task>-<n>`), mas o `--criteria` só casava a forma junta (`AC-F1B3-1`) e respondia "no criterion of F1B-3" com saída 0: um PASS sem conferir nada, na entrega inteira anterior do mesmo projeto. Agora casa também os segmentos do id da tarefa em sequência, com mais um depois deles; `AC-F1B-31-1` continua fora. O gate completo já traçava todos os ids, então nada chegou ao merge sem teste. Número: tarefas do passo 4.1 conferidas à mão por falha do `--criteria`, por entrega.

**Ao atualizar:** nada muda.

## 1.3.0 — a preparação da próxima entrega não vira sobra, e nenhuma suíte morre por `timeout`

Do feedback da entrega app-f1a de um projeto do autor (PR #3).

- **A worktree da preparação `--next` não aparece como sobra** (defeito): uma worktree recém-criada para a spec e o plano da próxima entrega, ainda sem nada escrito, aparecia no `status` da entrega atual como sobra, com a ordem de removê-la e de apagar a branch. Agora `start --slug <próxima> --next --worktree <caminho>` registra a worktree, também numa preparação já aberta. Essa worktree, as das tarefas que a preparação reservou e as branches delas deixam de ser sobra. Número: pendências de sobra apontadas em trabalho vivo, por entrega.
- **O `bash-guard.py` nega um comando de "Comandos" dentro de `timeout`** (melhoria): um `qa` rodou a suíte de interface dentro de `timeout 590`, e a execução morreu depois do primeiro fluxo. A negação manda rodar em background, com log próprio. Número: execuções de `qa` perdidas por ambiente, por entrega.

**Ao atualizar:** nada muda nos ledgers. Numa preparação já aberta, dê `start --slug <próxima> --next --worktree <caminho>` uma vez para registrar a worktree dela.

## 1.2.0 — a noite autônoma não para por rodadas, e menos retrabalho no fim

Do feedback de uma entrega de um projeto do autor (PR #2).

- **No modo autônomo, as rodadas de correção não têm teto** (melhoria, decisão do dono): antes, três rodadas reprovadas paravam a entrega até a volta do usuário; uma noite parou três horas antes por três falhas de ambiente diferentes, cada uma já corrigida. Agora as rodadas seguem; o uso da conta e o fim da noite (`--until`) continuam pausando. O modo supervisionado não muda: uma rodada, depois a pergunta ao usuário, e o `extend`. As revisões de spec, plano e segurança mantêm o limite: um Critical aberto depois de três rodadas ainda para a entrega. Para que algo sempre limite a noite, o `mode autonomous` sem `--until` é recusado quando o mod não registra o uso da conta. Número: horas de noite perdidas por parada.
- **O `status` avisa quando há commit depois do `qa --full`** (melhoria): lista os arquivos que mudaram, antes de o gate pedir a suíte inteira de novo, e o passo 6 manda fazer `defer` dos Minors do `qa` final, nunca corrigi-los depois dele. Aconteceu duas vezes numa entrega, cerca de 45 min cada. Número: execuções de `qa --full` por entrega.
- **O `bash-guard.py` nega `git checkout` e `git restore` que sobrescrevem trabalho não commitado** (melhoria): numa entrega com ledger, quando o `git status` lista como alterado um arquivo que o comando restauraria. Um `dev` perdeu trabalho assim duas vezes numa entrega, contra uma lição que nenhum teste do projeto confere. Troca de branch, `restore --staged`, `--ours`, `--theirs` e `-p` passam.
- **O molde do `CLAUDE.md` pergunta se a pasta de saída da verificação e a `.superpowers/` ficam fora do watcher do servidor de dev e do linter** (melhoria): um watcher que varria 37 mil arquivos travou o app e custou uma rodada.
- **O `add` do `qa` aceita pontuação depois do veredicto** (defeito): "Verdict: FAIL." era recusado, e o manager editava o relatório à mão.
- **Sem aviso de heartbeat com a entrega pausada** (defeito): depois do fim da noite, que apaga o heartbeat, o `status` mandava criá-lo de novo.

**Ao atualizar:** nada muda nos ledgers. Uma entrega já em modo autônomo segue sem teto de rodadas; sem o uso da conta registrado, dê `mode autonomous --until <HH:MM>` na próxima vez que ligar o modo. O kickoff não mexe num `CLAUDE.md` que já existe: copie para a linha "O que a verificação grava…" de "Execução em paralelo" o trecho novo do molde e preencha como o servidor de dev e o linter deixam de varrer essas pastas.

## 1.1.0 — `anonimizar` lembrado antes de publicar

Pedido do dono: a limpeza antes da primeira publicação não pode depender de alguém lembrar de pedi-la.

- **O molde do `docs/operacao.md` lembra a skill `anonimizar`** (melhoria): a seção "Publicar" ganha uma linha para rodá-la antes de tornar o repositório público pela primeira vez, porque o dado pessoal costuma sobreviver só no histórico do git.

**Ao atualizar:** nada muda nos ledgers. O kickoff não mexe num `docs/operacao.md` que já existe: copie a linha nova do molde para a seção "Publicar" dele.

## 1.0.0 — primeira versão

Um time de desenvolvimento multiagente para o Claude Code, ligado por projeto:

- **`kickoff`** prepara um projeto novo ou existente: `CLAUDE.md`, `CLAUDE.local.md`, `docs/`, `.gitignore`, o hook de segredos e as permissões dos agentes.
- **`manager`** conduz a entrega do tamanho ao merge: spec nos pedidos grandes, plano revisado e aprovado pelo usuário, ciclos curtos com o `dev` por tarefa (as independentes em paralelo), o `reviewer` e o `qa` ao mesmo tempo e uma rodada de correção; modo autônomo, pausa pelo uso da conta, telas, várias sessões e varredura de segurança em `references/`.
- **Agentes** `discovery` (fatos das fontes brutas antes do design), `dev` (teste primeiro), `reviewer` (spec, plano e diff; só o que prova), `qa` (suíte e critérios de aceite, com a verificação de interface quando há tela) e `newcomer` (lê o repositório como quem nunca o viu).
- **`ledger.py`** registra cada execução de agente e diz o que falta; **`gate.py`** confere localmente ledger, critérios de aceite com teste, build, tipos, lint, suíte inteira, auditoria e segredos, e grava o relatório de qualidade.
- **`validar`** percorre as decisões tomadas em nome do usuário; **`atualizar`** leva o projeto a uma versão nova; **`feedback-plugin`** devolve as métricas e lições de cada entrega ao plugin; **`anonimizar`** tira dados pessoais dos arquivos e do histórico e revisa a documentação com o `newcomer` antes de publicar.
- **Hooks**: varredura de segredos, UTF-8 e caracteres invisíveis no `pre-commit`; retomada da entrega ao abrir a sessão; guarda dos comandos (pular o hook, a branch principal, `cd` relativo, servidor de dev solto, entrega fora do modo `auto`); e o mod de andamento, com a linha sob o prompt e o painel `/andamento`.
- **Checklists** de qualidade independentes de stack (`general.md` e as fatias de acesso e dados, autenticação e sessões, web e interface) e o que toda spec e todo plano respondem (`spec-checklist.md`).

**Ao atualizar:** nada muda.
