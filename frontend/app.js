const $ = (selector) => document.querySelector(selector);

const THEME_KEY = 'pc-control-theme';
const themeToggle = $('#theme-toggle');
const themeColor = document.querySelector('meta[name="theme-color"]');

function applyTheme(theme) {
  const dark = theme === 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  themeToggle.setAttribute('aria-pressed', String(dark));
  themeToggle.setAttribute('aria-label', dark ? 'Ativar modo claro' : 'Ativar modo escuro');
  themeToggle.title = dark ? 'Ativar modo claro' : 'Ativar modo escuro';
  $('#theme-toggle-label').textContent = dark ? 'Claro' : 'Escuro';
  if (themeColor) themeColor.content = dark ? '#111315' : '#f8f8f6';
}

applyTheme(document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light');

themeToggle.addEventListener('click', () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme(next);
  try { localStorage.setItem(THEME_KEY, next); } catch (_) { /* Armazenamento indisponível. */ }
});

// Sem preferência salva, acompanha mudanças no tema do sistema.
const systemTheme = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)');
if (systemTheme && typeof systemTheme.addEventListener === 'function') {
  systemTheme.addEventListener('change', event => {
    let saved = null;
    try { saved = localStorage.getItem(THEME_KEY); } catch (_) {}
    if (saved !== 'dark' && saved !== 'light') {
      applyTheme(event.matches ? 'dark' : 'light');
    }
  });
}
const loginPanel = $('#login-panel');
const dashboard = $('#dashboard');
const loginFeedback = $('#login-feedback');
const actionFeedback = $('#action-feedback');
const dialog = $('#action-dialog');
const tabHome = $('#tab-home');
const tabApps = $('#tab-apps');
const homePanel = $('#panel-home');
const appsPanel = $('#panel-apps');
let currentSection = 'home';

function setDashboardSection(section, {focus = false, refresh = false} = {}) {
  const showApps = section === 'apps';
  currentSection = showApps ? 'apps' : 'home';
  homePanel.hidden = showApps;
  appsPanel.hidden = !showApps;

  tabHome.setAttribute('aria-selected', String(!showApps));
  tabApps.setAttribute('aria-selected', String(showApps));
  tabHome.tabIndex = showApps ? -1 : 0;
  tabApps.tabIndex = showApps ? 0 : -1;
  tabHome.classList.toggle('is-active', !showApps);
  tabApps.classList.toggle('is-active', showApps);

  $('#page-eyebrow').textContent = showApps ? 'BIBLIOTECA DO ECHO' : 'PAINEL DE CONTROLE';
  $('#page-title').textContent = showApps ? 'Meus aplicativos' : 'Meu computador';
  $('#page-subtitle').textContent = showApps
    ? 'Abra e feche programas do Windows diretamente pelo iPhone.'
    : 'Gerencie seu desktop de forma simples e rápida.';

  if (focus) (showApps ? tabApps : tabHome).focus();
  if (refresh && showApps && !dashboard.hidden) refreshApps();
}

tabHome.addEventListener('click', () => setDashboardSection('home'));
tabApps.addEventListener('click', () => setDashboardSection('apps', {refresh: true}));
[tabHome, tabApps].forEach(tab => {
  tab.addEventListener('keydown', event => {
    let next = null;
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      next = tab === tabHome ? 'apps' : 'home';
    } else if (event.key === 'Home') {
      next = 'home';
    } else if (event.key === 'End') {
      next = 'apps';
    }
    if (!next) return;
    event.preventDefault();
    setDashboardSection(next, {focus: true, refresh: true});
  });
});
const isSecurePanel = window.location.protocol === 'https:';
const volumeButtons = [...document.querySelectorAll('[data-volume]')];
let volumeRequestPending = false;
let volumeAvailable = false;
$('#remember-option').hidden = !isSecurePanel;
$('#security-options').hidden = !isSecurePanel;
let pollHandle = null;

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: 'same-origin',
    cache: 'no-store',
    ...options,
    headers: {'X-PC-Panel': '1', ...(options.headers || {})}
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(body.detail || `Erro ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return body;
}

function showLogin() {
  loginPanel.hidden = false;
  dashboard.hidden = true;
  if (pollHandle !== null) clearInterval(pollHandle);
  pollHandle = null;
}

function showDashboard() {
  loginPanel.hidden = true;
  dashboard.hidden = false;
  setDashboardSection('home');
  refreshStatus();
  refreshVolume();
  refreshApps();
  if (pollHandle !== null) clearInterval(pollHandle);
  pollHandle = setInterval(() => {
    refreshStatus();
    refreshVolume();
    if ($('#advanced-monitoring').open && Date.now() - advancedLastSync > 12000) {
      refreshAdvancedStatus();
    }
  }, 5000);
}

function setMetric(name, value) {
  const rounded = Number(value);
  $(`#${name}-value`).textContent = rounded.toFixed(1).replace(/\.0$/, '');
  $(`#${name}-bar`).style.width = `${Math.max(0, Math.min(100, rounded))}%`;
}

function humanUptime(total) {
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  return days ? `${days}d ${hours}h ${minutes}min` : `${hours}h ${minutes}min`;
}

async function refreshStatus() {
  try {
    const s = await api('/api/status');
    $('#computer-name').textContent = s.hostname;
    $('#system-name').textContent = s.system;
    $('#connection-text').textContent = 'Conectado';
    $('#connection-area').classList.remove('offline');
    setMetric('cpu', s.cpu_percent);
    setMetric('ram', s.memory_percent);
    setMetric('disk', s.disk_percent);
    $('#ram-total').textContent = `${s.memory_total_gb} GB de RAM instalada`;
    $('#uptime-value').textContent = humanUptime(s.uptime_seconds);
    $('#last-sync').textContent = 'Atualizado agora';
  } catch (error) {
    if (error.status === 401) {
      showLogin();
      loginFeedback.textContent = 'Sessão encerrada. Entre novamente.';
      return;
    }
    $('#connection-text').textContent = 'Sem conexão';
    $('#connection-area').classList.add('offline');
    $('#last-sync').textContent = 'Falha ao atualizar';
  }
}

$('#login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = $('#login-button');
  button.disabled = true;
  loginFeedback.textContent = '';
  try {
    await api('/api/login', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        password: $('#password').value,
        remember_device: isSecurePanel && $('#remember-device').checked
      })
    });
    $('#password').value = '';
    showDashboard();
  } catch (error) {
    loginFeedback.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

$('#logout').addEventListener('click', async () => {
  try { await api('/api/logout', {method: 'POST'}); }
  catch (_) { /* encerra a sessão da interface mesmo se a rede falhar */ }
  showLogin();
  loginFeedback.textContent = '';
});

$('#revoke-trusted').addEventListener('click', async () => {
  const confirmed = window.confirm(
    'Desconectar todos os dispositivos confiáveis? Você precisará fazer login novamente.'
  );
  if (!confirmed) return;

  const button = $('#revoke-trusted');
  button.disabled = true;
  try {
    await api('/api/trusted-devices/revoke-all', {method: 'POST'});
    showLogin();
    loginFeedback.textContent = 'Dispositivos desconectados. Faça login novamente.';
    $('#security-options').open = false;
  } catch (error) {
    actionFeedback.classList.remove('success');
    actionFeedback.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

function setVolumeButtons(enabled) {
  volumeButtons.forEach(button => { button.disabled = !enabled; });
}

function renderVolume({level, muted}) {
  const value = Number(level);
  if (!Number.isFinite(value)) throw new Error('Resposta de volume inválida.');
  const percent = Math.max(0, Math.min(100, Math.round(value)));
  $('#volume-value').textContent = percent + '%';
  $('#volume-state').textContent = muted ? 'Silenciado' : 'Volume do sistema';
  $('#volume-fill').style.width = percent + '%';
  $('#volume-mute').setAttribute('aria-pressed', String(Boolean(muted)));
  $('#volume-mute').setAttribute('aria-label', muted ? 'Ativar som' : 'Silenciar áudio');
  $('#volume-mute-label').textContent = muted ? 'Ativar som' : 'Silenciar';
}

async function refreshVolume() {
  if (volumeRequestPending || dashboard.hidden) return;
  try {
    const state = await api('/api/volume');
    if (dashboard.hidden || volumeRequestPending) return;
    renderVolume(state);
    volumeAvailable = true;
    setVolumeButtons(true);
    $('#volume-feedback').textContent = '';
  } catch (error) {
    if (dashboard.hidden || volumeRequestPending) return;
    volumeAvailable = false;
    setVolumeButtons(false);
    $('#volume-state').textContent = 'Indisponível';
    $('#volume-value').textContent = '—';
    $('#volume-fill').style.width = '0%';
    $('#volume-feedback').textContent = error.status === 503
      ? error.message
      : 'Não foi possível consultar o volume do ECHO.';
  }
}

volumeButtons.forEach(button => {
  button.addEventListener('click', async () => {
    if (!volumeAvailable || volumeRequestPending) return;
    volumeRequestPending = true;
    setVolumeButtons(false);
    $('#volume-feedback').textContent = '';
    try {
      const next = await api('/api/volume/' + button.dataset.volume, {method: 'POST'});
      if (dashboard.hidden) return;
      renderVolume(next);
    } catch (error) {
      if (dashboard.hidden) return;
      $('#volume-feedback').textContent = error.message;
      if (error.status === 401) {
        showLogin();
        loginFeedback.textContent = 'Sessão encerrada. Entre novamente.';
      }
    } finally {
      volumeRequestPending = false;
      if (!dashboard.hidden) setVolumeButtons(volumeAvailable);
    }
  });
});

const actions = {
  suspend: {
    title: 'Suspender computador?',
    message: 'O ECHO entrará em repouso e o painel ficará temporariamente indisponível. Você poderá acordá-lo pelo Wake-on-LAN.',
    button: 'Suspender agora'
  },
  lock: {
    title: 'Bloquear computador?',
    message: 'A tela será bloqueada. Seus programas continuarão abertos.',
    button: 'Bloquear agora'
  },
  restart: {
    title: 'Reiniciar computador?',
    message: 'Salve os arquivos antes de continuar. O Windows poderá solicitar que você feche programas.',
    button: 'Reiniciar'
  },
  shutdown: {
    title: 'Desligar computador?',
    message: 'Salve os arquivos antes de continuar. Após desligar, o painel ficará indisponível até o PC ser ligado novamente.',
    button: 'Desligar'
  }
};

function confirmAction(action) {
  const config = typeof action === 'string' ? actions[action] : action;
  if (!config) return Promise.resolve(false);
  // Fallback para navegadores sem suporte a dialog.
  if (typeof dialog.showModal !== 'function') {
    return Promise.resolve(window.confirm(`${config.title}\n\n${config.message}`));
  }
  $('#dialog-title').textContent = config.title;
  $('#dialog-message').textContent = config.message;
  const confirm = $('#confirm-action');
  const cancel = $('#cancel-action');
  confirm.textContent = config.button;
  confirm.classList.toggle('danger', action === 'shutdown');

  return new Promise(resolve => {
    let accepted = false;
    const onConfirm = () => { accepted = true; dialog.close(); };
    const onCancel = () => dialog.close();
    const onClose = () => {
      confirm.removeEventListener('click', onConfirm);
      cancel.removeEventListener('click', onCancel);
      dialog.removeEventListener('close', onClose);
      resolve(accepted);
    };
    confirm.addEventListener('click', onConfirm);
    cancel.addEventListener('click', onCancel);
    dialog.addEventListener('close', onClose);
    dialog.showModal();
  });
}

const APP_SYMBOLS = Object.freeze({
  vscode: 'VS',
  spotify: 'SP',
  chrome: 'CH',
  edge: 'ED',
  notepad: 'TXT',
  discord: 'DS',
  steam: 'ST',
  firefox: 'FF',
  vlc: 'VLC',
  brave: 'BR', dbeaver: 'DB', docker: 'DK', fluxer: 'FL',
  krita: 'KR', libreoffice: 'LO', lowriter: 'WR', localc: 'CA',
  loimpress: 'IM', lodraw: 'DR', lobase: 'BA', lomath: 'MA',
  matlab: 'MT', nvidiaapp: 'NV', onedrive: 'OD', positron: 'PS',
  qbittorrent: 'QB', hydra: 'HY', riot: 'RT', rockstar: 'RS',
  gitgui: 'GT', mediaplayer: 'MP', chatgpt: 'AI', whatsapp: 'WA',
  calculator: 'CAL', clock: 'CL', paint: 'PT', snipping: 'SN',
  photos: 'PH', clipchamp: 'CC', speedtest: 'ST', xbox: 'XB',
  gamebar: 'GB'
});

const appsList = $('#apps-list');
const appsFeedback = $('#apps-feedback');
const appsRefresh = $('#apps-refresh');
const appsSearch = $('#apps-search');
const appsShowUnavailable = $('#apps-show-unavailable');
const appsCount = $('#apps-count');
let appsCatalog = [];

function renderAppsCatalog() {
  const search = appsSearch.value.trim().toLocaleLowerCase('pt-BR');
  const visible = appsCatalog.filter(app =>
    (appsShowUnavailable.checked || app.available) &&
    (app.name.toLocaleLowerCase('pt-BR').includes(search) ||
     (app.category || '').toLocaleLowerCase('pt-BR').includes(search))
  );
  const available = appsCatalog.filter(app => app.available).length;
  appsCount.textContent = available + ' disponíveis de ' +
    appsCatalog.length + ' autorizados · exibindo ' + visible.length;

  if (!visible.length) {
    const empty = document.createElement('p');
    empty.className = 'apps-loading';
    empty.textContent = search
      ? 'Nenhum aplicativo corresponde à busca.'
      : 'Nenhum aplicativo nesta seleção. Marque “Mostrar não detectados” para conferir o catálogo.';
    appsList.replaceChildren(empty);
    return;
  }
  appsList.replaceChildren(...visible.map(createAppCard));
}

appsSearch.addEventListener('input', renderAppsCatalog);
appsShowUnavailable.addEventListener('change', renderAppsCatalog);

function createAppCard(app) {
  const card = document.createElement('div');
  card.className = 'app-card';

  const symbol = document.createElement('span');
  symbol.className = 'app-monogram';
  symbol.setAttribute('aria-hidden', 'true');
  symbol.textContent = APP_SYMBOLS[app.id] || 'APP';

  const description = document.createElement('div');
  description.className = 'app-description';
  const name = document.createElement('strong');
  name.textContent = app.name;
  const status = document.createElement('small');
  const category = app.category || 'Outros';
  status.textContent = !isSecurePanel ? 'Requer HTTPS'
    : (!app.available ? category + ' · Não detectado'
    : (app.running && app.can_close ? 'Janela aberta' : category +
       (!app.can_close ? ' · Apenas abrir' : ' · Disponível')));
  description.append(name, status);

  const controls = document.createElement('div');
  controls.className = 'app-actions';

  const openButton = document.createElement('button');
  openButton.className = 'app-launch';
  openButton.type = 'button';
  openButton.textContent = app.available ? 'Abrir' : 'Indisponível';
  openButton.disabled = !app.available || !isSecurePanel;
  openButton.setAttribute('aria-label', 'Abrir ' + app.name + ' no ECHO');

  const closeButton = document.createElement('button');
  closeButton.className = 'app-launch app-close';
  closeButton.type = 'button';
  closeButton.textContent = 'Fechar';
  closeButton.hidden = !app.can_close;
  closeButton.disabled = !isSecurePanel || !app.running || !app.can_close;
  closeButton.setAttribute('aria-label', 'Fechar janelas de ' + app.name + ' no ECHO');

  async function sendCommand(action) {
    const closing = action === 'close';
    const confirmed = await confirmAction({
      title: (closing ? 'Fechar ' : 'Abrir ') + app.name + '?',
      message: closing
        ? 'O ECHO vai solicitar o fechamento normal das janelas. Caso existam alterações não salvas, o aplicativo poderá pedir confirmação na tela do computador. Nenhum processo será encerrado à força.'
        : 'Este aplicativo será iniciado na área de trabalho do ECHO.',
      button: closing ? 'Solicitar fechamento' : 'Abrir aplicativo'
    });
    if (!confirmed) return;

    openButton.disabled = true;
    closeButton.disabled = true;
    appsFeedback.classList.remove('success');
    appsFeedback.textContent = 'Enviando comando ao ECHO...';
    try {
      const result = await api(
        '/api/apps/' + encodeURIComponent(app.id) + (closing ? '/close' : '/launch'),
        {method: 'POST'}
      );
      await refreshApps();
      appsFeedback.textContent = result.message;
      appsFeedback.classList.add('success');
    } catch (error) {
      appsFeedback.textContent = error.message;
      if (error.status === 401) {
        showLogin();
        loginFeedback.textContent = 'Sessão encerrada. Entre novamente.';
      } else if (error.status === 409 || error.status === 503) {
        await refreshApps();
        appsFeedback.textContent = error.message;
      }
    } finally {
      openButton.disabled = !app.available || !isSecurePanel;
      closeButton.disabled = !app.running || !app.can_close || !isSecurePanel;
    }
  }

  openButton.addEventListener('click', () => sendCommand('launch'));
  closeButton.addEventListener('click', () => sendCommand('close'));
  const favoriteButton = document.createElement('button');
  favoriteButton.type = 'button';
  favoriteButton.className = 'app-favorite';
  const starred = favoriteAppIds.has(app.id);
  favoriteButton.textContent = starred ? '★' : '☆';
  favoriteButton.setAttribute('aria-pressed', String(starred));
  favoriteButton.setAttribute('aria-label',
    starred ? 'Remover ' + app.name + ' dos favoritos'
    : 'Adicionar ' + app.name + ' aos favoritos');
  favoriteButton.title = starred ? 'Remover dos favoritos' : 'Adicionar aos favoritos';
  favoriteButton.disabled = !app.available && !starred;
  favoriteButton.addEventListener('click', () => toggleFavorite(app.id));

  controls.append(favoriteButton, openButton, closeButton);
  card.append(symbol, description, controls);
  return card;
}

async function refreshApps() {
  if (dashboard.hidden) return;
  appsRefresh.disabled = true;
  appsFeedback.textContent = '';
  const loading = document.createElement('p');
  loading.className = 'apps-loading';
  loading.textContent = 'Verificando aplicativos instalados...';
  appsList.replaceChildren(loading);
  try {
    const data = await api('/api/apps');
    if (dashboard.hidden) return;
    appsCatalog = Array.isArray(data.apps) ? data.apps : [];
    appsCatalog.sort((a, b) =>
      Number(b.running) - Number(a.running) ||
      Number(b.available) - Number(a.available) ||
      a.name.localeCompare(b.name, 'pt-BR')
    );
    renderAppsCatalog();
    renderFavoriteApps();
    renderRoutineDescriptions();
  } catch (error) {
    if (dashboard.hidden) return;
    loading.textContent = 'Não foi possível carregar os aplicativos.';
    appsFeedback.textContent = error.message;
    if (error.status === 401) {
      showLogin();
      loginFeedback.textContent = 'Sessão encerrada. Entre novamente.';
    }
  } finally {
    appsRefresh.disabled = false;
  }
}

appsRefresh.addEventListener('click', refreshApps);

document.querySelectorAll('[data-action]').forEach((button) => {
  button.addEventListener('click', async () => {
    const action = button.dataset.action;
    if (!await confirmAction(action)) return;
    actionFeedback.textContent = 'Enviando comando...';
    actionFeedback.classList.remove('success');
    button.disabled = true;
    try {
      const result = await api(`/api/actions/${action}`, {method: 'POST'});
      actionFeedback.textContent = result.message;
      actionFeedback.classList.add('success');
    } catch (error) {
      actionFeedback.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
});

(async () => {
  try { await api('/api/status'); showDashboard(); }
  catch (_) { showLogin(); }
})();

// Ativa instalação/experiência PWA somente em contexto seguro.
// O service worker nunca intercepta nem armazena respostas de /api/*.
if ('serviceWorker' in navigator && window.isSecureContext) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', {scope: '/'})
      .catch(error => console.warn('PWA indisponível:', error));
  }, {once: true});
}
