const $ = (selector) => document.querySelector(selector);
const loginPanel = $('#login-panel');
const dashboard = $('#dashboard');
const loginFeedback = $('#login-feedback');
const actionFeedback = $('#action-feedback');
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
  refreshStatus();
  if (pollHandle !== null) clearInterval(pollHandle);
  pollHandle = setInterval(refreshStatus, 5000);
}

function setMetric(name, value) {
  `#${name}-value`;
  $(`#${name}-value`).textContent = Number(value).toFixed(1).replace(/\.0$/, '');
  $(`#${name}-bar`).style.width = `${Math.max(0, Math.min(100, value))}%`;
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
    $('#connection-text').textContent = 'Conectado ao desktop';
    setMetric('cpu', s.cpu_percent);
    setMetric('ram', s.memory_percent);
    setMetric('disk', s.disk_percent);
    $('#ram-total').textContent = `${s.memory_total_gb} GB instalados`;
    $('#uptime-value').textContent = humanUptime(s.uptime_seconds);
  } catch (error) {
    if (error.status === 401) {
      showLogin();
      loginFeedback.textContent = 'Sessão encerrada. Entre novamente.';
      return;
    }
    $('#connection-text').textContent = 'Sem resposta do desktop';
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
      body: JSON.stringify({password: $('#password').value})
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
  try { await api('/api/logout', {method: 'POST'}); } catch (_) { /* limpa interface */ }
  showLogin();
  loginFeedback.textContent = '';
});

const messages = {
  lock: 'Bloquear a tela do computador agora?',
  restart: 'Reiniciar o PC? Salve seus arquivos antes de confirmar.',
  shutdown: 'Desligar o PC? Salve seus arquivos antes de confirmar.'
};

document.querySelectorAll('[data-action]').forEach((button) => {
  button.addEventListener('click', async () => {
    const action = button.dataset.action;
    if (!window.confirm(messages[action])) return;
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