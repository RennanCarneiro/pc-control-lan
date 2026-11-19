# PC Control LAN

Painel web local para controlar um desktop **Windows 10/11** pelo iPhone (Safari), no mesmo Wi-Fi/rede doméstica.

## Funcionalidades da v0.1

- Autenticação com senha local forte e sessão em cookie HttpOnly.
- Status de CPU, RAM, disco e tempo ligado, atualizados a cada 5 segundos.
- Bloqueio de tela, reinício e desligamento (com confirmação).
- Interface responsiva para celular.

**Ainda não incluído:** ligar o PC desligado (Wake-on-LAN), controle da tela, abrir aplicativos e acesso fora da LAN.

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
frontend/style.css     Estilos responsivos
frontend/app.js        Login, gráficos e botões
requirements.txt       Dependências
.gitignore             Exclusão de senhas e arquivos locais
README.md              Instruções
scripts/                Instalar/remover inicialização automática
```

## Próximas etapas

1. Testes no desktop Windows e Safari.
2. Wake-on-LAN e configuração da placa Ethernet.
3. Validar inicialização automática após login no Windows.
4. HTTPS local e mais comandos autorizados.

Projeto pessoal/educacional; comandos de energia podem exigir confirmação do Windows ou falhar dependendo das permissões.
