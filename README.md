# PC Control LAN

**Versão no código: 1.1.0-rc1** (candidata à v1.1; validar no ECHO antes da versão estável).

Painel web local para controlar um desktop **Windows 10/11** pelo iPhone (Safari), no mesmo Wi-Fi/rede doméstica.

## Funcionalidades atuais

- Autenticação com senha local forte e sessão em cookie HttpOnly.
- Status de CPU, RAM, disco e tempo ligado, atualizados a cada 5 segundos.
- Bloqueio de tela, suspensão, reinício e desligamento (com confirmação).
- Volume do Windows: aumentar/diminuir 5% e silenciar/reativar áudio (biblioteca opcional pycaw).
- Abrir e solicitar fechamento normal de aplicativos aprovados do Windows diretamente pelo iPhone (com confirmação e limite de repetição).
- Interface responsiva para celular.
- Interface clara/escura com preferência salva.
- HTTPS local opcional via mkcert, com sessão confiável por 30 dias e revogação dos acessos salvos.
- Inicialização automática após login no Windows (script de instalação incluído).
- PWA para iPhone com icone proprio, modo standalone e tela offline segura.
- Navegação em duas abas: **Painel** para controles e desempenho; **Aplicativos** para o catálogo pesquisável.
- Até seis aplicativos favoritos por iPhone, com acesso rápido no Painel.
- Controle multimídia com teclas Windows de play/pause, anterior e próxima.
- Duas rotinas editáveis (Modo estudo e Modo lazer), com até quatro programas permitidos cada.
- Monitoramento avançado recolhível: GPU NVIDIA (se detectada), rede, temperaturas disponíveis e processos por CPU/RAM.
- Cabeçalhos de segurança, CSP sem script inline, auditoria local rotativa e testes automatizados em Windows.

**Ainda não incluído:** autenticação Face ID por passkeys, ligar o PC desligado diretamente pela PWA (Wake-on-LAN usa app próprio no iPhone), controle da tela e acesso fora da LAN.

## Novidades da candidata à v1.1: Ferramentas e Gaming

A navegação tem agora **Painel**, **Aplicativos**, **Ferramentas** e **Gaming**.
As oito funções a seguir foram projetadas para preservar a arquitetura LAN-only
e não introduzir shell, terminal remoto nem ações arbitrárias.

### 1. Apagar o monitor

Em **Ferramentas > Monitor do ECHO**, o botão envia um comando Win32
`WM_SYSCOMMAND / SC_MONITORPOWER` para desligar a tela. Não desliga o PC,
não suspende e não encerra programas. Um movimento de mouse/teclado pode
reacender o monitor. Exige sessão autenticada e HTTPS.

### 2. Enviar textos e links ao Windows

Em **Ferramentas > Enviar texto e links**, envie até 4.000 caracteres para
a área de transferência do usuário Windows. **Substitui o conteúdo existente**,
mas não cola automaticamente em nenhum programa, não abre URL, não usa shell
nem executa scripts. O texto não é salvo no servidor nem registrado no log;
somente o número de caracteres é auditado. Exige confirmação, HTTPS e sessão.

### 3. Captura de tela sob demanda — DESATIVADA por padrão

Para evitar exposição involuntária de documentos, mensagens e senhas,
**a função nasce desabilitada**. Para habilitar conscientemente no ECHO:

```powershell
cd D:\pc-control-lan
.\.venv\Scripts\python.exe -m pip install -r requirements-screenshot.txt
notepad .env
```

Acrescente **uma linha** ao `.env` (não duplique variáveis existentes):

```env
PC_CONTROL_SCREENSHOT_ENABLED=1
```

Reinicie o servidor. Em **Ferramentas > Captura da tela**, confirme cada
captura. O backend captura **apenas sob demanda**, limita a imagem JPEG a
1.280 × 900 e 2 MiB, com intervalo mínimo de 15 s; não grava a imagem no
servidor nem faz streaming. A imagem aparece temporariamente no iPhone e é
descartada ao trocar de aba, sair da sessão ou tocar **Limpar imagem**.
O endpoint é POST com proteção CSRF, autenticação, HTTPS e `no-store`.
Funciona somente com sessão Windows interativa desbloqueada e captura
disponível no sistema. Para desligar novamente, remova a variável ou use
`PC_CONTROL_SCREENSHOT_ENABLED=0` e reinicie o servidor.

### 4. Histórico de desempenho, até 24 horas

O servidor registra uma amostra por minuto de **CPU, RAM, GPU (se houver) e
temperatura da CPU** em SQLite privado:
`%LOCALAPPDATA%\PCControlLAN\telemetry.sqlite3`. Retém no máximo 24 h,
sobrevive à reinicialização do servidor e envia até 300 amostras por
consulta autenticada. O gráfico é desenhado localmente com Canvas,
**sem CDN**, na aba Ferramentas. A coleta acontece enquanto o **servidor**
está rodando; se o computador estiver desligado, não existem amostras desse
intervalo. Não registra lista de processos, nomes de arquivos ou atividade
do usuário.

### 5. Agendar ações com cancelamento

Na aba Ferramentas, programe **suspender**, **desligar** ou **abrir até quatro
apps de Modo estudo/lazer** em um horário futuro entre 1 minuto e 12 horas
(**horário local do ECHO**). Apenas **um agendamento por vez**, com confirmação
antes de criar e opção **Cancelar**. As rotinas usam somente IDs de aplicativos
já aprovados pelo servidor. A programação fica **somente na memória**;
reiniciar/parar o servidor a cancela. Após iniciada a execução, não é garantido
que o cancelamento possa impedir a ação; mantenha arquivos salvos antes de
agendar desligamento.

### 6. Modo Gaming

A aba Gaming reúne CPU, RAM, GPU e temperaturas disponíveis, atalhos para
jogos/launchers aprovados que o ECHO realmente encontra e botão
**Executar Modo lazer**. Não controla jogos fora da lista permitida e não
interage diretamente com anti-cheat, arquivos do jogo ou processos protegidos.

### 7. Armazenamento por unidade

Em Ferramentas, são mostradas as unidades montadas (como `C:` e `D:`),
capacidade total e espaço livre. A consulta é de **metadados apenas**:
não percorre diretórios e não permite excluir arquivos. O servidor marca
a unidade quando está com 90%+ de uso, ou 80%+ e menos de 10 GiB livres.

### 8. Alertas visuais configuráveis

Os limites são salvos **no iPhone**: temperatura da CPU (padrão 85 °C),
temperatura da GPU (85 °C) e uso de disco (90%). Em Ferramentas o painel
mostra alertas quando dados recentes ultrapassam os limites. **Não há
notificações push** ou monitoramento ativo no iPhone com a PWA fechada;
a verificação ocorre ao abrir Ferramentas, a cada 30 segundos enquanto a aba estiver visível, ou ao tocar **Verificar agora**.
São avisos informativos e não substituem software de proteção térmica do PC.

### Instalar e validar

```powershell
cd D:\pc-control-lan
git pull origin main
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Reinicie o processo antigo do PC Control LAN e execute
` .\.venv\Scripts\python.exe main.py ` (sem espaços extras no terminal).
Feche e reabra a PWA para atualizar os arquivos do cache.
Os controles novos exigem **HTTPS local** e a mesma autenticação existente.

**Limites que permanecem:** acordar um PC totalmente desligado diretamente
pela PWA exige um dispositivo sempre ligado na LAN para transmitir Wake-on-LAN;
o app Simple Wake On Lan do iPhone continua sendo a alternativa atual.
A versão ainda é uma **release candidate** até confirmar os testes no ECHO.

## Novidades da candidata à v1.0

### Favoritos

Na aba **Aplicativos**, toque na estrela de um programa disponível para adicioná-lo aos favoritos. O Painel exibe até **seis atalhos**; cada abertura continua exigindo confirmação. As preferências são armazenadas apenas no `localStorage` do navegador/PWA do iPhone, não na API nem no banco de sessões. Safari e PWA instalada podem usar armazenamentos separados.

### Controle multimídia

Na aba **Painel**, use **Anterior**, **Play/Pause** e **Próxima**. O servidor só aceita essas três teclas multimídia predefinidas e exige HTTPS, sessão e cabeçalho de proteção. A resposta confirma o envio da tecla, **não** confirma o estado real da reprodução; Spotify, navegador ou player podem ignorar teclas globais dependendo da sessão e da configuração.

### Rotinas personalizáveis

**Modo estudo** inicia por padrão VS Code, DBeaver e Brave; **Modo lazer** inicia Steam e Spotify. Use **Personalizar os modos** para escolher até **quatro aplicativos** por modo e salvar a preferência neste iPhone. Uma confirmação antecede cada rotina; a PWA faz requisições de abertura **sequenciais** aos endpoints de aplicativos já autorizados, sem executar scripts ou comandos de texto. Programas não disponíveis não são abertos, e erros individuais são mostrados em vez de interromper a segurança do catálogo. Não é um agendador autônomo: a rotina só ocorre após o toque do usuário.

### Monitoramento avançado

Expanda **Monitoramento avançado** no Painel para consultar:

- Rede: download e upload estimados em KB/s desde a última coleta (primeira amostra apenas estabelece referência). Os contadores são de todas as interfaces da máquina, inclusive virtuais.
- Processos: cinco maiores consumidores de CPU e de RAM por nome e uso, sem PID, caminhos, usuário ou argumentos. CPU por processo pode iniciar em 0% até a segunda amostra.
- GPU: uso, memória e temperatura da primeira GPU reportada pelo `nvidia-smi`, quando o utilitário da NVIDIA estiver disponível.
- Temperatura da CPU: prefere o sensor real do **Libre Hardware Monitor** (via HTTP local `127.0.0.1:8085/data.json`), identificando o processador por `SensorId`/`HardwareId` e priorizando **CPU Package** ou **Tctl/Tdie**. Sem essa leitura, usa `psutil` como alternativa e mostra **Indisponível** caso não haja sensor. Não inventamos temperaturas.

A consulta só ocorre com a seção aberta, com atualização espaçada para poupar recursos.

### Configurar a temperatura real da CPU no ECHO (Libre Hardware Monitor)

1. Baixe uma versão atual pelo repositório oficial: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases. Extraia o ZIP em uma pasta local do ECHO. Não baixe binários de sites de terceiros.
2. Abra `LibreHardwareMonitor.exe` (pode ser necessário executar como administrador para ter acesso aos sensores do processador). Confira na interface do programa se o sensor **CPU Package**, **Core (Tctl/Tdie)** ou outro sensor de temperatura da CPU exibe um valor real.
3. No programa, ative **Options > Remote Web Server > Run**. Use a porta **8085**; se houver a opção de interface/IP, selecione **127.0.0.1 / loopback**. O endereço deve ser usado somente no ECHO, nunca no iPhone.
4. Teste no navegador **do próprio ECHO** o endereço `http://127.0.0.1:8085/data.json`: deve aparecer um objeto JSON com `Children`, `SensorId` e valores de temperatura. Se a página não abrir, confira se o servidor HTTP do LHM está ligado e a porta correta.

**Segurança importante:** algumas versões do LHM não permitem selecionar 127.0.0.1 na interface e podem escutar em todas as placas de rede (`0.0.0.0` ou `+`). **Não permita entrada da porta 8085 no Windows Firewall nem redirecione essa porta no roteador.** Verifique o endereço usado pelo servidor no PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8085 -State Listen |
  Select-Object LocalAddress, LocalPort, State
```

Se aparecer `0.0.0.0`, `::` ou o IP LAN, o servidor também poderá aceitar conexões externas. Para bloquear o acesso remoto à porta 8085, execute esta regra **no PowerShell como administrador** (uma vez):

```powershell
New-NetFirewallRule -DisplayName "PC Control - bloquear LHM na rede" -Direction Inbound -Action Block -Protocol TCP -LocalPort 8085 -Profile Any
```

A regra bloqueia entradas externas e não muda o código do PC Control LAN. Se você alterar a porta do Libre Hardware Monitor, atualize também essa regra.

5. Atualize o PC Control LAN e teste a leitura diretamente pelo Python:

```powershell
cd D:\pc-control-lan
git pull origin main
.\.venv\Scripts\python.exe lhm_sensors.py
```

Deve aparecer o nome do sensor e uma temperatura em graus Celsius, por exemplo `CPU Package: 51.2 °C (Libre Hardware Monitor)`. Valores de exemplo não representam a temperatura real do ECHO.

6. Reinicie o servidor do PC Control LAN e reabra a PWA. Em **Painel > Monitoramento avançado**, a temperatura exibirá também a origem e o sensor detectado.

**Funcionamento:** a API do PC Control LAN faz exclusivamente um `GET /data.json` para `127.0.0.1`, com tempo limite de 1,8 s e limite de 1 MiB na resposta. Ela não aceita URLs, IPs ou identificadores livres fornecidos pelo iPhone, não acessa dispositivos da rede e não repassa o inventário completo de sensores ao celular. O LHM **precisa permanecer executando** na sessão do Windows para que a temperatura seja atualizada. Caso a porta local do LHM seja diferente de 8085, defina `PC_CONTROL_LHM_PORT=PORTA` no `.env` local e reinicie o servidor.

**Compatibilidade:** a interface WMI do LHM foi descontinuada na série 0.9.5; por isso esta integração usa a API HTTP do LHM. Se o aplicativo não reconhecer os sensores da sua CPU, a PWA indicará **Indisponível**, sem alterar as funcionalidades existentes. Não recomendamos usar o servidor web do LHM diretamente a partir do iPhone.

### Revisão de segurança e testes

- Continuam obrigatórios login e cabeçalho de painel em comandos, com HTTPS adicional para abertura de programas e multimídia.
- A política CSP permite scripts apenas da própria origem. O script de inicialização do tema foi movido para `frontend/theme-init.js`, evitando `unsafe-inline`.
- A tela offline usa `offline.css` e `offline.js` externos, armazenados pelo service worker, para manter o botão de recarregar funcionando sob essa mesma política CSP.
- Acrescentados `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` e `Permissions-Policy`.
- Auditoria rotativa em `%LOCALAPPDATA%\PCControlLAN\audit.log` (nomes das ações, sem senhas, tokens ou conteúdo de arquivos).
- Testes unitários para mídia, telemetria e regressões de API. A automação GitHub Actions usa um runner Windows com Python 3.12 e verifica também a sintaxe JavaScript.

**Instalação das ferramentas de teste** (não são exigidas para usar a PWA):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Como esta versão altera módulos do servidor, reinicie `main.py` após `git pull origin main`. Abra novamente a PWA no iPhone para carregar os arquivos versionados. **A v1.0 estável só deve ser marcada depois de testes reais no ECHO**, sobretudo para confirmar os teclas multimídia e a GPU.

## Navegação em abas

Na tela inicial da PWA, o menu de duas abas permite alternar entre **Painel** (status do ECHO, bloqueio/suspensão/energia, áudio e desempenho) e **Aplicativos** (busca, filtro, abertura e fechamento dos programas autorizados). A lista de apps não ocupa mais espaço na tela principal: é obtida ao abrir a aba **Aplicativos**, sem navegar para uma página externa ou perder a sessão.

Os botões de aba são acessíveis pelo toque e pelo teclado (setas esquerda/direita, Home e End). Não é necessário instalar novamente a PWA após atualizar os arquivos e reiniciar o servidor; abra-a novamente e, se necessário, encerre e reabra para atualizar o cache.

## Abrir aplicativos pelo iPhone

A seção **Aplicativos** mantém uma lista estrita de **48 opções aprovadas**, elaborada a partir do inventário local do ECHO (300 registros de atalhos, Menu Iniciar e programas instalados). Entre elas estão:

- **Desenvolvimento:** VS Code, DBeaver, Positron, Docker Desktop, Git GUI e MATLAB R2026b.
- **Navegadores e comunicação:** Brave, Chrome, Edge, Firefox, Discord, Fluxer e WhatsApp.
- **Criação e escritório:** Krita, LibreOffice (Writer, Calc, Impress, Base, Draw, Math), ChatGPT, OneDrive, Paint e Clipchamp.
- **Utilitários e mídia:** Bloco de Notas, qBittorrent, NVIDIA App, VLC, Media Player, Calculadora, Relógio, Ferramenta de Captura, Fotos e Speedtest.
- **Jogos:** Steam, Hydra, Riot Client, Rockstar Games Launcher, Xbox, Xbox Game Bar e seis jogos que o inventário associa ao Steam: Castlevania Anniversary Collection, METAL GEAR RISING, Red Dead Redemption 2, Risk of Rain 2, Skyrim Special Edition e The Witcher 3.

O painel mostra apenas os **aplicativos realmente detectados**, com busca por nome/categoria e opção **Mostrar não detectados**. Uma confirmação é exigida antes de enviar cada comando. Nem todos os 48 estarão disponíveis ao mesmo tempo, e uma entrada de jogo via Steam pode solicitar instalação ou atualização antes de abrir.

**Dois tipos de abertura:** aplicativos Win32 podem usar executáveis em caminhos predefinidos ou registrados no Windows; aplicativos da Microsoft Store usam apenas o AppUserModelID (AUMID) **pré-aprovado** no código. Os IDs da Store são consultados localmente via `Get-StartApps`, com cache breve. Jogos cadastrados via Steam usam somente o AppID fixo correspondente e a opção `-applaunch`; nenhum ID, URL ou caminho pode ser fornecido livremente pelo celular.

O catálogo **não inclui** PowerShell, Prompt, Terminal, Regedit, serviços, scripts, instaladores/desinstaladores, ferramentas de configuração de VPN ou o próprio PC Control LAN. Alguns jogos aparecem no inventário apenas com um launcher compartilhado (por exemplo, via Hydra), portanto o painel abre o launcher, não uma suposta execução direta impossível de validar pelo registro. A lista continua fixa em `app_launcher.py` e só deve crescer após revisão.

O botão **Fechar** só é exibido para aplicativos Win32 cujo executável foi localizado e só fica ativo quando há uma janela principal visível. Para Microsoft Store, Steam games e aplicativos com múltiplos processos/instâncias não atribuíveis de forma segura, aparece **Apenas abrir**. Ao utilizá-lo, o servidor identifica o processo pelo **caminho exato do executável aprovado** e solicita o fechamento normal por **WM_CLOSE** (API Win32), sem usar `taskkill /F`, `kill()` ou `terminate()`. O Windows pode exibir uma confirmação para salvar arquivos ou o programa pode permanecer em segundo plano; a API retorna que *solicitou* o fechamento, e não que o processo necessariamente terminou. **Salve seu trabalho antes de fechar pelo iPhone**.

O painel **não executa comandos arbitrários, scripts ou caminhos informados pelo celular**: a API recebe apenas um ID da lista fixa em `app_launcher.py`. O processo é iniciado sem shell e sem argumentos. A abertura e o fechamento do mesmo app são limitados a uma solicitação de cada tipo a cada quatro segundos, evitando ações repetidas por múltiplos toques. A API exige **HTTPS local**, sessão autenticada e cabeçalho `X-PC-Panel: 1` nos POSTs, como nas demais funções.

A detecção combina caminhos de instalação comuns e o registro `App Paths` do Windows. Caso uma instalação não seja encontrada — especialmente apps instalados pela Microsoft Store — você pode configurar o caminho **localmente** no `.env`, por exemplo:

```dotenv
PC_CONTROL_APP_VSCODE=C:\Users\SeuUsuario\AppData\Local\Programs\Microsoft VS Code\Code.exe
```

O caminho deve ser absoluto e apontar para um arquivo `.exe` existente. Para aplicativos Win32, a variável opcional segue o padrão `PC_CONTROL_APP_<ID_EM_MAIÚSCULAS>` (por exemplo, `PC_CONTROL_APP_DBEAVER` ou `PC_CONTROL_APP_POSITRON`), apontando para o executável de nome aprovado. Aplicativos da Store e jogos Steam são identificados por AUMID/AppID fixo, sem overrides de caminho. Apenas o usuário do PC pode alterar o `.env`, que nunca deve ser compartilhado ou enviado ao GitHub. Após editar o `.env`, reinicie o servidor e pressione **Atualizar** na seção Aplicativos.

**Importante:** o servidor inicia os programas na sessão do Windows em que ele está rodando. O PC precisa estar ligado e o usuário do Windows deve ter feito login. Abrir um programa não equivale a desbloquear uma sessão bloqueada: o aplicativo pode ser iniciado, mas a tela continuará bloqueada.

Para testar após o `git pull origin main` e reiniciar o servidor, comece pelo **Bloco de Notas**, se aparecer disponível. Abra-o pelo iPhone, deixe o arquivo vazio e depois toque em **Fechar**; evite testar com documentos não salvos. O estado **Janela aberta** é uma verificação instantânea: depois do pedido de fechamento, toque em **Atualizar** para conferir o resultado. Os controles existentes de energia, volume, login e HTTPS permanecem separados.

### Testes do lançador

```powershell
.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v
```

Os testes usam simulações de processos e mensagens `WM_CLOSE`: não abrem ou fecham aplicativos de verdade e não executam comandos de suspensão/desligamento.

### Descobrir aplicativos adicionais instalados no ECHO

O GitHub não possui acesso à lista de programas instalados no PC. Para ampliar a lista de aplicativos aprovados com segurança, existe um inventário local e somente leitura:

```powershell
cd D:\pc-control-lan
git pull origin main
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\inventory-apps.ps1
```

O script combina nomes do **Menu Iniciar**, atalhos e lista de programas do Windows. Ele **não abre programas, não executa alterações e não envia informações pela rede**. O relatório `app-inventory.json` é salvo apenas na pasta do projeto e ignorado pelo Git. **Revise-o antes de enviar**. O relatório contém nomes de aplicativos, nomes de executáveis e identificadores do Menu Iniciar, mas não caminhos completos de instalação nem credenciais.

Compartilhe `app-inventory.json` na conversa para avaliarmos quais programas são apropriados para abrir/fechar pelo painel. Utilitários administrativos, desinstaladores, comandos de sistema e outros componentes sensíveis não devem ser aprovados automaticamente. A inclusão exige adicionar explicitamente cada aplicativo seguro à lista controlada em `app_launcher.py`, com testes e confirmação na interface.

### Limitações da versão com inventário

A relação de 300 registros foi usada **somente para seleção e revisão**, e o relatório privado `app-inventory.json` continua ignorado pelo Git. Alguns apps da Store podem não aparecer se o Windows não os registrar no `Get-StartApps`; programas Win32 instalados em pastas personalizadas podem exigir configurar o executável no `.env`. A abertura de programas da Store e de jogos deve ser validada diretamente no ECHO; o código e seus testes automatizados não substituem um teste real no Windows.

## Controles de áudio e suspensão

A partir da versão com controles de áudio, o painel oferece **Diminuir 5%**, **Silenciar / Ativar som** e **Aumentar 5%** para a saída de áudio padrão do Windows. As alterações afetam o volume geral do sistema, não apenas uma aplicação.

A dependência de áudio é **opcional**: o restante do PC Control LAN continua funcionando caso ela não esteja instalada. Para ativar os controles no Windows, execute na raiz do projeto:

```powershell
git pull origin main
.\.venv\Scripts\python.exe -m pip install -r requirements-audio.txt
```

Depois reinicie o servidor `main.py`, usando o mesmo processo de antes. O backend devolve uma mensagem de indisponibilidade se o driver de áudio não estiver acessível ou a biblioteca estiver ausente.

**Compatibilidade:** a biblioteca pycaw documenta suporte a Python 3.10–3.14 no Windows. Se seu `.venv` usar Python 3.15 e o comando falhar, não altere o ambiente nem apague o `.venv` sem antes investigar; podemos escolher uma versão de Python suportada para esta dependência.

O botão **Suspender** exige confirmação e solicita o estado de suspensão ao Windows, com eventos de despertar habilitados para manter Wake-on-LAN quando o hardware permitir. A suspensão pode ser impedida por políticas de energia, permissões ou drivers. Salve seu trabalho antes de testar; o FastAPI ficará inacessível durante a suspensão e voltará a responder quando o ECHO acordar.

Para executar testes de lógica sem alterar o áudio real ou suspender o PC:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Todas as rotas novas `/api/volume`, `/api/volume/{action}` e `/api/actions/suspend` exigem uma sessão autenticada; comandos POST preservam o cabeçalho de segurança `X-PC-Panel: 1`. A PWA não armazena respostas de API no cache.

## Instalação no Windows

Abra o repositório clonado no VS Code e execute no PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Na primeira execução será criado o arquivo `.env` com a variável `PC_CONTROL_PASSWORD` (senha aleatória). Veja sua senha com `notepad .env`. **Nunca publique esse arquivo.**

Teste primeiro no próprio desktop: http://127.0.0.1:8765

Para acessar pelo iPhone, execute `ipconfig`, encontre o IPv4 da interface de rede ativa e abra no Safari `http://IP-DO-PC:8765` (exemplo: `http://192.168.1.50:8765`). O celular deve estar na mesma rede do PC. Se o Windows Firewall solicitar acesso, permita **somente em redes privadas**. O desktop pode estar conectado por cabo, desde que faça parte da mesma LAN.

Para criar um atalho no iPhone: Safari → Compartilhar → Adicionar à Tela de Início.

## Instalar como aplicativo no iPhone (PWA)

A interface pode ser instalada na Tela de Inicio do iPhone sem App Store, com um icone **pc.** proprio e abertura independente do Safari. O modo app usa o mesmo HTTPS local e continua acessivel **somente na rede domestica**. Nao funciona como controle remoto quando o ECHO esta desligado ou o celular esta fora da rede.

**Pre-requisito:** ter concluido a configuracao de HTTPS com certificado confiavel no iPhone, como descrito abaixo. A instalacao da PWA nao substitui autenticação nem HTTPS.

1. No ECHO, na pasta do projeto, execute `git pull origin main`.
2. **Reinicie o servidor Python** para carregar `/manifest.webmanifest` e `/sw.js` (se roda manualmente: `Ctrl+C` e `python main.py`; se usa inicio automatico: saia da sessao do Windows e entre novamente).
3. No Safari do iPhone, conectado ao Wi-Fi local, acesse `https://IPV4-DO-PC:8765`. Confirme que nao aparece aviso de certificado.
4. Toque em **Compartilhar > Adicionar a Tela de Inicio** e, se aparecer, deixe **Abrir como App** ativado. Confirme **Adicionar**.
5. Abra o novo icone **PC Control** na Tela de Inicio. Se pedir a senha pela primeira vez, entre e selecione **Confiar neste iPhone por 30 dias**. Dependendo do iOS, o app instalado pode ter armazenamento de cookies separado do Safari.

**O que acontece sem conexao:** uma tela neutra informa que o ECHO esta indisponivel e oferece **Tentar novamente**, sem mostrar controles funcionais nem dados antigos. O service worker armazena somente arquivos publicos da interface (CSS, JS, icones e tela offline). **Nunca armazena** respostas de `/api/*`, senha, cookies ou status do computador. Toda navegacao normal e recebida diretamente do servidor.

**Atualizacoes:** apos um novo `git pull` e reinicio do servidor, abra novamente o app. Os assets estaticos possuem versao para evitar cache antigo. Se o iPhone ainda mostrar uma versao anterior, encerre e reabra o app.

## Inicialização automática no Windows

O PC Control LAN pode iniciar em segundo plano **depois que você entra na sua conta do Windows**. Não é um serviço de sistema: quando o computador estiver desligado, ele não pode receber comandos da API. Wake-on-LAN será uma etapa separada.

Execute **uma vez** no PowerShell, na raiz do projeto:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install-autostart.ps1
```

Isso cria um atalho **PC Control LAN** somente na pasta Inicializar do usuário. Ele aponta para os arquivos do projeto e inicia o servidor com a janela oculta. Não solicita administrador, não abre portas no roteador e não altera regras do firewall.

**Requisitos:** projeto com dependências instaladas em `.venv` e senha já gerada no arquivo `.env`. Se mudar a pasta do projeto, execute o instalador novamente para atualizar o caminho.

**Como testar:** salve seu trabalho, termine o servidor manual com `Ctrl+C`, saia da sua conta do Windows e entre novamente. Depois abra `http://127.0.0.1:8765` no desktop ou o endereço IPv4 local no iPhone. Não é necessário reiniciar o computador para testar.

**Logs do início automático:**

```powershell
explorer "$env:LOCALAPPDATA\PCControlLAN\logs"
```

Arquivos: `launcher.log` (tentativa de início), `server-error.log` (logs do Python/Uvicorn) e `server-out.log` (saída padrão). Eles ficam fora do Git. Se a porta 8765 já estiver ocupada, o iniciador não tentará abrir outro servidor.

**Para desativar a inicialização automática:**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\uninstall-autostart.ps1
```

Isso remove apenas o atalho da pasta Inicializar. Não interrompe uma instância já em execução.

## HTTPS local e login rapido no iPhone

**Objetivo:** proteger a senha e permitir a opcao **Confiar neste iPhone por 30 dias**. O login de 30 dias so e oferecido em HTTPS; em HTTP, permanece a sessao atual de 8 horas. A sessao longa e armazenada por token aleatorio, com hash SHA-256 em SQLite em `%LOCALAPPDATA%\PCControlLAN`, fora do repositorio. Cookies `HttpOnly`, `SameSite=Strict` e `Secure` em HTTPS.

### 1. Instalar o mkcert (uma vez no Windows)

```powershell
winget install -e --id FiloSottile.mkcert
```

Reabra o PowerShell depois da instalacao. O mkcert instala uma autoridade certificadora local no Windows e cria um certificado para o IP privado do seu PC. A ferramenta NAO configura servicos nem portas por conta propria.

### 2. Gerar e ativar o certificado do PC

Com o projeto atualizado via `git pull origin main`, execute no PowerShell, na pasta do projeto:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-https.ps1
```

O script pergunta qual IPv4 privado voce usa para acessar o PC pelo iPhone, gera `certs/server.pem` e `certs/server-key.pem` e configura os caminhos no `.env`. Esses arquivos sao ignorados pelo Git. Se o IP do PC mudar, execute o script de novo com o novo IPv4 para emitir novo certificado.

### 3. Confiar no certificado no iPhone

1. No Windows, execute `mkcert -CAROOT` para localizar o certificado publico `rootCA.pem`.
2. Transfira **somente o `rootCA.pem`**, e NUNCA o arquivo `rootCA-key.pem`, para o seu iPhone por um canal privado. Algumas versoes do iOS podem exigir que a copia publica use extensao `.cer` para ser reconhecida como perfil de certificado.
3. No iPhone, abra o certificado transferido e instale o perfil em **Ajustes > Geral > VPN e Gerenciamento de Dispositivo** (ou a area **Perfil Baixado** que o sistema indicar).
4. Habilite a confianca TLS em **Ajustes > Geral > Sobre > Ajustes de Confianca dos Certificados**.

**Importante:** confiar nessa autoridade no iPhone permite confiar em certificados que ela emitir. Proteja a chave privada da autoridade no Windows (`rootCA-key.pem`); nao a copie para o celular nem para o GitHub. Se voce nao confiar nessa configuracao, use apenas a sessao curta e nao ative a permanencia de 30 dias. Documentacao oficial: https://support.apple.com/102390

### 4. Reiniciar o servidor e usar a conexao segura

Como a porta 8765 passa a usar HTTPS, encerre o processo Python anterior. Se o PC Control estiver iniciando automaticamente, saia da sessao do Windows e entre novamente; isso reiniciara o processo em segundo plano. Abra:

```text
https://IPV4-DO-PC:8765
```

**Nao use mais `http://` depois de habilitar o TLS.** No Safari, entre uma vez com a sua senha e mantenha selecionado **Confiar neste iPhone por 30 dias**. A sessao sera lembrada por ate 30 dias, mesmo se o servidor reiniciar, a menos que voce faca logout, limpe os cookies, revogue os acessos ou o prazo termine. A opcao fica oculta em HTTP.

No painel HTTPS, abra **Gerenciar dispositivos confiaveis** e escolha **Revogar acessos salvos** se perder o telefone ou quiser desconectar todos. Esta acao tambem encerra a sessao atual.

**Face ID/passkeys:** ainda nao implementamos passkeys nativas; elas exigem HTTPS e um hostname estavel (RP ID). O iPhone pode oferecer preenchimento de senha com biometria pelo app Senhas da Apple, mas isso nao equivale a autenticar por passkey.

### Reverter para HTTP, se necessario

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\disable-https.ps1
```

Reinicie o servidor depois. As sessoes de 30 dias nao funcionam em HTTP, e senhas trafegam sem criptografia. Reverter no PC nao remove a confianca na CA do iPhone; se nao precisar mais, remova o perfil nos Ajustes do iPhone.

## Cuidados

- Prototipo voltado exclusivamente para **rede doméstica privada e confiável**: HTTP não criptografa senha nem cookies. Não use em redes públicas/compartilhadas e não exponha a porta ao mundo (roteador, encaminhamento de portas, ngrok, DNS público).
- O servidor pode iniciar automaticamente **após o login do usuário no Windows** (veja a seção acima); antes do login não estará disponível.
- Salve seus documentos antes de reiniciar ou desligar. Este MVP não utiliza a opção `/f` para forçar o encerramento de aplicativos.
- A API usa ações pré-definidas, proteção básica anti-CSRF, limitação de tentativas e cookies HttpOnly/SameSite=Strict. Isso **não substitui HTTPS e firewall**.
- **Wake-on-LAN** exige placa de rede e BIOS/UEFI compatíveis; será implementado separadamente.

## Estrutura

```text
main.py                FastAPI, autenticação, métricas e comandos Windows
frontend/index.html    Interface
frontend/style.css     Estilos responsivos, tema e safe areas do iPhone
frontend/app.js        Login, status, comandos e registro da PWA
frontend/sw.js         Service worker; apenas cache de arquivos publicos
frontend/offline.html   Tela de sem conexao
frontend/manifest.webmanifest   Metadados da PWA
frontend/icons/         Icones PNG da PWA
windows_controls.py    Controle de volume/suspensão no Windows
app_launcher.py       Lista permitida e abertura de aplicativos
requirements-audio.txt  Dependência opcional do áudio
requirements.txt       Dependências
.gitignore             Exclusão de senhas e arquivos locais
README.md              Instruções
scripts/                Inicialização automática e configuração HTTPS
```

## Próximas etapas

1. Validar modo PWA no iPhone (icone, sessao e queda de rede).
2. Wake-on-LAN e configuração da placa Ethernet.
3. Validar inicialização automática após login no Windows.
4. Validar HTTPS no iPhone e avaliar passkeys em hostname estavel.

Projeto pessoal/educacional; comandos de energia podem exigir confirmação do Windows ou falhar dependendo das permissões.
