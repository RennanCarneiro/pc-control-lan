/* Ferramentas adicionais do PC Control LAN — sem bibliotecas externas. */
(() => {
  'use strict';

  const el = id => document.getElementById(id);
  const formatNumber = value => Number.isFinite(Number(value))
    ? Number(value).toFixed(1).replace('.', ',') : '—';
  const inHttps = () => isSecurePanel && !dashboard.hidden;
  let screenObjectUrl = null;
  let driveCache = [];
  let lastAdvanced = null;
  let lastHistory = [];
  let alertSettings = {cpu: 85, gpu: 85, disk: 90};
  const alertKey = 'pc-control-alert-thresholds-v1';

  try {
    const raw = JSON.parse(localStorage.getItem(alertKey) || 'null');
    if (raw && typeof raw === 'object') {
      for (const key of ['cpu', 'gpu', 'disk']) {
        const num = Number(raw[key]);
        if (Number.isFinite(num) && num >= 50 && num <=
            (key === 'disk' ? 100 : 110)) alertSettings[key] = num;
      }
    }
  } catch (_) { /* Preferência indisponível. */ }
  el('alerts-cpu').value = String(alertSettings.cpu);
  el('alerts-gpu').value = String(alertSettings.gpu);
  el('alerts-disk').value = String(alertSettings.disk);

  function feedback(id, message, success = false) {
    const target = el(id);
    target.textContent = message;
    target.classList.toggle('success', success);
  }

  function clearScreenshot() {
    el('screenshot-preview').removeAttribute('src');
    el('screenshot-preview').hidden = true;
    el('screenshot-clear').hidden = true;
    if (screenObjectUrl) URL.revokeObjectURL(screenObjectUrl);
    screenObjectUrl = null;
  }
  el('screenshot-clear').addEventListener('click', () => {
    clearScreenshot();
    feedback('screenshot-feedback', 'Imagem descartada do iPhone.');
  });

  el('monitor-off').disabled = !isSecurePanel;
  el('clipboard-send').disabled = !isSecurePanel;
  el('monitor-off').addEventListener('click', async () => {
    if (!inHttps()) return;
    if (!await confirmAction({
      title: 'Apagar monitor do ECHO?',
      message: 'O Windows continuará funcionando. Mouse ou teclado podem reacender a tela.',
      button: 'Apagar monitor'
    })) return;
    el('monitor-off').disabled = true;
    try {
      const result = await api('/api/tools/monitor-off', {method: 'POST'});
      feedback('monitor-feedback', result.message, true);
    } catch (error) {
      feedback('monitor-feedback', error.message);
      if (error.status === 401) showLogin();
    } finally {
      el('monitor-off').disabled = !isSecurePanel;
    }
  });

  el('clipboard-send').addEventListener('click', async () => {
    const text = el('clipboard-text').value;
    if (!text.trim() || text.length > 4000) {
      feedback('clipboard-feedback', 'Digite até 4.000 caracteres para enviar.');
      return;
    }
    if (!inHttps()) return;
    if (!await confirmAction({
      title: 'Copiar texto no ECHO?',
      message: 'A área de transferência atual do Windows será substituída. ' +
        'O texto não será executado nem colado automaticamente.',
      button: 'Enviar texto'
    })) return;
    el('clipboard-send').disabled = true;
    try {
      const result = await api('/api/tools/clipboard', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text})
      });
      feedback('clipboard-feedback', result.message, true);
      el('clipboard-text').value = '';
    } catch (error) {
      feedback('clipboard-feedback', error.message);
      if (error.status === 401) showLogin();
    } finally {
      el('clipboard-send').disabled = !isSecurePanel;
    }
  });

  async function checkScreenshotFeature() {
    el('screenshot-capture').disabled = true;
    if (!inHttps()) {
      el('screenshot-note').textContent = 'Capturas exigem conexão HTTPS local.';
      return;
    }
    try {
      const data = await api('/api/tools/features');
      el('screenshot-capture').disabled = !data.screenshots_enabled;
      el('screenshot-note').textContent = data.screenshots_enabled
        ? 'Captura única ativada no ECHO. Imagens podem conter dados particulares.'
        : 'Desativada por padrão. Ative PC_CONTROL_SCREENSHOT_ENABLED=1 no .env do ECHO.';
    } catch (error) {
      el('screenshot-note').textContent = error.message;
      if (error.status === 401) showLogin();
    }
  }

  el('screenshot-capture').addEventListener('click', async () => {
    if (!inHttps() || el('screenshot-capture').disabled) return;
    if (!await confirmAction({
      title: 'Capturar a tela do ECHO?',
      message: 'A imagem poderá mostrar mensagens, documentos ou informações privadas ' +
        'abertos no PC. Será exibida somente neste iPhone e descartada ao sair desta aba.',
      button: 'Capturar uma vez'
    })) return;
    el('screenshot-capture').disabled = true;
    feedback('screenshot-feedback', 'Solicitando captura...');
    try {
      const response = await fetch('/api/tools/screenshot', {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: {'X-PC-Panel': '1'}
      });
      if (!response.ok) {
        const info = await response.json().catch(() => ({}));
        const error = new Error(info.detail || 'Captura indisponível.');
        error.status = response.status;
        throw error;
      }
      if (!(response.headers.get('Content-Type') || '').startsWith('image/jpeg')) {
        throw new Error('Resposta não corresponde a uma imagem JPEG.');
      }
      const blob = await response.blob();
      if (blob.size > 2 * 1024 * 1024) throw new Error('Imagem excedeu o limite.');
      clearScreenshot();
      screenObjectUrl = URL.createObjectURL(blob);
      el('screenshot-preview').src = screenObjectUrl;
      el('screenshot-preview').hidden = false;
      el('screenshot-clear').hidden = false;
      feedback('screenshot-feedback', 'Captura recebida. Limpe-a após conferir.', true);
    } catch (error) {
      feedback('screenshot-feedback', error.message);
      if (error.status === 401) showLogin();
    } finally {
      await checkScreenshotFeature();
    }
  });

  // Armazenamento: lista de unidades, sem conteúdo ou caminhos de arquivos.
  async function loadStorage() {
    el('storage-refresh').disabled = true;
    try {
      const response = await api('/api/storage');
      driveCache = Array.isArray(response.drives) ? response.drives : [];
      const holder = el('storage-drives');
      if (!driveCache.length) {
        holder.textContent = 'Nenhuma unidade de armazenamento detectada.';
        return;
      }
      holder.replaceChildren(...driveCache.map(disk => {
        const card = document.createElement('div');
        card.className = 'drive-card';
        const header = document.createElement('div');
        const name = document.createElement('strong');
        name.textContent = disk.drive;
        const status = document.createElement('span');
        status.textContent = disk.warning ? 'Pouco espaço' : 'Disponível';
        if (disk.warning) status.className = 'warning-text';
        header.append(name, status);
        const meter = document.createElement('div');
        meter.className = 'drive-meter';
        const fill = document.createElement('span');
        fill.style.width = Math.min(100, Math.max(0, Number(disk.used_percent))) + '%';
        meter.append(fill);
        const info = document.createElement('small');
        info.textContent = formatNumber(disk.free_gb) + ' GB livres de ' +
          formatNumber(disk.total_gb) + ' GB · ' +
          formatNumber(disk.used_percent) + '% em uso';
        card.append(header, meter, info);
        return card;
      }));
      feedback('storage-feedback', 'Unidades atualizadas.', true);
      renderAlerts();
    } catch (error) {
      feedback('storage-feedback', error.message);
      if (error.status === 401) showLogin();
    } finally {
      el('storage-refresh').disabled = false;
    }
  }
  el('storage-refresh').addEventListener('click', loadStorage);

  // Histórico desenhado no canvas local; nenhuma biblioteca de gráficos ou CDN.
  function cssColor(token, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(token).trim() || fallback;
  }
  function drawHistory(canvas, points, fields, maxVal, unit) {
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    const left = 38, right = 14, top = 16, bottom = 26;
    const pw = w - left - right, ph = h - top - bottom;
    const text = cssColor('--muted', '#84918b');
    const grid = cssColor('--line-strong', '#dae2db');
    const available = points.filter(p => Number.isFinite(Number(p.timestamp)));
    ctx.font = '12px sans-serif';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = top + i / 4 * ph;
      ctx.strokeStyle = grid;
      ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(w-right, y); ctx.stroke();
      ctx.fillStyle = text;
      ctx.fillText((maxVal * (1-i/4)).toFixed(0) + unit, 3, y + 4);
    }
    if (available.length < 2) {
      ctx.fillStyle = text;
      ctx.fillText('O histórico será preenchido enquanto o servidor coletar amostras.', left + 8, top + ph/2);
      return;
    }
    const minT = available[0].timestamp;
    const maxT = available[available.length - 1].timestamp || minT + 1;
    const timeWidth = Math.max(1, maxT-minT);
    for (const {key, color} of fields) {
      ctx.strokeStyle = cssColor(color, '#557b6a');
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      let started = false;
      for (const sample of available) {
        const v = Number(sample[key]);
        if (sample[key] == null || !Number.isFinite(v)) {
          started = false;
          continue;
        }
        const x = left + (sample.timestamp - minT) / timeWidth * pw;
        const y = top + (1-Math.min(maxVal, Math.max(0,v))/maxVal)*ph;
        if (!started) ctx.moveTo(x,y);
        else ctx.lineTo(x,y);
        started = true;
      }
      ctx.stroke();
    }
    ctx.fillStyle = text;
    const first = new Date(minT * 1000).toLocaleTimeString('pt-BR', {hour:'2-digit',minute:'2-digit'});
    const last = new Date(maxT * 1000).toLocaleTimeString('pt-BR', {hour:'2-digit',minute:'2-digit'});
    ctx.fillText(first, left, h-5);
    ctx.fillText(last, w-right-40, h-5);
  }

  function renderHistory(points) {
    const fields = [
      {key:'cpu', color:'--accent'},
      {key:'ram', color:'--success'},
      {key:'gpu', color:'--danger'}
    ];
    drawHistory(el('history-chart'), points, fields, 100, '%');
    drawHistory(el('history-temperature'), points,
      [{key:'cpu_temp',color:'--accent'}], 110, '°');
    feedback('history-feedback', points.length
      ? points.length + ' amostras locais carregadas.'
      : 'Ainda sem histórico. Aguarde as próximas amostras do ECHO.', Boolean(points.length));
  }
  async function loadHistory() {
    el('history-refresh').disabled = true;
    try {
      const hours = ['1','6','24'].includes(el('history-hours').value)
        ? el('history-hours').value : '6';
      const result = await api('/api/history?hours=' + hours);
      lastHistory = Array.isArray(result.points) ? result.points : [];
      renderHistory(lastHistory);
    } catch (error) {
      feedback('history-feedback', error.message);
      if (error.status === 401) showLogin();
    } finally {
      el('history-refresh').disabled = false;
    }
  }
  el('history-hours').addEventListener('change', loadHistory);
  el('history-refresh').addEventListener('click', loadHistory);

  // Ações programadas são one-shot e desaparecem após reiniciar o servidor.
  function localTimeInput(date) {
    const pad = v => String(v).padStart(2,'0');
    return date.getFullYear() + '-' + pad(date.getMonth()+1) + '-' +
      pad(date.getDate()) + 'T' + pad(date.getHours()) + ':' + pad(date.getMinutes());
  }
  el('schedule-when').value = localTimeInput(new Date(Date.now()+30*60*1000));
  async function refreshSchedule() {
    try {
      const item = await api('/api/schedule');
      el('schedule-cancel').disabled = !item.active || !isSecurePanel;
      el('schedule-create').disabled = Boolean(item.active) || !isSecurePanel;
      el('schedule-status').textContent = item.active
        ? 'Programado: ' + ({
          shutdown:'Desligar', suspend:'Suspender', routine:'Abrir rotina'
        }[item.action] || item.action) + ' às ' +
          new Date(item.run_at*1000).toLocaleString('pt-BR')
        : 'Sem agendamento ativo. O servidor não preserva agendamentos após reiniciar.';
    } catch (error) {
      feedback('schedule-feedback', error.message);
      if (error.status === 401) showLogin();
    }
  }
  el('schedule-create').addEventListener('click', async () => {
    if (!inHttps()) return;
    const selected = el('schedule-action').value;
    const when = el('schedule-when').value;
    if (!when) {
      feedback('schedule-feedback','Selecione data e horário.');
      return;
    }
    const action = ['study','leisure'].includes(selected) ? 'routine' : selected;
    const apps = action === 'routine' ? routineChoices[selected] || [] : [];
    if (action === 'routine' && !apps.length) {
      feedback('schedule-feedback','Configure ao menos um programa na rotina.');
      return;
    }
    const label = el('schedule-action').selectedOptions[0]?.textContent || selected;
    if (!await confirmAction({
      title: 'Agendar ' + label + '?',
      message: 'O ECHO executará essa ação no horário configurado, mesmo com o iPhone fechado, ' +
        'desde que o PC Control LAN continue aberto. Salve documentos antes de agendar desligamento.',
      button: 'Confirmar agendamento'
    })) return;
    el('schedule-create').disabled = true;
    try {
      await api('/api/schedule', {
        method: 'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({when,action,apps})
      });
      feedback('schedule-feedback','Agendamento criado.',true);
      await refreshSchedule();
    } catch (error) {
      feedback('schedule-feedback',error.message);
      if (error.status === 401) showLogin();
      await refreshSchedule();
    }
  });
  el('schedule-cancel').addEventListener('click', async () => {
    if (!inHttps()) return;
    if (!await confirmAction({
      title:'Cancelar agendamento?',
      message:'O ECHO não executará a ação programada se ela ainda não tiver começado.',
      button:'Cancelar programação'
    })) return;
    try {
      const result=await api('/api/schedule',{method:'DELETE'});
      feedback('schedule-feedback',result.message,true);
      await refreshSchedule();
    } catch(error) {
      feedback('schedule-feedback',error.message);
      await refreshSchedule();
    }
  });

  function renderAlerts() {
    const warnings = [];
    const temp = Number(lastAdvanced?.cpu_temperature_c);
    if (lastAdvanced?.cpu_temperature_c != null &&
        temp >= alertSettings.cpu) {
      warnings.push('CPU: ' + formatNumber(temp) + ' °C (limite ' + alertSettings.cpu + ' °C)');
    }
    const gpu = Number(lastAdvanced?.gpu?.temperature_c);
    if (lastAdvanced?.gpu?.temperature_c != null &&
        gpu >= alertSettings.gpu) {
      warnings.push('GPU: ' + formatNumber(gpu) + ' °C (limite ' + alertSettings.gpu + ' °C)');
    }
    for (const drive of driveCache) {
      if (Number(drive.used_percent) >= alertSettings.disk) {
        warnings.push('Disco ' + drive.drive + ': ' +
          formatNumber(drive.used_percent) + '% em uso');
      }
    }
    const holder=el('alerts-list');
    if (!warnings.length) {
      holder.textContent='Nenhum limite ultrapassado nos dados consultados.';
      holder.classList.remove('has-warning');
    } else {
      holder.replaceChildren(...warnings.map(message=>{
        const p=document.createElement('p');
        p.textContent=message;
        return p;
      }));
      holder.classList.add('has-warning');
    }
  }
  el('alerts-save').addEventListener('click',()=>{
    const thresholds = {
      cpu:Number(el('alerts-cpu').value), gpu:Number(el('alerts-gpu').value),
      disk:Number(el('alerts-disk').value)
    };
    if (Object.entries(thresholds).some(([key,value])=>
      !Number.isFinite(value) || value<50 || value>(key==='disk'?100:110))) {
      el('alerts-list').textContent='Informe limites válidos entre 50 e 110 °C ou 50 e 100%.';
      return;
    }
    alertSettings=thresholds;
    try {localStorage.setItem(alertKey,JSON.stringify(thresholds));}
    catch (_) { /* Armazenamento opcional. */ }
    renderAlerts();
  });
  async function refreshAlerts() {
    try {
      const [advanced,storage]=await Promise.all([
        api('/api/advanced-status'),api('/api/storage')
      ]);
      lastAdvanced=advanced;
      driveCache=Array.isArray(storage.drives)?storage.drives:[];
      renderAlerts();
    } catch(error) {
      el('alerts-list').textContent='Não foi possível verificar: '+error.message;
    }
  }
  el('alerts-check').addEventListener('click',refreshAlerts);

  // Gaming: informações sob demanda e abertura por IDs de jogos já aprovados.
  function renderGames() {
    const holder=el('gaming-games');
    const games=appsCatalog.filter(app=>app.available && app.category==='Jogos');
    if (!games.length) {
      holder.textContent='Nenhum launcher ou jogo autorizado detectado no ECHO.';
      return;
    }
    holder.replaceChildren(...games.map(app=>{
      const button=document.createElement('button');
      button.type='button';
      button.className='gaming-game';
      button.disabled=!isSecurePanel;
      const monogram=document.createElement('span');
      monogram.className='app-monogram';
      monogram.textContent=APP_SYMBOLS[app.id]||'🎮';
      const label=document.createElement('span');
      label.textContent=app.name;
      button.append(monogram,label);
      button.addEventListener('click',async()=>{
        if (!await confirmAction({
          title:'Abrir '+app.name+'?',
          message:'Iniciar este programa autorizado no ECHO?',
          button:'Abrir programa'
        })) return;
        button.disabled=true;
        try{
          const result=await api('/api/apps/'+encodeURIComponent(app.id)+'/launch',{method:'POST'});
          feedback('gaming-feedback',result.message,true);
        }catch(error){
          feedback('gaming-feedback',error.message);
          if(error.status===401)showLogin();
        }finally{button.disabled=!isSecurePanel;}
      });
      return button;
    }));
  }
  async function refreshGaming() {
    el('gaming-refresh').disabled=true;
    try {
      const [status,advanced]=await Promise.all([
        api('/api/status'),api('/api/advanced-status')
      ]);
      el('gaming-cpu').textContent=formatNumber(status.cpu_percent)+'%';
      el('gaming-ram').textContent=formatNumber(status.memory_percent)+'%';
      el('gaming-gpu').textContent=advanced.gpu?.utilization_percent==null
        ? '—' : formatNumber(advanced.gpu.utilization_percent)+'%';
      el('gaming-temp').textContent=advanced.cpu_temperature_c==null
        ? '—' : formatNumber(advanced.cpu_temperature_c)+' °C';
      el('gaming-gpu-temp').textContent=advanced.gpu?.temperature_c==null
        ? '—' : formatNumber(advanced.gpu.temperature_c)+' °C';
      lastAdvanced=advanced;
      feedback('gaming-feedback','Dados atualizados.',true);
    }catch(error){
      feedback('gaming-feedback',error.message);
      if(error.status===401)showLogin();
    }finally{el('gaming-refresh').disabled=false;}
  }
  el('gaming-refresh').addEventListener('click',refreshGaming);
  el('gaming-leisure').addEventListener('click',()=>{
    if(typeof runRoutine==='function')runRoutine('leisure');
  });

  // Consultas espaçadas apenas enquanto a aba correspondente está visível.
  // Não cria monitoramento do iPhone em segundo plano nem notificações push.
  setInterval(() => {
    if (dashboard.hidden) return;
    if (currentSection === 'tools') refreshAlerts();
    else if (currentSection === 'gaming') refreshGaming();
  }, 30000);

  window.PCControlExtra={
    onTab(section){
      if(section!=='tools')clearScreenshot();
      if(section==='tools'){
        loadStorage();
        loadHistory();
        refreshSchedule();
        checkScreenshotFeature();
        refreshAlerts();
      }else if(section==='gaming'){
        renderGames();
        refreshGaming();
      }
    },
    onCatalog(){renderGames();},
    onLogout(){clearScreenshot();}
  };
})();
