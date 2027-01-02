# Lista de tarefas — PC: histórico das versões

Da mais recente para a mais antiga. O que o programa é e como usar está no [`LEIA-ME.md`](LEIA-ME.md).

## PC 3.0.5 — volta o topo anterior

- O topo volta ao formato da 3.0.3: a suspeita é de que a mudança do topo derrubava o programa nos testes do Windows.

## PC 3.0.4 — topo e ordem das abas

- O topo ocupa a faixa inteira (sem meta, convida a escolher uma) e as abas seguem a ordem do celular.

## PC 3.0.3 — mesmos nomes do celular

- Categorias mostram "N abertas", "Em aberto" sem número e complementares dizem "Liberada após…", como no celular.

## PC 3.0.2 — interface mais clara

- Topo em cartão, barra fina de dificuldade, telas vazias com o próximo passo e números das estatísticas em cartões visíveis.

## PC 3.0.1 — acompanha o celular 2.5.2

- Sem mudanças no programa do PC.

## PC 3.0.0 — acompanha o celular 2.5.1

- Sem mudanças no programa do PC.

## PC 2.9.9 — acompanha o celular 2.5.0

- Sem mudanças no programa do PC.

## PC 2.9.8 — acompanha o celular 2.4.8

- Sem mudanças no programa do PC.

## PC 2.9.7 — acompanha o celular 2.4.7

- Sem mudanças no programa do PC.

## PC 2.9.6 — acompanha o celular 2.4.6

- Sem mudanças no programa do PC.

## PC 2.9.5 — acompanha o celular 2.4.5

- Sem mudanças no programa do PC.

## PC 2.9.4 — ícones novos

- Ícones novos nas abas, iguais aos do celular.

## PC 2.9.3 — formulário mais enxuto

- Os formulários de tarefa não têm mais "Hábito a evitar" nem "Quantidade (meta)". Tarefas antigas com essas opções continuam como estão até serem editadas.

## PC 2.9.2 — tarefa complementar

- **Tarefa complementar:** no formulário da tarefa, escolha "abrir depois de" outra tarefa e quantas vezes (ex.: trocar a toalha após 3 banhos). Ela não entra na sequência diária.

## PC 2.9.1 — excluir com confirmação

- Excluir uma tarefa agora pergunta antes; a lixeira saiu.

## PC 2.9.0 — aba Saúde

- **Nova aba Saúde:** água do dia (até 10 pontos) e academia (ficha com séries, repetições e peso ou tempo/distância; 30 pontos por treino concluído, um por dia). Sincroniza entre PC e celular: atualize os dois.

## PC 2.8.4 — semanais pausadas em "Futuras"

- **Correção:** tarefas semanais (e "Outras") pausadas continuavam em "Em aberto" e não apareciam em "Futuras".

## PC 2.8.3 — telas mais enxutas

- Conteúdo centralizado, com largura máxima, em todas as abas.
- Tarefas em uma linha; sem a dica no fim; "Limpar concluídas" só aparece quando há concluídas.
- Recompensas: cartões maiores, botão bloqueado em cinza, texto mais curto e formulário atrás de "+ Nova recompensa".
- Estatísticas: números numa linha e gráfico com altura fixa.
- Histórico: agrupado por dia, com total, e filtro Todos / Ganhos / Gastos.

## PC 2.8.2 — Configurações em sub-abas

- Sub-abas Pontos, Aparência, Dados, Sincronização e Sistema; explicações no ícone ⓘ.
- A lista de cópias e a ordem das abas abrem em janelas próprias.
- **Cópias de segurança:** a diária e a de antes de sincronizar agora dividem o limite: ficam as 5 mais recentes ao todo (as manuais são contadas à parte).

## PC 2.8.1 — Configurações mais limpas

- "Mostrar QR code" e "Gerar novo código" viraram ícones dentro do quadro do código de pareamento.
- Saiu o texto de instruções abaixo dos botões.
- O atalho global Ctrl+Alt+T foi removido.

## PC 2.8.0 — atualização sem token

- O repositório agora é público: a busca de atualização não pede mais token nem nome do repositório, e o token salvo por versões anteriores é apagado do aparelho.

## PC 2.7.9 — "Resgatado" até o período virar

- **Recompensa com limite:** quando o limite do período é usado (ex.: 1× no mês), a caixa fica cinza e o botão mostra "Resgatado" até o período virar.

## PC 2.7.8 — corrige o fechamento ao restaurar a janela minimizada

- **A causa (achada pelo log da 2.7.7 e pelo evento 1000 do Windows, `0xc0000409` em `ucrtbase.dll`):** ao clicar na barra de tarefas, o `WM_ACTIVATE` chegava ao procedimento da janela (WNDPROC), que roda dentro do laço de eventos do Tcl, e ele chamava `after_idle` do Tk. Uma chamada ao Tk de dentro do WNDPROC zera o estado interno do `_tkinter`; no retorno seguinte do Tcl para o Python, na mesma rodada, o Python aborta (`abort()`), sem traceback, sem `crash.txt` e sem texto no log. O log mostra exatamente isso: o `WM_ACTIVATE` conclui e o processo some antes de "Restaurando a janela minimizada…".
- **A correção:** o WNDPROC não toca mais no Tk ao ativar a janela: só levanta uma bandeira. Um laço comum do Tk (`_vigiar_ativacao`, a cada 30 ms) vê a bandeira e faz a restauração, fora do WNDPROC.
- **Ainda no WNDPROC:** o tratamento do pedido de minimizar (`_minimizar_sem_preto`) continua chamando o Tk de lá, porque precisa responder na hora; ele funcionou em todos os testes. Se algum dia der problema parecido, é o próximo lugar a revisar.
- **Mantido:** o rastro de mensagens da 2.7.7, para confirmar nos logs que a janela volta sem fechar.

## PC 2.7.7 — rastro completo da ativação que restaura a janela

- **O que o log da 2.7.6 mostrou:** depois de arrastar a borda de cima (`SC_SIZE`) e mover a janela (`SC_MOVE`), minimizar (`SC_MINIMIZE`) funciona e a janela fica guardada em `(605, 373)`. Um segundo depois o clique na barra de tarefas a ativa (`WM_ACTIVATE` com `wparam=0x1`), o programa agenda a restauração, e o processo some **antes** de o Tk rodá-la: não aparece "Restaurando a janela minimizada…", nem "Encerrando o programa", nem erro, e o `crash.txt` fica vazio.
- **Esta versão ainda não corrige: acha a mensagem em que o processo morre.** Nos 3 segundos depois de uma ativação que vai restaurar, **toda** mensagem que chega à janela vai para o `log.txt` (`WNDPROC 0x… wparam=… lparam=…`), e cada mensagem registrada ganha uma linha `concluído` depois de o Tk tratá-la. A última linha do log aponta a culpada: sem `concluído`, o processo morreu dentro do tratamento dela.
- **Fora desses 3 segundos nada muda:** só as mensagens de fechar/destruir/ativar/minimizar continuam registradas, como na 2.7.6.
- **Testes:** `InterceptadorMinimizarTests` ganhou os casos do rastro.

## PC 2.7.6 — diagnóstico do fechamento ao restaurar a janela minimizada

- **O defeito:** depois de mover a janela, minimizar (botão da barra de tarefas) e clicar de novo para abrir, o programa some da barra de tarefas e da bandeja. No `log.txt` da 2.7.5 o último registro é "Janela minimizada…", sem "restaurada" nem erro, e a linha seguinte já é o programa iniciando de novo. Ciclos minimizar/restaurar com a janela parada funcionam (dezenas seguidos).
- **Esta versão não corrige: registra, para a causa deixar de ser palpite.** O `log.txt` passa a mostrar as mensagens do Windows que fecham ou destroem a janela (`WM_CLOSE`, `WM_DESTROY`, `WM_ENDSESSION`, `WM_SYSCOMMAND`, `WM_ACTIVATE`, `WM_SHOWWINDOW`), o pedido de fechar pelo X, "Encerrando o programa" (com quem chamou) e a posição guardada e restaurada. Uma queda nativa grava a pilha em `crash.txt`.
- **Como ler:** se aparecer "Encerrando o programa", o programa fechou por vontade própria e a pilha diz quem pediu; se o `log.txt` acabar sem essa linha e o `crash.txt` ganhar um texto novo, foi uma queda (e o `crash.txt` diz onde); se acabar sem nada nos dois, o processo foi morto de fora.

## PC 2.7.5 — minimizar e restaurar sem o quadro preto

- **O quadro preto vinha da minimização, não do fechar para a bandeja.** No vídeo de 28/11/2026 o mouse clica duas vezes no botão do programa na barra de tarefas: o 1º clique minimiza, o 2º restaura, e a janela volta preta e pintada aos pedaços por ~0,25 s. Minimizar de verdade faz o Windows descartar o desenho da janela, como o `withdraw()`. A correção da 2.7.4 (cloak) só valia para o X com a bandeja ligada, por isso o defeito continuou.
- **Agora minimizar não minimiza.** O programa pega o pedido de minimizar (o botão da janela e o botão da barra de tarefas mandam `SC_MINIMIZE`) e leva a janela para fora da tela, sem deixá-la de existir: o desenho fica. O botão continua na barra de tarefas; clicar nele (ou Alt+Tab, ou a bandeja, ou o atalho global) ativa a janela, e ela volta já pintada para a posição de antes. Janela maximizada continua minimizando do jeito do Windows.
- **Como conferir:** `log.txt` registra "Janela minimizada sem descartar o desenho" e "Janela restaurada da minimização, já pintada". E o `--medir-reabertura` ganhou a estratégia `minimizar_falso` (comparar com `minimizar`, o minimizar do Windows).
- **Desligar à força:** `--sem-minimizar-falso` (ou `--sem-cloak`, que desliga o cloak também).
- **Testes:** `InterceptadorMinimizarTests` e os casos de minimizar em `test_abertura.py`.

## PC 2.7.4 — reabrir a janela sem o quadro preto

- **Correção do quadro preto ao reabrir pela bandeja** (medida no Windows, 26/11/2026): esconder a janela com `withdraw()` faz o Windows descartar o desenho dela, e reabrir deixava ~1 s de janela à vista, preta e pintada aos pedaços (26 de 26 quadros por segundo ruins). Agora, ao fechar para a bandeja, a janela é só *encoberta* pelo DWM (cloak) e levada para fora da tela, sem deixar de existir; o botão dela sai da barra de tarefas e o foco passa para a barra. Reabrir leva 1 a 8 ms e nenhum quadro ruim (cloak e fora da tela, medidos antes).
- **Se não der certo** (Windows sem cloak, falha do DWM) o programa volta sozinho ao `withdraw()` de antes. Para desligar à força, abra com `--sem-cloak`.
- **Avisos e animações** (aviso de tarefas, resumo da semana, moeda voando) tratam a janela encoberta como escondida, como antes.
- **Continua valendo** o `--medir-reabertura`, que agora serve para conferir o resultado: a estratégia `atual` mede o novo comportamento e a `withdraw`, o jeito antigo, para comparar.
- **Testes:** `test_janela_oculta.py`.

## PC 2.7.3 — medir o quadro preto ao reabrir a janela

- **Medição, não palpite:** as correções anteriores do quadro preto (1.2.x a 2.x) foram deduções sem medida, e na gravação de 26/11/2026 a janela ainda reaparece com 1 quadro completo, ~0,3 s preta e pintada em pedaços. Para escolher a causa com dados, o programa ganhou um modo de diagnóstico: `--medir-reabertura`.
- **Como usar:** feche o programa e abra com `python main.py --medir-reabertura` (ou `"Lista de tarefas.exe" --medir-reabertura`). Ele esconde e reabre a própria janela de cinco jeitos (3 vezes cada, ~30 s no total; não mexa no mouse nem no teclado), fotografa a tela a cada reabertura e grava `medicao_reabertura.txt` ao lado do `log.txt`, abrindo o arquivo no fim. O resultado diz qual jeito não pisca.
- **Uso normal:** nada muda. O modo só existe com essa opção.
- **Testes:** `test_medicao_reabertura.py` (as contas e o relatório, sem precisar de tela).

## PC 2.7.2 — datas com barras fora do lugar

- **Datas mais flexíveis:** o leitor de datas também entende barras fora do lugar (`26/112026`), além de `26/12/2026` e só números. Acompanha a correção da máscara de data do celular (2.3.3).

## PC 2.7.1 — datas digitadas só com números

- **Datas mais flexíveis:** ao pausar uma tarefa ou marcar a primeira vez de uma tarefa por intervalo, a data também vale digitada só com números (`26122026`, `261226` ou `2612`, que usa o ano atual), além de `26/12/2026`. É a mesma regra do celular, que ganhou a correção da pausa na versão 2.3.2.

## PC 2.7.0 — tema Cyberpunk igual ao do celular

- **Cartões com os cantos cortados:** no tema Cyberpunk, os cartões das tarefas e recompensas têm os cantos cortados em diagonal e um contorno vermelho fino, como no celular (antes eram arredondados como nos outros temas).
- **Pontos em €$:** no lugar da moeda, os pontos aparecem como "€$" em amarelo neon (preto nos botões amarelos, para não sumir), também como no celular.
- **Etiquetas e quadros:** as etiquetas de pontos e de dias ("+5", "Todos os dias") também têm os cantos cortados; o quadro da meta, o aviso do cabeçalho, a faixa de resgate e o item escolhido no menu ficam com os cantos retos.
- Os outros temas não mudam (conferido por print, pixel a pixel).

## PC 2.6.1 — correção do diagnóstico da abertura

- O tempo desde o clique (novo na 2.6.0) não aparecia no log no Windows: a função do Windows recebia o processo com o tipo errado. Agora aparece "Programa começando N ms depois do clique" e "Janela visível … (N ms desde o clique)".

## PC 2.6.0 — clique sem esperar o disco

- **Gravação em segundo plano:** cada ação gravava no disco duas vezes e esperava o Windows confirmar (fsync), o que já passou de 150 ms (uma vez 3 s) em disco lento ou com antivírus. Agora a tela não espera: os dados prontos vão para uma fila que grava na ordem, com o mesmo cuidado de antes (arquivo temporário e troca atômica). Fechar o programa espera tudo chegar ao disco. Se uma gravação falhar, a próxima reescreve tudo a partir da memória.
- **Diagnóstico:** o log passa a registrar quanto tempo passou desde o clique no .exe até o programa começar e até a janela aparecer (inclui o carregador do .exe e o antivírus, que antes ninguém via).

## PC 2.5.0 — abre mais rápido e as abas abrem na hora

- **Moeda e etiquetas de preço prontas no disco:** a moeda (no cabeçalho e em cada "+5", "100"…) era redesenhada em alta resolução a cada uso. Agora é desenhada uma vez e guardada junto com as etiquetas na pasta temporária, e as próximas aberturas só leem os arquivos. Ao abrir: ~230 → ~10 ms. As etiquetas também são desenhadas só para o modo (claro/escuro) em uso.
- **Abas prontas antes do clique:** alguns segundos depois de a janela aparecer, com o mouse e o teclado parados, as outras abas são montadas em segundo plano, uma por vez. O primeiro clique em Recompensas caiu de ~1,1 s para ~80 ms, e em Configurações de ~390 para ~30 ms. A aparência é a mesma, conferida por print.

## PC 2.4.0 — janela aparece mais rápido

- **Cada parte da tela é desenhada uma vez só:** os botões, textos e barras eram redesenhados a cada ajuste de tamanho enquanto a janela se montava (614 desenhos para 145 peças). Agora os pedidos se juntam e cada peça é desenhada uma vez quando a janela está pronta para pintar: a montagem passa de ~400 para ~285 ms e a janela aparece ~80 ms antes. Vale também ao trocar de aba e redesenhar listas.

## PC 2.3.0 — sem faixas pretas nas tarefas, tela de abertura e cabeçalho mais leve

- **Correção:** com os fundos escuros mais fortes (Ônix, por exemplo), o nome e a bolinha de cada tarefa (e o "+N" de pontos) apareciam numa faixa preta ao abrir o programa, que só sumia ao passar o mouse. A cor de fundo era escurecida duas vezes; agora fica igual à do cartão desde o começo.
- **Tela de abertura:** ao clicar no programa aparece na hora uma imagem com a moeda e "Abrindo…", que some quando a janela fica pronta (antes ficava ~1 s sem nada na tela).
- **Cabeçalho mais leve:** a sequência, a meta e o aviso só são montados quando aparecem, e os quadros sem cor própria usam peças simples do Tk (mesma aparência): o cabeçalho passa de ~50 para ~15 ms quando não há meta nem sequência.

## PC 2.2.0 — abertura, lista longa, desfazer e Constância mais rápidos

- **Abrir mais rápido:** o dados.json guarda um selo (SHA-256 e tamanho) do arquivo de histórico. Se ao abrir o arquivo é exatamente o que o programa gravou, ele não confere registro por registro de novo (com 2 anos de uso: ~36 → ~22 ms). Se o arquivo foi mexido por fora, a conferência completa continua.
- **Lista longa sem custo:** com muitas tarefas, só as que aparecem na tela são desenhadas; as outras aparecem ao rolar (120 tarefas: 24 linhas criadas ao abrir, em vez de todas). As linhas escondidas preparadas de antemão param em 48.
- **Desmarcar e desfazer sem refazer a conta inteira:** tirar uma conclusão, um resgate, um bônus ou uma quantidade agora só desconta aquele registro (marcar + resgatar + desmarcar: ~22 → ~9 ms). Casos raros (o mesmo registro feito nos dois aparelhos, quebra de sequência, reativação) ainda fazem a conta do zero.
- **Constância:** o quadro usa os índices já montados e olha só as 17 semanas dele (4,8 → 1,3 ms).
- **Bibliotecas de rede sob demanda:** o "Buscar atualização" só carrega o suporte a HTTPS quando é usado (~13 ms a menos ao abrir).

## PC 2.1.0 — mais rápido (contas, sincronização e lista) e cópias de segurança menores

- **Recalcular só o que mudou:** marcar, resgatar, registrar quantidade e resgatar recompensa continuam a conta de onde ela parou, em vez de reler o histórico inteiro (com 2 anos de uso: de 14 para 4 ms por ação). Desfazer, sincronizar com mudanças antigas e a virada do dia ainda fazem a conta completa (o resultado é o mesmo; há testes que comparam as duas).
- **Sincronização mais rápida:** juntar os dados do celular continua a conta do PC e só soma o que chegou (com 2 anos de uso: de ~15 para ~5 ms).
- **Lista de tarefas mais rápida de desenhar:** as linhas usam peças mais leves do Tk (mesma aparência): 20 tarefas passam de ~260 para ~115 ms, e o programa abre ~30% mais rápido.
- **Cópias de segurança compactadas:** as cópias automáticas e manuais agora são .json.gz, cerca de 9x menores (com 2 anos de uso: 1,7 MB → 0,19 MB cada). As cópias antigas (.json) continuam aparecendo e podem ser restauradas.
- **Quantidade:** o trilho da barra de progresso aparece também no modo escuro.

## PC 2.0.0 — gráfico por mês, tarefas com quantidade e desfazer qualquer ação

- **Gráfico por mês:** em Estatísticas, nova opção "Meses" com os pontos ganhos nos últimos 12 meses.
- **Tarefa com quantidade:** no Editar tarefa, "Quantidade: meta" e "unidade" (ex.: 2000 ml, 20 páginas). A linha mostra "500/2000 ml" e uma barra; o "+" pergunta quanto você fez (com atalhos de ¼, ½ e o que falta) e o "−" tira o último registro. Ao chegar na meta, a tarefa fica marcada (Resgatar, como sempre). A meta vale por dia nas recorrentes, por semana nas semanais e no total nas outras. Os registros dos dois aparelhos se somam na sincronização.
- **Desfazer qualquer ação:** Ctrl+Z (fora dos campos de texto) ou "Mais ▾" > "Desfazer…" volta a última ação: marcar, resgatar, criar, editar, remover, fixar, pausar, registrar quantidade, resgatar recompensa, trocar a meta e outras (até 20 ações, enquanto o programa está aberto). Não desfaz se os pontos já foram gastos, nem depois de uma sincronização que trouxe mudanças.
- **Gravação mais rápida:** salvar os dados ficou cerca de 2x mais rápido (o JSON passou a ser montado pelo codificador em C do Python).

## PC 1.9.0 — mais leve e mais rápido

- **Atualização só com o que mudou:** a partir desta versão, o "Baixar e instalar" confere os arquivos que você já tem e baixa só as partes que mudaram (em geral só a parte do programa, cerca de 6 MB, em vez do zip inteiro de 17 MB). Se algo não bater, baixa o zip inteiro, como antes. (A atualização para esta 1.9.0 ainda vem inteira; a economia vale da próxima em diante.)
- **Executável menor:** saíram o suporte a fotos AVIF (formato que o programa não abre; 7,5 MB) e os fusos horários do Tcl (1 MB, não usados).
- **Contas da tarefa mais rápidas:** o bônus da sequência, o histórico da tarefa, o horário produtivo e o resumo da semana usam um índice montado uma vez, em vez de reler todo o histórico (de 4 a 7 ms para menos de 1 ms cada, com 2 anos de uso).
- **Abertura mais rápida:** se nada mudou desde a última vez que o programa foi fechado (mesmo dia, mesmos registros, mesmas tarefas), ele não recalcula o saldo e as estatísticas ao abrir.
- **Menos gravações:** criar as tarefas de um modelo de rotina grava os dados uma vez só, no fim.

## PC 1.8.0 — fixar no topo, pausar tarefa, bônus por sequência da tarefa, resumo da semana e criar várias

- **Fixar no topo:** clique com o botão direito numa tarefa (ou no ⓘ) > "Fixar no topo". A tarefa ganha uma ★ e fica sempre em cima, em qualquer ordem escolhida. Sincroniza com o celular.
- **Pausar uma tarefa até uma data:** botão direito > "Pausar…" (amanhã, 1 ou 2 semanas, 1 mês ou uma data). Pausada, ela vai para Futuras com "pausada até dd/mm", não avisa e não quebra a sequência; no dia seguinte ao fim da pausa volta sozinha. "Retomar" tira a pausa antes.
- **Bônus pela sequência de cada recorrente:** uma recorrente feita 7 dias seguidos rende +10% de pontos; 30 dias, +20%; 100 dias, +30%. Dias em que ela não estava agendada (ou pausada) não quebram. A mensagem do resgate mostra o bônus. Dá para desligar em Configurações, junto do bônus por sequência.
- **Resumo da semana:** em Estatísticas, botão "Resumo da semana" (pontos e tarefas comparados com a semana anterior, melhor dia, recorrente mais esquecida e sequência; dá para ver as semanas anteriores). A partir das 18h do último dia da semana ele abre sozinho, uma vez (ou avisa pela bandeja se o programa estiver escondido).
- **Criar várias tarefas colando uma lista:** cole no "Nova tarefa..." um texto com várias linhas: o programa pergunta e cria uma tarefa por linha, com o tipo e a dificuldade escolhidos (nomes que já existem são pulados).
- **Núcleo compartilhado:** campos "fixada" e "pausada_ate" das tarefas (sincronizados), o bônus por sequência da tarefa e o resumo da semana.

## PC 1.7.0 — histórico da tarefa, hora feita, modelos de rotina, lixeira, som, atalho global e QR code

- **Histórico de uma tarefa:** botão ⓘ na linha da tarefa. Mostra quantas vezes foi feita no mês, nos últimos 30 dias e no total, a sequência dela e as últimas vezes (data, hora e pontos), além das anotações.
- **Hora em que foi feita:** a linha da tarefa concluída mostra "feita às 07:40". Em Estatísticas, novo cartão "Horário mais produtivo" (a hora do dia em que você mais conclui tarefas, nos últimos 60 dias).
- **Modelos de rotina:** botão "Mais ▾" na aba Tarefas > "Modelos de rotina…". Escolha tarefas, dê um nome (ex.: "Rotina da manhã") e depois crie todas de uma vez; as que já existem com o mesmo nome são puladas. Os modelos sincronizam com o celular.
- **Lixeira:** "Mais ▾" > "Lixeira…". Tarefas e recompensas removidas ficam 30 dias e podem ser restauradas (voltam também no celular). O que o celular removeu também aparece aqui.
- **Som ao marcar e ao resgatar** (opcional, Configurações): um "plim" curto ao concluir uma tarefa e ao resgatar pontos ou recompensas.
- **Atalho global Ctrl+Alt+T** (opcional, Configurações): abre a nova tarefa de qualquer programa, mesmo com o programa escondido na bandeja.
- **Conectar o celular por QR code:** em Configurações, "Mostrar QR code". Aponte a câmera do celular (app 1.5.0) e toque no link: o app abre já com o código de pareamento e o IP deste PC.
- **Núcleo compartilhado:** hora da conclusão, histórico por tarefa, horário produtivo, modelos de rotina (sincronizados) e lixeira.

## PC 1.6.2 — anotações nas tarefas

- **Anotações:** campo "Anotações" no Editar tarefa (detalhes, links, endereço; até 2000 caracteres). A linha da tarefa ganha a etiqueta "Anotações": passe o mouse para ver o começo, clique para abrir o texto inteiro (selecionável), com um botão para cada link e "Editar". Sincroniza com o celular.

## PC 1.6.1 — "Buscar atualização" funcionando em todo Windows

- **Corrigido:** "Buscar atualização" falhava com "CERTIFICATE_VERIFY_FAILED ... unable to get issuer certificate" em alguns computadores. O Windows só baixa certos certificados raiz quando um navegador precisa deles, e o programa não disparava esse download. Agora o .exe leva a lista de certificados do pacote certifi e usa as duas (a do Windows continua valendo, para antivírus que inspecionam HTTPS).
- Se ainda assim o certificado não for aceito, a mensagem explica a causa provável em vez do erro técnico.

## PC 1.6.0 — hábitos a evitar, lembrete por tarefa, limite nas recompensas, constância, planilha e arrastar

- **Hábitos a evitar:** no menu de tipo da criação rápida, "A evitar" (ou "Hábito a evitar" no Editar tarefa). A linha mostra "Aconteceu": cada clique tira os pontos da dificuldade na hora (o saldo pode ficar negativo); o ↶ desfaz a última vez de hoje. Não entra na sequência.
- **Lembrete de uma tarefa:** "Lembrete às" no Editar tarefa. Na hora, uma notificação do Windows (pelo ícone da bandeja) ou um aviso na janela, uma vez por dia, só se a tarefa ainda não foi feita. Dá para desligar em Configurações ("Lembretes das tarefas").
- **Limite nas recompensas:** no Editar recompensa (repetíveis), "Limite: até N vez(es) por dia/semana/mês". A linha mostra "limite 0/1 na semana" e o resgate avisa quando libera.
- **Constância** (Estatísticas): nova opção no gráfico, com um quadradinho por dia (colunas = semanas), mais forte nos dias em que você fez mais recorrentes. Passe o mouse num dia para ver quantas foram.
- **Exportar planilha:** no Histórico, "Exportar planilha (CSV)" salva todo o histórico (separador ";" e vírgula decimal: o Excel em português abre direto).
- **Minha ordem com arrastar:** com "Minha ordem" escolhida no menu de ordem, cada tarefa ganha a alça ≡; arraste para mudar a posição (uma faixa mostra onde ela vai cair). A ordem sincroniza com o celular.
- **Núcleo compartilhado:** tarefas ganham "evitar" e "lembrete", recompensas ganham "limite" (todos sincronizam); o calendário de constância e a planilha também vêm do núcleo.

## PC 1.5.1 — "Minha ordem" das tarefas

- **Minha ordem:** novo item no menu de ordem das tarefas. Mostra as tarefas na ordem arrastada no celular (app 1.3.0); a ordem sincroniza entre os dois. No PC ainda não dá para arrastar.
- **Núcleo compartilhado:** as tarefas ganham uma posição (sincronizada). As que já existiam entram pela ordem do nome; as novas vão para o fim.

## PC 1.5.0 — subtarefas no PC, atualização pelo programa, lembrete, tema Cyberpunk, atalhos e bandeja

- **Subtarefas no PC.** O diálogo "Editar tarefa" ganhou o campo "Subtarefas" (uma por linha). Clicar na etiqueta "Subtarefas 1/3" abre a lista para marcar cada uma; marcar a última conclui a tarefa, como no celular.
- **Buscar atualização** (Configurações > Atualização do programa). Com o repositório e um token só de leitura (pode ser o mesmo do celular), o programa procura o Release do PC mais novo. "Baixar e instalar" baixa o zip do executável, confere o SHA-256, fecha o programa, troca os arquivos e abre de novo; seus dados não são tocados. Com o token salvo, ele confere sozinho uma vez por dia e avisa se houver versão nova. Rodando pelo Python, só abre a página do Release.
- **Lembrete diário pelo Windows** (Configurações, desligado de início): na hora escolhida, uma notificação diz quantas recorrentes faltam e se há tarefas aguardando resgate. Se não faltar nada, não avisa. Com a janela fechada precisa do ícone na bandeja; se o PC for ligado depois da hora, avisa ao abrir.
- **Tema Cyberpunk no PC** (Configurações > Aparência): preto azulado, botões amarelos, aba selecionada em vermelho, bordas ciano e cantos retos. O fundo e a cor de destaque escolhidos ficam guardados para quando você desligar. O tema é de cada aparelho: ligar no PC não muda o celular.
- **Bandeja:** parar o mouse no ícone mostra os pontos, quantas recorrentes faltam hoje e quantas aguardam resgate. O menu ganhou "Nova tarefa" e "Chamar o celular para sincronizar".
- **Atalhos novos:** Ctrl+Tab / Ctrl+Shift+Tab trocam de aba, Ctrl+Z desfaz a remoção de uma tarefa (enquanto o aviso aparece), F5 chama o celular para sincronizar e F1 mostra a lista de atalhos. (Ctrl+N, Ctrl+F, Ctrl+1/2/3 e Alt+1/2/3 continuam.)

## PC 1.4.2 — subtarefas do celular

- **Subtarefas criadas no celular (app 1.2.0) aparecem no PC:** embaixo do nome, "Subtarefas 1/3"; passe o mouse para ver a lista, com ✓ nas feitas. Editar a tarefa no PC mantém as subtarefas.
- **Núcleo compartilhado:** as subtarefas sincronizam nos dois sentidos e recomeçam junto com a tarefa; tarefas antigas ganham a lista vazia ao abrir.

## PC 1.4.1 — limpeza de código morto

- **Código morto removido (sem mudança de comportamento):**
  - `lista_diaria`, `lista_semanal` e `lista_outra`: sobra de quando cada categoria tinha a sua lista; eram atribuídos e nunca lidos.
  - `_cabecalhos_tarefas`: sobrou da reescrita do desenho da lista (1.3.9); os testes passam a olhar `_cabecalhos_guardados`.
  - `CaixaMarcacao.deselect`: nada chamava.
  - Em `dados.py`, os sete nomes internos reexportados de `regras.py` (`_analisar`, `_mesclar`, ...): ninguém os acessava por `dados`.
  - `--comparar` do `atualizar_nucleo.py`: comparava o núcleo do PC com o do celular, o que deixou de fazer sentido com a cópia única.
- **LEIA-ME corrigido:** a seção "Sincronização (preparação)" dizia que o Wi-Fi e o app de celular "vêm depois", e a lista de arquivos descrevia o `main.py` como "interface e tema". As duas foram reescritas com o estado atual.
- **Ficou de propósito:** `import json`, `shutil` e `uuid` em `regras.py` parecem sem uso, mas outros arquivos do núcleo os recebem por lá.

## PC 1.4.0 — sincronização cifrada, núcleo único, executável pelo GitHub

- **Conteúdo da sincronização cifrado.** Além de assinados, os pedidos e as respostas agora trafegam embaralhados com a chave do pareamento: quem escuta a rede não lê mais as tarefas nem os pontos (ainda dá para ver que houve sincronização e o tamanho aproximado). Liga sozinho quando os dois lados estão atualizados (PC 1.4.0 + celular 1.0.9), sem parear de novo; com um lado antigo segue como antes. É uma montagem própria com peças padrão (Diffie-Hellman, HMAC, SHAKE-256), só com a biblioteca do Python: não é um protocolo auditado como o TLS.
- **O núcleo existe uma vez só no repositório**, em `PC/pontos`. A pasta `Celular/src` recebe uma cópia na hora de testar ou gerar o APK (`python atualizar_nucleo.py --copiar`, dentro de `Celular`); os workflows fazem isso sozinhos. Não há mais como as duas cópias ficarem diferentes.
- **Executável pelo GitHub.** Depois dos testes na `main`, o workflow gera o `.exe` (o mesmo comando do `atualizacao.bat`), confere que ele abre e publica o Release `pc-vX.Y.Z` com `lista-de-tarefas-pc-vX.Y.Z-windows.zip`. Para atualizar por ele: feche o programa e extraia o zip por cima da pasta do `Lista de tarefas.exe` (os dados não estão no zip). O `atualizacao.bat` continua funcionando.
- **Testes:** cifra em `test_assinatura.py` e, em `test_sync_assinado.py`, o conteúdo cifrado nos dois sentidos e a passagem de "pareado sem cifra" para cifrado.

## PC 1.3.9 — lista de tarefas mais rápida

- **Trocar de categoria ou de estado ficou quase imediato.** As linhas de outros filtros ficam guardadas (escondidas) em vez de serem destruídas e recriadas; com o programa parado, as das outras categorias são preparadas de antemão. Medido com 40 recorrentes e 20 semanais: ida e volta entre categorias caiu de ~1600 ms para ~70 ms.
- **Abertura mais rápida.** A lista aparece em lotes de 12 linhas (o resto vem logo em seguida). Montar a interface caiu de ~1290 ms para ~450 ms na mesma medição.
- **Marcar uma tarefa** só mexe na linha que mudou, sem reposicionar as outras: de ~220 ms para ~50 ms.
- **Linha mais leve.** Os botões de editar/remover só são criados quando o mouse chega à linha, e os cantos arredondados dos cartões são desenhados uma vez e compartilhados.
- Os tempos são de uma máquina de teste com tela virtual: no seu PC os valores mudam, a proporção deve se manter. O `log.txt` continua registrando "Desempenho UI" para comparar.
- **Testes:** três novos em `test_ui_fumaca.py` (lotes e linhas prontas, marcar sem reposicionar, linha escondida com o mouse em cima).

## PC 1.3.8 — desfazer remoção, busca e ordem, sincronização assinada

- **Desfazer ao remover tarefa.** Remover não pergunta mais: a tarefa some e aparece no rodapé "removida — Desfazer" por 8 segundos. Desfazer traz a tarefa de volta com as conclusões dela, mesmo que a remoção já tenha chegado ao outro aparelho.
- **Busca e ordem da lista.** Campo "Buscar…" (Ctrl+F; Esc limpa) e menu de ordem ao lado dos filtros. Busca por nome (sem diferença de acentos e maiúsculas) e ordem por nome, pontos, dificuldade ou criação. A ordem é uma preferência de cada aparelho.
- **Sincronização assinada (novo `sync_assinatura.py`, no núcleo).** O código de 6 dígitos não trafega mais. Na primeira sincronização os aparelhos fazem um pareamento (Diffie-Hellman) e passam a assinar cada pedido e cada resposta (HMAC-SHA256); um pedido copiado da rede não vale de novo. Acontece sozinho, com o mesmo código já digitado. "Gerar novo código" no PC desfaz os pareamentos. **Limites:** os dados continuam sem criptografia (quem escuta a rede ainda os lê; só não consegue mais se passar por um dos aparelhos nem ler o código), e alguém que consiga ficar ENTRE os dois aparelhos no momento do pareamento ainda pode tentar descobrir o código. Vale só com PC 1.3.8 + celular 1.0.7; com um lado antigo tudo segue como antes (código no cabeçalho).
- **Núcleo compartilhado:** `regras.py`, `dados_tarefas.py` e o novo `sync_assinatura.py` (`NUCLEO.sha256` lista 15 arquivos).
- **Interface reorganizada (sem mudança de comportamento).** `from ui_base import *` saiu dos seis arquivos de interface: cada um importa pelo nome o que usa. Os diálogos foram para `ui_dialogos.py` (o `ui_base.py` caiu de 1257 para ~680 linhas) e a `Dica` foi para o `ui_base.py`.
- **Avisos num lugar só (`ui_avisos.py`).** Todo aviso/pergunta passa por ele e fica no `log.txt`; os testes os silenciam (uma janela esperando clique travava a suíte).
- **Erros ignorados agora deixam rastro.** Os 24 `except Exception: pass` registram o erro em nível DEBUG. Para vê-los no `log.txt`, abra o programa com a variável de ambiente `LISTA_TAREFAS_DEBUG=1`.
- **Porta em uso no Windows (achado pelos testes no GitHub).** O Windows deixava dois programas abrirem a porta 8765 ao mesmo tempo sem erro, então o aviso "a porta já está em uso" nunca aparecia. O servidor agora pede a porta com uso exclusivo.
- **Testes no GitHub.** O programa do PC passa a morar no mesmo repositório do celular (`PC/pontos`); `.github/workflows/testes-pc.yml` roda os testes no Windows e confere que o núcleo é idêntico ao do celular.
- **Testes:** novos `test_sync_assinado.py` (servidor do PC contra o cliente do celular de verdade), `test_assinatura.py`, `test_higiene_ui.py` (sem `import *`, sem `messagebox` direto, sem nome inexistente) e casos em `test_regras_tarefas.py` e `test_ui_fumaca.py`.

## PC 1.3.7 — desfazer reativação, semanal com limite, contadores e estatística das semanais

- **Desfazer reativação.** Reativou sem querer? Enquanto a nova vez ainda não foi marcada, a semanal mostra o botão "↶" e volta para Concluídas. Se a mesma reativação foi feita nos dois aparelhos, desfazer num deles desfaz as duas.
- **Semanal "até N vezes por semana".** Ao criar ou editar uma semanal dá para escolher quantas vezes por semana ela vale (padrão 1 = semanal comum, com o Reativar). Com 2 ou mais, a linha ganha o "+1"/"−1" e o contador "1/3", como as recorrentes com limite; cada vez vale os pontos e ela vai para Concluídas ao atingir o limite.
- **Contadores dos filtros.** "Recorrentes (0 de 2)" = 0 no estado escolhido (Em aberto/Concluídas/Futuras) de 2 que existem. Quando os dois números são iguais, aparece só um.
- **Estatísticas: semanais.** Nova opção "Semanais" no seletor do gráfico (Semanas | Dias | Semanais): quantas vezes cada semanal foi feita nesta semana e a média das 4 semanas anteriores (conta reativações e o "+1").
- **Núcleo compartilhado alterado:** `regras.py`, `dados_tarefas.py` e `dados_estatisticas.py` (`NUCLEO.sha256` igual nos dois projetos). Use PC 1.3.7 com celular 1.0.6: um aparelho antigo não perde nem duplica pontos, mas mostra uma semanal com limite como semanal comum.
- **Atalhos de teclado.** Ctrl+1/2/3: Recorrentes, Semanais, Outras. Alt+1/2/3: Em aberto, Concluídas, Futuras. Ctrl+N: campo de nova tarefa. Funcionam de qualquer aba (voltam para Tarefas).
- **Menu lateral:** abrir uma aba por atalho ou pelo programa agora também marca a aba no menu (antes o destaque ficava na anterior).
- **Teste das atrasadas corrigido.** `test_atrasadas_ficam_num_bloco_proprio_no_topo` conferia a borda do CustomTkinter, que o cartão não usa mais (o contorno são 4 faixas de 1 px do `CartaoSuave`). O programa estava certo; o teste agora confere as faixas.
- **LEIA-ME:** removidas as linhas "(descreva aqui)" esquecidas nas seções 1.3.4 e 1.3.5.
- **Testes:** 271 no total; novos em `test_regras_tarefas.py` (desfazer reativação, semanal com limite, frequência) e `test_ui_fumaca.py` (botões, contadores, atalhos).

## PC 1.3.6 — reativar tarefa semanal na mesma semana

- **Para que serve.** Uma semanal concluída só voltava para "Em aberto" quando a semana virava. Agora, em **Concluídas**, ela tem o botão **Reativar**: a tarefa volta para "Em aberto" e pode ser feita (e pontuar) de novo na mesma semana, quantas vezes quiser. Os pontos já ganhos continuam. Abaixo do nome aparece "2ª vez nesta semana", "3ª vez…".
- **Regras.** Só semanais, só concluídas e já resgatadas (se estiver aguardando resgate, resgate antes). Desmarcar a 2ª vez tira só os pontos dela. Na semana seguinte tudo volta ao normal. Uma semanal arquivada por "Limpar concluídas" também volta ao ser reativada.
- **Como funciona.** A reativação é um evento (oculto no histórico, 0 pontos) que abre uma nova "rodada" da semana (período `s:AAAA-MM-DD#2`). Por ser evento, sincroniza como os outros: a mesma reativação, ou a mesma 2ª conclusão feita no PC e no celular, conta uma vez só.
- **Compatibilidade.** Use PC 1.3.6 com celular 1.0.5. Um aparelho antigo não perde nem duplica pontos (soma as conclusões normalmente), mas continua mostrando a tarefa como concluída nessa semana.
- **Núcleo compartilhado alterado:** `regras.py` e `dados_tarefas.py` (`NUCLEO.sha256` atualizado, igual nos dois projetos).
- **Testes:** `ReativarSemanalTests` em `test_regras_tarefas.py` (7 novos) e um de fumaça da tela (`test_ui_fumaca.py`).

## PC 1.3.5 — limite de tentativas do código de pareamento

Só muda o servidor de sincronização (`wifi_sync.py`). Nenhum arquivo do núcleo compartilhado foi alterado.

- **Por quê.** O código de pareamento tem 6 dígitos e viaja por HTTP na rede local; sem limite, alguém na mesma rede podia testar os 1 milhão de combinações.
- **O que faz.** Depois de **5 códigos errados em 5 minutos**, o endereço que errou fica **5 minutos** recebendo "429 Muitas tentativas", mesmo com o código certo. Acertar o código zera a conta, e os outros aparelhos da rede não são afetados. Errar uma ou duas vezes ao digitar não muda nada. A tabela de endereços nunca passa de ~1000 entradas.
- **No celular** (1.0.4 ou mais novo) a mensagem diz que o PC bloqueou por alguns minutos por causa do código errado; celular antigo mostra "o PC recusou (429)".
- **Testes:** `LimiteDeTentativasTests` e `BloqueioNoServidorTests` em `test_sync_wifi.py` (5 novos, com relógio simulado).


## PC 1.3.4 — sincronização incremental

Muda só a conversa entre o PC e o celular (arquivo novo do núcleo compartilhado: `sync_incremental.py`, igual ao do celular 1.0.3). Regras, dados e aparência continuam iguais.

- **O que mudou.** Depois de uma sincronização completa, PC e celular sabem que têm os mesmos eventos de pontos. Nas seguintes, o celular manda só os eventos que não estão nessa "base" e o PC devolve só os que o celular não tem. Com ~12 mil eventos (anos de uso), cada troca caiu de cerca de 1,5 MB para cerca de 4 KB em cada sentido (medido com o servidor do PC e o cliente do celular de verdade).
- **Segurança.** A base é conferida por um resumo (quantidade + soma de hashes dos ids). Se o resumo não bater, ou se algum evento da base sumiu dos dados do PC (cópia antiga restaurada, por exemplo), o PC responde `{"refazer": true}` e o celular manda tudo, como sempre foi. Nada é aplicado antes dessa conferência.
- **Compatibilidade.** O PC avisa `"incremental": true` em `/rev`; celular antigo (que não pede) continua recebendo tudo, e celular novo contra PC antigo continua mandando tudo. Não houve mudança de protocolo.
- **Testes:** `SincronizacaoIncrementalTests` em `test_sync_wifi.py` (6 novos). Núcleo: `NUCLEO.sha256` agora lista 14 arquivos.


## PC 1.3.3 — janela pintada fora da tela, sem transparência

Só muda a abertura e a reabertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **O que o vídeo da 1.3.2 mostrou.** A janela aparecia completa, ficava preta por ~0,25 s (só "Configurações" e "Futuras" desenhados) e era repintada. Acontecia na abertura e na reabertura pela bandeja, mesmo com a opacidade em 0,99. Pelo log, a interface estava montada e a janela "visível" em ~0,7 s; o quadro preto vinha depois, na troca de opacidade.
- **Mudança.** O programa não usa mais `-alpha` em lugar nenhum. A janela é montada, reaberta e pintada **fora da tela** (posição -20000) e só depois entra na posição, já pronta. Ao fechar para a bandeja a posição é guardada e a janela volta no mesmo lugar; na primeira abertura ela fica centralizada na tela (antes ficava onde o Windows a colocava).
- **Por quê.** `-alpha` liga o estilo de janela transparente do Windows (`WS_EX_LAYERED`), cuja superfície nasce preta e é repintada aos poucos. Uma janela comum fora da tela é pintada por inteiro pelo Tk antes de aparecer. Esta é uma dedução; não foi medida no Windows. Se ainda piscar, mande outra gravação e o `log.txt` (a linha "Abertura: posição …" mostra onde a janela estava).
- **Testes.** `test_abertura.py` agora confere a ordem (fora da tela → pintar → entrar na tela), a posição guardada ao fechar, a reabertura no mesmo lugar, que nenhum código chama `-alpha` e que a janela não fica presa fora da vista.

## PC 1.3.2 — reabrir pela bandeja também aparece pronto e sem esperar

Só muda a abertura e a reabertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **O que o vídeo e o `log.txt` da 1.3.1 mostraram.** A primeira abertura já saía pronta (a janela surge completa, ~780 ms depois de iniciar, dos quais ~390 ms são a montagem da interface). Mas ao fechar no X (vai para a bandeja) e abrir de novo, ela voltava a aparecer preta e era pintada aos poucos por ~0,25 s.
- **Causa da reabertura preta.** O Tk só aplica a transparência de uma janela *escondida* quando ela é exibida de novo, então ela reaparecia por um instante com a opacidade antiga (visível, sem desenho). Agora, ao fechar para a bandeja, a janela **fica transparente antes de ser escondida**; ao reabrir, volta invisível, o Tk a pinta e só depois ela fica visível (opacidade 0,99, como na 1.3.1). O início direto na bandeja (`--minimizado`) também deixa a janela escondida já transparente.
- **Espera para ser notado.** O programa conferia os pedidos de abrir (clique no ícone da bandeja, abrir o programa de novo, celular) a cada 500 ms com a janela escondida e a cada 200 ms visível; ou seja, até meio segundo só para perceber o clique. Agora confere a cada 100 ms (`INTERVALO_FILA_MS`) nos dois casos; cada conferência é só a leitura de uma fila vazia.
- **Segurança:** se uma janela já exibida estiver com a transparência ainda ligada, `_exibir_pintada` a torna visível, para nunca ficar invisível.
- **O que conferir no PC:** fechar no X e reabrir (pela bandeja e abrindo o programa de novo) deve mostrar a janela já completa, sem o retângulo preto, em ~0,3 s depois do clique. Se ainda aparecer, grave de novo e mande junto o `log.txt`.
- **Testes:** `test_abertura.py` agora tem 26 testes (fechar para a bandeja já transparente, reabrir volta invisível e só depois aparece, pedido de abrir sem esperar mais que 100 ms).

## PC 1.3.1 — a janela aparece já pronta, sem o retângulo preto que se enchia aos poucos

Só muda a abertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **O que a gravação de tela mostrou.** Mesmo depois da 1.3.0, a janela aparecia como um retângulo preto que ia sendo pintado em pedaços por ~0,2 s (a barra lateral primeiro, o resto depois), ao contrário do Brave e do Explorador, que aparecem prontos.
- **A causa.** O programa esconde a janela com transparência (`-alpha 0`) enquanto ela é pintada e, no fim, voltava a opacidade para `1.0`. No Windows, o Tk entende `1.0` como "tirar o estilo de janela transparente" (`WS_EX_LAYERED`) e o Windows recria a superfície da janela, que nasce preta e é repintada aos poucos, já à vista. Ou seja, o truque que escondia o quadro meio desenhado era o que o trazia de volta no último passo.
- **A correção.** A opacidade final passa a ser `0.99` (constante `ALPHA_VISIVEL` no `ui_core.py`). O estilo transparente é mantido, a superfície não é recriada e a janela surge com o que foi pintado enquanto estava invisível. A diferença de 1% não é perceptível. Vale para a abertura, para o início na bandeja e para reabrir pela bandeja.
- **O que conferir no PC:** abrir o programa e reabri-lo pela bandeja deve mostrar a janela já completa, como o Brave. Se ainda aparecer o retângulo preto, grave de novo e mande junto o `log.txt`.
- **Testes:** `test_abertura.py` agora tem 22 testes; dois deles garantem que nenhum arquivo do programa volte a pedir opacidade 1.0.

## PC 1.3.0 — abertura mais rápida: a barra de título não esconde mais a janela

Só muda a abertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **O que o `log.txt` mostrou.** A interface ficava montada em ~240 ms, mas a janela só aparecia 613 ms depois de iniciar (numa abertura) e 1245 ms (em outra). A diferença era espera: 350 ms fixos + até ~1,5 s para a janela "assentar" depois de o CustomTkinter escondê-la e reexibi-la para pintar a barra de título. Essa espera foi criada na 1.2.6 a 1.2.9 para evitar o quadro meio desenhado, mas custava de 0,4 s a 1 s a cada abertura.
- **Agora a causa some, em vez de ser esperada.** No Windows a cor escura/clara da barra de título é aplicada direto pelo DWM (`DwmSetWindowAttribute`, atributos 20 e 19) e a moldura é redesenhada sem esconder a janela. Sem o ciclo esconder/reexibir, não há o que esperar. Se essa chamada falhar por qualquer motivo, o programa volta sozinho ao ajuste original do CustomTkinter (com a espera de antes). A troca de tema em tempo de execução também passa a usar esse caminho.
- **Esperas reduzidas:** início da revelação 350 → 20 ms; conferência a cada 50 → 25 ms (mesmo teto de ~1,5 s); silêncio da janela 0,25 → 0,1 s; segunda pintura 80 → 40 ms. As constantes ficam no começo do `ui_core.py`.
- **Não muda:** a janela continua nascendo transparente e só é revelada depois de pintada; o início na bandeja e a reabertura pela bandeja seguem como estavam.
- **O que conferir no PC:** a barra de título deve continuar escura (se ficar clara, mande o `log.txt`) e o quadro meio desenhado não pode voltar. As linhas "Janela visível N ms depois de iniciar" e "Abertura: ..." do `log.txt` devem cair para algo perto de 300 a 400 ms. O que acontece antes de o programa começar a contar (o Windows carregando o programa e o antivírus) não aparece no log.
- **Testes:** `test_abertura.py` foi de 13 para 20 testes (barra pintada sem esconder, modo claro, Windows antigo, queda para o ajuste original, fora do Windows, tempos curtos).

## PC 1.2.9 — abertura: espera a janela "assentar" e reabertura pela bandeja sem o quadro preto

Só muda a abertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **O que a gravação mostrou (quadro a quadro).** Ao abrir, a janela aparecia completa por 1 quadro, ficava preta por ~50 ms e era repintada aos poucos por ~230 ms. Ou seja: depois de revelada, a janela era escondida e reexibida de novo (o Windows descarta o desenho ao reexibir). Na 1.2.7/1.2.8 a revelação esperava o CustomTkinter *começar* o ajuste da barra de título, não o *fim* dele.
- **Agora a revelação espera a janela assentar:** o programa anota cada vez que a janela é exibida ou escondida (`<Map>`/`<Unmap>`) e só revela depois de 0,25 s sem nenhum desses eventos (e com a barra de título pronta), com limite de ~1,5 s. Seja o ajuste da barra, o ícone ou a bandeja a causa, ele espera acabar.
- **Reabrir pela bandeja** (o X da janela só a esconde; abrir de novo mostrava o mesmo quadro preto por ~0,2 s): a janela volta transparente, o Tk pinta tudo e só então ela fica visível. Janela já visível: nada muda.
- **Diagnóstico no `log.txt`:** a linha "Abertura: ..." agora inclui quantas vezes a janela foi exibida/escondida e há quanto tempo foi a última.
- **Testes:** `test_abertura.py` com 13 testes (espera a janela calma, filtro dos eventos dos widgets filhos, reabertura pela bandeja, janela já visível não pisca).

## PC 1.2.8 — abertura em duas etapas e diagnóstico no log

Só muda a abertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **Por quê.** Na 1.2.7 o quadro meio desenhado ficou mais curto, mas ainda aparecia (caixas escuras, e uma ou outra peça já completa, como se a lista estivesse sendo montada à vista).
- **Revelação em duas etapas.** 1) Depois de o CustomTkinter terminar a barra de título, o programa **religa a transparência** (caso algo a tenha desfeito), reexibe a janela se preciso e deixa o Tk pintar tudo; 2) 80 ms depois pinta de novo, para pegar o que os widgets agendam com atraso curto, e só então revela. Início na bandeja: sem mudança.
- **Diagnóstico no `log.txt`:** uma linha "Abertura: transparência X, N tarefas do Tk agendadas, estado Y, N ms desde o início", logo antes de pintar. Se a transparência aparecer como 1.0 ali, algo a desfez antes da hora; se aparecerem muitas tarefas agendadas, a lista está sendo montada em lotes depois do início.
- **Testes:** `test_abertura.py` ajustado para as duas etapas (8 testes).

## PC 1.2.7 — abertura: espera a barra de título e reexibe a janela completa

Só muda a abertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **Por quê.** A 1.2.6 revelava a janela depois de um tempo fixo e de uma conferência do estado dela, o que não cobre o momento em que o CustomTkinter ainda está pintando a barra de título (ele esconde e reexibe a janela de ~200 ms depois de criada). Quem ficava com a janela meio desenhada por ~1 s continuava vendo o quadro.
- **Agora** a janela só é revelada depois de o CustomTkinter terminar esse ajuste da barra de título (o sinal é ele guardar o estado anterior da janela; espera no máximo ~0,6 s), de reexibi-la se o ajuste a deixou escondida e de o Tk pintar a interface inteira ainda transparente. Fora do Windows, ou com o ajuste desligado, não espera nada. Quando o programa inicia na bandeja, nada muda.
- **Se ainda acontecer:** confira em Configurações qual versão está instalada (precisa ser 1.2.7) e mande as linhas "Interface montada em N ms" e "Janela visível N ms depois de iniciar" do `log.txt`.
- **Testes:** `test_abertura.py` passou de 4 para 8 (espera a barra, desiste em ~0,6 s, reexibe se ficou escondida, bandeja não espera e o sinal da barra no Windows e fora dele).

## PC 1.2.6 — abertura sem o quadro meio desenhado

Só muda a abertura da janela; dados, sincronização, regras e aparência continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **O defeito.** Às vezes, ao abrir o programa, a janela aparecia por cerca de 1 s só com caixas escuras e sem texto, e depois se completava. O CustomTkinter esconde e reexibe a janela por volta dos 200 ms para pintar a barra de título, e a interface cheia ainda estava sendo pintada quando a janela ficava visível. Como depende da velocidade do PC naquele momento, acontecia só de vez em quando.
- **A correção.** A janela nasce transparente e só fica visível depois de o CustomTkinter reexibi-la (espera até cerca de 1 s) e de o Tk terminar de pintar tudo (`update()`), então o primeiro quadro que se vê já está completo. Quando o programa inicia na bandeja (janela escondida de propósito), nada muda.
- **Cores do fundo escolhido.** `cor_no_fundo` guardava o resultado duas vezes (um cache dentro do outro); ficou um só, de 8192 entradas, que o CustomTkinter consulta a cada pintura de cada widget.
- **Se ainda acontecer:** o `log.txt` da pasta de dados agora registra "Interface montada em N ms" e "Janela visível N ms depois de iniciar". Esses dois números mostram se o tempo está na montagem ou no desenho.
- **Testes:** 4 novos em `test_abertura.py` (espera a reexibição, pinta antes de revelar, desiste depois de 1 s e não espera na bandeja).

## PC 1.2.5 — limpeza do ui_base e script para subir a versão

Só limpeza interna; a aparência, os dados, a sincronização e as regras continuam iguais. Nenhum arquivo do núcleo compartilhado foi alterado.

- **Código morto removido do `ui_base.py`:** `_NIVEL_JANELA`, `fundo_ativo()` e `_modo_escuro_ativo()` (ninguém usava, nem os testes).
- **`test_fundos.py` passa a ser pulado** quando o ambiente não tem tkinter/customtkinter, como os outros testes de interface, em vez de derrubar a suíte inteira.
- **LEIA-ME:** as barras invertidas sobrando na seção da 1.2.4 saíram.
- **`subir_versao.py`:** `python subir_versao.py 1.2.6` muda `versao.py`, o título do LEIA-ME e abre a seção nova, e já refaz o manifesto; recusa versão igual ou menor (`--forcar` para de propósito). Sem argumento, só mostra se os lugares concordam. Novo `test_subir_versao.py`.
- **Testes:** 205 (eram 202).

## PC 1.2.4 — fundos do modo escuro: Ônix (preto total) e fundos coloridos

Só muda a aparência; dados, sincronização e regras continuam iguais (não exige atualizar o celular). Nenhum arquivo do núcleo compartilhado foi alterado: o fundo escolhido fica em `tema["fundo"]`, que, como o resto do tema, é de cada aparelho e não sincroniza.

- **Novo em Configurações > Aparência: "Fundo (modo escuro)".** Uma fileira de amostras, no estilo dos temas do Discord: **Padrão** (o cinza de sempre), **Ônix** (preto total, com a janela em #000000 e painéis e cartões quase pretos, bom para tela OLED) e seis fundos coloridos escuros: **Meia-noite**, **Oceano**, **Floresta**, **Café**, **Vinho** e **Ameixa**. Vale na hora, em todas as abas e janelas.
- **Só o fundo muda.** Textos, a cor de destaque, as imagens e o contorno laranja das atrasadas ficam como estavam. O modo **Claro** não muda (o fundo só vale no modo Escuro, ou no Sistema com o Windows no escuro); a lista **Modo** continua igual.
- **Como funciona.** Os cinzas de fundo do tema escuro passam por um único ponto (`cor_no_fundo`, em `ui_base.py`), que os troca pelos do fundo escolhido; o gráfico das estatísticas e as imagens desenhadas com bordas suaves usam o mesmo caminho. Para criar outro fundo, basta acrescentar uma linha em `FUNDOS` (nome e matiz).
- **Testes:** `test_fundos.py` (7 novos: o Padrão não muda nada, a janela do Ônix fica preta e mantém a hierarquia painel < cartão < botão, textos e cores com matiz não mudam, os fundos coloridos têm cor e continuam escuros, fundo desconhecido vira Padrão, as amostras ignoram o fundo ativo e o fundo escolhido é guardado com o tema).

## PC 1.2.3 — limpeza de código morto e núcleo igual ao do celular

Só limpeza interna; a aparência, os dados, a sincronização e as regras continuam iguais (não exige atualizar o celular, mas a versão 0.9.7 do app traz o mesmo núcleo e o "Resgatar todas").

- **Núcleo.** Os 13 arquivos compartilhados voltaram a ser idênticos aos do celular. Saíram do núcleo, nos dois projetos, `recalcular_custos`, `renomear_recompensa` e `renomear_tarefa` (ninguém chamava), e os imports sem uso de `dados_backup.py`.
- **Imports sem uso removidos** de `dados_persistencia.py`, `wifi_sync.py`, `main.py` e de dois arquivos de teste. Os do `ui_base.py` ficaram, porque as outras telas os recebem por `from ui_base import *` e usam.
- **Novo teste `test_higiene.py`:** reprova imports sem uso (entende a reexportação por `import *`). Para um caso de propósito, ponha `# noqa` na linha.
- **`atualizar_nucleo.py --comparar PASTA`:** compara os arquivos do núcleo com os do outro projeto e avisa qual está diferente (`python atualizar_nucleo.py --comparar ..\Celular`).
- **Testes:** 201 (eram 200).

## PC 1.2.2 — espaçamento uniforme na linha da tarefa

Só muda a aparência; dados, sincronização e regras continuam iguais (não exige atualizar o celular). Nenhum arquivo do núcleo compartilhado foi alterado.

- **Distâncias iguais.** A caixa de marcação, a bolinha de dificuldade e o nome ficam agora a 8 px uns dos outros (antes eram cerca de 3 px entre a caixa e a bolinha e 11 px entre a bolinha e o nome).
- **Etiquetas alinhadas ao nome.** As etiquetas de repetição ("A cada 10 dias", "Atrasada há 5 dias"...) começam na mesma coluna do nome da tarefa. As medidas ficam juntas no início do `ui_tarefas.py` (`ESPACO_ITENS` e vizinhas) para ajustes futuros.

## PC 1.2.1 — borda inferior dos cartões alinhada

Só muda a aparência; dados, sincronização e regras continuam iguais (não exige atualizar o celular). Nenhum arquivo do núcleo compartilhado foi alterado.

- **O defeito.** Depois da 1.1.10, nos cartões com contorno (as tarefas atrasadas, em laranja), a reta de baixo ficava 1 px acima do ponto onde terminam os cantos de baixo, e os dois cantos pareciam "escorregar" para fora da linha.
- **A correção.** O contorno de 1 px deixou de ser desenhado pelo canvas do CustomTkinter (que encurta a reta de baixo em 1 px) e passou a ser quatro faixas de 1 px do próprio Tk, encostadas exatamente nas bordas do cartão, com as medidas já na escala da tela. Os cantos suaves se encaixam nas pontas delas.

## PC 1.1.10 — linhas da lista de tarefas desenhadas com bordas suaves

Só muda a aparência; dados, sincronização e regras continuam iguais (não exige atualizar o celular). Nenhum arquivo do núcleo compartilhado foi alterado.

- **Por quê.** Quando o Windows está com "Suavizar bordas das fontes da tela" desligado, o CustomTkinter desenha os cantos arredondados, a caixa de marcação e o círculo como texto, e eles saem serrilhados. As peças abaixo agora são imagens desenhadas em alta resolução e reduzidas, então ficam suaves com essa opção ligada ou desligada.
- **Caixa de marcação, círculo de dificuldade e etiquetas** (repetição, "Atrasada há N dias", "Limite atingido" e a etiqueta de pontos com a moeda) agora são imagens com borda e letras suavizadas, nos temas claro e escuro. A caixa marcada usa a cor de destaque do tema. As etiquetas também aparecem na aba Recompensas (custo com a moeda).
- **Cartões das tarefas** (inclusive o contorno laranja das atrasadas): as retas continuam sendo traços do Tk, que são sempre nítidos, e os quatro cantos são imagens suaves colocadas por cima.
- **O que ainda depende do Windows:** botões, campos de texto, os filtros em forma de segmentos e o restante do programa ainda são desenhados pelo CustomTkinter e continuam serrilhados enquanto a suavização de fontes do Windows estiver desligada (o aviso em Configurações > Aparência explica como ligar).
- **Testes:** 3 novos (cantos suaves, largura das etiquetas desenhadas, caixa de marcação) e 3 ajustados para ler o texto das etiquetas, que agora está dentro da imagem.

## PC 1.1.9 — ícones mais nítidos, sem a etiqueta repetida do limite e aviso de suavização de fontes

Só muda a aparência; dados, sincronização e regras continuam iguais (não exige atualizar o celular). Nenhum arquivo do núcleo compartilhado foi alterado.

- **Sem a etiqueta "1 de 5 na semana".** Nas tarefas com limite em aberto, o progresso fica só no contador "1/5" ao lado do -1/+1. Ao parar o mouse sobre o contador aparece o texto completo ("1 de 5 na semana · 1 hoje"). Depois que a tarefa atinge o limite e vai para Concluídas, a etiqueta "Limite atingido: 5 de 5 na semana" continua aparecendo, porque ali não há contador.
- **Ícones desenhados em vez de símbolos de texto.** A estrela da meta (★/☆), o X de remover (✕), as setas de mover (◀ ▶) e o lápis de editar da lista de tarefas eram caracteres de texto, que o Windows desenha serrilhados quando a suavização de fontes está desligada. Agora são imagens desenhadas em alta resolução e reduzidas (bordas suaves), nas cores certas do tema claro e do escuro; a estrela da meta fica dourada e as setas dos extremos da lista ficam apagadas.
- **Fotos redimensionadas com LANCZOS** (miniaturas, pôsteres dos cartões e miniatura da meta), que dá bordas e detalhes mais limpos ao reduzir.
- **Aviso sobre o serrilhado do Windows.** Em Configurações > Aparência aparece um aviso quando o Windows está com "Suavizar bordas das fontes da tela" desligado. Com essa opção desligada, todo o texto do programa e os cantos arredondados dos botões e cartões (que o CustomTkinter desenha como texto) ficam serrilhados, e isso só se resolve ligando a opção: Win+R > `SystemPropertiesPerformance` > marcar "Suavizar bordas das fontes da tela" > Aplicar, e abrir o programa de novo.
- **Testes:** 4 novos em `test_ui_fumaca.py` (progresso só no contador e etiqueta de "Limite atingido" nas concluídas, ícones suaves e seus estados, bordas suaves do desenho, consulta da suavização só no Windows).

## PC 1.1.8 — menu principal na lateral esquerda

Só muda a aparência da janela; dados, sincronização e regras continuam iguais (não exige atualizar o celular). Nenhum arquivo do núcleo compartilhado foi alterado.

- **Menu à esquerda.** Tarefas, Recompensas, Estatísticas, Histórico e Configurações (as que estiverem visíveis, na ordem escolhida em Configurações) ficam numa coluna à esquerda, com ícone e nome. O item atual fica em negrito, na cor de destaque do tema e com fundo levemente colorido; os outros ganham um fundo cinza ao passar o mouse. O conteúdo ocupa o resto da largura, logo abaixo do cabeçalho, que continua igual.
- **Dá para voltar ao menu em cima.** Configurações > Aparência > "Menu principal": "À esquerda" (novo padrão) ou "Em cima" (a barra de antes). A troca refaz a janela na mesma aba e é uma preferência só deste aparelho, guardada no `wifi_sync.json` (chave `menu`); não sincroniza com o celular.
- **Testes:** 2 novos de interface (menu à esquerda por padrão e troca de aba; volta para cima e gravação da preferência) e o teste da "barra única de navegação" passou a aceitar qualquer um dos dois menus. Conferi o visual por imagem numa tela virtual; veja no Windows o tema claro e com a imagem de cabeçalho.

## PC 1.1.7 — meta com estimativa, chama na sequência, atalho de futuras, moeda animada, estados vazios e modo compacto

Só muda a aparência e o comportamento da tela; dados, sincronização e regras continuam iguais (não exige atualizar o celular). Nenhum arquivo do núcleo compartilhado foi alterado.

- **Meta com "faltam" e estimativa.** Abaixo da barra da meta, no cabeçalho, aparece "faltam 612 · ~3 meses no ritmo atual". O ritmo é a média de pontos ganhos por dia nos últimos 28 dias (dias, semanas ou meses, conforme o prazo); sem histórico de ganhos aparece só "faltam 612", e com a meta pronta o texto some.
- **Sequência com chama.** Com 1 dia ou mais, a sequência ganha uma chama desenhada e o texto fica laranja; zerada, continua discreta como antes.
- **Atalho das tarefas de outros dias.** A linha "3 tarefas em outros dias · ver futuras" virou um botão na cor de destaque do tema, com seta, que abre o filtro Futuras.
- **Moedinha ao receber pontos.** Ao resgatar uma tarefa, usar "Resgatar todas" ou registrar uma vez numa tarefa com limite, uma moeda sai da linha e voa até o contador de pontos, que pisca em dourado ao chegar (cerca de meio segundo). Não anima com a janela escondida ou minimizada. Para desligar, `ANIMAR_MOEDA = False` no topo de `ui_tarefas.py`.
- **Estados vazios.** No lugar de "Nada em aberto." agora há uma frase em destaque e uma linha de apoio: "Tudo em dia!", "Nada concluído ainda" ou "Nenhuma tarefa aqui ainda" (quando a aba não tem nenhuma tarefa).
- **Modo compacto.** Configurações > Aparência > "Modo compacto na lista de tarefas": linhas e etiquetas mais baixas, fonte um pouco menor, cabem mais tarefas na tela. É uma preferência deste aparelho (guardada no `wifi_sync.json`, não sincroniza) e vale na hora, sem reiniciar. As medidas estão em `DENSIDADE`, no topo de `ui_tarefas.py`.
- **Testes:** 8 novos de interface em `test_ui_fumaca.py` (texto de falta e estimativa, meta no cabeçalho, chama da sequência, botão de futuras, estados vazios, modo compacto e sua gravação, voo da moeda e janela escondida). A moeda voando e as cores foram conferidas por imagem numa tela virtual; confira no Windows a animação, a chama e o tema claro.

## PC 1.1.6 — aba Tarefas: contador do filtro corrigido, pontos em etiqueta, progresso do limite e barra de adicionar mais enxuta

Só muda a aparência e a organização da aba Tarefas; dados, sincronização e regras continuam iguais (não exige atualizar o celular).

- **Corrigido: contador de "Em aberto / Concluídas / Futuras".** Os números mostravam o total de todos os tipos (por exemplo, "Em aberto (15)" mesmo em Recorrentes, que tinha 4). Agora contam só o tipo selecionado (Recorrentes, Semanais ou Outras) e mudam quando você troca de tipo. Os números do filtro de tipo continuam acompanhando o estado selecionado.
- **Pontos em etiqueta.** O "+5" de cada tarefa agora fica numa etiqueta com borda (o mesmo estilo das etiquetas de repetição) e de largura fixa, formando uma coluna alinhada em todas as linhas.
- **Progresso do limite.** Nas tarefas com limite (ex.: "Até 5x por semana") aparece o contador, como "1/5", entre o -1 e o +1. A etiqueta "1 de 5 na semana" abaixo do nome continua, porque traz também o período e quantas vezes foi feita hoje. Ao atingir o limite a tarefa vai para Concluídas, como já era.
- **Barra de adicionar tarefa.** O botão "Todos os dias" agora só aparece quando o tipo escolhido é Recorrente (antes ficava cinza e desativado nos outros tipos); ao voltar para Recorrente ele reaparece no mesmo lugar. Os menus e o botão ganharam dicas ao parar o mouse ("Tipo da tarefa…", "Dificuldade: define os pontos da tarefa", "Em que dias a tarefa recorrente aparece").
- **Testes:** 4 novos de interface em `test_ui_fumaca.py` (contador por tipo, contador com tarefas de outros dias, botão de dias, etiqueta de pontos e contador do limite). Todos os testes passaram numa tela virtual; o visual foi conferido por imagem, mas o tema, as fontes e o efeito do mouse continuam a pedir uma olhada no Windows.

## PC 1.1.5 — aba Tarefas: bloco "Atrasadas", filtros em duas linhas e dica na bolinha de dificuldade

Só muda a aparência e a organização da aba Tarefas; dados, sincronização e regras continuam iguais (não exige atualizar o celular).

- **Bloco "Atrasadas".** Em "Em aberto", as recorrentes por intervalo que já passaram do dia (as que mostram "Atrasada há N dias") sobem para um bloco próprio no topo, com o título "Atrasadas (N)" em laranja e o cartão com contorno laranja. As demais ficam abaixo, em "Em dia (N)". A ordem alfabética vale dentro de cada bloco. Os títulos só aparecem quando há alguma atrasada; sem atrasadas a lista fica como antes. Marcar a tarefa (aguardando resgate) já a tira do bloco.
- **Filtros em duas linhas.** O filtro de tipo (Recorrentes / Semanais / Outras) ficou maior e em negrito, na largura toda. O de estado (Em aberto / Concluídas / Futuras) foi para uma linha própria logo abaixo, alinhado à esquerda, menor e em cinza.
- **Dica na bolinha colorida.** As cores continuam como eram (verde, amarelo e vermelho); ao parar o mouse sobre a bolinha aparece "Dificuldade: Fácil / Média / Difícil".
- **Corrigido (já existia na 1.1.4):** reconstruir a interface (por exemplo, ao trocar o tema) dava o erro "bad window path name" ao remontar a aba Tarefas, por causa da faixa "Resgatar todas" antiga. A faixa agora é esquecida antes de a aba ser montada de novo.
- **Testes:** 5 novos de interface em `test_ui_fumaca.py` (bloco de atrasadas, ausência de títulos sem atrasadas, atrasada marcada sai do bloco, filtros em duas linhas, dica da bolinha). Os 2 testes de interface que a 1.1.4 deixava de rodar por falta de tela foram rodados aqui (com uma tela virtual) e um deles estava desatualizado (esperava um cabeçalho fixo no topo da lista): foi ajustado. Os 174 testes da 1.1.4 mais os novos passaram. Conferi a aparência numa tela virtual, mas o tema, as fontes e o efeito ao passar o mouse continuam a pedir uma olhada no Windows.

## PC 1.1.4 — aba Tarefas redesenhada (cores, filtros, linhas, "Resgatar todas" e cabeçalho)

Só muda a aparência e a organização da tela; dados, sincronização e regras continuam iguais. **Não pude abrir a janela aqui: confira no Windows** (principalmente o efeito ao passar o mouse nas linhas, ver "Se algo ficar estranho" abaixo). A bolinha colorida de dificuldade foi mantida como estava.

- **Azul só para o que importa.** Os menus "Recorrente" e "Fácil" ficaram em cinza; a cor de destaque do tema fica no botão Adicionar, no filtro de tipo selecionado e nas abas. O filtro de estado (Em aberto, Concluídas, Futuras) ficou compacto, cinza e à direita, na mesma linha do filtro de tipo. No "+1/-1" das tarefas com limite, o +1 é cinza e o -1 só contorno.
- **Linhas em cartões.** Cada tarefa é um cartão com o nome maior, etiquetas (repetição, "Atrasada há…", progresso) com texto mais legível e os pontos em negrito à direita. Editar e remover aparecem só quando o mouse está sobre a linha (o espaço fica reservado, a linha não pula) e a linha clareia. O campo "Nova tarefa..." usa o mesmo fundo dos cartões, sem moldura.
- **"Resgatar todas" virou uma faixa no topo da lista**: "3 aguardando resgate · +30 [Resgatar todas]". Só aparece quando há tarefas aguardando (de qualquer tipo); some quando não há. O rodapé ficou só com "Limpar concluídas".
- **Cabeçalho.** Abaixo da sequência há uma barra de progresso das recorrentes de hoje, e o texto agora diz "Hoje: 0 de 2 recorrentes · bônus +5" (antes "faltam 2"), em letra maior e com mais contraste. O número conta só as recorrentes que valem para a sequência hoje, por isso pode ser menor que as da lista (por exemplo, as "a cada 10 dias" que ainda não vencem). O núcleo compartilhado ganhou o campo `total` em `info_sequencia()` (aditivo; o celular pode ignorar).
- **Menos caixas e menos vão.** O espaço entre a barra de abas e o painel caiu de ~49 px para ~22 px (vale para todas as abas). O título "Em aberto (4)" dentro da lista, que repetia o botão do filtro, saiu (o de "Em outros dias" continua).
- **Listas curtas.** Em "Em aberto": uma linha "N tarefas em outros dias · ver futuras" (clicável) nas recorrentes, e a dica "marque as tarefas ao longo do dia e use Resgatar todas…" quando há até 4 tarefas e nenhuma aguardando.
- **Se algo ficar estranho:** em `ui_tarefas.py`, `EFEITO_HOVER_NAS_LINHAS = False` desliga o efeito de passar o mouse (editar/remover ficam sempre visíveis e a cor da linha não muda). As cores estão nas constantes do topo do mesmo arquivo.
- **Testes:** os de interface foram ajustados (faixa de resgate, barra da sequência); como não há tela aqui, foram pulados. Rodei o código novo da aba contra uma interface simulada (sem janela) para pegar erros de execução, mas isso não mostra o visual.

## PC 1.1.3 — Resgatar todas, novo código de pareamento, atualizador com SHA-256 e ajuda do firewall

- **Resgatar todas (aba Tarefas).** Botão no canto inferior esquerdo, com a quantidade aguardando ("Resgatar todas (3)"); fica desativado quando não há nenhuma. Credita todas as tarefas marcadas de uma vez, com uma só gravação, e confere a sequência das recorrentes uma vez no fim (um bônus só). Pendências de dias anteriores entram como resgate automático do dia em que foram marcadas, igual ao que o programa já faz sozinho. Repetir não duplica pontos.
  - **Celular:** a regra está no núcleo compartilhado (`dados_tarefas.py`: `resgatar_todas()` e `quantas_aguardando_resgate()`; o `NUCLEO.sha256` foi atualizado). Para valer no celular, copie os arquivos do núcleo para o projeto do celular (veja a 1.1.0) e ligue um botão a `resgatar_todas()`. O teste `test_resgatar_todas.py` vale nos dois projetos.
- **Gerar novo código de pareamento (Configurações > Sincronização por Wi-Fi).** Pede confirmação, grava o código novo e ele vale na hora, sem reiniciar: o código antigo passa a ser recusado. O celular pareado precisa digitar o novo (Mais > Dados e sincronização). Se não for possível gravar o arquivo, o código anterior continua valendo.
- **Atualizador confere o SHA-256.** Novo arquivo `MANIFESTO.sha256` (um hash por arquivo do pacote, gerado por `python gerar_manifesto.py`). O `atualizar.ps1` confere todos depois de extrair o ZIP e, se algum não bater ou faltar, recusa a atualização antes de copiar qualquer coisa. Um teste falha se o `MANIFESTO.sha256` ficar desatualizado: depois de mudar qualquer arquivo do programa, rode `python gerar_manifesto.py`. **A conferência só passa a valer a partir da próxima atualização depois desta**, porque quem roda a atualização para instalar a 1.1.3 ainda é o `atualizar.ps1` antigo. Pacotes sem `MANIFESTO.sha256` continuam atualizando, com um aviso.
- **Mensagens de firewall em português.** Se o servidor não consegue abrir a porta 8765, Configurações mostra (em vermelho) o motivo e o que fazer, no lugar do erro técnico cru: porta em uso por outra cópia do programa, ou bloqueio do Windows/antivírus, com o passo a passo para "Permitir um aplicativo pelo firewall" em rede Privada (o detalhe técnico vai junto, no fim, e no `log.txt`). O texto de ajuda geral do firewall também ficou mais claro. Observação: quando o Firewall bloqueia só a entrada, o programa abre a porta normalmente e não tem como saber; nesse caso vale o texto de ajuda.
- **Testes:** `test_resgatar_todas.py` (8), 6 novos em `test_sync_wifi.py` (código novo, mensagens de erro), 4 em `test_manutencao.py` (hashes) e 2 de interface em `test_ui_fumaca.py`. **Não pude abrir a janela aqui (sem tela/tkinter): os 2 testes de interface e a aparência do botão e do campo novo precisam ser conferidos no Windows; o trecho do `atualizar.ps1` também não pôde ser executado aqui.**

## PC 1.1.2 — configuração do código gravada com segurança e servidor sem conexões penduradas

Nenhuma mudança na tela nem no formato dos dados; não exige atualizar o celular.

- **`wifi_sync.json` (código de 6 dígitos, bandeja) gravado de forma atômica.** Arquivo temporário + `fsync` + troca (com nova tentativa se o Windows bloquear o arquivo por instantes): se o programa fechar no meio, fica o arquivo anterior inteiro. Falhas de gravação agora vão para o `log.txt` em vez de serem ignoradas em silêncio.
- **Servidor de sincronização com `timeout`.** Uma conexão que abre e para (sinal fraco, Wi-Fi caído) é encerrada após 30 s sem dados e libera a thread (`TIMEOUT_CONEXAO`, em `wifi_sync.py`).
- **Cópia antes de sincronizar:** conferido que já é completa (histórico incluso) e feita uma vez por dia desde a 1.1.0; ganhou um teste que passa por uma sincronização real.
- **Testes:** 8 novos em `test_sync_wifi.py` (conexão parada, gravação interrompida, cópia do dia).

## PC 1.1.1 — "aguardando resgate" sincroniza e o programa avisa quando o celular está em outra versão

Acompanha o app do celular 0.9.2. **Atualize os dois.**

- **Aguardando resgate vale nos dois aparelhos.** Marcar uma tarefa num aparelho deixa ela "aguardando resgate" também no outro (com o botão Resgatar), e desmarcar ou resgatar num aparelho vale para o outro: vence a alteração mais recente, como nas demais mudanças. Isso substitui o que a 1.0.8 dizia ("a pendência é local").
  - Resgatar nos dois aparelhos ao mesmo tempo conta os pontos uma vez só.
  - Se uma tarefa já foi resgatada (em qualquer aparelho), a pendência some sozinha.
  - O resgate automático de um dia anterior usa o mesmo identificador de evento nos dois aparelhos (`auto-<tarefa>-<dia>`): se os dois resgatam sozinhos, depois da sincronização há um evento só, sem linha "duplicada" no histórico.
- **Aviso de versões diferentes.** O PC e o celular passam a informar o número do "acordo" entre eles (protocolo, agora 2) e a versão do programa, nos pedidos `/rev` e `/sync`. Quando o outro aparelho está numa versão diferente, a linha de contato em Configurações mostra, por exemplo, "último contato do celular às 15:50 · atenção: o celular está com uma versão antiga (0.9.0): atualize os dois para tudo funcionar igual". Nada é bloqueado. O protocolo sobe sempre que uma mudança exige os dois lados atualizados (a constante `PROTOCOLO`, em `regras.py`).
- **Compatibilidade.** Celular antigo (sem protocolo) continua sincronizando e aparece como "versão antiga". Nenhuma mudança no formato dos arquivos.
- **Testes:** `test_pendencia.py` (12, nos dois projetos), 4 novos de versão em `test_sync_wifi.py` e o ajuste de `test_resgate.py`. Também rodei o cliente real do celular contra este servidor: a tarefa pendente no PC chegou pendente no celular e o resgate feito no celular sincronizou de volta.

## PC 1.1.0 — núcleo compartilhado com o celular e cópias de segurança com restauração

Acompanha o app do celular 0.9.1. **Atualize os dois.** Nenhuma mudança no formato dos dados nem no protocolo de sincronização.

**Núcleo compartilhado (para a manutenção; não muda nada na tela).** As regras e a camada de dados que existiam em duas cópias (PC e celular) agora são os MESMOS arquivos nos dois projetos: `regras.py` (o que era o topo do `dados.py`), `dados.py`, `dados_nucleo.py`, `dados_tarefas.py`, `dados_recompensas.py`, `dados_configuracao.py`, `dados_estatisticas.py`, `dados_imagens.py`, `dados_migracao.py` (nova: a leitura/normalização dos dados, que estava dentro da persistência), `dados_backup.py`, `backups.py`, `sync.py` e `pacote.py`. Só o `dados_persistencia.py` é de cada aparelho (o do PC guarda o histórico em arquivo próprio). O `NUCLEO.sha256` lista o hash desses arquivos e o teste `test_nucleo.py` falha se um deles mudar sem o hash ser atualizado, ou se o celular tiver uma cópia diferente. Para mexer num deles: edite, rode `python atualizar_nucleo.py` e copie os arquivos para o outro projeto (a pasta `Celular/src`). Efeito colateral bom: o celular ganhou o cálculo em cache do histórico e das recompensas que o PC já tinha.

**Cópias de segurança (Configurações > Cópias de segurança).**
- O programa guarda sozinho uma **cópia completa por dia** (`dados.backup-AAAA-MM-DD.json`, as 5 mais recentes) e uma **antes de aplicar uma sincronização** (`dados.antes-da-sinc-AAAA-MM-DD.json`, a primeira do dia, as 3 mais recentes). As duas incluem o histórico de pontos.
- Corrigido: a cópia de antes da sincronização (`dados.json.antes-da-sinc-wifi.json`) só tinha tarefas e recompensas, sem o histórico, e era sobrescrita a cada vez. A nova é completa. A antiga continua sendo lida na recuperação automática, mas não pode ser restaurada pela tela (restaurá-la apagaria o histórico).
- **Fazer uma cópia agora** (`dados.backup-manual-…`, as 5 mais recentes) e **Abrir a pasta das cópias**.
- **Restaurar…** troca os dados atuais pelos da cópia, depois de confirmar. Antes, os dados atuais são guardados (`dados.antes-de-restaurar-…`, as 3 mais recentes): para desfazer uma restauração, restaure essa. Tema, ordem das abas e a identidade deste aparelho não mudam. Arquivos ilegíveis e de formato antigo são recusados com uma mensagem, sem mexer nos dados.
- Atenção: restaurar não apaga nada no celular. Se ele tem dados mais novos, a próxima sincronização os traz de volta. Para voltar mesmo no tempo, restaure o mesmo dia nos dois (ou sincronize antes).
- A recuperação automática de um `dados.json` corrompido agora também procura nas cópias diárias e manuais.
- A cópia diária é feita 5 s depois de abrir e conferida a cada minuto; uma falha só vai para o `log.txt`.
- **Testes:** `test_backup.py` (11) e `test_nucleo.py` (2). A tela nova não pôde ser aberta aqui: confira no Windows.

## PC 1.0.9 — horários com fuso (quem alterou por último vale de verdade)

Acompanha o app do celular 0.9.0. **Atualize os dois.**

- **O problema.** Os horários eram gravados sem fuso e comparados como texto. Entre PC e celular em fusos diferentes (viagem, relógio de um deles em outro fuso), a edição mais antiga podia ganhar de uma mais nova em tarefas, recompensas, configurações e remoções.
- **A correção.** Cada ação passa a ser gravada com o fuso do aparelho (ex.: `2026-10-24T10:25:00.123-03:00`). Para decidir quem alterou por último e a ordem dos eventos, o programa compara o momento real (convertido para UTC) em vez do texto. Os 10 primeiros caracteres continuam sendo o dia local de quem fez a ação, então estatísticas, sequência e "feitas hoje" não mudam.
- **Dados antigos.** Nada precisa ser convertido: horários antigos (sem fuso) são lidos como hora local do aparelho que os lê, como já eram. Nenhuma mudança no formato de arquivo nem no protocolo.
- **Telas.** Histórico e data do último resgate aparecem no relógio do aparelho que está olhando.
- **Resgate automático** de pendências de dias anteriores usa o fim do dia em que a tarefa foi marcada, já no novo formato.
- **Versões misturadas.** PC 1.0.9 com celular antigo (e o contrário) continua sincronizando, mas a comparação precisa só vale quando os dois estão atualizados.
- **Testes:** 12 novos em `test_tempo.py` (fusos diferentes, texto que ordenaria errado, dado antigo contra novo, remoções, configurações, ordem dos eventos). Rodei os testes de dados com o fuso do sistema em Tóquio, São Paulo, UTC e Auckland.

## PC 1.0.8 — marcar tarefa agora deixa o resgate pendente (igual ao celular)

Acompanha o app do celular 0.8.9. **Atualize os dois** para o comportamento ficar igual nos dois aparelhos.

- **Marcar não pontua mais na hora.** Ao marcar uma tarefa comum (recorrente, semanal ou outra), ela fica "aguardando resgate" e a linha mostra o botão **Resgatar** no lugar dos pontos. Os pontos (e o bônus de sequência, se fechar o dia) só entram ao resgatar. Desmarcar uma pendente só tira a marca; desmarcar uma já resgatada desfaz os pontos, como antes. Tarefas com limite de vezes continuam registrando direto (+1/−1).
- **Resgate automático.** Uma pendência de um dia anterior é resgatada sozinha na virada do dia, ao abrir o programa ou na checagem de cada minuto. O resgate vale para o dia em que a tarefa foi marcada (período e hora desse dia): não marca como feita a tarefa de hoje, e os pontos entram nas estatísticas daquele dia. O bônus de sequência não é pago nesse caso.
- **A pendência é local.** "Aguardando resgate" não vai para o outro aparelho: só os pontos, depois de resgatados, sincronizam. A sincronização e o pacote .zip agora descartam essa marca ao receber tarefas do outro lado.
- **Compatibilidade.** Nenhuma mudança no formato dos dados ou no protocolo; versões antigas do celular continuam sincronizando.
- **Testes:** 11 novos em `test_resgate.py` (pendente não pontua, desmarcar, resgate único, desfazer, sequência, limite, resgate automático de ontem, sincronização); os testes antigos passaram a resgatar depois de marcar. A tela (botão Resgatar, caixa marcada, linha refeita ao mudar) segue o mesmo desenho do restante da lista, mas **não pude abrir a janela aqui**: confira no Windows.

## PC 1.0.7 — sincronização com o celular que pula o trabalho quando nada mudou

Acompanha o app do celular 0.8.8. **Atualize os dois**; cada lado continua funcionando com o outro mesmo sem atualizar (veja abaixo).

- **Consulta `/rev`.** O servidor do PC ganhou uma consulta minúscula: responde só uma "revisão" dos dados dele e avisa que aceita envio compactado (`gzip`). O celular guarda a revisão da última sincronização completa; no ciclo seguinte, se nem o PC nem o celular mudaram, ele **pula a troca de dados inteira** (antes, a cada 30 s, eram ~3 MB de ida e volta mais a mesclagem nos dois lados, mesmo sem nada novo). A revisão muda a cada gravação no PC e a cada abertura do programa, então qualquer ação do PC ou do celular dispara a sincronização completa como sempre.
- **`/sync` devolve a `rev`** depois de aplicar o que o celular mandou, para o celular saber que está em dia.
- **Compatibilidade.** Celular antigo (0.8.7 ou menos) nunca chama `/rev` e sincroniza como antes. Celular novo com PC antigo recebe 404 em `/rev`, não usa o atalho nem envia compactado, e sincroniza como antes.
- **Testes:** 3 novos (`/rev` barata e só muda quando o PC grava, `/rev` exige o código, `/sync` devolve a `rev` atual). Além da suíte, rodei o cliente real do celular contra este servidor: sincronização completa, ciclo sem mudanças (só a consulta `/rev`), mudança no PC, mudança no celular e PC antigo simulado.
- Observação sobre a 1.0.1 (abaixo): onde está escrito que o app Android "ainda não pede gzip", isso deixou de ser verdade; o app já pede, e agora também envia compactado.

## PC 1.0.6 — lista de Tarefas mais leve e programa mais quieto na bandeja

- **Lista de Tarefas.** A ordenação por nome guarda a chave de cada nome já calculada (antes refazia a normalização de acentos e a divisão em números a cada comparação, a cada redesenho). E a pergunta "esta recorrente aparece hoje?" passa a ser feita uma vez por tarefa a cada redesenho, em vez de duas ou três. Nada muda na tela nem nas regras.
- **Linhas da lista.** Não troquei os widgets das etiquetas (os quadrinhos de repetição e situação) por algo mais simples: o jeito mais barato mudaria o visual (cantos e borda) e não dá para conferir isso sem abrir a janela no Windows. Se a aba Tarefas ainda parecer lenta ao abrir, veja no `log.txt` a linha `Desempenho UI: ... _render_tarefas levou N ms` antes de decidir o próximo passo.
- **Bandeja.** Com a janela escondida, a fila de pedidos da interface (bandeja, sincronização) passa a ser conferida a cada 500 ms em vez de 200 ms; com a janela visível continua a cada 200 ms. Efeito: o clique no ícone da bandeja pode levar até 0,5 s para abrir a janela, e o programa acorda menos da metade das vezes quando fica ligado o dia todo. Não usei um "aviso" vindo das outras threads para zerar a espera, porque o programa evita chamar o Tkinter fora da thread da tela e não dá para testar isso no Windows daqui.

## PC 1.0.5 — abertura mais rápida e cálculo de pontos mais enxuto

- **Abertura do .exe.** O executável agora é gerado em modo `--onedir` (antes `--onefile`). No modo antigo, a cada abertura o programa descompactava tudo numa pasta temporária (e o antivírus costumava verificar esses arquivos), o que atrasava a janela. Agora os arquivos já estão descompactados ao lado do executável.
  - O executável continua em `dist\Lista de tarefas.exe`, junto de `dados.json`, `dados.eventos.jsonl` e `imagens`, então nada muda nos dados nem no atualizador. A novidade é a pasta `dist\_internal`: **ela precisa ficar sempre ao lado do .exe** (se levar o programa para outro lugar, leve as duas).
  - O `atualizacao.bat` compila numa pasta temporária (`build-saida`, apagada ao final) e só então copia para `dist`, trocando o `.exe` e a `_internal` sem tocar nos dados. Se você tinha o .exe antigo, ele é substituído normalmente.
  - Para conferir: o `log.txt` deve continuar mostrando a linha `Roboto:` com `familia_mono` igual a `Roboto Mono` (as fontes agora vêm de `dist\_internal\fontes`).
- **Cálculo mais enxuto.** `reconstruir()` (roda a cada tarefa marcada) agora faz uma única passada pelos eventos e não ordena a lista de novo na análise de duplicados; o histórico reaproveita a análise da última reconstrução em vez de refazê-la. Num histórico de 3 anos (16 mil eventos), medido fora do Windows: reconstruir ~32 → ~22 ms, recalcular o histórico ~19 → ~9 ms, marcar uma tarefa ~39 → ~28 ms. As regras de pontuação não mudaram: o resultado novo foi comparado com o antigo em 40 cenários aleatórios (conclusões, limites, desfazer, bônus, resgates únicos e quebras) e saiu idêntico.

## PC 1.0.4 — Histórico e filtros mais eficientes

- **Histórico:** as primeiras 50 entradas continuam sendo exibidas com o botão “Ver mais”, mas as linhas passam a ser reaproveitadas por identificador do evento. Ao voltar para a aba depois de uma ação, a interface atualiza/reordena os registros existentes em vez de destruir e recriar cada widget. Os registros antigos, anteriores ao modelo de eventos, também recebem uma chave estável para a interface.
- **Filtros da aba Tarefas:** as contagens são atualizadas no texto dos botões existentes quando a versão instalada do CustomTkinter oferece essa estrutura, mantendo a seleção sem reconstruir os botões. Há uma alternativa de compatibilidade caso a implementação interna seja diferente.
- **Saldo e lista de Tarefas:** o recálculo do saldo foi mantido, sem alterar as regras de pontuação. A montagem inicial da lista de Tarefas não foi alterada, pois o tempo de cerca de 460 ms precisa ser medido no Windows antes de justificar a complexidade de renderização em lotes.
- **Validação:** testes automatizados e verificações de sintaxe executados; os testes que exigem uma janela gráfica precisam ser confirmados no Windows.

## PC 1.0.3 — código de pareamento e IP em destaque (Roboto Mono)

Na seção "Sincronização automática por Wi-Fi" (Configurações), o código de pareamento e o endereço do PC deixaram de ficar no meio de um parágrafo cinza e agora aparecem numa caixa própria: o rótulo pequeno em cima e o número grande embaixo, em negrito, na **Roboto Mono** (a versão de largura fixa da Roboto). Cada dígito ocupa a mesma largura, o que facilita ler e digitar códigos e endereços; o código aparece agrupado (`847 432`) e o IP com a porta. O restante do programa continua em Roboto.

- Foram acrescentados `fontes/RobotoMono-Regular.ttf`, `fontes/RobotoMono-Bold.ttf` (cerca de 175 KB no total) e a licença `fontes/OFL-RobotoMono.txt`. O `atualizacao.bat` já empacota a pasta `fontes` inteira, então nada muda na geração do .exe.
- Se a Roboto Mono não carregar, o programa usa uma fonte de largura fixa do sistema (Consolas no Windows) e registra o aviso no `log.txt`; nada quebra.
- Para conferir no seu PC, abra o `log.txt` e procure a linha que começa com `Roboto:`: devem constar 5 arquivos em `carregadas` (ou `fallback_windows`), `erros` vazio e `familia_mono` igual a `Roboto Mono`.
- `carregar_fontes()` agora pode ser chamada mais de uma vez sem duplicar as entradas do status.
- **Correção no atualizador (`atualizar.ps1`).** Ao atualizar, as subpastas `fontes` e `testes` não eram atualizadas de verdade: o PowerShell, ao copiar uma pasta para um destino que já existe, cria a pasta *dentro* dele (`fontes\fontes`) em vez de mesclar. Para as fontes antigas isso passava despercebido (os arquivos eram iguais), mas as fontes novas, como a Roboto Mono, não chegariam ao lugar certo e o `testes.bat` rodaria testes desatualizados. Agora as pastas são mescladas arquivo por arquivo, e o atualizador remove as pastas duplicadas `fontes\fontes` e `testes\testes` que atualizações antigas possam ter deixado. O `atualizacao.bat` também conserta essas pastas duplicadas antes de compilar: assim, a atualização da 1.0.2 para a 1.0.3, que ainda é feita pelo atualizador antigo, já gera o .exe com a Roboto Mono. Se mesmo assim o `log.txt` mostrar `familia_mono` diferente de `Roboto Mono`, rode o `atualizar.bat` mais uma vez (a segunda execução já usa o atualizador corrigido).
- Testes: 6 novos (88 no total), cobrindo os arquivos e licenças das fontes, o carregamento (inclusive a reserva quando a Roboto Mono falta) e a caixa na tela.

## PC 1.0.2 — Recompensas mais ágeis, log com rotação, atualizador que limpa e mais testes

**Recompensas.** A aba monta os cartões/linhas em lotes de tempo, e não mais tudo de uma vez: ao abrir, a primeira tela já aparece cheia e o resto completa logo em seguida, sem travar a janela. Com 30 recompensas (sem foto), o clique na aba passou a responder em ~250 ms (antes ~800 ms); o tempo para terminar de montar tudo é praticamente o mesmo (~1 s). Se algo mudar no meio da montagem, ela recomeça sem deixar sobras; mudar só o saldo continua atualizando as barras no lugar, sem recriar nada.

**Log com rotação.** O `log.txt` agora tem rotação: nunca passa de ~0,5 MB e guarda os dois anteriores como `log.txt.1` e `log.txt.2`.

**Versão em um só lugar.** O número da versão fica só em `versao.py` (`VERSAO_PC`). Um teste confere se o título e a seção mais recente deste LEIA-ME acompanham esse número, e o `atualizar.ps1` avisa quando o nome do ZIP não bate com a versão que o pacote traz por dentro.

**Atualizador (`atualizar.bat` / `atualizar.ps1`).**
- Cada pacote traz um `MANIFESTO.txt`: a lista dos arquivos do programa. O atualizador confere se o ZIP chegou completo (tudo o que o manifesto lista precisa estar lá) e, depois de copiar, **apaga os arquivos que a versão anterior listava e a nova não traz mais** (por exemplo, um módulo renomeado). Só é apagado o que está no manifesto da versão anterior: dados, imagens, logs, backups, `.venv-build` e `dist` nunca são tocados.
- A lista fixa de arquivos obrigatórios dentro do script deixou de existir; o manifesto a substitui (a conferência mínima por `main.py`, `app.py` e `atualizacao.bat` continua para pacotes sem manifesto).
- A primeira atualização a partir da 1.0.1 não remove nada, porque a 1.0.1 não tinha manifesto; a remoção funciona a partir da atualização seguinte.
- Para gerar o manifesto depois de mexer nos arquivos: `python gerar_manifesto.py`. Um teste falha se ele estiver desatualizado.

**Limpeza.** O painel das abas deixou de ser um `CTkTabview` com o seletor nativo escondido atrás da barra de navegação (um remendo): agora é um painel simples (`PainelAbas`), com a mesma aparência (conferida comparando capturas de tela, sem nenhum pixel diferente). `atualizar_tarefas()` deixou de aceitar um argumento que nunca era usado.

**Testes.** 42 novos (82 no total): regras de tarefas (sequência e bônus, tarefas por intervalo, tarefas com limite de vezes, impedimento de desfazer pontos já gastos), manutenção (versão, manifesto, log com rotação) e interface (painel de abas, Recompensas montadas em lotes). Rode com `testes.bat`.

## PC 1.0.1 — mais rápido ao marcar tarefas, ao abrir e ao sincronizar

**Histórico em arquivo próprio (mudança no formato de gravação do PC).**
- O histórico de eventos agora fica em `dados.eventos.jsonl` (uma linha por evento, só com acréscimos), ao lado do `dados.json`, que passa a guardar só o estado (tarefas, recompensas, configurações). Cada ação grava poucas linhas novas em vez de reescrever o histórico inteiro: salvar caiu de ~160 ms para ~10 ms num histórico de 3 anos (16 mil eventos).
- **Os dois arquivos precisam ficar juntos** (`dados.json` + `dados.eventos.jsonl`); faça backup dos dois. Se o arquivo de eventos sumir, o programa avisa e tenta recuperar o histórico de um backup completo.
- Na primeira abertura, o `dados.json` antigo (com os eventos dentro) é convertido automaticamente e uma cópia completa fica em `dados.antes-do-historico-separado.json`. **Versões anteriores do PC não leem o formato novo**; para voltar a uma versão antiga, restaure essa cópia.
- Uma queda de energia no meio da gravação não perde ações: os eventos são gravados antes do estado, e uma última linha cortada é descartada em silêncio ao abrir.
- Os pacotes trocados com o celular e o protocolo de sincronização não mudaram; o app Android atual continua compatível.

**Marcar tarefa.** A lista de tarefas não é mais apagada e recriada a cada clique: só a linha que mudou é refeita (as demais são reaproveitadas, na mesma ordem). Com 40 tarefas, marcar passou de ~0,85 s para ~0,15 s nas medições. Se uma marcação for recusada, a caixa volta ao estado real.

**Abertura.** Só a aba que aparece é montada; as outras são montadas na primeira vez em que são abertas (a primeira abertura de Configurações ou Recompensas leva um instante a mais). Com "iniciar com o Windows" e a bandeja ligada (`--minimizado`), a janela nem é montada até você abri-la pela bandeja, e o celular continua sincronizando normalmente. Se a bandeja não subir, a janela é mostrada em vez de o programa ficar invisível.

**Sincronização Wi-Fi.**
- A captura dos dados na thread da tela deixou de copiar todo o histórico (120 ms → 4 ms), e a mesclagem ficou ~3,5x mais rápida (318 ms → 88 ms), pois os eventos, que nunca são alterados, deixaram de ser copiados um a um.
- O servidor aceita e responde com gzip quando o cliente avisa (`Content-Encoding` / `Accept-Encoding`): a resposta de ~3 MB cai para ~130 KB. O app Android atual ainda não pede gzip, então para ele a resposta continua sem compactar; o ganho de rede só vale quando o app do celular passar a pedir. O limite de tamanho vale também depois de descompactar.
- Envio só dos eventos novos (em vez de todo o histórico) **não** foi feito: exige mudança nos dois lados e o gzip já resolve a maior parte do tráfego.

**Testes.** 30 testes novos (40 no total): eventos separados (conversão, linha cortada, arquivo sumido, recuperação), sincronização (servidor real com gzip, limites e token) e um teste de fumaça da interface que abre a janela com dados temporários e sem rede (`LISTA_TAREFAS_SEM_REDE=1`; pula sozinho se não houver tela). Também foi corrigido um vazamento entre testes no `test_imagens_diferidas`. Rode com `testes.bat`.

## PC 0.9.9 — barra de navegação entre os painéis
- A barra de Tarefas, Recompensas, Estatísticas, Histórico e Configurações agora é um seletor independente, posicionado no fundo da janela entre o cabeçalho e o painel de conteúdo. O seletor sobreposto dentro do painel foi ocultado.
- A seleção continua ligada às abas nativas, preservando a ordem configurada, a visibilidade das abas e o carregamento sob demanda.
- Mantidos o botão `-1` com fundo e os indicadores coloridos de dificuldade; a alteração da fonte Roboto segue em pausa.

## PC 0.9.8 — tentativa anterior de espaçamento
- Ajuste de margem do painel de conteúdo; não separava de fato a navegação do painel e foi substituído pela barra externa na versão 0.9.9.

## PC 0.9.7 — ajustes de interface
- Botão `-1` agora tem fundo próprio e estado de hover, combinando visualmente com o botão `+1`.
- Os arquivos da fonte Roboto estão incluídos no pacote, sem exigência de instalação manual no Windows. A alteração da família visual da fonte permanece em avaliação.
- Na aba Tarefas, a dificuldade é indicada por um círculo colorido: verde (fácil), amarelo (médio) e vermelho (difícil). O texto da dificuldade foi removido da linha da tarefa.

## PC 0.9.5

- Aba Tarefas: os filtros Em aberto, Concluídas e Futuras exibem contagens dinâmicas entre parênteses.
- Os filtros Recorrentes, Semanais e Outras também exibem quantidades, recalculadas conforme o estado selecionado e as alterações nas tarefas.
- Alteração restrita à aba Tarefas; as demais abas e as regras de negócio permanecem inalteradas.

## PC 0.9.4

- Aba Tarefas reorganizada com filtros de estado (Em aberto, Concluídas e Futuras) e categoria (Recorrentes, Semanais e Outras), mantendo as demais abas inalteradas.

## PC 0.9.3

- Corrigida a fila de carregamento gradual das imagens das recompensas: a fila agora é normalizada para `deque` antes de usar `popleft()`.
- Tarefas: ao marcar, desfazer ou registrar uma tarefa, redesenha apenas a coluna afetada; os indicadores globais continuam sendo recalculados.
- Histórico e recompensas: resultados são armazenados em cache por revisão dos dados, evitando ordenar e analisar repetidamente sem mudanças.
- Recompensas com imagens: fotos são carregadas em pequenos lotes depois da montagem dos cartões/lista, reduzindo o pico de trabalho ao abrir a aba. O cache remove entradas de imagens que já não são usadas.
- Sincronização Wi-Fi: a mesclagem e reconstrução dos dados passam a ocorrer na thread da requisição HTTP, com captura/aplicação na thread da interface. Uma revisão evita sobrescrever ações feitas durante a mesclagem; em caso de concorrência a operação tenta novamente.
- Medição de desempenho: operações demoradas de carregamento, gravação, renderização e histórico passam a gerar medições em `log.txt` quando excedem 150 ms.
- Camada de dados modularizada em persistência, núcleo, imagens, tarefas, recompensas, configurações e estatísticas, preservando a API `Dados` usada pela interface e sincronização.
- Criados testes automatizados para operações de tarefas/recompensas, cache, persistência e mesclagem entre aparelhos. Use `testes.bat` depois de preparar o ambiente com `testar.bat`.

## PC 0.9.1
- Corrigido o caminho passado de `atualizar.bat` para PowerShell: o diretório agora é passado com `\.` ao final para evitar que a barra invertida escape a aspa de fechamento no Windows.
- O script PowerShell também remove aspas literais externas por segurança antes de validar o caminho.
- Novo fluxo de atualização em um clique: `atualizar.bat` busca em Downloads o ZIP de PC mais recente (`lista-de-tarefas-v*-pc.zip`), aplica os arquivos por cima do projeto, gera o executável e o abre.
- A atualização preserva explicitamente `dados.json`, backups de dados, a pasta `imagens`, `log.txt`, o ambiente `.venv-build` e a pasta `dist`. O pacote Android não é selecionado pelo atualizador.
- `atualizacao.bat` também abre o executável automaticamente depois que a compilação termina com sucesso.
- Novo `testar.bat`: executa `python main.py` sem precisar compilar o `.exe`, reaproveitando o ambiente `.venv-build`.
- O teste via Python usa `dist\dados.json` e `dist\imagens`, os mesmos dados do executável gerado. Assim não cria um segundo conjunto de dados ao lado do código-fonte.
- A pasta de dados definida pelo teste é ativada apenas no processo iniciado pelo `testar.bat`; o funcionamento normal do `.exe` continua usando a própria pasta (dist).
- Dependências continuam fixadas em `requirements.txt` e só são instaladas/atualizadas quando o arquivo muda.
- Mantidas as melhorias anteriores de desempenho, gravação segura, recuperação de dados, sincronização e modularização da interface.
