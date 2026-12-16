# {{PROJECT_NAME}} — este computador

O Claude Code lê este arquivo junto com o `CLAUDE.md`, e ele fica fora do git: aqui vai só o que vale para esta máquina (outra máquina tem o seu). O que vale para o projeto em qualquer lugar fica no `CLAUDE.md`.

## Execução em paralelo

- Quanto uma cópia ocupa no pico, com a preparação, o armazenamento de dados e a verificação (build e suíte; a suíte inteira do `qa` à parte, se for maior): _(memória `X` GB, disco `Y` GB; ou "a medir")_
- Memória livre mínima para despachar uma cópia ou um `qa`: _(GB, entre crases; abaixo disso o `manager` espera)_
- Disco livre mínimo: _(GB, entre crases; abaixo disso o `status` avisa)_
- Com o usuário usando a máquina: _(quantas cópias pesadas ao mesmo tempo, entre crases, e a memória livre que já conta como falta)_

## Ambiente

- Ambiente dos comandos: _(o prefixo, entre crases, que todo comando do projeto precisa nesta máquina, como `export PATH="/c/ferramentas/node:$PATH"`; o `gate.py` e os agentes o rodam antes de cada comando; sem ele, nada)_

## Quadro de tarefas

Só quando o `CLAUDE.md` diz que o projeto tem quadro.

- Site: _(o endereço da ferramenta)_
- Servidor: _(o servidor MCP do conector nesta máquina, como `mcp__nome`)_
- Padrão de cards: _(o caminho do arquivo com o formato dos cards, ou "nenhum")_

## O que o projeto deixa na máquina

O que o projeto cria fora do código nesta máquina (emuladores, clones de build, cópias, pastas de saída, pilhas de contêiner). O `ledger.py footprint` mede só isso, sem varrer o disco, e o aviso de disco do `status` manda rodá-lo quando o disco cai.

- _(um caminho ou glob por linha, entre crases, seguido do que é, como `~/.android/avd/app-*.avd` emuladores do app)_
- Comando: _(opcional, entre crases, escrito para o shell das linhas de "Comandos" do `CLAUDE.md` (no Windows, o Git Bash), depois do "Ambiente dos comandos": o que não é caminho, como uma pilha de contêineres; imprime uma linha por item, com o nome e o tamanho no fim, como `1.5GB`)_

## Uso da conta

O mod do plugin grava o uso da assinatura (janela de 5 horas e semana) ao lado do ledger, e o `manager` economiza ou pausa por ele. Sem estas linhas valem os números padrão.

- Economia a partir de quanto uso, em %: _(padrão 60: o `reviewer` passa a sonnet e roda uma cópia por vez)_
- Pausa a partir de quanto uso da janela de 5 horas, em %: _(padrão 85: nada novo é despachado até o reset)_
- Pausa a partir de quanto uso da semana, em %: _(padrão 95)_
- Sempre econômico: _(sim, entre crases, numa conta Pro, para economizar desde o início; padrão não)_
