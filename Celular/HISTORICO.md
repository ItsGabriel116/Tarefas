# Lista de tarefas — app do celular (Android): histórico das versões

Da mais recente para a mais antiga. A visão geral do projeto está no [`README.md`](../README.md).

## 2.5.5 — textos que não cabiam

- A ajuda do lembrete e a ordem "Manual" das recompensas cabem na tela.

## 2.5.4 — telas internas e textos

- Telas vazias com o próximo passo, aviso no lugar do gráfico vazio, "FALTA 1" no singular e textos que não cabiam ajustados.

## 2.5.3 — atualização sem pular para as Transferências

- **Buscar e baixar atualização** abre a página da versão nova no navegador, e o APK é baixado por lá. Antes abria o link direto, e no Brave a tela de Transferências entrava por cima do aviso de confirmação.

## 2.5.2 — tema Cyberpunk novo

- Tema Cyberpunk com visual de HUD: topo em bloco amarelo, cores neon, cantos cortados em duas pontas, rótulos em letra de terminal e barra com contorno ciano.

## 2.5.1 — tela Mais mais limpa

- "Mais" sem o cartão de pontos, com as opções em cartões e o aviso de sincronização só no topo.

## 2.5.0 — busca na lupa e barra de dificuldade

- Busca recolhida numa lupa, barra fina de dificuldade no lugar da bolinha, cartão do topo alinhado e aviso do PC mais compacto.

## 2.4.9

- Painel do topo em cartão (pontos, sequência com selo e aviso de sincronização embaixo) e texto "Liberada após 3× …" nas complementares.
- Correção: com um fundo escolhido (Ônix etc.), o fundo da tela continuava azulado.

## 2.4.8 — tela de tarefas mais enxuta

- Aviso de sincronização em uma linha (toque abre Dados), texto "Liberada: …" nas complementares, "Desfazer última ação" em Mais, sem o número em "Em aberto" e sem o link de futuras.

## 2.4.7 — tela de tarefas mais clara

- Barra de baixo mais visível, "falta 1 recorrente", cartões mais compactos, "X" da busca só com texto e contadores com nome.

## 2.4.6 — correção da barra

- Correção: a barra de baixo sumia atrás dos botões do Android.

## 2.4.5 — barra flutuante

- A barra de baixo ficou flutuante, arredondada e só com ícones.

## 2.4.4 — ícones novos

- Ícones novos nos menus, iguais aos do PC.

## 2.4.3 — formulário mais enxuto

- Os formulários de tarefa não têm mais "Hábito a evitar" nem "Quantidade (meta)". Tarefas antigas com essas opções continuam como estão até serem editadas.

## 2.4.2 — tarefa complementar

- **Tarefa complementar:** no formulário da tarefa, escolha "abrir depois de" outra tarefa e quantas vezes (ex.: trocar a toalha após 3 banhos). Ela não entra na sequência diária.

## 2.4.1 — barra mais enxuta

- A barra de baixo ficou com Tarefas, Saúde e Mais; Recompensas e Estatísticas abrem por dentro de Mais.
- Excluir uma tarefa agora pergunta antes; a lixeira e os modelos de rotina saíram.

## 2.4.0 — aba Saúde

- **Nova aba Saúde:** água do dia (até 10 pontos) e academia (ficha com séries, repetições e peso ou tempo/distância; 30 pontos por treino concluído, um por dia). Sincroniza entre PC e celular: atualize os dois.

## 2.3.7 — limite das cópias de segurança

- **Cópias de segurança:** a diária e a de antes de sincronizar agora dividem o limite: ficam as 5 mais recentes ao todo (as manuais são contadas à parte).

## 2.3.6 — atualização sem token

- O repositório agora é público: a busca de atualização não pede mais token nem nome do repositório, e o token salvo por versões anteriores é apagado do aparelho.

## 2.3.5 — cartões de recompensa do mesmo tamanho

- Na visão em cartões, o nome e os detalhes ocupam uma altura fixa: um cartão com mais informações (ex.: limite) não fica mais alto que os outros.

## 2.3.4 — "Resgatado" e QR code do PC

- **Recompensa com limite:** quando o limite do período é usado (ex.: 1× no mês), a caixa fica cinza e o botão mostra "Resgatado" até o período virar.
- **Correção (QR code):** o APK não registrava o endereço `listatarefas://` no Android, e o link do QR code do PC não era reconhecido.

## 2.3.3 — barras da data em todas as teclas

- **Correção (Pausar tarefa):** no 2.3.2 a barra só entrava depois do dia (`26/112026`), e a data continuava sendo recusada. Agora as barras são refeitas a cada tecla (`26/11/2026`), também ao apagar, e uma data com as barras fora do lugar, como `26/112026`, também é entendida.

## 2.3.2 — datas digitadas só com números

- **Correção (Pausar tarefa):** o campo "Ou até a data" recusava a data digitada no teclado numérico (que não tem a barra), com o aviso "Digite a data como dd/mm/aaaa", e a tarefa não pausava. Agora as barras entram sozinhas enquanto você digita (`26122026` vira `26/12/2026`), e a data também vale se vier só com números ou com `-` e `.`.
- O campo "Primeira vez em" (tarefa por intervalo) ganhou o mesmo teclado numérico e as barras automáticas.

## 2.3.1 — textos das Configurações dentro da tela

- **Correção:** os interruptores com texto comprido (resgatar ao marcar, deslizar o cartão, buscar enquanto digita, lembretes, tema Cyberpunk, bônus da sequência e "hábito a evitar" na tarefa) passavam da borda da tela. Agora o texto quebra em várias linhas ao lado do interruptor, e tocar no texto continua ligando e desligando.

## 2.3.0 — APK menor

- **APK ~0,9 MB menor:** saem o SQLite (o app não usa banco de dados) e a parte do Pillow que desenha texto com fontes (o app só abre e reduz fotos).

## 2.2.0 — APK menor

- **APK ~0,7 MB menor:** os codecs de texto chinês, japonês e coreano e o compressor zstd do Python (bibliotecas nativas que o app nunca usa) ficam fora do APK.

## 2.1.0 — APK menor

- **APK ~1 MB menor (31,1 → ~30 MB):** partes da biblioteca padrão do Python que o app nunca usa (ferramentas de teste, depurador, multiprocessamento, e-mail por IMAP/SMTP, etc.) ficam fora do APK.

## 2.0.0 — abertura, desfazer e Constância mais rápidos

- **Abrir mais rápido:** se o arquivo de histórico é exatamente o que o app gravou (selo SHA-256 guardado no dados.json), ele não é conferido registro por registro de novo ao abrir.
- **Desmarcar e desfazer sem refazer a conta inteira:** só o registro desfeito é descontado.
- **Constância:** o quadro olha só as semanas que mostra.

## 1.9.0 — mais rápido e mais leve

- **Recalcular só o que mudou:** marcar, resgatar, registrar quantidade e resgatar recompensa continuam a conta de onde ela parou, em vez de reler o histórico inteiro a cada toque.
- **Sincronização mais rápida:** juntar os dados do PC continua a conta do celular e só soma o que chegou.
- **Cópias de segurança compactadas** (.json.gz, ~9x menores); as antigas continuam valendo.
- **APK menor:** saíram partes de bibliotecas que o app nunca usa (login OAuth do Flet, backend "trio", ferramentas de teste do Flet e suporte a PDF do Pillow), cerca de 0,8 MB.

## 1.8.0 — gráfico por mês, tarefas com quantidade e desfazer qualquer ação

- **Gráfico por mês:** em Estatísticas, nova opção "Meses" (pontos dos últimos 12 meses).
- **Tarefa com quantidade:** no formulário da tarefa, "Meta" e "Unidade" (ex.: 2000 ml). O cartão mostra "500/2000 ml" e uma barra; o "+" pergunta quanto você fez (com atalhos de ¼, ½ e o que falta) e o menu ⋮ tem "Tirar o último registro". Ao chegar na meta, a tarefa fica marcada (ou já resgatada, com o resgate automático ligado). Os registros do PC e do celular se somam.
- **Desfazer qualquer ação:** o botão ↶ ao lado dos pontos, no topo, volta a última ação (marcar, resgatar, criar, editar, remover, fixar, pausar, quantidade, resgatar recompensa…), enquanto o app está aberto.
- **Gravação mais rápida:** salvar os dados ficou cerca de 2x mais rápido.

## 1.7.0 — mais rápido

- **Contas da tarefa mais rápidas:** o bônus da sequência, o histórico da tarefa, o horário produtivo e o resumo da semana usam um índice montado uma vez, em vez de reler todo o histórico a cada toque.
- **Abertura mais rápida:** se nada mudou desde a última vez (mesmo dia, mesmos registros, mesmas tarefas), o app não recalcula o saldo e as estatísticas ao abrir.
- **Menos gravações:** com o "resgate automático" ligado, marcar uma tarefa grava os dados uma vez só (antes eram duas); criar as tarefas de um modelo de rotina também grava uma vez só.

## 1.6.0 — fixar no topo, pausar tarefa, bônus por sequência da tarefa, resumo da semana e criar várias

- **Fixar no topo:** menu ⋮ do cartão > "Fixar no topo". A tarefa ganha um alfinete e fica sempre em cima, em qualquer ordem. Sincroniza com o PC.
- **Pausar uma tarefa até uma data:** menu ⋮ > "Pausar…" (amanhã, 1 ou 2 semanas, 1 mês ou uma data). Pausada, ela vai para Futuras com "pausada até dd/mm", não avisa e não quebra a sequência; volta sozinha depois. "Retomar" no menu tira a pausa antes.
- **Bônus pela sequência de cada recorrente:** 7 dias seguidos rendem +10% de pontos; 30 dias, +20%; 100 dias, +30%. Desliga em Configurações > Bônus por sequência de dias.
- **Resumo da semana:** em Estatísticas, botão "Resumo da semana" (com as semanas anteriores). A partir das 18h do último dia da semana ele aparece sozinho, uma vez, ao abrir o app.
- **Criar várias tarefas colando uma lista:** no "Nova tarefa", cole vários nomes no campo Nome, um por linha: cria uma tarefa por linha com o tipo, a dificuldade e os dias escolhidos.

## 1.5.0 — histórico da tarefa, hora feita, modelos de rotina, lixeira, som, tamanho do texto e QR code

- **Histórico de uma tarefa:** no menu ⋮ do cartão, "Histórico": quantas vezes foi feita no mês, nos últimos 30 dias e no total, a sequência dela e as últimas vezes com data e hora.
- **Hora em que foi feita:** o cartão da tarefa concluída mostra "feita às 07:40". Em Estatísticas, novo cartão "Horário mais produtivo".
- **Modelos de rotina:** Mais > Modelos de rotina. "Novo modelo" guarda um conjunto de tarefas (ex.: "Rotina da manhã"); o botão ao lado do modelo cria todas de uma vez (as que já existem com o mesmo nome são puladas). Sincroniza com o PC.
- **Lixeira:** Mais > Lixeira. Tarefas e recompensas removidas ficam 30 dias e podem ser restauradas (voltam também no PC).
- **Som ao marcar e ao resgatar** (opcional, Configurações): um som curto ao concluir uma tarefa e ao resgatar. Com o celular no silencioso, fica quieto.
- **Tamanho do texto** (Configurações > Aparência): Pequeno, Normal, Grande ou Enorme, só neste aparelho e por cima do tamanho do sistema.
- **Conectar pelo QR code do PC:** no PC (1.7.0), Configurações > "Mostrar QR code". Aponte a câmera do celular e toque no link: o app abre, guarda o código e o IP do PC e já sincroniza.

## 1.4.1 — anotações nas tarefas

- **Anotações:** campo "Anotações" no formulário da tarefa (detalhes, links, endereço; até 2000 caracteres). A tarefa mostra "anotações" no cartão, e o menu ⋮ ganha "Ver anotações": o texto dá para selecionar e copiar, cada link vira um botão que abre no navegador, e "Editar" volta ao formulário. Sincroniza com o PC.

## 1.4.0 — hábitos a evitar, lembrete por tarefa, limite nas recompensas, constância, planilha e foco

- **Hábitos a evitar:** no formulário da tarefa, "Hábito a evitar". Cada vez que acontecer, toque no ⊖ (ou deslize para a direita): tira os pontos da dificuldade na hora (o saldo pode ficar negativo). O cartão mostra quantas vezes foi hoje, e dá para desfazer pelo aviso ou pelo menu ⋮. Não entra na sequência nem no "faltam N".
- **Lembrete de uma tarefa:** campo "Lembrete às" no formulário (ex.: 08:00). Chega uma notificação nesse horário nos dias da tarefa, só se ela ainda não foi feita (recorrentes nos dias delas; semanais até serem feitas na semana; outras até serem feitas). Usa as notificações ligadas em Configurações.
- **Limite nas recompensas:** nas repetíveis, "Limite: até N vezes por dia/semana/mês". Passou do limite, o resgate avisa quando libera. O cartão mostra "limite 0/1 na semana".
- **Constância** (Estatísticas): um quadradinho por dia das últimas 15 semanas, mais forte nos dias em que você fez mais recorrentes; o mais forte é o dia que contou na sequência. Segure num dia para ver quantas foram.
- **Exportar planilha:** no Histórico, "Exportar CSV" salva todo o histórico de pontos (data, hora, tipo, descrição, pontos e saldo), pronto para o Excel ou o Google Planilhas.
- **Foco (temporizador):** no menu ⋮ de uma tarefa, "Foco". Escolha 5 a 60 minutos; uma faixa mostra o tempo restante, e no fim a tarefa é marcada sozinha (com "Desfazer") e o celular vibra. Com as notificações ligadas, avisa mesmo com o app fechado.
- As notificações agora só cancelam o que saiu da agenda: um lembrete que acabou de chegar não some mais quando a agenda é refeita.

## 1.3.0 — atalhos no ícone, widget, deslizar, desfazer, minha ordem e botão na notificação

- **O app agora se chama "Tarefas" de verdade.** A troca anunciada na 1.2.1 ficou de fora daquela versão por engano; entra nesta.
- **Atalhos no ícone:** segurando o ícone do app aparecem "Nova tarefa", "Resgatar tudo" e "Sincronizar". Dá para arrastar cada um para a tela inicial.
- **Widget na tela inicial:** pontos, quantas recorrentes faltam hoje (ou "feitas ✓"), quantas aguardam resgate e a meta. Tocar abre o app. Ele se atualiza quando o app muda algo e, sozinho, a cada 30 minutos; se o dia virar sem o app ser aberto, pede para abrir. Para colocar: segure numa área vazia da tela inicial → Widgets → Tarefas.
- **Deslizar o cartão da tarefa:** para a direita marca (ou registra mais uma vez, nas com limite), para a esquerda remove (com Desfazer). Dá para desligar em Configurações. Deslizar em cima de um cartão não troca mais de aba; para trocar, deslize fora dos cartões ou toque na barra de baixo.
- **Desfazer ao marcar:** depois de marcar, aparece "Desfazer" por alguns segundos (o de remover já existia).
- **Minha ordem:** no menu de ordem da lista, "Minha ordem" mostra uma alça ⠿ em cada cartão para arrastar. A ordem sincroniza com o PC, que também ganhou "Minha ordem" no menu (no PC ainda não dá para arrastar).
- **Botão na notificação:** quando há tarefas aguardando resgate, o lembrete diário vem com "Resgatar tudo", que abre o app e resgata.
- **Meta no topo:** agora diz quanto falta ("faltam 110").

## 1.2.1 — ícone do app e nome "Tarefas"

- **O app se chama "Tarefas" no celular** (embaixo do ícone, na lista de apps e nas notificações). É o mesmo app: atualiza por cima, sem perder nada.
- **Escolha do ícone** (Mais → Configurações → "Ícone do app"): moeda (o de sempre), Cyberpunk, Halloween ou **Automático**, que segue o tema (Cyberpunk com o tema Cyberpunk, abóbora no Halloween de outubro, moeda no resto do ano).
- A troca acontece quando você sai do app, porque em alguns celulares ela fecha o app. **No Samsung, trocar o ícone costuma tirar o atalho da tela inicial**: o app continua na gaveta de apps, é só arrastar o atalho de novo. Quem não mexer na opção continua com a moeda e nada muda.
- **Ícone temático do Android 13+:** o ícone agora tem a versão de uma cor, então segue as cores do papel de parede quando "Ícones de apps" estiver ligado em Papel de parede e estilo → Paleta de cores.
- Prints automáticos: mais uma tela, a seção do ícone.

## 1.2.0 — subtarefas, lembrete por notificação, cantos cortados e APK menor

- **Subtarefas.** No formulário da tarefa, o campo "Subtarefas" (uma por linha, até 30). Elas aparecem embaixo do nome com um quadradinho cada e um contador ("Subtarefas 1/3"). Marcar a última marca a tarefa sozinha. Recomeçam junto com a tarefa (a cada dia nas recorrentes, a cada semana nas semanais). Com a tarefa já marcada, ficam travadas; desmarque a tarefa para mexer nelas. Sincronizam com o PC, que mostra o andamento.
- **Lembrete diário por notificação** (Mais → Configurações, desligado de início). Ao ligar, o Android pede a permissão. Na hora escolhida (padrão 19:00) chega uma notificação, mesmo com o app fechado, dizendo quantas recorrentes faltam e se há tarefas aguardando resgate. Se não faltar nada, não avisa. O app agenda os próximos 7 dias e refaz a agenda sempre que algo muda; os lembretes continuam depois de reiniciar o celular.
- **Cantos cortados no tema Cyberpunk.** Cartões de tarefas e recompensas, estatísticas, botões, chips, diálogos e o botão "+" ganham os cantos em diagonal das telas do jogo.
- **APK com cerca de metade do tamanho** (~29 MB em vez de ~58 MB): as bibliotecas nativas vão comprimidas e o Android as descompacta uma vez, na instalação.
- **Vibração curta** ao marcar uma subtarefa.
- **Prints automáticos:** a cada pedido de mudança no GitHub, as telas principais (tema padrão, Cyberpunk e claro) são fotografadas no tamanho do S24 Ultra, para conferir a aparência antes de aceitar.

## 1.1.5 — atualização mais clara

- **Atualização sem o "app fantasma" confuso.** Ao tocar em "Buscar e baixar atualização", antes de abrir o navegador o app troca para uma tela "Atualizando para a versão X", com os três passos (baixar, instalar, abrir pelo instalador) e um botão para voltar. É essa imagem que o Android guarda nos apps recentes, então o card que sobra depois da instalação deixa de mostrar a versão antiga do app. Tocar nele abre a versão nova normalmente.
- **Aviso "Atualizado: versão X → Y"** na primeira abertura depois de instalar uma versão nova. (Começa a valer a partir da próxima atualização: esta versão só anota em qual você está.)
- **Por que o card não some sozinho:** tirar um app da lista de recentes exige um comando nativo do Android que o Flet não oferece. Se ele continuar lá, é só arrastá-lo para fora; não há outro app rodando.

## 1.1.4 — tema Cyberpunk mais suave, botões e desempenho organizados

- **Tema Cyberpunk mais confortável.** O amarelo neon cheio cansava a vista em botões e barras grandes. O amarelo ficou 31% menos brilhante (`#D9C93B`), o vermelho 14% (`#E0304F`), o ciano 20% (`#3FC1D1`) e o texto 15%. Tudo continua bem legível: texto preto no botão amarelo tem contraste 12,4:1 (o mínimo recomendado é 4,5:1).
- **Salvar e Sincronizar lado a lado** em Dados e sincronização, do mesmo tamanho.
- **Quadro de Desempenho organizado.** Em vez do texto corrido: dois números em destaque (montar e enviar, com o pior caso embaixo) e uma tabela por tela (vezes, típico e pior), das mais lentas para as mais rápidas, com nomes legíveis ("Configurações" em vez de "config").
- **Correção:** a aba Estatísticas era medida com o nome "mais", e por isso não aparecia no desempenho.

## 1.1.3 — tema Cyberpunk

- **Tema Cyberpunk** (Mais → Configurações → Aparência, só neste aparelho): amarelo e vermelho neon sobre quase preto, com ciano de apoio.
  - Os pontos aparecem em **eurodólares (€$)** em todo o app: cabeçalho, selos das tarefas, recompensas, meta e histórico.
  - As bolinhas de dificuldade viram ciano (fácil), amarelo (média) e vermelho (difícil); no histórico, ganhos em ciano e gastos em vermelho.
  - Sempre escuro. Enquanto ligado, vale por cima do modo, da cor de destaque, do fundo e do tema de Halloween; ao desligar, a aparência de antes volta como estava.
- Só o celular: o PC não muda e a sincronização não leva o tema (a aparência já era de cada aparelho).

## 1.1.2 — limpeza de código morto

- **Código morto removido (sem mudança de comportamento):** `_wifi_em_execucao` (atribuído e nunca usado); duas variáveis sem uso no início do deslize entre abas; `import datetime` repetido dentro de duas funções; e `_busca_viva`, que guardava o mesmo campo duas vezes, virou `_campo_busca`.
- **Núcleo:** saíram de `dados.py` sete nomes internos reexportados que ninguém usava (por isso o PC também sobe de versão).

## 1.1.1 — busca sem fechar o teclado, documentação e testes reorganizados

- **Busca sem fechar o teclado.** A cada letra o app redesenhava a tela inteira, e o Android fechava o teclado. Agora a busca troca só os cartões da lista; o cabeçalho, o botão "+" e os filtros (com o campo de busca) não são tocados.
- **Selo de pontos mais estreito.** Na 1.1.0 ele ficou largo demais (sobrava espaço com "+5" e o texto da tarefa quebrava). Continua com a mesma largura em todos os cartões, só que na medida do "+100".
- **Desempenho medido no aparelho (S24 Ultra):** montar a tela leva cerca de 6 ms e enviá-la, 7 ms; só o primeiro desenho passa de 100 ms. Não há o que otimizar aqui por enquanto.
- **Testes e script do núcleo em cópia única.** Os 9 testes que valem para os dois projetos e o `atualizar_nucleo.py` existem só em `PC/pontos`; a pasta `Celular` os recebe junto com o núcleo (`python PC/pontos/atualizar_nucleo.py --levar Celular`).
- **Documentação dividida.** A visão geral do repositório está no `README.md` (que o GitHub mostra na página inicial); as novidades de cada versão ficam neste `HISTORICO.md` (celular) e em `PC/pontos/HISTORICO.md`. O `LEIA-ME.md` do PC ficou só com o que o programa é e como usar.
- **Cache do build menor e mais rápido.** A pasta do Flutter saiu do cache: o job caiu de 502 s para 416 s na medição (o tempo varia de um build para outro; sem cache nenhum foi de 533 a 752 s).

## 1.1.0 — filtros da aba Tarefas alinhados

- **Filtros alinhados (visto num S24 Ultra).** Três acertos na aba Tarefas:
  - **Categorias:** o nome fica em cima e a contagem embaixo ("Recorrentes" / "3 de 7"), centralizados. Numa linha só o texto quebrava em dois botões e não no terceiro.
  - **Estados:** "Em aberto", "Concluídas" e "Futuras" voltam a caber numa linha só (antes "Futuras" caía sozinha para a linha de baixo, empurrada pela lupa e pelo botão de ordem).
  - **Busca e ordem:** ganharam uma linha própria — o campo "Buscar tarefa" fica sempre à mostra, com o botão de ordem ao lado. Não há mais a lupa para abrir e fechar.
- **Selos de pontos do mesmo tamanho**, para as moedas ficarem numa coluna só.
- Só aparência: dados, regras e sincronização não mudam (não exige atualizar o PC).

## 1.0.9 — sincronização cifrada, núcleo único, testes nos pull requests

- **Conteúdo da sincronização cifrado.** Além de assinados, os pedidos e as respostas agora trafegam embaralhados com a chave do pareamento: quem escuta a rede não lê mais as tarefas nem os pontos (ainda dá para ver que houve sincronização e o tamanho aproximado). Liga sozinho quando os dois lados estão atualizados (PC 1.4.0 + celular 1.0.9), sem parear de novo; com um lado antigo segue como antes. É uma montagem própria com peças padrão (Diffie-Hellman, HMAC, SHAKE-256), só com a biblioteca do Python: não é um protocolo auditado como o TLS.
- **O núcleo existe uma vez só no repositório**, em `PC/pontos`. A pasta `Celular/src` recebe uma cópia na hora de testar ou gerar o APK (`python atualizar_nucleo.py --copiar`, dentro de `Celular`); os workflows fazem isso sozinhos. Não há mais como as duas cópias ficarem diferentes.
- **Testes do celular nos pedidos de mudança (pull requests).** Os testes e a fumaça com o Flet real rodam antes de aceitar; o APK continua sendo gerado só na `main`.
- **Releases:** o do APK é sempre marcado como o mais recente (é nele que o app procura a atualização); os do programa do PC (`pc-vX.Y.Z`) ficam à parte.
- **Para testar fora do GitHub:** rode `python atualizar_nucleo.py --copiar` dentro de `Celular` antes dos testes.

## 1.0.8 — medidas no aparelho, busca ao digitar, testes de build

- **Medidas de desempenho no aparelho.** Em Mais → Dados e sincronização, no fim da tela, aparece quanto tempo as últimas telas levaram: para montar (Python) e para enviar ao aparelho (Flet). É o que faltava para saber onde o celular gasta tempo; a parte de montar, medida fora do aparelho, já era rápida (12 ms para 40 cartões).
- **Busca enquanto digita.** A lista filtra a cada letra; o campo de busca é o mesmo controle a cada redesenho, para o teclado não fechar. Se no seu aparelho o teclado fechar ao digitar, desligue em Configurações ("Buscar tarefas enquanto digito") e a busca volta a valer só ao confirmar.
- **Workflow (só execução manual, nunca publica):** `opcoes_extras` passa opções ao `flet build` e `cache = nao` mede o build sem o cache. O resumo do build mostra o tempo do `flet build` e o tamanho de cada pasta do cache.
- **O que as medições mostraram (build de teste em 14/11):**
  - `--android-legacy-packaging` gera um APK de **29 MB** em vez de 57,7 MB (as bibliotecas vão compactadas). Em troca, o Android as extrai ao instalar, então o app ocupa mais espaço instalado. **Não está ligado**; para ligar, acrescente a opção em "Gerar APK" no workflow.
  - O cache de 3,4 GB economiza cerca de 1 minuto num build de 9: sem ele o job levou 561 s, com ele 502 s. Ficou como está.
- **Testes:** `ResumoDesempenhoTests` em `test_preferencias.py` e a fumaça com o Flet real cobrindo a busca ao digitar.

## 1.0.7 — desfazer remoção, busca e ordem, sincronização assinada

- **Desfazer ao remover tarefa.** Remover não pergunta mais: a tarefa some e aparece embaixo "removida — Desfazer" por 8 segundos. Desfazer traz a tarefa de volta com as conclusões dela, mesmo que a remoção já tenha chegado ao outro aparelho.
- **Busca e ordem da lista.** Lupa e botão de ordem ao lado dos estados (a busca vale ao confirmar no teclado). Busca por nome (sem diferença de acentos e maiúsculas) e ordem por nome, pontos, dificuldade ou criação. A ordem é uma preferência de cada aparelho.
- **Sincronização assinada (novo `sync_assinatura.py`, no núcleo).** O código de 6 dígitos não trafega mais. Na primeira sincronização os aparelhos fazem um pareamento (Diffie-Hellman) e passam a assinar cada pedido e cada resposta (HMAC-SHA256); um pedido copiado da rede não vale de novo. Acontece sozinho, com o mesmo código já digitado. "Gerar novo código" no PC desfaz os pareamentos. **Limites:** os dados continuam sem criptografia (quem escuta a rede ainda os lê; só não consegue mais se passar por um dos aparelhos nem ler o código), e alguém que consiga ficar ENTRE os dois aparelhos no momento do pareamento ainda pode tentar descobrir o código. Vale só com PC 1.3.8 + celular 1.0.7; com um lado antigo tudo segue como antes (código no cabeçalho).
- **Núcleo compartilhado:** `regras.py`, `dados_tarefas.py` e o novo `sync_assinatura.py` (`NUCLEO.sha256` lista 15 arquivos).
- **Descrições nos botões de ícone** (voltar, mais opções, remover, novo): aparecem no toque longo e para leitores de tela.
- **Release com SHA-256.** O workflow publica `lista-de-tarefas-vX.Y.Z.apk.sha256` junto do APK. O app não confere esse resumo sozinho porque quem baixa o APK é o navegador; a assinatura do Android continua barrando APK de outro autor.
- **Workflow:** o do APK só dispara com mudanças em `Celular/` ou nele mesmo, e confere o núcleo contra `PC/pontos`.
- **Vale conferir no aparelho:** a lupa/ordem na aba Tarefas, o "Desfazer" ao remover e a primeira sincronização depois de atualizar os dois (ela pareia sozinha).
- **Testes:** novos `test_assinatura.py` e casos em `test_regras_tarefas.py` e na fumaça com o Flet real.

## 1.0.6 — desfazer reativação, semanal com limite, contadores e estatística das semanais

- **Desfazer reativação.** Reativou sem querer? Enquanto a nova vez ainda não foi marcada, a semanal mostra "Desfazer reativação" no menu ⋮ e volta para Concluídas. Se a mesma reativação foi feita nos dois aparelhos, desfazer num deles desfaz as duas.
- **Semanal "até N vezes por semana".** Ao criar ou editar uma semanal dá para escolher quantas vezes por semana ela vale (padrão 1 = semanal comum, com o Reativar). Com 2 ou mais, a linha ganha o "+1"/"−1" e o contador "1/3", como as recorrentes com limite; cada vez vale os pontos e ela vai para Concluídas ao atingir o limite.
- **Contadores dos filtros.** "Recorrentes (0 de 2)" = 0 no estado escolhido (Em aberto/Concluídas/Futuras) de 2 que existem. Quando os dois números são iguais, aparece só um.
- **Estatísticas: quadro das semanais** (abaixo do gráfico). Quantas vezes cada semanal foi feita nesta semana e a média das 4 semanas anteriores (conta reativações e o "+1").
- **Núcleo compartilhado alterado:** `regras.py`, `dados_tarefas.py` e `dados_estatisticas.py` (`NUCLEO.sha256` igual nos dois projetos). Use PC 1.3.7 com celular 1.0.6: um aparelho antigo não perde nem duplica pontos, mas mostra uma semanal com limite como semanal comum.
- **Lembrete de resgate.** A partir das 19 h, ao abrir o app (ou voltar a ele), se houver tarefas marcadas e não resgatadas, aparece um aviso com o botão "Resgatar todas", no máximo uma vez por dia. Dá para desligar em Configurações. **Não é notificação do Android** (com o app fechado não aparece): isso exigiria uma extensão nativa do Flet que não dá para testar sem o aparelho.
- **Workflow:** a versão do Flet dos Releases fica num lugar só (`env.FLET_RELEASE`) e o `restore-keys` do cache usa o `CACHE_V` (antes tinha `-v1-` fixo, então subir o `CACHE_V` ainda restaurava o cache velho). O `default` do input de execução manual não pode ler variáveis: o novo `testes/test_workflow.py` reprova se ele, o `FLET_RELEASE` e o `flet==` do `pyproject.toml` discordarem.
- **Testes:** 187 sem Flet (como no GitHub); novos em `test_regras_tarefas.py`, `test_preferencias.py`, `test_workflow.py` e a fumaça com o Flet 1.0.4 real (`test_fumaca_flet_real.py`).

## 1.0.5 — reativar tarefa semanal na mesma semana

- **Para que serve.** Uma semanal concluída só voltava para "Em aberto" quando a semana virava. Agora, em **Concluídas**, ela tem o botão **Reativar** no lugar dos pontos (também no menu ⋮): a tarefa volta para "Em aberto" e pode ser feita (e pontuar) de novo na mesma semana, quantas vezes quiser. Os pontos já ganhos continuam. Abaixo do nome aparece "2ª vez nesta semana", "3ª vez…".
- **Regras.** Só semanais, só concluídas e já resgatadas (se estiver aguardando resgate, resgate antes). Desmarcar a 2ª vez tira só os pontos dela. Na semana seguinte tudo volta ao normal. Uma semanal arquivada por "Limpar concluídas" também volta ao ser reativada.
- **Como funciona.** A reativação é um evento (oculto no histórico, 0 pontos) que abre uma nova "rodada" da semana (período `s:AAAA-MM-DD#2`). Por ser evento, sincroniza como os outros: a mesma reativação, ou a mesma 2ª conclusão feita no PC e no celular, conta uma vez só.
- **Compatibilidade.** Use PC 1.3.6 com celular 1.0.5. Um aparelho antigo não perde nem duplica pontos (soma as conclusões normalmente), mas continua mostrando a tarefa como concluída nessa semana.
- **Núcleo compartilhado alterado:** `regras.py` e `dados_tarefas.py` (`NUCLEO.sha256` atualizado, igual nos dois projetos).
- **Testes:** `ReativarSemanalTests` em `test_regras_tarefas.py` (7 novos) e um de fumaça com o Flet real (`test_fumaca_flet_real.py`), que passou com o Flet 1.0.4.

## 1.0.4

Sem mudança no núcleo compartilhado nem nas telas. Mexe no build (GitHub), nos testes e em duas correções pequenas do app.

**Build (`.github/workflows/gerar-apk.yml`, novo `.github/dependabot.yml`)**
- **Três jobs com permissão mínima:** `testes` (falham em ~30 s, antes de Java/cache), `apk` (só leitura) e `publicar` (único com escrita no repositório). O `apk` só começa se os testes passaram.
- **Actions fixadas por hash** (o comentário `# v4` diz a versão) e **Dependabot** semanal para trocá-los. Mexer só em `.github/` não gera Release.
- **Cancelamento seguro:** um envio novo cancela testes/build antigos só de **branch**; tag nunca; e o job `publicar` nunca é cancelado no meio.
- **`--cleanup-app --cleanup-packages`** no `flet build` (APK menor). O tamanho do APK aparece no resumo da execução. Para desligar, ponha `LIMPAR: "nao"` no `env` do job `apk` do workflow.
- **Teste de outra versão do Flet sem publicar:** Actions > Compilar Android > Run workflow, escolha a versão (ex.: 1.1.2) e "publicar = nao". Só a cópia do servidor usa a versão escolhida; o `pyproject.toml` do repositório continua com a dos Releases. Só um build com o Flet 1.0.4 pode virar Release.
- **Job `fumaca-flet` (informativo):** monta as telas com o Flet real (`testes/test_fumaca_flet_real.py`); se falhar, o build segue.

**Testes**
- 161 testes, **sem `ResourceWarning`** (sockets e arquivos fechados). Os 3 que precisam do Pillow são pulados quando ele não existe (como no GitHub).

**App**
- `atualizador.py` fecha a resposta de erro do GitHub (antes ficava a conexão aberta até o coletor de lixo).
- Mensagem clara quando o PC (1.3.5+) bloqueia por código errado (429).

## 1.0.3

Núcleo compartilhado: novo arquivo `sync_incremental.py` (igual ao do PC 1.3.4; `NUCLEO.sha256` agora lista 14 arquivos). **Vale conferir no aparelho** os itens de tela (não foi possível abrir o Flet de verdade ao montar esta entrega).

- **Sincronização incremental.** Depois de uma sincronização completa, o app só manda os eventos novos e recebe só os que lhe faltam (com ~12 mil eventos: de ~1,5 MB para ~4 KB por troca). A base é conferida por um resumo nos dois lados; se não bater, ou se a base deixou de existir aqui (cópia restaurada), o app manda tudo como antes. Só vale com o PC 1.3.4 ou mais novo; com um PC antigo nada muda.
- **Laço de sincronização sem acordar a cada 3 s.** Agora ele dorme até haver motivo: dados salvos, pedido de sincronização (aviso do PC, volta do segundo plano, "Sincronizar agora"), fim do prazo de 30 s ou virada do dia. Salvar uma ação sincroniza na hora, como antes.
- **Miniaturas das fotos em disco.** Gerada uma vez (pasta `miniaturas` ao lado dos dados; nome leva tamanho e data da foto, então foto trocada = miniatura nova) e lida do disco nas próximas aberturas. A foto original não fica mais na memória. A foto em si, a sincronização e o PC não mudam.
- **Aba Tarefas com redesenho parcial.** Ao marcar, resgatar ou desfazer, só o cartão que mudou é refeito; a lista e os cartões iguais são reaproveitados (o Flet não reenvia o que não mudou). Durante o deslize entre abas tudo é refeito, como antes. Se algo aparecer errado na lista, desligue com `"redesenho_parcial": false` em `preferencias.json`.
- **Testes:** 160 (eram 147): laço que dorme e acorda, miniaturas (gerar uma vez, foto trocada, foto ilegível), cartões reaproveitados, e a troca incremental contra um PC falso (primeira troca, trocas seguintes, base recusada, dados restaurados, PC sem incremental).

## 1.0.2

Sem mudança no núcleo compartilhado nem na tela.

- **Build mais rápido:** o cache do Flet, Flutter e Gradle deixou de ser regravado (~1 GB) a cada build. A chave agora só muda quando mudam as dependências ou as configurações do Flet (a linha `version` não conta); para forçar um cache novo, suba o `CACHE_V` no workflow. O cache do pip também deixou de ser perdido a cada versão.
- **Resumo da execução** mostra o tamanho do APK gerado.
- **`pyproject.toml`:** `[tool.flet.compile]` liga a pré-compilação do app e dos pacotes para `.pyc`, para o app abrir mais rápido. Vale conferir no log do primeiro build se o Flet aceitou.

## 1.0.1

Sem mudança no núcleo compartilhado.

- **Novo: fundo do modo escuro, como no PC.** Em Mais > Configurações > Aparência, uma fileira de bolinhas escolhe o fundo: **Padrão**, **Ônix** (preto total, bom para tela OLED) e seis fundos coloridos escuros (**Meia-noite**, **Oceano**, **Floresta**, **Café**, **Vinho** e **Ameixa**). As cores das superfícies (janela, painéis, cartões, campos) seguem a mesma hierarquia nos oito; o texto, a cor de destaque e o modo claro não mudam, e em outubro o tema de Halloween continua com o fundo dele. A escolha fica em `tema["fundo"]` (a mesma chave do PC; é de cada aparelho). Novo módulo `fundos.py`, sem Flet. Se o Flet instalado recusar o esquema de cores, o app usa só a cor de fundo da página e registra um aviso, em vez de travar. **Vale conferir no aparelho** (não foi possível abrir o Flet de verdade ao montar esta entrega).
- **`v_tarefas` dividida** (eram 121 linhas) em `_filtros_tarefas`, `_faixa_resgate`, `_blocos_tarefas` e `_rodape_tarefas`. Nada muda na tela.
- **Testes do núcleo do PC agora rodam aqui também:** `test_dados.py` e `test_regras_tarefas.py` (33 testes sobre arquivos que são idênticos nos dois lados).
- **`subir_versao.py`:** `python subir_versao.py 1.0.2` (dentro de `Celular`) muda a versão no `pyproject.toml`, no `VERSAO_APP` e no LEIA-ME de uma vez, e recusa versão igual ou menor. Sem argumento, só mostra se os três concordam. Novo `test_subir_versao.py`.
- **Testes:** 147 (eram 105): `test_fundos.py`, `test_subir_versao.py`, os dois do núcleo e duas fumaças (fundo escolhido e recuo para a cor da página).

## 1.0.0

- **Aba Tarefas reorganizada (só a aparência; as regras e o núcleo compartilhado não mudaram).** O objetivo foi deixar o celular tão arrumado quanto o PC:
  - **Cada tarefa é um cartão** com altura regular. A marcação (caixa, "+" ou abóbora) agora ocupa sempre o mesmo espaço, então todos os nomes começam na mesma linha (antes o "+" e o botão da abóbora eram mais largos que a caixa e desalinhavam o texto).
  - **Detalhes em uma linha só**, em texto simples ("A cada 10 dias · Atrasada há 5 dias"), no lugar das etiquetas com borda que quebravam em várias linhas. O ponto de dificuldade ficou ao lado do nome.
  - **Pontos em uma pílula discreta**, o menu ficou menor e o botão **Resgatar** ficou compacto, para sobrar mais espaço para o nome.
  - **Filtros como no PC:** Recorrentes / Semanais / Outras são o filtro principal; Em aberto / Concluídas / Futuras viraram fichas pequenas embaixo e contam só a categoria escolhida (antes os dois filtros eram barras iguais e confundiam).
  - **Atrasadas num bloco próprio no topo** (com contorno laranja nos cartões), seguido de "Em dia", e o atalho **"N tarefas em outros dias · ver futuras ›"** no fim da lista, como no PC.
  - **Cabeçalho mais baixo:** pontos à esquerda e sequência à direita na mesma linha; a barra da meta ganhou a largura inteira (a contagem 120/732 ficou acima dela).
  - **"Resgatar todas"** virou uma faixa colorida e o estado vazio ficou centralizado.
- **Testes:** 105 (novo: atrasadas sobem e o filtro de estado troca). Sem mudança no núcleo compartilhado.

## 0.9.9

- **Corrigido: a versão mostrada no app (e enviada ao PC) ficou em 0.9.6** nas entregas 0.9.7 e 0.9.8, embora o APK fosse mais novo. Isso fazia o botão de atualizar achar que sempre havia versão nova e o PC avisar "versão antiga". O app agora mostra a versão certa. O novo `test_versao.py` reprova a entrega se `VERSAO_APP` (em `tela_base.py`) for diferente da `version` do `pyproject.toml` ou se o LEIA-ME não começar pela versão atual; ele roda no GitHub antes de gerar o APK.

## 0.9.8

- **Corrigido: o download da atualização chegava a 100% e nunca terminava.** O app abria o link na janelinha interna do navegador, onde o download do APK trava. Agora ele pede o navegador de verdade (Chrome), que baixa com notificação e abre a instalação ao tocar nela.
- **Novo botão "Abrir a página de Releases no navegador"** (em Atualizar o app): plano B que abre a página do Release no GitHub, onde você já está conectado, para baixar o APK de lá se o download direto falhar.
- Sem mudança no núcleo compartilhado.

## 0.9.7

- **Núcleo de novo igual ao do PC.** O `dados_tarefas.py` do celular estava atrás do PC (faltavam `resgatar_todas`, `quantas_aguardando_resgate` e os dois auxiliares). Os dois projetos voltaram a ter os 13 arquivos do núcleo idênticos, e o `atualizar_nucleo.py` ganhou `--comparar PASTA`, que compara com o outro projeto (rode no PC e no celular antes de entregar: `python atualizar_nucleo.py --comparar ..\Celular`).
- **Novo: "Resgatar todas" na aba Tarefas.** Quando há tarefas marcadas aguardando resgate, aparece uma linha "N aguardando resgate · +pontos" com o botão **Resgatar todas**, como no PC (um só toque credita tudo e confere a sequência uma única vez).
- **Código morto removido.** Do núcleo (nos dois projetos): `recalcular_custos`, `renomear_recompensa` e `renomear_tarefa`, que ninguém chamava. Só do celular: `_pagina_por_indice` (sobra do deslize entre abas), `mesclar_com`, `secao_tarefas`, `chave_por_rotulo` e as cópias soltas `src/icon.png` e `src/moeda.png` (o app usa as de `src/assets/`).
- **Imports sem uso (cerca de 170).** Depois da divisão do `tela.py` cada módulo tinha ficado com o cabeçalho de imports inteiro. Agora cada um importa só o que usa. O novo `test_higiene.py` reprova imports sem uso, então isso não volta sem ninguém notar (e roda no GitHub antes de gerar o APK).
- **Workflow (`gerar-apk.yml`):** novo passo que confere o `NUCLEO.sha256` e um aviso (não reprova) quando a versão do `pyproject.toml` é menor ou igual à do último Release.
- **Testes:** 101 (eram 91): `test_resgatar_todas.py` (os mesmos do PC), `test_higiene.py` e a fumaça de "Resgatar todas" na tela.

## 0.9.6

- **Corrigido: "não foi possível atualizar: 'page' object has no attribute 'launch_url'".** No Flet 1.x abrir um endereço é feito pelo serviço `UrlLauncher`; o app passou a usar esse serviço (com o jeito antigo como reserva). Afetava só o botão de atualizar o app.

## 0.9.5

- **Aviso de sincronização parada.** Se a sincronização estiver ligada e a última que deu certo tiver 3 dias ou mais, aparece uma linha discreta em vermelho no cabeçalho ("Sem sincronizar com o PC há N dias…"). O momento da última sincronização agora é guardado (`preferencias.json`), então vale também depois de fechar e abrir o app.
- **Resgate ao marcar (opcional).** Em Mais > Configurações, o botão "Resgatar os pontos ao marcar a tarefa" faz os pontos entrarem na hora, sem o segundo toque. Desligado por padrão; vale só neste aparelho e não muda nada no PC.
- **`tela.py` dividido em módulos:** `tela_base.py` (constantes e componentes), `tela_tarefas.py`, `tela_recompensas.py`, `tela_mais.py` (estatísticas, menu Mais, histórico), `tela_dados.py` (configurações, dados e sincronização, cópias, atualização) e `tela.py` (estado, tema e sincronização). Nada muda na tela. As miniaturas das fotos já eram guardadas em cache.
- **Build:** o cache do Gradle passou a ser feito no mesmo cache do Flutter (o do `setup-java` nunca achava os arquivos, porque o projeto Android só existe depois do `flet build`). As actions continuam por versão (`@v4`), não por hash.
- **Testes:** `test_preferencias.py` e `test_telas_fumaca.py` (abre todas as telas com um Flet de mentira; é pulado quando o Flet de verdade está instalado). Total: 90. Sem mudança no núcleo compartilhado.

## 0.9.4

- **Histórico em arquivo próprio, como no PC.** Os eventos de pontos agora ficam em `dados.eventos.jsonl` (uma linha por evento, só com acréscimos) e o `dados.json` guarda só o estado (tarefas, recompensas, configurações). Cada ação grava poucas linhas em vez de reescrever o histórico inteiro, o que mantém o app rápido com anos de uso. Linha cortada por queda de energia é descartada sem aviso; linhas ruins no meio geram aviso.
- **Conversão automática.** Na primeira abertura, o `dados.json` antigo (com os eventos dentro) é copiado para `dados.antes-do-historico-separado.json` e convertido. Nada muda na tela.
- **Recuperação melhor.** Se o `dados.json` ou o arquivo de histórico estiver ilegível ou sumir, o app procura nas cópias de segurança (incluindo as diárias) antes de começar vazio, e avisa o que fez.
- **Testes:** `test_eventos_separados.py` (12, os mesmos do PC). Total: 83. Sem mudança no núcleo compartilhado.

## 0.9.3

- **Atualizar o app pelo celular (Mais > Dados e sincronização > Atualizar o app).** O botão **Buscar e baixar atualização** consulta o último Release do repositório; se a versão for maior que a instalada, pega o link temporário do APK e abre no navegador, que baixa o arquivo e mostra a instalação (o Android pede uma vez para permitir instalar do navegador). Como o repositório é privado, é preciso um token do GitHub (Settings > Developer settings > Fine-grained tokens, só neste repositório, **Contents: somente leitura**); ele fica guardado só no celular, em `atualizacao_config.json`. Os dados continuam, pois o APK é assinado com a mesma chave.
- **Testes:** `test_atualizador.py` (7, contra um GitHub falso). Total: 71.
- Novo arquivo: `src/atualizador.py` (só do celular). Sem mudança no núcleo compartilhado.

## 0.9.2

- **"Aguardando resgate" sincroniza com o PC.** Marcar, desmarcar ou resgatar uma tarefa num aparelho vale para o outro (vence a alteração mais recente). Resgatar nos dois ao mesmo tempo conta uma vez só; tarefa já resgatada perde a pendência; o resgate automático do dia anterior gera um único evento nos dois aparelhos.
- **Aviso de versão diferente.** O app informa o protocolo e a versão ao PC e mostra, em Dados e sincronização, quando o PC está em outra versão ("atenção: o PC está com uma versão antiga (1.0.7): atualize os dois…"). Nada é bloqueado.
- **Testes:** 64 no total (novos: `test_pendencia.py` e `test_cliente_wifi.py`, que testa o cliente contra um PC falso novo e um PC antigo). Núcleo compartilhado atualizado (`regras.py`, `sync.py`, `dados_tarefas.py`); acompanha o PC 1.1.1.

## 0.9.1

- **Núcleo compartilhado com o PC.** As regras e a camada de dados agora são os mesmos arquivos nos dois projetos (`regras.py`, `dados.py`, `dados_*.py`, `backups.py`, `sync.py`, `pacote.py`); só o `dados_persistencia.py` é do celular. O `src/NUCLEO.sha256` guarda o hash deles e o teste `test_nucleo.py` falha se algum mudar sem o hash ser atualizado. Para mexer: edite, rode `python atualizar_nucleo.py` (dentro de `Celular`) e leve os mesmos arquivos para a pasta `pontos` do PC. O `dados.py` antigo de 1500 linhas virou esse conjunto de módulos; nada muda na tela.
- **Cópias de segurança (Mais > Dados e sincronização).** Uma cópia completa por dia (as 5 mais recentes), outra antes de aplicar uma sincronização (a primeira do dia, as 3 mais recentes) e **Fazer uma cópia agora**. **Restaurar** troca os dados pelos da cópia, depois de confirmar, e guarda antes os dados atuais (para desfazer, restaure essa). A aparência deste aparelho não muda. Se o PC tem dados mais novos, a próxima sincronização os traz de volta; para voltar no tempo, restaure também no PC.
- A cópia de antes da sincronização passou a ser gerada pelo mesmo código do PC (completa, uma por dia).
- **Testes:** `test_backup.py` (11), `test_nucleo.py` (2) e o ajuste de `test_celular.py`: 47 no total.
- Acompanha o PC 1.1.0.

## 0.9.0

- **Horários com fuso.** As ações passam a ser gravadas com o fuso do aparelho e, para decidir quem alterou por último e a ordem dos eventos, o app compara o momento real (UTC) e não o texto. Corrige a edição mais antiga ganhando da mais nova entre aparelhos em fusos diferentes. O dia local de cada ação não muda (estatísticas e sequência iguais); dados antigos continuam valendo, sem conversão. Histórico e data de resgate aparecem no relógio deste aparelho. Acompanha o PC 1.0.9.
- **Testes:** `test_tempo.py` (12), junto com `test_resgate.py` e `test_celular.py`.

## 0.8.9

- **Resgate automático no dia certo.** A pendência de um dia anterior era resgatada com o período e a hora de *hoje*: numa recorrente, isso marcava como feita a tarefa de hoje e jogava os pontos nas estatísticas de hoje. Agora o resgate vale para o dia em que a tarefa foi marcada. O "aguardando resgate" também deixou de passar para o outro aparelho na sincronização (o PC 1.0.8 passa a ter o mesmo fluxo).
- **Código morto removido** de `alternar_tarefa` (o trecho que pontuava na hora nunca era alcançado desde que o resgate manual existe).

- **Dados ilegíveis não somem em silêncio.** Se o `dados.json` estiver corrompido, o app guarda o arquivo (`.corrompido`, ou `.corrompido-DATA` se já houver um) e mostra um aviso ao abrir. Antes, começava vazio sem dizer nada e podia sobrescrever o arquivo guardado.
- **Gravação mais segura.** O `dados.json` agora é forçado ao disco (`fsync`) antes de substituir o anterior, para a bateria acabando na hora de salvar não deixar o arquivo vazio.
- **Cópia antes de mesclar.** Antes de aplicar uma sincronização que muda algo, o app guarda `dados.antes-da-sinc-AAAA-MM-DD.json` (a primeira do dia; ficam as 3 últimas).
- **Sincronização poupa bateria com o PC desligado.** Depois de falhas seguidas, o intervalo cresce (30 s → 1 min → 2 min → 4 min → 5 min) e volta ao normal no primeiro sucesso. "Sincronizar agora" e o aviso do PC ao abrir continuam imediatos.
- **Tema de Halloween** ganhou uma chave em Configurações > Aparência (só neste aparelho). Continua ligado por padrão em outubro.
- **Limpeza.** Removido `wifi_sync.py` (cópia antiga do servidor, nunca usada pelo app), importação sem uso e docstring desatualizada do `sync.py`; erros ao iniciar a sincronização agora vão para o log em vez de serem ignorados.
- **Novos:** 22 testes, verificação de sintaxe e `.gitignore`.
