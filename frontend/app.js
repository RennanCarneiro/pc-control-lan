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
const tabTools = $('#tab-tools');
const tabGaming = $('#tab-gaming');
const homePanel = $('#panel-home');
const appsPanel = $('#panel-apps');
const toolsPanel = $('#panel-tools');
const gamingPanel = $('#panel-gaming');
const DASHBOARD_TABS = Object.freeze({
  home: [tabHome, homePanel],
  apps: [tabApps, appsPanel],
  tools: [tabTools, toolsPanel],
  gaming: [tabGaming, gamingPanel]
});
let currentSection = 'home';

function setDashboardSection(section, {focus = false, refresh = false} = {}) {
  const target = Object.hasOwn(DASHBOARD_TABS, section) ? section : 'home';
  currentSection = target;
  for (const [key, [tab, panel]] of Object.entries(DASHBOARD_TABS)) {
    const selected = key === target;
    tab.setAttribute('aria-selected', String(selected));
    tab.tabIndex = selected ? 0 : -1;
    tab.classList.toggle('is-active', selected);
    panel.hidden = !selected;
  }

  const captions = {
    home: ['PAINEL DE CONTROLE', 'Meu computador', 'Gerencie seu desktop de forma simples e rápida.'],
    apps: ['BIBLIOTECA DO ECHO', 'Meus aplicativos', 'Abra e feche programas autorizados pelo iPhone.'],
    tools: ['FERRAMENTAS DO ECHO', 'Ferramentas', 'Histórico, armazenamento e ações úteis em um só lugar.'],
    gaming: ['JOGOS E DESEMPENHO', 'Modo Gaming', 'Jogos e estatísticas em uma tela dedicada.']
  };
  const [eyebrow, title, subtitle] = captions[target];
  $('#page-eyebrow').textContent = eyebrow;
  $('#page-title').textContent = title;
  $('#page-subtitle').textContent = subtitle;

  if (focus) DASHBOARD_TABS[target][0].focus();
  if (refresh && target === 'apps' && !dashboard.hidden) refreshApps();
  if (typeof window.PCControlExtra?.onTab === 'function') {
    window.PCControlExtra.onTab(target, refresh);
  }
}

Object.entries(DASHBOARD_TABS).forEach(([name, [tab]]) => {
  tab.addEventListener('click', () => setDashboardSection(name, {refresh: true}));
  tab.addEventListener('keydown', event => {
    const keys = Object.keys(DASHBOARD_TABS);
    const index = keys.indexOf(name);
    let next = null;
    if (event.key === 'ArrowRight') next = keys[(index + 1) % keys.length];
    else if (event.key === 'ArrowLeft') next = keys[(index - 1 + keys.length) % keys.length];
    else if (event.key === 'Home') next = keys[0];
    else if (event.key === 'End') next = keys[keys.length - 1];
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
  if (typeof window.PCControlExtra?.onLogout === 'function') {
    window.PCControlExtra.onLogout();
  }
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
    if (typeof window.PCControlExtra?.onCatalog === 'function') {
      window.PCControlExtra.onCatalog();
    }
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

// Favoritos e rotinas são preferências locais do iPhone, não comandos remotos.
const FAVORITES_KEY = 'pc-control-favorites-v1';
const ROUTINES_KEY = 'pc-control-routines-v1';
const ROUTINE_DEFAULTS = Object.freeze({
  study: ['vscode', 'dbeaver', 'brave'],
  leisure: ['steam', 'spotify']
});
const ROUTINE_NAMES = Object.freeze({study: 'Modo estudo', leisure: 'Modo lazer'});

function readLocalPreference(key, fallback) {
  try {
    const stored = localStorage.getItem(key);
    return stored ? JSON.parse(stored) : fallback;
  } catch (_) {
    return fallback;
  }
}

function writeLocalPreference(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch (_) {
    return false;
  }
}

const rawFavorites = readLocalPreference(FAVORITES_KEY, []);
const favoriteAppIds = new Set(
  (Array.isArray(rawFavorites) ? rawFavorites : [])
    .filter(id => typeof id === 'string' && /^[a-z0-9_]+$/.test(id))
    .slice(0, 6)
);

const rawRoutines = readLocalPreference(ROUTINES_KEY, ROUTINE_DEFAULTS);
function normaliseRoutine(name) {
  const saved = rawRoutines && Array.isArray(rawRoutines[name])
    ? rawRoutines[name] : ROUTINE_DEFAULTS[name];
  return [...new Set(saved.filter(id =>
    typeof id === 'string' && /^[a-z0-9_]+$/.test(id)))].slice(0, 4);
}
let routineChoices = {
  study: normaliseRoutine('study'),
  leisure: normaliseRoutine('leisure')
};

function renderFavoriteApps() {
  const container = $('#favorites-grid');
  if (!appsCatalog.length) {
    container.textContent = 'Verificando aplicativos disponíveis...';
    return;
  }
  const apps = [...favoriteAppIds].map(id =>
    appsCatalog.find(app => app.id === id && app.available)).filter(Boolean);

  if (!apps.length) {
    const empty = document.createElement('p');
    empty.className = 'favorites-empty';
    empty.textContent = favoriteAppIds.size
      ? 'Seus favoritos não foram detectados neste Windows.'
      : 'Nenhum favorito ainda. Abra Aplicativos e toque na estrela de um programa.';
    container.replaceChildren(empty);
    return;
  }

  const nodes = apps.map(app => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'favorite-shortcut';
    button.disabled = !isSecurePanel;
    button.setAttribute('aria-label', 'Abrir ' + app.name + ' no ECHO');

    const symbol = document.createElement('span');
    symbol.className = 'app-monogram';
    symbol.textContent = APP_SYMBOLS[app.id] || 'APP';
    symbol.setAttribute('aria-hidden', 'true');
    const label = document.createElement('strong');
    label.textContent = app.name;
    button.append(symbol, label);
    button.addEventListener('click', async () => {
      if (!await confirmAction({
        title: 'Abrir ' + app.name + '?',
        message: 'O ECHO vai iniciar este programa.',
        button: 'Abrir aplicativo'
      })) return;
      button.disabled = true;
      try {
        const result = await api('/api/apps/' +
          encodeURIComponent(app.id) + '/launch', {method: 'POST'});
        $('#favorites-feedback').textContent = result.message;
        $('#favorites-feedback').classList.add('success');
        await refreshApps();
      } catch (error) {
        $('#favorites-feedback').textContent = error.message;
        $('#favorites-feedback').classList.remove('success');
        if (error.status === 401) showLogin();
      } finally {
        button.disabled = !isSecurePanel;
      }
    });
    return button;
  });
  container.replaceChildren(...nodes);
}

function toggleFavorite(id) {
  const app = appsCatalog.find(app => app.id === id);
  if (!app) return;
  if (favoriteAppIds.has(id)) {
    favoriteAppIds.delete(id);
  } else {
    if (!app.available) return;
    if (favoriteAppIds.size >= 6) {
      appsFeedback.textContent = 'Limite de seis favoritos. Remova um antes de adicionar outro.';
      return;
    }
    favoriteAppIds.add(id);
  }
  const saved = writeLocalPreference(FAVORITES_KEY, [...favoriteAppIds]);
  appsFeedback.textContent = saved ? 'Favoritos atualizados neste iPhone.'
    : 'Alteração temporária: não foi possível salvar no iPhone.';
  renderFavoriteApps();
  renderAppsCatalog();
}

$('#favorites-manage').addEventListener('click', () => {
  setDashboardSection('apps', {refresh: !appsCatalog.length});
  window.scrollTo({top: 0, behavior: 'smooth'});
});

function renderRoutineDescriptions() {
  for (const mode of ['study', 'leisure']) {
    const apps = routineChoices[mode]
      .map(id => appsCatalog.find(app => app.id === id))
      .filter(Boolean);
    $('#routine-' + mode + '-description').textContent = apps.length
      ? apps.map(app => app.name).join(', ')
      : (appsCatalog.length ? 'Sem aplicativos configurados' : 'Carregando...');
    const button = document.querySelector('[data-routine="' + mode + '"]');
    button.disabled = !isSecurePanel || !apps.length;
  }
}

function renderRoutineSettings() {
  const holder = $('#routine-settings-fields');
  const groups = [];
  for (const mode of ['study', 'leisure']) {
    const fieldset = document.createElement('fieldset');
    const legend = document.createElement('legend');
    legend.textContent = ROUTINE_NAMES[mode] + ' (até quatro apps)';
    fieldset.append(legend);
    for (let index = 0; index < 4; index++) {
      const label = document.createElement('label');
      label.textContent = 'Aplicativo ' + (index + 1);
      const select = document.createElement('select');
      select.dataset.routineSelect = mode;
      select.dataset.slot = String(index);

      const blank = document.createElement('option');
      blank.value = '';
      blank.textContent = 'Nenhum';
      select.append(blank);

      for (const app of appsCatalog.filter(a => a.available)) {
        const option = document.createElement('option');
        option.value = app.id;
        option.textContent = app.name;
        select.append(option);
      }
      const wanted = routineChoices[mode][index] || '';
      if (wanted && ![...select.options].some(opt => opt.value === wanted)) {
        const missing = document.createElement('option');
        missing.value = wanted;
        missing.textContent = wanted + ' (não detectado)';
        select.append(missing);
      }
      select.value = wanted;
      label.append(select);
      fieldset.append(label);
    }
    groups.push(fieldset);
  }
  holder.replaceChildren(...groups);
}

$('#routine-settings').addEventListener('toggle', () => {
  if ($('#routine-settings').open) renderRoutineSettings();
});

$('#routine-save').addEventListener('click', () => {
  const choices = {study: [], leisure: []};
  for (const select of document.querySelectorAll('[data-routine-select]')) {
    const mode = select.dataset.routineSelect;
    const id = select.value;
    if (!id || !appsCatalog.some(app => app.id === id) || choices[mode].includes(id)) {
      continue;
    }
    choices[mode].push(id);
  }
  routineChoices = choices;
  const saved = writeLocalPreference(ROUTINES_KEY, routineChoices);
  renderRoutineDescriptions();
  $('#routines-feedback').textContent = saved
    ? 'Rotinas salvas neste iPhone.' : 'Alterações temporárias; armazenamento indisponível.';
  $('#routine-settings').open = false;
});

let routineRunning = false;
async function runRoutine(mode) {
  if (!isSecurePanel || routineRunning) return;
  const names = (routineChoices[mode] || []).map(id =>
    appsCatalog.find(app => app.id === id && app.available)).filter(Boolean);
  if (!names.length) {
    $('#routines-feedback').textContent = 'Nenhum programa disponível nesta rotina.';
    return;
  }
  if (!await confirmAction({
    title: 'Executar ' + ROUTINE_NAMES[mode] + '?',
    message: 'O ECHO vai abrir: ' + names.map(app => app.name).join(', ') +
      '. Não serão executados scripts nem comandos livres.',
    button: 'Iniciar rotina'
  })) return;

  routineRunning = true;
  document.querySelectorAll('[data-routine]').forEach(button => button.disabled = true);
  const feedback = $('#routines-feedback');
  feedback.classList.remove('success');
  const started = [];
  const errors = [];
  for (const app of names) {
    if (dashboard.hidden) break;
    feedback.textContent = 'Abrindo ' + app.name + '...';
    try {
      await api('/api/apps/' + encodeURIComponent(app.id) + '/launch',
        {method: 'POST'});
      started.push(app.name);
    } catch (error) {
      if (error.status === 401) {
        showLogin();
        errors.push('Sessão encerrada');
        break;
      }
      errors.push(app.name + ': ' + error.message);
    }
  }
  if (!dashboard.hidden) {
    await refreshApps();
    feedback.textContent = 'Abertos: ' + (started.join(', ') || 'nenhum') +
      (errors.length ? '. Não abertos: ' + errors.join('; ') : '.');
    feedback.classList.toggle('success', started.length > 0 && !errors.length);
  }
  routineRunning = false;
  if (!dashboard.hidden) renderRoutineDescriptions();
}
document.querySelectorAll('[data-routine]').forEach(button => {
  button.addEventListener('click', () => runRoutine(button.dataset.routine));
});

// Os controles de mídia só enviam teclas padrão do Windows, nunca texto.
const mediaButtons = [...document.querySelectorAll('[data-media]')];
mediaButtons.forEach(button => {
  button.disabled = !isSecurePanel;
  button.addEventListener('click', async () => {
    mediaButtons.forEach(item => item.disabled = true);
    $('#media-feedback').textContent = 'Enviando comando de mídia...';
    try {
      const result = await api('/api/media/' +
        encodeURIComponent(button.dataset.media), {method: 'POST'});
      $('#media-feedback').textContent = result.message;
    } catch (error) {
      $('#media-feedback').textContent = error.message;
      if (error.status === 401) showLogin();
    } finally {
      mediaButtons.forEach(item => item.disabled = !isSecurePanel);
    }
  });
});

// Dados avançados são consultados somente quando o painel é expandido.
let advancedBusy = false;
let advancedLastSync = 0;

function renderTopProcesses(id, rows, metric) {
  const target = $('#' + id);
  if (!Array.isArray(rows) || !rows.length) {
    target.textContent = 'Nenhum processo disponível.';
    return;
  }
  target.replaceChildren(...rows.map(item => {
    const line = document.createElement('div');
    line.className = 'advanced-process';
    const label = document.createElement('span');
    label.textContent = item.name;
    const value = document.createElement('strong');
    value.textContent = metric === 'cpu'
      ? Number(item.cpu_percent).toFixed(1) + '%'
      : Number(item.memory_mb).toFixed(0) + ' MB';
    line.append(label, value);
    return line;
  }));
}

async function refreshAdvancedStatus() {
  if (advancedBusy || dashboard.hidden || currentSection !== 'home' ||
      !$('#advanced-monitoring').open) return;
  advancedBusy = true;
  $('#advanced-refresh').disabled = true;
  $('#advanced-feedback').textContent = 'Consultando...';
  try {
    const data = await api('/api/advanced-status');
    if (dashboard.hidden) return;
    const gpu = data.gpu;
    $('#advanced-gpu-name').textContent = gpu ? gpu.name : 'Não detectada';
    $('#advanced-gpu-detail').textContent = gpu
      ? (gpu.utilization_percent == null ? 'Uso indisponível'
        : gpu.utilization_percent + '% de uso') +
        (gpu.temperature_c == null ? '' : ' · ' + gpu.temperature_c + ' °C')
      : 'GPU via nvidia-smi (opcional)';
    $('#advanced-temp').textContent =
      data.cpu_temperature_c == null ? 'Indisponível' : data.cpu_temperature_c + ' °C';
    const cpuSource = $('#advanced-temp-source');
    cpuSource.textContent = data.cpu_temperature_c != null
      ? (data.cpu_temperature_source || 'Sensor do sistema') +
        (data.cpu_temperature_sensor ? ' · ' + data.cpu_temperature_sensor : '')
      : 'Para ativar: Libre Hardware Monitor no ECHO';
    const network = data.network || {};
    $('#advanced-down').textContent = network.download_kbps == null
      ? 'Aferindo...' : Number(network.download_kbps).toFixed(1);
    $('#advanced-up').textContent = network.upload_kbps == null
      ? 'Aferindo...' : Number(network.upload_kbps).toFixed(1);
    const processes = data.processes || {};
    renderTopProcesses('advanced-top-cpu', processes.top_cpu, 'cpu');
    renderTopProcesses('advanced-top-memory', processes.top_memory, 'memory');
    advancedLastSync = Date.now();
    $('#advanced-feedback').textContent = 'Atualizado agora';
  } catch (error) {
    $('#advanced-feedback').textContent = error.message;
    if (error.status === 401) showLogin();
  } finally {
    advancedBusy = false;
    $('#advanced-refresh').disabled = false;
  }
}

$('#advanced-monitoring').addEventListener('toggle', () => {
  if ($('#advanced-monitoring').open) refreshAdvancedStatus();
});
$('#advanced-refresh').addEventListener('click', refreshAdvancedStatus);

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
