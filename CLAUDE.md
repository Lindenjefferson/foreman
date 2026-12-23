# foreman — como trabalhar neste repositório

## Propósito

Este repositório é o plugin `foreman` do Claude Code: um time de desenvolvimento multiagente e independente que constrói produtos pequenos de forma autônoma e leva cada um pelo ciclo inteiro (descoberta, triagem, desenvolvimento, testes, documentação, auditoria, segurança e operação), com a qualidade de um produto grande. O `manager` orquestra e gere a entrega; agentes especializados implementam (`dev`), revisam (`reviewer`) e validam (`qa`); o usuário só decide as questões de produto e aprova o plano e o merge.

Três princípios valem para toda mudança:
- **Só orquestração.** O plugin conduz e gere o desenvolvimento (skills, agentes, `ledger.py`, `gate.py`, princípios gerais). Não traz código, template nem configuração de produto.
- **Independente de stack.** Nada de framework, fornecedor ou linguagem. Regra de stack ou de projeto mora no `CLAUDE.md` e no `docs/lessons.md` de cada projeto.
- **Enxuto.** Toda mudança remove o que ficou desnecessário, duplicado ou sem uso. Uma regra geral curta vale mais que várias específicas.

## O que rege o plugin

Antes das regras de como mudá-lo, para que ele existe. Estas premissas valem dos dois lados, para mudar o plugin e para o que ele entrega; toda decisão de desenho responde a elas, e o que contraria uma delas não entra:

- **Nenhum agente parado.** Orquestrar é manter o trabalho andando: despachar de uma vez tudo o que já pode andar, salvo o que colide (os mesmos arquivos, um recurso que não se isola, uma dependência declarada ou falta de capacidade), e nunca encerrar a vez à espera de uma notificação ou de um relógio. A vez só termina esperando o usuário numa decisão que é dele (✋ 1, ✋ 2, o passo `ask` que o `ledger.py status` devolve), e depois de despachar o que já podia andar. Espera que dá para medir é defeito, não paciência.
- **Reduzir o tempo até a entrega pronta.** O que o plugin ganha se mede no relógio da entrega, não no número de etapas que ele cumpre. Etapa que não encurta o caminho nem evita retrabalho sai.
- **Duvidar de tudo que é proposto, inclusive do que o próprio plugin propõe.** Pedido, achado e relatório valem pelo que se confere, não por quem os trouxe — outro agente, outro modelo ou o plugin. Um pedido do dono diz por que uma ideia entra, nunca se ela é viável; o filtro de ideias abaixo diz como se confere.
- **Não executar o que não se entendeu.** Perguntar antes custa menos que uma rodada de correção: na dúvida sobre o que foi pedido, confirmar; sobre a tarefa, devolver em vez de adivinhar.
- **Simplificar em vez de complicar.** A menor mudança que resolve: ajuste cirúrgico no arquivo certo em vez de caminho novo, e o mecanismo que já existe em vez de um segundo para a mesma coisa.
- **Um repositório que o dev entende, e no git só o que é fonte.** Organização é parte da entrega, não arrumação no fim: cada arquivo que uma rodada cria é decidido entre entrar no git (fonte, documento, artefato que alguém vai ler) ou ficar fora (área de trabalho de agente, material que vem de fora, saída de build e de teste), e o que entra tem nome e lugar previsíveis, no mesmo slug da entrega. Artefato que o usuário vai ler nunca mora em pasta ignorada; a exceção são as capturas e gravações do `qa` em `.superpowers/screens/`, binárias e refeitas a cada entrega, que o relatório do `qa` nomeia uma a uma. Os documentos dizem o que existe hoje: o que saiu some do texto, sem marca, e o plano de uma entrega publicada e os relatórios anteriores ao último ficam só no git (o histórico das versões é a exceção, porque a skill `atualizar` o lê). O que a IA escreveu se enxuga ao tocar, como qualquer arquivo do plugin; remover o que o usuário escreveu vai para a aprovação dele.
- **Critério objetivo antes de começar.** Cada mudança diz qual é a meta de sucesso antes de entrar; sem ela não há como saber se funcionou, nem como aplicar o filtro de ideias, que cobra o número dessa meta.
- **O plugin não entrega o que não cumpre.** O que ele passa a exigir de uma entrega vale para ele mesmo: ou a mesma garantia existe aqui, ou este arquivo diz por que o risco é diferente. Menos aparato que uma entrega de produto é legítimo (o plugin não tem usuário, dado em runtime nem deploy); padrão mais baixo não é. Entrega melhor que o projeto que a executa é dívida, não qualidade.

## Mapa: onde cada informação mora

Cada componente tem **uma** fonte de verdade, o próprio arquivo. Os outros documentos apontam para ela com uma linha e um link, nunca copiam o comportamento.

| O quê | Onde |
|---|---|
| Fluxo de entrega, passos, regras do manager | [`plugins/foreman/skills/manager/SKILL.md`](plugins/foreman/skills/manager/SKILL.md); o que vale só numa situação (modo autônomo, pausa e uso do plano, telas, execução em paralelo, várias sessões, varredura de segurança, quadro de tarefas do projeto), em [`references/`](plugins/foreman/skills/manager/references/), um arquivo por situação |
| Hub: uma sessão que delega a vários projetos e avisa quando uma sessão de projeto espera o dono | [`skills/hub/SKILL.md`](plugins/foreman/skills/hub/SKILL.md) e a docstring de [`hub.py`](plugins/foreman/skills/hub/hub.py); o marcador de espera, na de [`hooks/espera.py`](plugins/foreman/hooks/espera.py) |
| Vigiar, deste repositório, o plugin instalado nos projetos de um hub (não vai com o plugin) | [`.claude/skills/vigiar-projetos/SKILL.md`](.claude/skills/vigiar-projetos/SKILL.md) |
| Validar as decisões tomadas em nome do usuário; pedido de feedback ao plugin | [`skills/validar/SKILL.md`](plugins/foreman/skills/validar/SKILL.md), [`skills/feedback-plugin/SKILL.md`](plugins/foreman/skills/feedback-plugin/SKILL.md) |
| Limpeza e anonimização de um projeto antes de publicar, com a leitura de quem nunca o viu | [`skills/anonimizar/SKILL.md`](plugins/foreman/skills/anonimizar/SKILL.md) e o agente [`newcomer`](plugins/foreman/agents/newcomer.md) |
| Preparação de um projeto e de uma máquina nova, allowlist de comandos, template do `CLAUDE.md` dos projetos | [`plugins/foreman/skills/kickoff/SKILL.md`](plugins/foreman/skills/kickoff/SKILL.md) e [`templates/`](plugins/foreman/skills/kickoff/templates/) |
| Papel, escopo e relatório de cada agente | [`plugins/foreman/agents/`](plugins/foreman/agents/) (`dev`, `reviewer`, `qa`, `discovery`, `newcomer`); o que eles têm em comum (skills, servidor de dev, emulador e dispositivo, processos), em [`checklists/agents-shared.md`](plugins/foreman/checklists/agents-shared.md) |
| Princípios gerais de qualidade (Invariants, acesso, testes, auth, UI, auditoria) | [`plugins/foreman/checklists/general.md`](plugins/foreman/checklists/general.md), o índice, e as fatias que ele lista, lidas quando o produto tem o que os itens delas tratam ([`access-and-data.md`](plugins/foreman/checklists/access-and-data.md), [`auth-and-sessions.md`](plugins/foreman/checklists/auth-and-sessions.md), [`web-and-ui.md`](plugins/foreman/checklists/web-and-ui.md), [`device-and-lifecycle.md`](plugins/foreman/checklists/device-and-lifecycle.md)) |
| O que spec e plano respondem (pré-mortem, premissas, domínio) | [`plugins/foreman/skills/manager/templates/spec-checklist.md`](plugins/foreman/skills/manager/templates/spec-checklist.md) |
| Regras exatas do ledger (ciclos, pendências, métricas) | docstring de [`ledger.py`](plugins/foreman/skills/manager/ledger.py); a reserva de memória entre os projetos da máquina, na de [`memoria.py`](plugins/foreman/skills/manager/memoria.py); o que o quadro de tarefas do projeto deve mostrar, na de [`board.py`](plugins/foreman/skills/manager/board.py) |
| Checagens do gate e relatório de qualidade | docstring de [`gate.py`](plugins/foreman/skills/manager/gate.py) |
| Scan de segredos, termos do dono e caminhos de home (a lista `foreman.terms`), UTF-8, caracteres invisíveis, allowlist e falso positivo | docstring de [`hooks/pre-commit-secret-scan.py`](plugins/foreman/hooks/pre-commit-secret-scan.py) |
| Hooks de sessão e de ferramenta (retomada após compactação, `foreman.home` na versão em uso, atualização pela metade, pular o `pre-commit`, branch principal (negada no modo autônomo, perguntada fora dele, também no merge), sessão de hub e agente `reviewer` (só leitura, sem aprovar, integrar nem kickoff; no hub, o abridor de contas da máquina fora do `hub.py abrir` é perguntado), fim da vez com tarefa, revisão ou `qa` prontos e não despachados, ou com `dev` rodando sem heartbeat, `cd` relativo antes de integrar, `checkout` ou `restore` sobre trabalho não commitado, comando do projeto dentro de `timeout`, servidor de dev solto, entrega iniciada fora do modo auto, texto publicado pelo `gh` com termo do dono) | docstrings de [`hooks/session-start.py`](plugins/foreman/hooks/session-start.py), [`hooks/bash-guard.py`](plugins/foreman/hooks/bash-guard.py) e [`hooks/stop-guard.py`](plugins/foreman/hooks/stop-guard.py), registrados em [`hooks/hooks.json`](plugins/foreman/hooks/hooks.json); a escolha entre `python` e `python3`, no topo de [`hooks/python.sh`](plugins/foreman/hooks/python.sh) |
| Linha de andamento, painel `/andamento` e o uso da conta em `usage-<sessão>.json` (mod) | comentário do topo de [`hooks/andamento.js`](plugins/foreman/hooks/andamento.js), listado em `modules` no `hooks.json` |
| Testes dos scripts | `plugins/foreman/skills/manager/tests/`, `plugins/foreman/skills/hub/tests/`, `plugins/foreman/hooks/tests/` (o do mod é `andamento.test.ts`) |
| Ideias (não triadas, backlog, em espera, recusadas) | [`docs/roadmap.md`](docs/roadmap.md) |
| Histórico das versões, com as notas de atualização (vai com a versão instalada) | [`plugins/foreman/UPGRADING.md`](plugins/foreman/UPGRADING.md), aplicadas pela skill [`atualizar`](plugins/foreman/skills/atualizar/SKILL.md) |
| Apresentação, começo rápido, componentes em uma linha | [`README.md`](README.md) |
| Diagramas do README (fluxo da entrega e arquitetura): a fonte Archify e o SVG exportado do visualizador | [`docs/diagramas/`](docs/diagramas/), refeitos no mesmo PR que muda o que eles mostram |
| Caminho mínimo para contribuir (clone, hook, testes, PR, quando a versão sobe) | [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Uma entrega passo a passo, para quem chega ao repositório | [`docs/como-e-uma-entrega.md`](docs/como-e-uma-entrega.md) |
| Manifesto e marketplace | [`plugins/foreman/.claude-plugin/plugin.json`](plugins/foreman/.claude-plugin/plugin.json), [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json) |

## Como as peças se encaixam

O `kickoff` prepara o projeto uma vez. A cada pedido, o `manager` dimensiona o trabalho, cria a branch, escreve spec e plano (o `reviewer` revisa o plano, e a spec num domínio sensível, e o usuário aprova o plano: ✋ 1) e roda ciclos: `dev` por tarefa, depois `reviewer` e `qa` em paralelo, uma rodada de correção. Cada execução de agente vai para o `ledger.py`, que diz o que falta. No fim, o `gate.py` lê o ledger e o `CLAUDE.md` do projeto e responde READY ou NOT READY; com READY, o usuário aprova merge e push (✋ 2). Os detalhes estão nos arquivos do mapa acima.

## Regras para mudar o plugin

- **Toda ideia passa pelo mesmo filtro antes de entrar**, venha de uma entrega, de uma revisão ou de outro modelo:
  1. o problema é conferido no código ou no ledger (tarefa, rodada, horas, tokens), de preferência com um teste que falha, e não só na descrição de quem o relatou. Uma ocorrência só entra quando custou uma rodada, mais de uma hora ou quebrou um script, ou quando é uma regra do próprio plugin impossível de seguir; o resto vai para "Em espera" até o segundo caso;
  2. a mudança cabe nos três princípios: regra geral que garante um bom produto em qualquer stack (o que é de stack ou de projeto volta para o projeto), no arquivo do componente e sem cópia;
  3. a ideia tenta primeiro virar checagem (teste, ledger, gate, hook); texto de prompt fica para o que um script não confere, e regra de prompt ignorada duas vezes vira checagem. O prompt não cresce numa versão: linha que entra tira outra, ou o PR diz por que cresceu;
  4. cada regra nova diz que número do ledger deve mudar (rodadas por ciclo, achados por origem por ciclo, horas por agente); o `feedback-plugin` da entrega seguinte traz esses números, que o `ledger.py history` soma por versão do plugin, e a regra que não mudou nada em duas entregas sai;
  5. o que muda o desenho do fluxo (tirar uma etapa, mudar quem faz o quê, mexer na segurança) vai para o usuário decidir.

  Toda ideia passa pelo roadmap e termina na seção da versão que a entregou, no histórico (`plugins/foreman/UPGRADING.md`), em "Em espera" com o sinal que a traz de volta, ou em "Recusado" com o motivo em uma linha; a que veio de um projeto sai do arquivo de atritos que o projeto mantiver (a skill `feedback-plugin` o lê) na rodada seguinte do `feedback-plugin` lá, porque o destino fica aqui. Antes de fechar cada versão, uma revisão por outro modelo, com base nos ledgers e relatórios das entregas, e uma revisão do diff inteiro e dos arquivos que ele toca tiram o que ficou repetido, específico de stack, impossível de conferir ou sem uso, e conferem que a documentação e o repositório continuam organizados: cada informação no arquivo que o mapa diz, links válidos, nenhum arquivo solto ou sem uso. Uma lição que se repete em dois projetos é candidata a princípio em `checklists/general.md`.
- **Fonte única por componente.** Comportamento novo vai para o arquivo do componente; README e este `CLAUDE.md` ganham no máximo uma linha com link. Ao mudar um componente, conferir que README, `CLAUDE.md`, `docs/roadmap.md`, o histórico e os outros componentes que o citam continuam consistentes (mesmos termos, nenhuma cópia). Única cópia permitida: os três princípios acima, idênticos palavra por palavra na seção "Propósito e princípios" do README; as duas cópias mudam juntas, no mesmo commit. Uma regra que um agente precisa e que mora num arquivo que ele não lê vai também no arquivo dele (cada agente lê o próprio e o que ele nomeia): é o caso do texto de fonte como dado, no `qa` e no `discovery`, e do teste instável, no `qa` e no manager.
- **Enxugar ao tocar.** Ao editar um arquivo, remover o que ficou obsoleto, duplicado ou sem uso, e listar o que saiu no PR.
- **Teste primeiro** para `ledger.py`, `gate.py`, `hub.py`, os hooks e o mod: o teste novo falha antes da mudança. Ledgers de versões anteriores continuam legíveis, ou a quebra vai para o "Ao atualizar" da versão no histórico (`plugins/foreman/UPGRADING.md`).
- Sem datas no texto dos documentos: o git registra quando cada coisa mudou. A origem vai como versão, PR ou "decisão do dono".
- Arquivos em UTF-8 e LF (`.gitattributes`). Prompts de skills e agentes em inglês; README, este arquivo, o roadmap e o histórico em português, e também os moldes do kickoff e os rótulos que os scripts leem no `CLAUDE.md` dos projetos ("Comandos", "Testes", "Versão"), na língua dos projetos do dono.
- Nunca `git commit --no-verify`.

## Testar e validar

```bash
out=$(mktemp -d); for t in plugins/foreman/hooks/tests/test_*.py plugins/foreman/skills/*/tests/test_*.py; do sh plugins/foreman/hooks/python.sh "$t" > "$out/$(basename "$t").log" 2>&1 & done; wait; tail -qn1 "$out"/*.log; ! grep -L "^ALL PASS" "$out"/*.log | grep .
(cd plugins/foreman && claude plugin test)
claude plugin validate plugins/foreman
claude plugin validate .
sh plugins/foreman/hooks/python.sh plugins/foreman/hooks/pre-commit-secret-scan.py --range main..HEAD
```

Cada arquivo de teste Python roda sozinho com o Python 3 (sem pytest) e imprime `ALL PASS`, e o laço os roda em paralelo, com a saída de cada um num log e o nome de cada um que falhou no fim; as suítes do `ledger.py` são vários `test_ledger*.py`, um por área, com o que é comum em `ledger_testlib.py`, para o teste primeiro rodar só a da área em poucos minutos; o `claude plugin test` roda os testes `.test.ts` do mod. Cada um sai com código diferente de zero quando um assert falha; o último varre cada commit da branch, como o gate faz nos projetos, e pega o que entrou com o hook pulado. Rode os cinco antes de abrir o PR. Não há CI: os testes rodam só localmente, porque o que o CI pegava (as suítes no Windows e o `validate`) os comandos acima pegam aqui.

Num clone novo, instale aqui o mesmo `pre-commit` que o `kickoff` instala em qualquer projeto (a premissa "o plugin não entrega o que não cumpre"), porque um hook mora em `.git/hooks` e não viaja no clone: `sh plugins/foreman/hooks/python.sh plugins/foreman/hooks/pre-commit-secret-scan.py --install-pre-commit`. Ele lê só linhas adicionadas, então os fixtures de teste já commitados não barram nada; um commit que adicione linha parecida com segredo é barrado com o fingerprint, e só o dono assina o `.foreman-secrets-allow`. As regras de permissão que o kickoff escreve em qualquer projeto valem aqui também, em `.claude/settings.json`: o `deny` do `--no-verify`, do `core.hooksPath`, do `sudo`, do force push e da edição da allowlist; o push da branch principal pergunta pelo `bash-guard.py`.

## Versão e release

- Trabalho numa branch `feat/...` ou `fix/...` a partir da `main`, entregue por PR. Mudança só de documentação fora do que se instala (`docs/`, `README.md`, este arquivo) ou de limpeza do backlog vai numa branch `docs/...` e não sobe a versão; o dono a junta à `main` por merge `--no-ff`, sem PR (decisão do dono), e quem é de fora abre PR.
- **Major, minor e patch.** Major só quando um ledger da versão anterior deixa de ser legível — a única quebra irreversível, e o teste do `ledger.py` a confere; minor quando há comportamento novo; patch quando é só correção, sem mudança de comportamento. Uma v2 significa exatamente essa quebra, nada mais.
- Cada release sobe a `version` de `plugin.json` (instalações do GitHub ficam fixas nela) e ganha uma seção no histórico (`plugins/foreman/UPGRADING.md`) com os itens entregues, que saem de `docs/roadmap.md`, o número do PR e o parágrafo "Ao atualizar" ("nada muda" quando nada muda, para a skill `atualizar` saber), que nomeia o contorno que um projeto usou à espera do conserto, para a `atualizar` procurá-lo e propor a remoção.
- As lições de uma entrega acumulam na versão seguinte e saem num ponto de parada da entrega (nenhum agente rodando); correção de script quebrado (hook, gate, ledger) pode sair sozinha. Cada item do backlog diz se é **defeito** (o plugin não faz o que o arquivo dele diz) ou **melhoria**: defeito conferido não espera na fila, sai no próximo ponto de parada; melhoria espera a versão.
- Merge e instalação do plugin atualizado só com pedido explícito do dono.
