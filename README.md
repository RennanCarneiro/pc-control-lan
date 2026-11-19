# PC Control LAN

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

**Ainda não incluído:** autenticação Face ID por passkeys, ligar o PC desligado diretamente pela PWA (Wake-on-LAN usa app próprio no iPhone), controle da tela e acesso fora da LAN.

## Abrir aplicativos pelo iPhone

A seção **Aplicativos** detecta os programas que o ECHO possui instalados e mostra o botão **Abrir** apenas para os disponíveis. Os IDs autorizados são **Visual Studio Code, Spotify, Google Chrome, Microsoft Edge, Bloco de Notas, Discord, Steam, Mozilla Firefox e VLC Media Player**. A lista é fixa e pode ser expandida conscientemente no código, em vez de expor qualquer executável encontrado no PC. Uma confirmação é exigida antes de enviar o comando.

O botão **Fechar** só fica disponível quando há uma janela principal visível do programa. Ao utilizá-lo, o servidor identifica o processo pelo **caminho exato do executável aprovado** e solicita o fechamento normal por **WM_CLOSE** (API Win32), sem usar `taskkill /F`, `kill()` ou `terminate()`. O Windows pode exibir uma confirmação para salvar arquivos ou o programa pode permanecer em segundo plano; a API retorna que *solicitou* o fechamento, e não que o processo necessariamente terminou. **Salve seu trabalho antes de fechar pelo iPhone**.

O painel **não executa comandos arbitrários, scripts ou caminhos informados pelo celular**: a API recebe apenas um ID da lista fixa em `app_launcher.py`. O processo é iniciado sem shell e sem argumentos. A abertura e o fechamento do mesmo app são limitados a uma solicitação de cada tipo a cada quatro segundos, evitando ações repetidas por múltiplos toques. A API exige **HTTPS local**, sessão autenticada e cabeçalho `X-PC-Panel: 1` nos POSTs, como nas demais funções.

A detecção combina caminhos de instalação comuns e o registro `App Paths` do Windows. Caso uma instalação não seja encontrada — especialmente apps instalados pela Microsoft Store — você pode configurar o caminho **localmente** no `.env`, por exemplo:

```dotenv
PC_CONTROL_APP_VSCODE=C:\Users\SeuUsuario\AppData\Local\Programs\Microsoft VS Code\Code.exe
```

O caminho deve ser absoluto e apontar para um arquivo `.exe` existente. As variáveis opcionais seguem o padrão `PC_CONTROL_APP_VSCODE`, `PC_CONTROL_APP_SPOTIFY`, `PC_CONTROL_APP_CHROME`, `PC_CONTROL_APP_EDGE`, `PC_CONTROL_APP_NOTEPAD`, `PC_CONTROL_APP_DISCORD`, `PC_CONTROL_APP_STEAM`, `PC_CONTROL_APP_FIREFOX` e `PC_CONTROL_APP_VLC`. Apenas o usuário do PC pode alterar o `.env`, que nunca deve ser compartilhado ou enviado ao GitHub. Após editar o `.env`, reinicie o servidor e pressione **Atualizar** na seção Aplicativos.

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
