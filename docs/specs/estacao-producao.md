# Estação Produção

## Por quê

Hoje a entrega termina no ✋ 2: merge, tag `v<versão>` e branch apagada (`skills/manager/SKILL.md`, passo 7). O que acontece em produção não fica registrado em lugar nenhum. O ledger não registra nem o merge, e o `start --archive` da entrega seguinte arquiva o ledger, muitas vezes antes de existir resultado. Um defeito que o dono acha em produção ou um rollback só voltam se alguém lembrar. Num app do autor, um formulário quebrado abaixo de 768 px foi achado pelo dono em produção e custou um `fix-4` e cerca de 1h15m de publicação (roadmap, "Componente reutilizado sem e2e no contexto em que é montado"). Esse item pede justamente contar "achado pelo dono em produção" por entrega.

A ideia vem da última estação de um pipeline de produto de referência ("Produção: teste em produção, ok testado ou rollback"), cujo resultado volta para o radar de triagem. É a primeira de três peças que o dono escolheu trazer, nesta ordem: Produção, Radar de triagem e Quadro do pipeline. O radar vai ler o que esta estação registra.

**Meta** (números do relatório de qualidade): "defeitos achados em produção por entrega" e "rollbacks por entrega", por origem, com meta 0. Toda versão com tag tem um resultado no relatório da entrega seguinte, e todo rollback ou defeito volta como item com decisão antes do gate seguinte. O `feedback-plugin` das duas entregas seguintes traz esses números. Se nas duas tudo ficar "sem registro", a regra sai (filtro 4 do `CLAUDE.md`).

## Objetivos

- O dono diz o resultado de uma versão publicada quando souber ("1.4.0 ok", "voltei para a 1.3.2", "achei tal defeito na 1.4.0"), e o manager o grava com `ledger.py production`.
- O resultado sobrevive ao arquivamento da entrega e não depende do ledger em curso.
- Uma versão com tag e sem resultado aparece no `status` como lembrete, nunca como pendência que trava.
- Um rollback ou defeito volta como item adiado no próximo `start`, com a recomendação "hotfix pequeno agora". O dono decide fazer, descartar ou mover, e o gate já barra item adiado sem decisão.
- O relatório de qualidade da entrega seguinte ganha a seção "Production", com o resultado de cada versão desde o relatório anterior. "Sem registro" aparece separado de "ok".
- Num projeto em que o push na branch principal já publica em produção, o manager pergunta o resultado no próprio turno do ✋ 2, depois do push.

## Fora do escopo

- Publicar, conferir o deploy ou ler monitoramento (hospedagem, Sentry). É coisa de stack, e o plugin nunca publica.
- Medir o tempo entre o merge e a produção. A hora do registro não é a da publicação, então o número seria falso.
- Atribuir o defeito à entrega que o introduziu. O registro guarda a versão em que ele foi achado.
- O radar de triagem e o quadro do pipeline, as próximas specs.
- A regra do e2e de componente reutilizado, que segue em "Em espera" até o segundo caso.

## O que não pode acontecer

- O resultado travar a entrega seguinte ou o arquivamento (o que seria um ✋ 3, recusado pelo dono).
- O manager gravar um resultado que o dono não disse, inclusive no modo autônomo.
- "Sem registro" ser contado como "ok".
- Um ledger de versão anterior deixar de ser legível.

## Abordagens

- **A. Registro à parte, cobrado no próximo `start`** (escolhida pelo dono). O resultado fica num arquivo ao lado do ledger, lido pelo `status`, pelo `start` e pelo gate. Nada trava, a volta reaproveita o caminho dos itens "moved to" e a mudança é minor.
- **B. ✋ 3: a entrega só fecha com o resultado.** É o mais parecido com o pipeline de referência. Recusado: trava o projeto que publica dias depois, contraria "nenhum agente parado" e convida a registrar "ok" só para destravar.
- **C. Só documento** (um histórico no `docs/operacao.md`). Recusado: não tem checagem nem número, nada fica legível para o radar, e preencher pede commit na branch principal fora de uma entrega.

## Desenho decidido

- **Comando** (nome decidido pelo dono): `ledger.py production --version <x.y.z> --result ok|rollback|defect [--text <texto>] [--origin <origem>]`.
  - O manager só o roda com a palavra do dono. A checagem: no modo autônomo, o comando recusa, porque o dono não está para dizer (decisão de quem escreve a spec).
  - `rollback` e `defect` exigem `--text`. `--origin` usa as cinco origens que o ledger já tem (`design`, `assumption`, `plan`, `execution`, `environment`).
  - Só o `ok` exige a tag `v<versão>`. Um `rollback` ou `defect` de versão sem tag (PR sem tag, clone sem `fetch --tags`) grava com `untagged`, para não se perder.
  - O arquivo só recebe linhas novas. O estado de uma versão é a última linha dela, e cada `defect` conta um defeito, mesmo que a versão já tenha um "ok" (decisão de quem escreve a spec).
  - Um `ok` cobre também as versões com tag anteriores a ela que ainda não têm resultado, para o caso de várias entregas publicadas juntas: elas ficam "ok, coberta por <versão>". Um `rollback` ou `defect` não cobre nada, porque só vale para a versão nomeada (decisão de quem escreve a spec).
- **Onde mora:** `.superpowers/production.jsonl`, ao lado do ledger e fora do git, como o `approval.json`. Cada linha é `{version, result, text, origin, at}` (com `covered_by` nas cobertas), num esquema estável que o radar e o `hub.py` vão ler. A cópia que fica no git é a seção do relatório de qualidade.
- **`status`:** lista as versões com tag e sem resultado como lembrete. O lembrete só aparece depois do primeiro `production` gravado no projeto, e só para as tags posteriores à primeira versão registrada, para não incomodar um projeto que nunca publica nem listar o passado inteiro.
- **Volta como item adiado** (decisão de quem escreve a spec):
  - Entrega aberta é o ledger cujo último `gate` não é READY. O item é gravado num lugar só: nesse ledger; senão, na preparação `next-` mais antiga; senão, no `start` seguinte. Um ledger já READY, à espera do arquivamento, nunca recebe o item, senão ele some no `start --archive`.
  - Nos dois casos o item traz o texto do resultado e a recomendação "hotfix pequeno agora". Cada resultado tem id `P<n>`. O vínculo com o item gerado é uma linha `{type: link, ref: P<n>, slug, item}`, que não conta como resultado nem muda o estado da versão. É por ela que nada carrega duas vezes e que o Quadro mostra onde o item está.
  - Só a escrita do `defer` é reaproveitada do caminho dos "moved to". A leitura é nova, porque aquele caminho lê o relatório commitado.
- **`gate.py --report`:** ganha a seção "Production" com as versões desde o relatório anterior (ok, rollback, defeito ou sem registro) e os dois números da meta. A seção só aparece quando o projeto tem o `production.jsonl`. O `feedback-plugin` conta a entrega sem a seção como "sem registro", e um clone novo perde só os resultados ainda não relatados (decisão de quem escreve a spec).
- **Manager:**
  - O parágrafo "Test environment before production" do passo 7 continua: publicar primeiro no ambiente de testes e provar lá o backup e o rollback. Ele ganha uma frase: ao ouvir o resultado de produção, grave com `production`. Para o prompt não crescer, o parágrafo é condensado; se não couber, o PR diz por que cresceu uma frase.
  - Quando o "Publicar" do `docs/operacao.md` do projeto diz que o push publica, a pergunta do resultado entra no turno do ✋ 2, depois da tag.
- **Versão:** minor. Os ledgers antigos seguem legíveis, e um projeto sem `production.jsonl` funciona como hoje.

## Casos de canto (revisão do Fable das três specs)

- **Onde mora com worktrees:** o `production.jsonl` mora sempre no `.superpowers/` da worktree principal, qualquer que seja o `--ledger`. Assim ele não se multiplica por frente nem some com uma worktree.
- **Trava:** o `production` e o `defer` que ele gera escrevem sob a `memoria.lock`, relendo o arquivo dentro da trava, para duas sessões não gerarem o mesmo id.
- **Texto de fora é dado:** o texto do `production` é lido da entrada padrão, nunca de um argumento, e reduzido a uma linha de 200 caracteres, sem ` -> `, como o `clean` do `hub.py`. Assim ele não forja uma decisão "moved to" no relatório nem vira comando.
- **Palavra do dono:** o adiado com origem `production` só é resolvido com a palavra do dono nesta janela. No modo autônomo ou vindo do hub, vira `note --validar` (nunca `--blocked`, que põe o texto num comando) e conta como sem decisão. O `production` também recusa um pedido repassado pelo hub.
- **Linha quebrada:** quem lê o `production.jsonl` (o `status`, o `start` e o gate) pula a linha inválida e a anuncia como aviso, com o arquivo e o número da linha. Só o comando que escreve recusa até o conserto, para uma linha truncada não travar o `start`.

## Fica para quem constrói

- O texto exato das mensagens do `status` e da seção do relatório.
- Como o gate acha "as versões desde o relatório anterior": pelas tags entre a versão do relatório anterior e a atual.
- Os testes primeiro, no `test_ledger.py` e no `test_gate.py`, incluindo:
  - um ledger de versão anterior;
  - várias versões publicadas juntas;
  - uma versão sem tag;
  - um defeito que já virou item.
- Atualizar o diagrama `docs/diagramas/fluxo-da-entrega` (ganha a estação depois do ✋ 2), `docs/como-e-uma-entrega.md`, o histórico e o roadmap (o item em espera passa a contar o número).
