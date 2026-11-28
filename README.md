<p align="center">
  <img src="icone.png" width="96" alt="Ícone do Sentinela">
</p>

<h1 align="center">Sentinela</h1>

<p align="center"><b>Seu assistente pessoal de tarefas</b> — lembretes, rotinas, planos e check-ins que perguntam como você está e sugerem o próximo passo.</p>

<p align="center">
  <img src="https://img.shields.io/badge/assistente_pessoal-de_tarefas-7c9dff?style=for-the-badge" alt="Assistente pessoal de tarefas">
</p>

<p align="center">
  <a href="https://github.com/Mecanomaniac/sentinela/releases/latest"><img src="https://img.shields.io/github/v/release/Mecanomaniac/sentinela?label=vers%C3%A3o&color=3fc8a0" alt="Versão"></a>
  <a href="https://github.com/Mecanomaniac/sentinela/actions/workflows/testes.yml"><img src="https://github.com/Mecanomaniac/sentinela/actions/workflows/testes.yml/badge.svg" alt="Testes"></a>
  <img src="https://img.shields.io/badge/plataforma-Windows%20%7C%20Linux-ff7a59" alt="Windows e Linux">
  <img src="https://img.shields.io/badge/python-3.10%2B-7c9dff?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/interface-tkinter-c77dff" alt="tkinter">
  <img src="https://img.shields.io/badge/idioma-portugu%C3%AAs-3fc8a0" alt="Português">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-f5b942" alt="Licença MIT"></a>
  <a href="https://github.com/Mecanomaniac/sentinela/releases"><img src="https://img.shields.io/github/downloads/Mecanomaniac/sentinela/total?label=downloads&color=8d909a" alt="Downloads"></a>
</p>

<p align="center"><img src="docs/captura.png" alt="Tela principal do Sentinela" width="900"></p>

## O que é

O Sentinela é um **assistente pessoal de tarefas** para o computador, que fica de guarda perto do relógio e organiza o seu dia em colunas:

| Coluna | Para quê |
|---|---|
| **Fazer** | urgências e lembretes (○ → ▶ iniciar → ✔ concluir) |
| **Rotina** | o que se repete: todo dia, dias úteis, dias da semana, mensal |
| **Planos** | médio prazo, com prazo e barra de progresso |
| **Lazer** | quanto tempo você usou em cada atividade (cada clique = 30 min) |
| **Problemas** | maus hábitos para acompanhar (cada clique = +1 vez hoje) |

Ele também pergunta **como você está** (0 a 10) e, de tempos em tempos, faz um **check-in**: sugere o que fazer agora, cobrando mais firme quando você está motivado e indo com calma quando está desanimado. Tudo fica **só no seu computador**: sem conta, sem nuvem, sem internet.

## Baixar

Na página da [última versão](https://github.com/Mecanomaniac/sentinela/releases/latest):

| Sistema | Arquivo | Como usar |
|---|---|---|
| **Windows 10/11** | `Sentinela-windows-x64.exe` | Dê dois cliques. Não precisa instalar. |
| **Linux** (x64) | `Sentinela-linux-x64.tar.gz` | Extraia e rode `./instalar.sh` (instala só para o seu usuário, sem sudo) ou `./Sentinela` direto. |

> No Windows, o SmartScreen pode avisar que o programa não é conhecido (ele não tem assinatura digital paga): clique em **Mais informações → Executar assim mesmo**.

### Windows × Linux

As duas versões são o **mesmo código** e têm as mesmas telas.

<p align="center"><img src="docs/captura-linux.png" alt="Sentinela rodando no Linux" width="760"><br><sub>O Sentinela no Linux</sub></p>

Diferenças de integração com o sistema:

| | Windows | Linux |
|---|---|---|
| Dados | `%APPDATA%\Sentinela\` | `~/.local/share/Sentinela/` |
| Iniciar com o sistema | registro do Windows | `~/.config/autostart/sentinela.desktop` |
| Atalho global Ctrl+Alt+T | sempre | em sessões X11 (no Wayland o atalho global não é permitido) |
| Ícone perto do relógio | sempre | quando o ambiente tem bandeja (GNOME precisa da extensão *AppIndicator*); sem bandeja, o X fecha o app |
| Molduras das janelas | barra de título escura, borda colorida e cantos arredondados (Windows 11) | borda colorida desenhada pelo app; a barra de título segue o tema do sistema |

## Rodar pelo código-fonte

Precisa de Python 3.10+ com tkinter (no Linux: `sudo apt install python3-tk python3-venv`).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Gerar o executável: `build.bat` (Windows) ou `./build.sh` (Linux) → pasta `dist/`.

Testes: `python -m unittest discover -s tests` · interface: `python tests/fumaca_ui.py` e `python tests/fumaca_tour.py` · bandeja e atalho (Windows): `python tests/fumaca_bandeja.py`.

## Como usar

Fechar a janela (X) deixa o Sentinela no ícone perto do relógio, e os lembretes continuam ativos. **Ctrl+Alt+T** abre o app de qualquer lugar, já na caixa de nova tarefa. Abrir o programa de novo mostra a janela que já está aberta. Para sair de vez: botão direito no ícone → Sair (ou ⚙ → Sair de vez).

## Engrenagem ⚙ (canto superior direito)

- **Ajuda: tour pelo aplicativo** — guia em 5 etapas que destaca cada área (barra Hoje, entrada rápida, Fazer/Rotina/Planos, Lazer/Problemas, humor e check-in). Também abre com **F1**.
- **Ajuda: atalhos e entrada rápida** — a cola dos marcadores e atalhos.
- **Exportar / Importar configurações** — salva num `.json` só as preferências (check-in, silêncio à noite, sempre por cima, registro por coluna, músicas, indicador do Claude, tamanho da janela, iniciar com o Windows). Tarefas, rotinas e planos não vão no arquivo e não mudam ao importar.

## Tarefas em 2 etapas

No Fazer, o círculo avança: ○ → **▶ iniciar** (vira o foco do "AGORA" e sobe para o topo) → **✔ concluir**. Clicar no ✔ reabre. Botão direito: iniciar, concluir direto ou voltar para não iniciada. Na barra Hoje, o ▶ do chip inicia e o ✓ conclui.

## Check-in e lembretes

O check-in tem "Estou fazendo uma das tarefas…": mostra a lista do dia; clicar em uma inicia/foca e fecha. "Fale comigo de novo em 5/10/15/30/40 min" só escolhe o tempo (não fecha): vale a partir de quando a janela fechar e fica lembrado como padrão. O aviso de lembrete tem "Lembrar de novo em 5/10/15/30/40 min" (em rotinas vale só para hoje, sem mudar o horário fixo).

## Lazer

4ª coluna. Cadastre a atividade uma vez; cada clique no cartão marca 1 uso = 30 min. Mostra hoje e semana (a semana começa na segunda). Clique sem querer: Ctrl+Z ou botão direito → Desfazer último uso.

## Problemas (maus hábitos)

5ª coluna, vermelha. Cadastre o hábito uma vez; cada clique conta +1 vez hoje (sem tempo). O cartão mostra hoje, ontem, a média por dia da semana anterior e um mini-gráfico de 7 dias; o topo compara o total de hoje com ontem (▲/▼). Clique sem querer: Ctrl+Z ou botão direito → Desfazer.

## Mini registro (classificar eventos)

Cada coluna tem um **☐ ✎** no título. Ligado (☑), cada clique que conta (concluir tarefa/rotina, avançar plano, +30 min de lazer, +1 problema) abre uma caixinha: um clique numa categoria já usada classifica; ou digite uma nova categoria e/ou uma nota; Esc pula. O registro fica oculto (botão direito no cartão → Ver registros) e entra nos relatórios. Desfazer o clique apaga o registro junto.

## Relatórios (fechamento do dia)

Quando o dia vira (ou ao abrir o app), cada dia terminado é resumido: vezes de cada problema, tarefas e rotinas feitas, minutos de lazer e humor médio. Fica em `dados.json` (`diario`) e também em `%APPDATA%\Sentinela\relatorios\` (Linux: `~/.local/share/Sentinela/relatorios/`): `diario.jsonl` (um dia por linha) e `problemas.csv` (abre no Excel: data;problema;vezes) e `registros.csv` (data;hora;coluna;item;categoria;nota). ⚙ → Abrir relatórios.

## Indicador do Claude (pílula flutuante)

Fica acima da barra de tarefas, no canto esquerdo (arrastável). Bateria = quanto resta da cota da semana; medidor HOJE = uso do dia em relação à meta (padrão 15%/dia). Clique para ver detalhes; botão direito para calibrar, voltar ao canto ou esconder.

É uma **estimativa** (`uso_claude.py`): soma os tokens dos registros do Claude Code em `~/.claude/projects` (só o campo `usage`, sem login nem internet) e converte em % com uma calibração: digite `/usage` no Claude Code e informe a % da semana e quando renova. Não conta o uso no site/app do Claude; recalibre se divergir.

## Entrada rápida

| Marcador | Efeito | Exemplo |
|---|---|---|
| `!` | urgente | `Pagar boleto ! @18h` |
| `@14:30` `@14h` | horário do lembrete | `Ligar @16h` |
| `@hoje` `@amanha` `@sex` `@25/12` | data | `Reunião @25/12 14:30` |
| `+30m` `+2h` `+3d` | daqui a pouco | `Tirar o bolo +40m` |
| `#diario` `#util` `#fds` `#semanal` `#mensal15` `#seg,qua,sex` | vira rotina | `Academia #seg,qua,sex @7h` |

Em Planos, a data vira o prazo. Atalhos: `Ctrl+1/2/3` muda de coluna, `Ctrl+Z` desfaz exclusão, duplo clique edita, botão direito abre mais opções.

## Versões

O Sentinela segue o [versionamento semântico](https://semver.org/lang/pt-BR/) (`MAIOR.MENOR.CORREÇÃO`). A versão atual fica em `versao.py`, aparece no menu ⚙ e as mudanças de cada versão estão no [CHANGELOG](CHANGELOG.md).

## Licença

[MIT](LICENSE) — use, modifique e compartilhe à vontade, mantendo o crédito.
