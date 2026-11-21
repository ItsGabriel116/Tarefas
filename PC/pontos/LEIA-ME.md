# Lista de tarefas — PC 2.6.1

Tarefas (recorrentes, semanais e outras) que dão pontos, trocáveis por recompensas.

## Regra de numeração das versões
A partir da versão 0.9.0, a numeração segue a regra de progressão combinada: o último componente avança de 0 até 9. Ao chegar em 9, ele volta a 0 e incrementa o componente anterior; se este também estiver em 9, o incremento continua para o primeiro componente. Exemplos: `0.9.0` → `0.9.1` → … → `0.9.9` → `1.0.0`; e `0.8.9` → `0.9.0`. Assim, não será criada uma versão `0.9.10` segundo essa convenção.

## Novidades de cada versão
Estão em [`HISTORICO.md`](HISTORICO.md), da mais recente para a mais antiga.

## Como atualizar
- **Pelo próprio programa (a partir da 1.5.0):** Configurações > Atualização do programa. Informe o repositório (já vem preenchido) e um token do GitHub só de leitura (Settings > Developer settings > Fine-grained tokens, só este repositório, Contents: somente leitura; pode ser o mesmo do celular), clique em **Buscar atualização** e depois em **Baixar e instalar**. O programa fecha, troca os arquivos e abre de novo. Com o token salvo, ele confere sozinho uma vez por dia.
- **Pelo executável pronto:** em Releases do GitHub, baixe `lista-de-tarefas-pc-vX.Y.Z-windows.zip` (Release `pc-vX.Y.Z`), feche o programa e extraia o zip por cima da pasta onde está o `Lista de tarefas.exe`. Seus dados não estão no zip.
- **Pelo código (como sempre foi):** `atualizar.bat` aplica um zip do código e `atualizacao.bat` gera o executável. Detalhes nas seções abaixo.

## Testar sem gerar o executável (Windows)
1. Feche a Lista de tarefas caso esteja aberta.
2. Dê dois cliques em `testar.bat`.
3. A janela do programa será aberta com o Python diretamente; erros de inicialização ficam visíveis no terminal.

O primeiro uso pode levar mais tempo porque cria `.venv-build` e instala as dependências fixadas. Depois, o ambiente é reutilizado e a inicialização do teste é mais rápida. O teste usa a mesma base de dados de `dist` que o executável; suas alterações são reais e não são isoladas.

## Executar testes de regressão (Windows)
Depois de executar `testar.bat` ao menos uma vez para preparar `.venv-build`, feche o programa e execute `testes.bat`. A suíte usa apenas a biblioteca padrão do Python para verificar as regras de dados e a sincronização; não abre a interface gráfica nem modifica seus dados reais.

## Gerar o executável (Windows)
Dê dois cliques em `atualizacao.bat`. Ele prepara o ambiente de build quando necessário, compila `dist\Lista de tarefas.exe` e abre o aplicativo após uma compilação bem-sucedida. Requer Python 3.10 ou superior. Feche o programa antes de compilar. Se o Python for removido ou atualizado para uma instalação incompatível, apague `.venv-build` e execute novamente.

## Atualizar tudo em um clique (Windows)
Se `atualizar.bat` já está funcionando na pasta fixa do projeto, não precisa copiar arquivos manualmente: basta colocar o ZIP da nova versão em Downloads e executar o atualizador existente. Se esta for a primeira vez que instala o atualizador, extraia o ZIP e copie os arquivos de dentro de `pontos` por cima da pasta fixa do projeto. Em ambos os casos, não apague `dist`, `.venv-build`, `dados.json`, `imagens` nem `log.txt`.

1. Coloque o ZIP desejado em Downloads. O atualizador escolhe o ZIP `lista-de-tarefas-v*-pc.zip` com a maior versão numérica (por exemplo, `0.9.3` vence `0.9.1`, `0.9.0` e `0.8.10`); em versões iguais, usa a data de modificação como desempate. Ele não escolhe pacotes sem o sufixo `-pc`, evitando misturar o projeto Android.
2. Feche o aplicativo, inclusive o ícone da bandeja.
3. Dê dois cliques em `atualizar.bat` na pasta fixa do projeto.

O atualizador extrai os arquivos em uma pasta temporária, valida que o pacote contém o código do PC, copia o código por cima do projeto sem alterar os dados persistentes e chama `atualizacao.bat`. Se não houver ZIP compatível ou o aplicativo ainda estiver aberto, a operação é interrompida antes de substituir os arquivos.

**Importante:** mantenha o executável final sempre em `dist\Lista de tarefas.exe` junto de `dist\dados.json` e `dist\imagens`. Não apague nem limpe a pasta `dist` ao atualizar; os BATs mantêm esses dados nesse local.

## Recursos
- **Tarefas**: em ordem alfabética, editáveis (nome, tipo, dificuldade, dias). Recorrentes podem aparecer só em dias
  específicos (ex.: academia seg/qua/sex); os dias aparecem abaixo de cada tarefa e, fora deles, ela fica em "Em outros dias".
- **Recompensas**: visão em lista ou em cartões (com foto, pontos e porcentagem), foto com **ajuste de recorte** (veja abaixo), arrastar para reordenar, "Ordenar por", meta em destaque (☆), resgate único ou repetível
  (as únicas vão para "Resgatadas" e dá para desfazer), preço em R$ com conversão automática pela taxa do ponto.
- **Bônus por sequência**: concluiu todas as recorrentes do dia = +1 dia de sequência e bônus. Dias sem recorrentes agendadas
  não contam nem quebram a sequência.
- **Estatísticas**: totais, melhor sequência e gráfico de pontos por semana ou por dia.
- **Meta no cabeçalho**: mostra uma miniatura da foto da recompensa escolhida como meta à esquerda do nome e da barra de progresso.
- **Aparência**: ícones nas abas (acompanham a cor), modo claro/escuro, cor de destaque, imagem do cabeçalho, ordem e visibilidade das abas.

## App do celular
O app Android fica no mesmo repositório do GitHub, na pasta `Celular` (este pacote traz só o programa do PC). Os dois se sincronizam por Wi-Fi; o histórico do app está em `Celular/HISTORICO.md`.

## Tarefas que se repetem a cada N dias, semanas ou meses
Em uma tarefa **recorrente**, além dos dias da semana, dá para escolher **“A cada N dias/semanas/meses”** (ex.: trocar a toalha
de 3 em 3 dias, a escova de dentes de 3 em 3 meses). Você informa a **primeira vez** (data em que ela passa a valer).
- A tarefa aparece quando vence e **continua aparecendo, marcada como “Atrasada há N dias”, até você fazer**.
- Depois de feita, só volta passado o intervalo, **contado a partir do dia em que você fez** (se atrasou, o prazo seguinte
  também atrasa). Enquanto isso fica em “Em outros dias”, com a data da próxima vez.
- Usa os pontos das recorrentes (conforme a dificuldade) e **não entra na sequência diária**: não quebra nem completa a sequência.
- Vale no PC (Nova tarefa > botão de repetição, ou ✎) e no celular (Nova tarefa / Editar), e sincroniza entre os dois.
Se um aparelho ainda estiver numa versão antiga, ele mostra essas tarefas todos os dias até ser atualizado.

## Tarefas com limite de vezes (“Até N vezes”)
Para tarefas que podem ser feitas **em qualquer dia, até um limite por período** (ex.: arrumar o uniforme, no máximo 5x por semana,
mesmo que sejam 2x no mesmo dia). Em uma recorrente, escolha **“Até N vezes”**, o número e o período (**dia, semana ou mês**).
- A tarefa aparece todos os dias com o botão **+1** (no celular, o botão **+**): cada toque registra uma vez e **vale os pontos da tarefa**.
  A etiqueta mostra o andamento, ex.: “2 de 5 na semana · 2 hoje”.
- Ao chegar ao limite, vai para “Concluídas” (“Limite atingido”) e volta quando o período virar. Desmarcar a caixinha desfaz a última vez.
  O botão **↶** (no celular, o menu ⋮ > “Desfazer a última vez”) desfaz a última vez registrada, mesmo antes de chegar ao limite.
- A semana começa no dia configurado em Configurações. Não entra na sequência diária.
- Se dois aparelhos registrarem vezes sem sincronizar, ao juntar valem no máximo N por período (as primeiras) e os pontos acompanham isso.
- Trocar o período de uma tarefa (ex.: de semana para mês) recomeça a contagem do novo período.
Se um aparelho ainda estiver numa versão antiga, ele mostra a tarefa como recorrente comum e não entende essas vezes até ser atualizado.

## Ajuste da foto da recompensa
Ao escolher uma imagem (na recompensa nova ou ao trocar a foto), abre a janela de ajuste: a imagem aparece inteira e uma
caixa 3:4 (formato do cartão) mostra o que vai aparecer. Arraste a caixa para mover; arraste um canto, use a roda do mouse
ou o controle **Zoom** para mudar o tamanho; **Maior área** volta ao maior recorte possível. À direita há a prévia do cartão.
Para reajustar depois: ✎ (editar) da recompensa > **Ajustar recorte…** (aplica na hora). O programa guarda o original da
foto, então dá para reajustar quantas vezes quiser sem perder qualidade. Fotos antigas (anteriores à versão 8) também podem
ser ajustadas: a foto que já estava guardada passa a ser o original.
O celular recebe a foto já recortada pela sincronização; o original fica só no PC.

## Segundo plano no PC (bandeja) e início com o Windows
Em Configurações > Sincronização automática por Wi-Fi há duas opções (ficam disponíveis no .exe):
- **Continuar rodando ao fechar a janela (ícone na bandeja)**: o X só esconde a janela; o programa segue sincronizando.
  Para abrir, clique no ícone da bandeja (ou abra o programa de novo: ele só mostra a janela que já está aberta). Para encerrar de
  verdade, use **Sair** no menu do ícone.
- **Iniciar com o Windows, já escondido na bandeja**: assim, sempre que o PC estiver ligado, o celular consegue sincronizar.
O celular só sincroniza com o PC ligado e na mesma rede Wi-Fi (não existe servidor intermediário).
Parando o mouse no ícone da bandeja, aparecem os pontos e o que falta hoje; o menu dele tem também "Nova tarefa" e "Chamar o celular para sincronizar".

## Lembrete diário pelo Windows
Em Configurações, "Lembrete diário (notificação do Windows)" e a hora. Uma vez por dia, a partir dessa hora, se ainda faltar alguma recorrente ou houver tarefa aguardando resgate, aparece uma notificação do Windows (com o ícone na bandeja) ou um aviso na janela.

## Hábitos a evitar, lembretes das tarefas e limite nas recompensas
- **Hábito a evitar** ("A evitar" no tipo da criação rápida): cada "Aconteceu" tira os pontos da dificuldade; o ↶ desfaz a última de hoje.
- **Lembrete às** (Editar tarefa): notificação naquela hora, nos dias em que a tarefa está em aberto. Desliga em Configurações > "Lembretes das tarefas".
- **Limite** (Editar recompensa, só repetíveis): até N vezes por dia, semana ou mês.

## Histórico de cada tarefa, modelos de rotina, lixeira e som
- **ⓘ na linha da tarefa:** quantas vezes foi feita (no mês, em 30 dias, no total), a sequência dela e as últimas vezes com data e hora. A linha mostra "feita às HH:MM"; Estatísticas mostra o horário mais produtivo.
- **Mais ▾ (aba Tarefas):** "Modelos de rotina" guarda um conjunto de tarefas para criar todas de uma vez; "Lixeira" guarda o que foi removido por 30 dias.
- **Configurações:** "Som ao marcar tarefas e ao resgatar" e "Atalho global Ctrl+Alt+T" (abre a nova tarefa de qualquer programa, mesmo com o programa na bandeja).

## Fixar, pausar, bônus da tarefa, resumo da semana e criar várias
- **Botão direito numa tarefa:** "Fixar no topo" (★, sempre em cima) e "Pausar…" (vai para Futuras até a data; não avisa nem quebra a sequência).
- **Bônus da própria recorrente:** +10% com 7 dias seguidos, +20% com 30, +30% com 100 (Configurações, junto do bônus por sequência).
- **Resumo da semana:** em Estatísticas; abre sozinho uma vez por semana, a partir das 18h do último dia.
- **Colar uma lista** no "Nova tarefa..." cria uma tarefa por linha.

## Quantidade e desfazer
- **Quantidade** (Editar tarefa): meta e unidade; o "+" da linha registra quanto você fez e ela conclui ao chegar na meta.
- **Ctrl+Z** desfaz a última ação (até 20, enquanto o programa está aberto); também em "Mais ▾" na aba Tarefas.

## Atalhos de teclado
F1 mostra a lista no programa. Ctrl+N nova tarefa · Ctrl+F buscar · Ctrl+1/2/3 Recorrentes/Semanais/Outras · Alt+1/2/3 Em aberto/Concluídas/Futuras · Ctrl+Tab próxima aba (Ctrl+Shift+Tab a anterior) · Ctrl+Z desfazer a última ação · F5 chamar o celular para sincronizar.

## Sincronização por Wi-Fi
- O celular inicia a sincronização: **ao abrir o app, logo depois de cada alteração feita nele, ao voltar do segundo plano e a cada 30 segundos**.
  Os dados **e as fotos das recompensas** são trocados nos dois sentidos. O celular continua funcionando sem o PC.
- **Ao abrir o programa do PC** (ou reabrir a janela pela bandeja), ele avisa pela rede os celulares que estiverem com o app aberto, e eles
  sincronizam na hora, sem esperar os 30 segundos. É um aviso por broadcast: se a rede bloquear, o celular sincroniza no ciclo normal.
- Digite no celular só o **código de pareamento** (6 dígitos, em Configurações no PC): o app **procura o PC sozinho** na rede, mesmo que
  o IP mude. O campo IP é opcional (use se a busca automática não funcionar; algumas redes bloqueiam essa busca).
- Ou toque em **Mostrar QR code** (Configurações no PC) e aponte a câmera do celular: o link abre o app já com o código e o IP.
- Em Mais > Dados e sincronização o celular mostra a **última sincronização**, ou o motivo de não ter conseguido (código incorreto,
  PC não encontrado). No PC, Configurações mostra o horário do último contato do celular.
- O Windows pode pedir autorização no Firewall (redes privadas) na primeira vez.

## Como os dados são guardados
Os dados ficam no formato de eventos: cada conclusão, resgate, desfazer e bônus é um registro com id único, e o saldo é calculado somando os registros. Por isso juntar os dados do PC e do celular não perde nem duplica pontos.

## Arquivos
- `main.py` e `app.py` — abrem o programa
- `ui_*.py` — a interface: `ui_core` (janela, cabeçalho, menu), `ui_tarefas`, `ui_recompensas`, `ui_estatisticas`, `ui_config`, `ui_dialogos` (janelas de diálogo), `ui_base` (peças comuns e tema) e `ui_avisos` (avisos e perguntas)
- `regras.py`, `dados.py` e `dados_*.py` — regras, resets automáticos, tarefas, recompensas, imagens, estatísticas e salvamento (sem interface)
- `sync.py`, `sync_incremental.py`, `sync_assinatura.py` — juntar os dados de dois aparelhos, enviar só o que mudou, e pareamento/assinatura/cifra
- `wifi_sync.py` — servidor de sincronização do PC (dados, fotos, resposta à busca do celular)
- `partes_pc.py` — divide o executável em partes no Release, para a atualização baixar só o que mudou
- `som.py` e `atalho_global.py` — sons ao marcar/resgatar e o atalho Ctrl+Alt+T do Windows
- `pacote.py` e `backups.py` — cópia dos dados em .zip (dados + fotos) e cópias de segurança
- `bandeja.py` — ícone na bandeja e início com o Windows
- `lembrete_pc.py` — lembrete diário (notificação do Windows)
- `atualizador_pc.py` — buscar, baixar e instalar a versão nova do programa pelo GitHub
- `icone.py` e `fontes_app.py` — desenho da moeda e as fontes
- `versao.py`, `subir_versao.py`, `gerar_manifesto.py`, `atualizar_nucleo.py`, `hash_requirements.py` — versão e ferramentas de manutenção
- `atualizacao.bat`, `atualizar.bat`/`atualizar.ps1`, `testar.bat`, `testes.bat` — gerar o executável, aplicar um zip do código e rodar os testes
- `dados.antes-da-v5.json` (criado na primeira abertura da versão 6) — cópia de segurança do seu arquivo antigo
- `dados.json` (criado ao usar) — tudo que você cadastra e configura
- `imagens/` (criada ao usar) — fotos das recompensas e imagem do cabeçalho


Nesta versão, a família Roboto é definida na configuração por plataforma do CustomTkinter e nas fontes nomeadas do Tk. Os arquivos TTF acompanham o pacote; não é preciso instalar a fonte no Windows. O registro é feito no processo do aplicativo e a execução registra o resultado em `log.txt`.
