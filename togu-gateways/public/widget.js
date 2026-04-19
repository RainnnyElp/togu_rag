(function () {
  const config = window.TOGU_CHAT_CONFIG || {};
  const apiBaseUrl = config.apiBaseUrl || '/api';
  const storageKey = config.storageKey || 'togu-widget-state-v1';
  const brand = config.accentColor || '#1d4ed8';

  const state = {
    open: false,
    unread: 0,
    sending: false,
    sessionId: null,
    history: [],
    quickActions: config.quickActions || ['Поступление', 'Контакты', 'Стоимость'],
    persistHistory: config.persistHistory !== false
  };

  function loadState() {
    if (!state.persistHistory) return;
    try {
      const raw = localStorage.getItem(storageKey);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      state.sessionId = parsed.sessionId || null;
      state.history = Array.isArray(parsed.history) ? parsed.history : [];
    } catch (_err) {
      /* ignore */
    }
  }

  function saveState() {
    if (!state.persistHistory) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify({ sessionId: state.sessionId, history: state.history.slice(-30) }));
    } catch (_err) {
      /* ignore */
    }
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  function formatTime(iso) {
    const date = iso ? new Date(iso) : new Date();
    return date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
  }

  function injectStyles() {
    if (document.getElementById('togu-widget-css')) return;
    const link = document.createElement('link');
    link.id = 'togu-widget-css';
    link.rel = 'stylesheet';
    link.href = (config.assetsBaseUrl || '') + '/widget.css';
    if (!config.assetsBaseUrl) link.href = '/widget.css';
    document.head.appendChild(link);
  }

  function createRoot() {
    const root = document.createElement('div');
    root.className = 'togu-chat-root';
    root.style.setProperty('--togu-brand', brand);
    document.body.appendChild(root);
    return root;
  }

  function renderStartCard() {
    return `
      <section class="togu-chat-start">
        <h3 class="togu-chat-start-title">${escapeHtml(config.title || 'Помощник ТОГУ')}</h3>
        <p class="togu-chat-start-text">${escapeHtml(config.welcomeMessage || 'Здравствуйте! Задайте вопрос о поступлении, программах, общежитии или контактах.')}</p>
        <div class="togu-quick-actions">
          ${state.quickActions.map((label) => `<button class="togu-chip" type="button" data-action="quick" data-value="${escapeHtml(label)}">${escapeHtml(label)}</button>`).join('')}
        </div>
      </section>
    `;
  }

  function renderMessages() {
    return state.history
      .map((item) => {
        const roleClass = item.role === 'user' ? 'user' : 'assistant';
        const cardsHtml = Array.isArray(item.cards) && item.cards.length
          ? `<div class="togu-cards">${item.cards
              .map((card) => `
                <div class="togu-info-card">
                  <div class="togu-info-card-title">${escapeHtml(card.title || '')}</div>
                  ${(card.lines || []).map((line) => `<div class="togu-info-card-line">${escapeHtml(line)}</div>`).join('')}
                </div>
              `)
              .join('')}</div>`
          : '';
        const sourcesHtml = Array.isArray(item.sources) && item.sources.length
          ? `<div class="togu-sources">${item.sources
              .map((source) => `
                <button class="togu-source" type="button" data-action="quick" data-value="Расскажите подробнее про: ${escapeHtml(source.title)}">
                  <div class="togu-source-title">${escapeHtml(source.title || 'Источник')}</div>
                  <div class="togu-source-label">${escapeHtml(source.label || source.url || '')}</div>
                </button>
              `)
              .join('')}</div>`
          : '';
        const suggestionsHtml = Array.isArray(item.suggestions) && item.suggestions.length
          ? `<div class="togu-suggestions"><div class="togu-suggestion-row">${item.suggestions
              .map((s) => `<button class="togu-chip" type="button" data-action="quick" data-value="${escapeHtml(s)}">${escapeHtml(s)}</button>`)
              .join('')}</div></div>`
          : '';
        return `
          <div class="togu-message ${roleClass}">
            <div>
              <div class="togu-bubble">${escapeHtml(item.text)}</div>
              <div class="togu-meta">${item.role === 'assistant' ? 'Помощник' : 'Вы'} · ${formatTime(item.at)}</div>
              ${roleClass === 'assistant' ? cardsHtml + sourcesHtml + suggestionsHtml : ''}
            </div>
          </div>
        `;
      })
      .join('');
  }

  function renderTyping() {
    if (!state.sending) return '';
    return `
      <div class="togu-message assistant">
        <div>
          <div class="togu-bubble">
            <span class="togu-typing">
              <span class="togu-dot"></span>
              <span class="togu-dot"></span>
              <span class="togu-dot"></span>
            </span>
          </div>
          <div class="togu-meta">Помощник · печатает...</div>
        </div>
      </div>
    `;
  }

  function render(root) {
    root.innerHTML = `
      <span class="togu-chat-unread" ${state.unread ? 'style="display:flex"' : ''}>${state.unread || ''}</span>
      <button class="togu-chat-launcher" type="button" aria-label="Открыть чат">💬</button>
      <section class="togu-chat-window ${state.open ? 'is-open' : ''}" aria-live="polite">
        <header class="togu-chat-header">
          <div class="togu-chat-header-row">
            <div>
              <h2 class="togu-chat-title">${escapeHtml(config.title || 'Помощник ТОГУ')}</h2>
              <p class="togu-chat-subtitle">${escapeHtml(config.subtitle || 'Онлайн · demo mode')}</p>
            </div>
            <div class="togu-chat-controls">
              <button class="togu-chat-control" type="button" data-action="reset" title="Сбросить">↺</button>
              <button class="togu-chat-control" type="button" data-action="close" title="Свернуть">×</button>
            </div>
          </div>
        </header>
        <div class="togu-chat-body">
          ${state.history.length ? '' : renderStartCard()}
          ${renderMessages()}
          ${renderTyping()}
        </div>
        <footer class="togu-composer">
          <form class="togu-form">
            <textarea class="togu-input" rows="1" placeholder="Напишите вопрос..." maxlength="1500"></textarea>
            <button class="togu-submit" type="submit" ${state.sending ? 'disabled' : ''}>➜</button>
          </form>
          <div class="togu-helper-row">
            <span>Enter — отправить, Shift+Enter — новая строка</span>
            <button class="togu-link-button" type="button" data-action="quick" data-value="Контакты">Быстрый пример</button>
          </div>
        </footer>
      </section>
    `;

    const body = root.querySelector('.togu-chat-body');
    if (body) body.scrollTop = body.scrollHeight;

    root.querySelector('.togu-chat-launcher').onclick = () => {
      state.open = !state.open;
      if (state.open) state.unread = 0;
      render(root);
    };

    root.querySelectorAll('[data-action="close"]').forEach((button) => {
      button.onclick = () => {
        state.open = false;
        render(root);
      };
    });

    root.querySelectorAll('[data-action="reset"]').forEach((button) => {
      button.onclick = async () => {
        if (state.sessionId) {
          await fetch(`${apiBaseUrl}/reset`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sessionId: state.sessionId })
          }).catch(() => {});
        }
        state.sessionId = null;
        state.history = [];
        saveState();
        render(root);
      };
    });

    root.querySelectorAll('[data-action="quick"]').forEach((button) => {
      button.onclick = () => sendMessage(button.dataset.value || '', root);
    });

    const form = root.querySelector('.togu-form');
    const input = root.querySelector('.togu-input');
    if (input) {
      input.addEventListener('input', () => {
        input.style.height = 'auto';
        input.style.height = `${Math.min(input.scrollHeight, 112)}px`;
      });
      input.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && !event.shiftKey) {
          event.preventDefault();
          form.requestSubmit();
        }
      });
      if (state.open) {
        setTimeout(() => input.focus(), 30);
      }
    }
    form.onsubmit = (event) => {
      event.preventDefault();
      sendMessage(input.value, root);
    };
  }

  async function sendMessage(rawText, root) {
    const text = String(rawText || '').trim();
    if (!text || state.sending) return;

    state.history.push({ role: 'user', text, at: new Date().toISOString() });
    state.sending = true;
    state.open = true;
    saveState();
    render(root);

    try {
      const response = await fetch(`${apiBaseUrl}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          sessionId: state.sessionId,
          channel: 'web_stream',
          user: { page: window.location.href, userAgent: navigator.userAgent }
        })
      });

      // Prepare AI message bubble
      const aiMessage = {
        role: 'assistant',
        text: '',
        at: new Date().toISOString(),
        sources: [],
        suggestions: [],
        cards: []
      };
      state.history.push(aiMessage);
      
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      state.sending = false; // Hide typing indicator
      
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop(); // keep last incomplete part
        
        for (const line of lines) {
           if (line.startsWith('data: ')) {
               const dataStr = line.slice(6);
               if (dataStr === '[DONE]') continue;
               try {
                   const data = JSON.parse(dataStr);
                   if (data.sessionId) state.sessionId = data.sessionId;
                   if (data.sources) aiMessage.sources = data.sources;
                   if (data.suggestions) aiMessage.suggestions = data.suggestions;
                   if (data.chunk) aiMessage.text += data.chunk;
                   if (data.reply) aiMessage.text = data.reply; // non-streaming fallback
                   render(root);
               } catch (e) {
                   // ignoring partial json errors
               }
           }
        }
      }
      
      if (!state.open) state.unread += 1;
    } catch (_err) {
      state.history.push({
        role: 'assistant',
        text: 'Не удалось связаться с backend API. Проверьте, что сервер запущен.',
        at: new Date().toISOString(),
        sources: [],
        suggestions: ['Повторить', 'Контакты']
      });
    } finally {
      state.sending = false;
      saveState();
      render(root);
    }
  }

  function boot() {
    injectStyles();
    loadState();
    const root = createRoot();
    render(root);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
