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

## Cuidados

- Prototipo voltado exclusivamente para **rede doméstica privada e confiável**: HTTP não criptografa senha nem cookies. Não use em redes públicas/compartilhadas e não exponha a porta ao mundo (roteador, encaminhamento de portas, ngrok, DNS público).
- O serviço é iniciado manualmente. Se o PC for desligado ou reiniciado, será necessário iniciar a API novamente até configurarmos a inicialização automática.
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
```

## Próximas etapas

1. Testes no desktop Windows e Safari.
2. Wake-on-LAN e configuração da placa Ethernet.
3. Inicialização automática no Windows.
4. HTTPS local e mais comandos autorizados.

Projeto pessoal/educacional; comandos de energia podem exigir confirmação do Windows ou falhar dependendo das permissões.
