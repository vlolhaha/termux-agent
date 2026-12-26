(() => {
  'use strict';

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
  const icon = (name, cls = '') => `<svg class="${cls}"><use href="#i-${name}"/></svg>`;
  const fmtNum = (n) => n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k' : String(n || 0);
  const fmtInt = (n) => Number(n || 0).toLocaleString();

  /* ------------------------------------------------------------- i18n */
  const I18N = {
    vi: {
      newChat: 'Cuộc trò chuyện mới', searchChats: 'Tìm chat', yourChats: 'Chat của bạn',
      toolsSkills: 'Công cụ & skill', settings: 'Cài đặt', emptyTitle: 'Bạn cần hỗ trợ gì?',
      emptySub: 'Hỏi bất cứ điều gì, chạy tool, nạp skill hoặc gõ <code>/</code> để xem lệnh.',
      sugExplore: 'Khám phá workspace này', sugCode: 'Viết script Python', sugSkills: 'Liệt kê skill',
      jumpLatest: 'Cuối chat', askPlaceholder: 'Hỏi bất cứ điều gì',
      composerHint: 'Agent có thể chạy tool · gõ <code>/</code> để xem lệnh · dữ liệu lưu tại <code>./session</code>',
      uploadFiles: 'Tải file lên', uploadImage: 'Tải ảnh lên', chooseModel: 'Chọn model',
      tabGeneral: 'Tổng quan', tabProviders: 'Nhà cung cấp', tabEndpoints: 'Endpoint', tabRules: 'Quy tắc (AGENTS.md)',
      tabAddons: 'Skill & MCP', tabHistory: 'Lịch sử chat', tabStats: 'Thống kê token',
      secModel: 'Model & kết nối', activeEndpoint: 'Endpoint đang dùng',
      modelSearchLabel: 'Model (tìm và chọn từ danh sách API)', searchModels: 'Tìm model…', reload: 'Tải lại',
      currentModel: 'Đang dùng:', displayName: 'Tên hiển thị', temperature: 'Temperature', maxTokens: 'Max tokens',
      thinkingLevel: 'Mức suy nghĩ', workspace: 'Thư mục workspace', testConnection: 'Kiểm tra kết nối',
      secLanguage: 'Ngôn ngữ', uiLang: 'Ngôn ngữ giao diện', replyLang: 'Ngôn ngữ model trả lời',
      secAppearance: 'Giao diện', theme: 'Chủ đề', chatBackground: 'Hình nền chat',
      secPrompt: 'System prompt thêm', extraPromptPh: 'Hướng dẫn thêm...',
      secProviders: 'Kết nối nhà cung cấp', secAddEndpoint: 'Thêm / sửa endpoint',
      epName: 'Tên', epType: 'Loại', epModel: 'Model mặc định', saveEndpoint: 'Lưu endpoint', newEndpoint: 'Endpoint mới',
      secEndpointList: 'Các endpoint đã lưu (dùng được tất cả)',
      secRules: 'Quy tắc / AGENTS.md', ruleScope: 'Phạm vi', ruleName: 'Tên file', ruleContent: 'Nội dung',
      saveRule: 'Lưu quy tắc', newRule: 'Quy tắc mới', secRuleList: 'File quy tắc',
      secSkillsAdd: 'Thêm / sửa skill (SKILL.md)', skillName: 'Tên skill', skillDesc: 'Mô tả', skillContent: 'Hướng dẫn (Markdown)',
      saveSkill: 'Lưu skill', newSkill: 'Skill mới', secMcpAdd: 'Thêm MCP server', mcpName: 'Tên server', saveMcp: 'Lưu MCP server',
      secHistory: 'Xuất / nhập lịch sử chat', historyHint: 'Xuất sẽ lưu toàn bộ chat thành file JSON. Nhập sẽ thêm chat từ file đã xuất.',
      exportAll: 'Xuất tất cả chat', exportCurrent: 'Xuất chat hiện tại', importChats: 'Nhập chat',
      secAboutData: 'Dữ liệu', dataHint: 'Chat lưu trong <code>./session</code>. File tải lên ở <code>./upload</code>. Ảnh nền ở <code>./background</code>.',
      saveSettings: 'Lưu cài đặt', connectProvider: 'Kết nối nhà cung cấp',
      connectHint: 'Đăng nhập xong, model mặc định được chọn tự động. Đổi model bằng <code>/models</code>.',
      statsAll: 'Tất cả chat', statsCurrent: 'Chat hiện tại', toolsTitle: 'Công cụ & tích hợp',
      tabTools: 'Tool', tabSkills: 'Skill', tabPlugins: 'Plugin', tabMcp: 'MCP', reloadAll: 'Tải lại tất cả', activity: 'Hoạt động',
      loginBrowser: 'Đăng nhập bằng trình duyệt', loginDevice: 'Dùng mã thiết bị', connect: 'Kết nối', disconnect: 'Ngắt',
      connected: 'đang dùng', load: 'Đang tải…', current: 'hiện tại', use: 'Dùng', edit: 'Sửa', del: 'Xoá',
      add: 'Thêm', save: 'Lưu', cancel: 'Huỷ', close: 'Đóng',
      subagents: 'Subagent', view: 'Xem', stop: 'Dừng', retry: 'Tải lại',
    },
    en: {
      newChat: 'New chat', searchChats: 'Search chats', yourChats: 'Your chats',
      toolsSkills: 'Tools & skills', settings: 'Settings', emptyTitle: 'What can I help with?',
      emptySub: 'Ask anything, run tools, load a skill or type <code>/</code> for commands.',
      sugExplore: 'Explore this workspace', sugCode: 'Write a Python script', sugSkills: 'List skills',
      jumpLatest: 'Latest', askPlaceholder: 'Ask anything',
      composerHint: 'Agent can run tools · type <code>/</code> for commands · data saved in <code>./session</code>',
      uploadFiles: 'Upload files', uploadImage: 'Upload image', chooseModel: 'Choose model',
      tabGeneral: 'General', tabProviders: 'Providers', tabEndpoints: 'Endpoints', tabRules: 'Rules (AGENTS.md)',
      tabAddons: 'Skills & MCP', tabHistory: 'Chat history', tabStats: 'Token stats',
      secModel: 'Model & connection', activeEndpoint: 'Active endpoint',
      modelSearchLabel: 'Model (search and pick from the API list)', searchModels: 'Search models…', reload: 'Reload',
      currentModel: 'Current:', displayName: 'Display name', temperature: 'Temperature', maxTokens: 'Max tokens',
      thinkingLevel: 'Thinking level', workspace: 'Workspace directory', testConnection: 'Test connection',
      secLanguage: 'Language', uiLang: 'Interface language', replyLang: 'Model reply language',
      secAppearance: 'Appearance', theme: 'Theme', chatBackground: 'Chat background',
      secPrompt: 'Extra system prompt', extraPromptPh: 'Additional instructions...',
      secProviders: 'Connect a provider', secAddEndpoint: 'Add / edit endpoint',
      epName: 'Name', epType: 'Type', epModel: 'Default model', saveEndpoint: 'Save endpoint', newEndpoint: 'New endpoint',
      secEndpointList: 'Saved endpoints (all are usable)',
      secRules: 'Rules / AGENTS.md', ruleScope: 'Scope', ruleName: 'File name', ruleContent: 'Content',
      saveRule: 'Save rule', newRule: 'New rule', secRuleList: 'Rule files',
      secSkillsAdd: 'Add / edit skill (SKILL.md)', skillName: 'Skill name', skillDesc: 'Description', skillContent: 'Instructions (Markdown)',
      saveSkill: 'Save skill', newSkill: 'New skill', secMcpAdd: 'Add MCP server', mcpName: 'Server name', saveMcp: 'Save MCP server',
      secHistory: 'Export / import chat history', historyHint: 'Export saves every chat as a JSON file. Import adds chats from an exported file.',
      exportAll: 'Export all chats', exportCurrent: 'Export current chat', importChats: 'Import chats',
      secAboutData: 'Data', dataHint: 'Chats are saved in <code>./session</code>. Uploaded files are in <code>./upload</code>. Background images are in <code>./background</code>.',
      saveSettings: 'Save settings', connectProvider: 'Connect a provider',
      connectHint: 'After login, the default model is selected automatically. Change the model with <code>/models</code>.',
      statsAll: 'All chats', statsCurrent: 'Current chat', toolsTitle: 'Tools & integrations',
      tabTools: 'Tools', tabSkills: 'Skills', tabPlugins: 'Plugins', tabMcp: 'MCP', reloadAll: 'Reload all', activity: 'Activity',
      loginBrowser: 'Sign in with browser', loginDevice: 'Use device code', connect: 'Connect', disconnect: 'Disconnect',
      connected: 'active', load: 'Loading…', current: 'current', use: 'Use', edit: 'Edit', del: 'Delete',
      add: 'Add', save: 'Save', cancel: 'Cancel', close: 'Close',
      subagents: 'Subagents', view: 'View', stop: 'Stop', retry: 'Reload',
    },
  };
  function t(key, fallback = '') {
    const lang = (state && state.config && state.config.ui_lang) || 'vi';
    return (I18N[lang] && I18N[lang][key]) || I18N.vi[key] || fallback || key;
  }
  function applyI18n() {
    const lang = (state.config.ui_lang === 'en') ? 'en' : 'vi';
    document.documentElement.lang = lang;
    $$('[data-i18n]').forEach((el) => { const key = el.dataset.i18n; if (I18N[lang][key]) el.innerHTML = I18N[lang][key]; });
    $$('[data-i18n-ph]').forEach((el) => { const key = el.dataset.i18nPh; if (I18N[lang][key]) el.placeholder = I18N[lang][key]; });
  }

  /* ------------------------------------------------------- fuzzy matching */
  // Score a query against a target string; higher is better, 0 means no match.
  function fuzzyScore(target, query) {
    const text = String(target || '').toLowerCase();
    const q = String(query || '').toLowerCase().trim();
    if (!q) return 1;
    if (text === q) return 1000;
    if (text.startsWith(q)) return 900 - Math.min(text.length, 80);
    const wordStart = new RegExp('(^|[^a-z0-9])' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).test(text);
    if (wordStart) return 800 - Math.min(text.length, 80);
    const at = text.indexOf(q);
    if (at >= 0) return 700 - at - Math.min(text.length, 80) * 0.2;
    // subsequence match: every query char appears in order
    let pos = 0, gaps = 0, first = -1, last = -1;
    for (const ch of q) {
      const found = text.indexOf(ch, pos);
      if (found < 0) return 0;
      if (first < 0) first = found;
      gaps += found - pos;
      last = found;
      pos = found + 1;
    }
    const span = last - first + 1;
    const density = q.length / Math.max(span, 1);
    return 300 + density * 200 - gaps * 2 - Math.min(text.length, 120) * 0.1;
  }
  function rankBySearch(items, query, textOf) {
    const q = String(query || '').trim();
    if (!q) return items.slice();
    return items.map((item) => ({ item, score: fuzzyScore(textOf(item), q) }))
      .filter((row) => row.score > 0)
      .sort((a, b) => b.score - a.score || String(textOf(a.item)).localeCompare(String(textOf(b.item))))
      .map((row) => row.item);
  }

  const THINKING_LEVELS = ['minimal', 'low', 'medium', 'high', 'xhigh'];
  const THINKING_DESC = {
    minimal: { vi: 'Gần như không suy nghĩ, trả lời nhanh', en: 'Almost no thinking, fastest replies' },
    low: { vi: 'Suy nghĩ ít, nhanh', en: 'Light thinking, fast' },
    medium: { vi: 'Cân bằng (mặc định)', en: 'Balanced (default)' },
    high: { vi: 'Suy nghĩ sâu hơn', en: 'Deeper reasoning' },
    xhigh: { vi: 'Suy nghĩ tối đa', en: 'Maximum reasoning' },
  };
  function supportsThinking(model, provider) {
    const m = String(model || '').toLowerCase();
    if (provider === 'openai-codex') return true;
    return /(^|[/\-_])(o1|o3|o4|gpt-5|codex|deepseek-r1|deepseek-reasoner|qwq|qwen3|claude.*(thinking|opus|sonnet)|gemini-2\.5|gemini-3|grok-[34]|kimi-k2-thinking|magistral)/.test(m) || /thinking|reasoning/.test(m);
  }

  function isMobileDevice() {
    const ua = navigator.userAgent || '';
    if (/Android|iPhone|iPad|iPod|Mobile|Windows Phone|Opera Mini/i.test(ua)) return true;
    // iPadOS reports Macintosh but exposes touch points.
    if (/Macintosh/i.test(ua) && (navigator.maxTouchPoints || 0) > 1) return true;
    const coarse = window.matchMedia?.('(pointer: coarse)').matches;
    const fine = window.matchMedia?.('(pointer: fine)').matches;
    return Boolean(coarse && !fine);
  }

  const state = {
    config: {}, sessions: [], session: null, commands: [],
    busy: false, controller: null, pendingFiles: [],
    slashItems: [], slashIndex: 0, slashOpen: false,
    live: null, liveRaw: '', liveThought: '', toolCards: new Map(),
    currentToolsTab: 'tools', languages: [], modelGroups: [], pickerMode: 'chat',
    thinkingCb: null, settingsTab: 'general', statsMode: 'all',
    subagents: [], subagentsSig: '', subagentTimer: null, agentsPollTimer: null,
  };

  /* ------------------------------------------------------------------ API */
  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    });
    let data = {};
    try { data = await res.json(); } catch (_) { /* empty */ }
    if (!res.ok || data.ok === false) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  let toastTimer;
  function toast(message, ms = 2600) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add('hidden'), ms);
  }

  /* ------------------------------------------------------------- markdown */
  function renderMarkdown(src) {
    const stash = [];
    let work = String(src || '').replace(/```([^\n]*)\n([\s\S]*?)```/g, (_m, lang, code) => {
      const key = `\u0001${stash.length}\u0001`;
      stash.push(`<pre><span class="lang">${esc(lang.trim())}</span><code>${esc(code.replace(/\n$/, ''))}</code></pre>`);
      return '\n' + key + '\n';
    });
    const lines = esc(work).split('\n');
    const inline = (s) => {
      s = s.replace(/`([^`]+)`/g, (_m, code) => {
        const key = `\u0001${stash.length}\u0001`;
        stash.push(`<code>${code}</code>`);
        return key;
      });
      s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_m, label, href) => {
        const safe = /^(https?:|mailto:|#|\/)/i.test(href) ? href : '#';
        return `<a href="${safe}" target="_blank" rel="noreferrer">${label}</a>`;
      });
      s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
      s = s.replace(/~~([^~]+)~~/g, '<del>$1</del>');
      return s;
    };
    const out = [];
    let mode = null;
    let buf = [];
    const flush = () => {
      if (mode === 'ul') out.push('<ul>' + buf.map((x) => `<li>${inline(x)}</li>`).join('') + '</ul>');
      else if (mode === 'ol') out.push('<ol>' + buf.map((x) => `<li>${inline(x)}</li>`).join('') + '</ol>');
      else if (mode === 'quote') out.push('<blockquote>' + buf.map(inline).join('<br>') + '</blockquote>');
      else if (mode === 'p') out.push('<p>' + buf.map(inline).join('<br>') + '</p>');
      mode = null;
      buf = [];
    };
    for (const raw of lines) {
      const line = raw.replace(/\s+$/, '');
      const stashMatch = line.match(/^\u0001(\d+)\u0001$/);
      if (stashMatch) { flush(); out.push(stash[Number(stashMatch[1])]); continue; }
      const heading = line.match(/^(#{1,3})\s+(.*)$/);
      if (heading) { flush(); const level = heading[1].length; out.push(`<h${level}>${inline(heading[2])}</h${level}>`); continue; }
      if (/^\s*[-*+]\s+/.test(line)) {
        if (mode !== 'ul') { flush(); mode = 'ul'; }
        buf.push(line.replace(/^\s*[-*+]\s+/, ''));
        continue;
      }
      if (/^\s*\d+\.\s+/.test(line)) {
        if (mode !== 'ol') { flush(); mode = 'ol'; }
        buf.push(line.replace(/^\s*\d+\.\s+/, ''));
        continue;
      }
      if (/^&gt;\s?/.test(line)) {
        if (mode !== 'quote') { flush(); mode = 'quote'; }
        buf.push(line.replace(/^&gt;\s?/, ''));
        continue;
      }
      if (/^(---+|\*\*\*+)$/.test(line)) { flush(); out.push('<hr>'); continue; }
      if (!line.trim()) { flush(); continue; }
      if (mode && mode !== 'p') flush();
      mode = 'p';
      buf.push(line);
    }
    flush();
    return out.join('\n').replace(/\u0001(\d+)\u0001/g, (_m, i) => stash[Number(i)] || '');
  }

  /* -------------------------------------------------------------- sessions */
  async function loadSessions() {
    const data = await api('/api/sessions');
    state.sessions = data.sessions || [];
    renderSessionList();
  }

  function renderSessionList() {
    const query = $('#searchInput').value.trim().toLowerCase();
    const list = $('#chatList');
    list.innerHTML = '';
    state.sessions.filter((s) => !query || (s.title || '').toLowerCase().includes(query)).forEach((s) => {
      const el = document.createElement('div');
      el.className = 'chat-item' + (state.session && s.id === state.session.id ? ' active' : '');
      el.innerHTML = `<svg style="width:16px;height:16px;color:var(--faint)"><use href="#i-bolt"/></svg>
        <span class="chat-title">${esc(s.title || 'New chat')}</span>
        <button class="icon-btn delete-chat" title="Delete chat">${icon('trash')}</button>`;
      el.addEventListener('click', () => loadSession(s.id));
      el.querySelector('.delete-chat').addEventListener('click', async (e) => {
        e.stopPropagation();
        if (!confirm('Xoá session này?')) return;
        await api('/api/session/' + s.id, { method: 'DELETE' });
        if (state.session && state.session.id === s.id) state.session = null;
        await loadSessions();
        if (!state.session) await newChat(false);
        toast('Đã xoá session');
      });
      list.appendChild(el);
    });
  }

  function stopAgent(silent = false) {
    const controller = state.controller;
    if (!controller) return;
    const sessionId = state.session?.id;
    state.controller = null;
    state.busy = false;
    controller.abort();
    updateSendButton();
    // Also cancel the generation server-side so the old chat really stops.
    if (sessionId) {
      fetch('/api/stop', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId }),
        keepalive: true,
      }).catch(() => {});
    }
    if (!silent) toast('Đã dừng agent');
  }

  async function newChat(select = true) {
    stopAgent(true);
    const data = await api('/api/session/new', {
      method: 'POST',
      body: JSON.stringify({ title: 'New chat' }),
    });
    state.session = data.session;
    state.sessions.unshift(data.session);
    renderSessionList();
    if (select) renderMessages();
    return data.session;
  }

  async function loadSession(id) {
    // Only one agent runs at a time: switching chats stops the previous one and
    // resets the composer button for the newly selected session.
    if (!state.controller || state.session?.id !== id) stopAgent(true);
    const data = await api('/api/session/' + id);
    state.session = data.session;
    try {
      const list = await api('/api/sessions');
      state.sessions = list.sessions || [];
    } catch (_) { /* keep cached list */ }
    renderMessages();
    renderSessionList();
    refreshAgentsBadge();
    if (!$('#subagentsModal').classList.contains('hidden')) loadSubagents();
    closeSidebarOnMobile();
  }

  function closeSidebarOnMobile() {
    if (window.innerWidth <= 720) $('#app').classList.add('sidebar-closed');
  }

  /* --------------------------------------------------------------- render */
  function renderMessages() {
    const thread = $('#thread');
    thread.innerHTML = '';
    const session = state.session;
    if (!session || !session.messages || !session.messages.length) {
      thread.appendChild(buildEmpty());
    } else {
      session.messages.forEach((m) => thread.appendChild(renderStoredMessage(m)));
    }
    renderActivity(session ? session.activity || [] : []);
    updateTokenBadge(session ? session.totals : null);
    updateContextInfo();
    // Opening a chat must land at the newest message, even after images load.
    scrollBottom(true);
    requestAnimationFrame(() => scrollBottom(true));
    setTimeout(() => scrollBottom(true), 80);
    setTimeout(() => scrollBottom(true), 350);
    thread.querySelectorAll('img').forEach((img) => img.addEventListener('load', () => scrollBottom(true), { once: true }));
  }

  function updateContextInfo() {
    const el = $('#contextInfo');
    if (!el) return;
    const session = state.session;
    const msgs = (session && session.messages) || [];
    if (!msgs.length) { el.textContent = ''; return; }
    const chars = JSON.stringify(msgs).length;
    const estimate = Math.round(chars / 4);
    el.textContent = `Context ~${fmtNum(estimate)} tok · ${msgs.length} msg`;
  }

  function buildEmpty() {
    const el = document.createElement('div');
    el.className = 'empty';
    el.innerHTML = `<div class="empty-mark">${icon('spark')}</div>
      <h1>What can I help with?</h1>
      <p>Ask anything, run tools, load a skill or type <code>/</code> for commands.</p>
      <div class="suggestions">
        <button class="suggestion" data-text="Giải thích codebase này và liệt kê các tool có sẵn.">Explore this workspace</button>
        <button class="suggestion" data-text="Viết một script Python gửi request tới API và in ra số token.">Write a Python script</button>
        <button class="suggestion" data-text="Liệt kê các skill, plugin và MCP server đang có.">List integrations</button>
      </div>`;
    el.querySelectorAll('.suggestion').forEach((btn) => {
      btn.addEventListener('click', () => {
        $('#prompt').value = btn.dataset.text;
        $('#prompt').dispatchEvent(new Event('input'));
        $('#prompt').focus();
      });
    });
    return el;
  }

  function renderStoredMessage(m) {
    const wrap = document.createElement('div');
    if (m.role === 'user') {
      wrap.className = 'msg user';
      const files = (m.attachments || []).map((a) => {
        if (isImage(a) && a.url) {
          return `<button class="image-chip" type="button" data-preview="${esc(a.url)}"
                    data-name="${esc(a.name || '')}"><img src="${esc(a.url)}" alt="${esc(a.name || 'image')}"></button>`;
        }
        return `<span class="file-chip">${icon('file')}${esc(a.name || 'file')}</span>`;
      }).join('');
      wrap.innerHTML = `<div class="bubble">${esc(typeof m.content === 'string' ? m.content : JSON.stringify(m.content))}${files ? `<div class="files">${files}</div>` : ''}</div>`;
      wrap.querySelectorAll('[data-preview]').forEach((btn) => btn.addEventListener('click', () =>
        openLightbox(btn.dataset.preview, btn.dataset.name)));
      return wrap;
    }
    wrap.className = 'msg assistant';
    const thought = m.reasoning
      ? `<details class="thought"><summary>${icon('brain')}<span>Thought process</span></summary><div class="thought-body">${esc(m.reasoning)}</div></details>` : '';
    const tools = (m.tool_calls || []).map((call) => {
      const result = (m.tool_results || []).find((r) => r.id === call.id);
      const label = describeArgs(call.name, call.arguments);
      const status = call.status === 'error' ? 'error' : 'ok';
      return `<details class="tool-card ${status}"><summary>
          <span class="tool-dot"></span>${icon('terminal')}
          <span class="tool-name">${esc(call.name)}</span>
          <span class="tool-label">${esc(label)}</span>
          <span class="tool-meta">${call.duration_ms || 0}ms</span>
        </summary><pre>${esc(result ? result.content : JSON.stringify(call.arguments, null, 2))}</pre></details>`;
    }).join('');
    wrap.innerHTML = `<div class="msg-head"><span class="dot"></span><span>Assistant</span></div>
      ${thought}${tools}<div class="md">${renderMarkdown(m.content || '')}</div>
      <div class="msg-actions"><button title="Copy">${icon('copy')}</button><button title="Regenerate">${icon('refresh')}</button></div>`;
    wrap.querySelector('.msg-actions button').addEventListener('click', async () => {
      await navigator.clipboard.writeText(m.content || '');
      toast('Đã copy');
    });
    wrap.querySelectorAll('.msg-actions button')[1].addEventListener('click', () => {
      $('#prompt').value = 'Hãy trả lời lại câu trước, chi tiết hơn.';
      $('#prompt').dispatchEvent(new Event('input'));
      $('#prompt').focus();
    });
    return wrap;
  }

  function describeArgs(name, args) {
    if (args && typeof args === 'object') {
      for (const key of ['command', 'path', 'pattern', 'query', 'url', 'id', 'prompt', 'name']) {
        if (args[key]) return String(args[key]).replace(/\n/g, ' ').slice(0, 90);
      }
    }
    return name || '';
  }

  function createLiveMessage() {
    const wrap = document.createElement('div');
    wrap.className = 'msg assistant';
    wrap.dataset.phase = 'connecting';
    wrap.innerHTML = `<div class="msg-head"><span class="dot"></span><span>Assistant</span><span class="live-status">Đang kết nối…</span></div>
      <details class="thought hidden"><summary>${icon('brain')}<span>Thought process</span></summary><div class="thought-body"></div></details>
      <div class="tools"></div><div class="md cursor"></div>
      <div class="msg-actions"><button title="Copy">${icon('copy')}</button></div>`;
    return wrap;
  }

  /* ------------------------------------------------------------ transport */
  function scrollBottom(force = false) {
    const el = $('#scroll');
    const near = el.scrollHeight - el.scrollTop - el.clientHeight < 140;
    if (force || near) el.scrollTop = el.scrollHeight;
    updateJumpButton();
  }

  function updateJumpButton() {
    const el = $('#scroll');
    const btn = $('#jumpLatest');
    if (!el || !btn) return;
    const away = el.scrollHeight - el.scrollTop - el.clientHeight > 220;
    btn.classList.toggle('hidden', !away || !(state.session && state.session.messages && state.session.messages.length));
  }

  function jumpToLatest() {
    const el = $('#scroll');
    el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    updateJumpButton();
  }

  async function sendMessage(text, attachments = []) {
    if (state.busy) return;
    if (!state.session) await newChat(false);
    const sessionId = state.session.id;
    $('#thread').querySelector('.empty')?.remove();
    // Show the user's message right away; the server saves it while streaming.
    $('#thread').appendChild(renderStoredMessage({ role: 'user', content: text, attachments }));
    const live = createLiveMessage();
    $('#thread').appendChild(live);
    scrollBottom(true);
    state.live = live;
    state.liveRaw = '';
    state.liveThought = '';
    state.toolCards.clear();
    const controller = new AbortController();
    state.controller = controller;
    state.busy = true;
    updateSendButton();

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, text, attachments }),
        signal: controller.signal,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.error || `HTTP ${res.status}`);
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n\n')) >= 0) {
          const chunk = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          handleSSEChunk(chunk);
        }
      }
      if (buffer.trim()) handleSSEChunk(buffer);
    } catch (err) {
      if (err.name !== 'AbortError') {
        const banner = document.createElement('div');
        banner.className = 'error-banner';
        banner.textContent = 'Lỗi: ' + err.message;
        live.insertBefore(banner, live.querySelector('.md'));
      }
    } finally {
      if (state.controller === controller) {
        state.busy = false;
        state.controller = null;
      }
      if (state.live === live) state.live = null;
      updateSendButton();
      live.querySelector('.md')?.classList.remove('cursor');
      live.querySelector('.live-status')?.remove();
      stopAgentsPoll();
      // Switching chats mid-run must not pull the old conversation back into view.
      if (state.session?.id === sessionId) await loadSession(sessionId);
      else await loadSessions().catch(() => {});
      scrollBottom(true);
      if (!$('#subagentsModal').classList.contains('hidden')) loadSubagents();
    }
  }

  function handleSSEChunk(chunk) {
    let eventName = 'message';
    let dataText = '';
    chunk.split('\n').forEach((line) => {
      if (line.startsWith('event:')) eventName = line.slice(6).trim();
      else if (line.startsWith('data:')) dataText += line.slice(5).trim();
    });
    if (!dataText) return;
    let data;
    try { data = JSON.parse(dataText); } catch (_) { return; }
    dispatchEvent(eventName, data);
  }

  function setPhase(live, phase, text) {
    const el = live || state.live;
    if (!el) return;
    el.dataset.phase = phase;
    const status = el.querySelector('.live-status');
    if (status && text !== undefined) status.textContent = text;
  }

  function dispatchEvent(kind, data) {
    const live = state.live;
    if (!live) return;
    const md = live.querySelector('.md');
    const thought = live.querySelector('.thought');
    switch (kind) {
      case 'status': {
        const text = data.text || '';
        if (!text) { setPhase(live, 'done', ''); break; }
        let phase = 'thinking';
        if (/tool/i.test(text)) phase = 'tool';
        else if (/trả lời|stream|viết|writing/i.test(text)) phase = 'typing';
        setPhase(live, phase, text);
        break;
      }
      case 'token':
        state.liveRaw += data.delta || '';
        if (md) md.innerHTML = renderMarkdown(state.liveRaw);
        setPhase(live, 'typing', state.config.ui_lang === 'en' ? 'Writing reply…' : 'Đang viết câu trả lời…');
        scrollBottom();
        break;
      case 'reasoning': {
        state.liveThought += data.delta || '';
        if (thought) {
          thought.classList.remove('hidden');
          thought.classList.add('live');
          thought.querySelector('.thought-body').textContent = state.liveThought;
        }
        setPhase(live, 'thinking', state.config.ui_lang === 'en' ? 'Thinking…' : 'Đang suy nghĩ…');
        scrollBottom();
        break;
      }
      case 'tool_start': {
        const card = document.createElement('details');
        card.className = 'tool-card';
        card.open = true;
        card.innerHTML = `<summary><span class="tool-dot"></span>${icon('terminal')}
          <span class="tool-name">${esc(data.name)}</span>
          <span class="tool-label">${esc(data.label || describeArgs(data.name, data.args))}</span>
          <span class="tool-meta">running…</span></summary><pre>Running…</pre>`;
        live.querySelector('.tools').appendChild(card);
        state.toolCards.set(data.id, card);
        setPhase(live, 'tool', (state.config.ui_lang === 'en' ? 'Running tool: ' : 'Đang chạy tool: ') + (data.name || ''));
        pushActivity({ type: 'tool_start', name: data.name, label: data.label, ts: Date.now() / 1000 });
        if (/subagent|task/i.test(String(data.name || ''))) {
          startAgentsPoll();
          setTimeout(refreshAgentsBadge, 300);
        }
        scrollBottom();
        break;
      }
      case 'tool_end': {
        const card = state.toolCards.get(data.id);
        if (card) {
          card.classList.add(data.error ? 'error' : 'ok');
          card.querySelector('.tool-meta').textContent = (data.duration_ms || 0) + 'ms';
          card.querySelector('pre').textContent = data.result || '';
        }
        setPhase(live, 'thinking', state.config.ui_lang === 'en' ? 'Thinking…' : 'Đang suy nghĩ…');
        pushActivity({ type: 'tool_end', name: data.name, error: data.error, duration_ms: data.duration_ms, ts: Date.now() / 1000 });
        break;
      }
      case 'question': {
        const q = document.createElement('div');
        q.className = 'question-card';
        q.innerHTML = (data.questions || []).map((item, i) =>
          `<h4>${esc(item.question || item.header || 'Question')}</h4>` +
          (item.options || []).map((opt) => {
            const label = typeof opt === 'string' ? opt : (opt.label || opt.description || '');
            return `<button data-answer="${esc(label)}">${esc(label)}</button>`;
          }).join('')).join('');
        q.querySelectorAll('button').forEach((btn) => btn.addEventListener('click', () => {
          $('#prompt').value = btn.dataset.answer;
          $('#prompt').dispatchEvent(new Event('input'));
          $('#prompt').focus();
        }));
        live.querySelector('.tools').appendChild(q);
        break;
      }
      case 'todos': {
        const todos = Array.isArray(data.todos) ? data.todos : [];
        pushActivity({
          type: 'todos', ts: Date.now() / 1000,
          text: todos.map((t) => `[${t.status || 'pending'}] ${t.content || ''}`).join(', '),
        });
        break;
      }
      case 'usage':
        updateTokenBadge(data.totals);
        state.live.dataset.usage = JSON.stringify(data.totals || {});
        break;
      case 'error': {
        const banner = document.createElement('div');
        banner.className = 'error-banner';
        banner.textContent = data.message || 'Unknown error';
        live.insertBefore(banner, md);
        setPhase(live, 'done', state.config.ui_lang === 'en' ? 'Error' : 'Lỗi');
        pushActivity({ type: 'error', text: data.message, ts: Date.now() / 1000 });
        break;
      }
      case 'done':
        if (md) md.innerHTML = renderMarkdown((data.message && data.message.content) || state.liveRaw);
        setPhase(live, 'done', state.config.ui_lang === 'en' ? 'Done' : 'Xong');
        pushActivity({ type: 'done', ts: Date.now() / 1000 });
        updateContextInfo();
        break;
      default:
        if (data.text) pushActivity({ type: kind, text: data.text, ts: Date.now() / 1000 });
    }
  }

  function updateTokenBadge(totals) {
    const t = totals || {};
    const total = Number(t.total_tokens || 0);
    $('#tokenText').textContent = total
      ? `${fmtNum(t.prompt_tokens)} / ${fmtNum(t.completion_tokens)} · ${fmtNum(total)} tok`
      : '0 tokens';
  }

  /* -------------------------------------------------------------- activity */
  function renderActivity(items) {
    const body = $('#activityBody');
    body.innerHTML = '';
    items.forEach((item) => pushActivity(item, body));
  }

  function pushActivity(item, target) {
    const body = target || $('#activityBody');
    if (!body) return;
    const map = {
      tool_start: ['terminal', 'Tool started', item.label || item.name || ''],
      tool_end: ['check', `Tool ${item.error ? 'failed' : 'done'}`, `${item.name || ''}${item.duration_ms ? ' · ' + item.duration_ms + 'ms' : ''}`],
      error: ['alert', 'Error', item.text || ''],
      done: ['spark', 'Turn complete', ''],
      token: ['spark', 'Streaming', ''],
      reasoning: ['brain', 'Thinking', ''],
      todos: ['check', 'Todo list updated', item.text || ''],
    };
    const [ic, title, text] = map[item.type] || ['bolt', item.type || 'event', item.text || ''];
    const row = document.createElement('div');
    row.className = 'event-row';
    row.innerHTML = `<div class="ev-icon">${icon(ic)}</div><div class="ev-body">
      <div class="ev-title">${esc(title)}</div>
      ${text ? `<div class="ev-text">${esc(String(text).slice(0, 400))}</div>` : ''}
      <div class="ev-time">${item.ts ? new Date(item.ts * 1000).toLocaleTimeString() : ''}</div></div>`;
    body.prepend(row);
    while (body.children.length > 120) body.lastChild.remove();
  }

  /* --------------------------------------------------------------- composer */
  function updateSendButton() {
    const btn = $('#sendBtn');
    btn.disabled = !state.busy && !$('#prompt').value.trim() && !state.pendingFiles.length;
    btn.classList.toggle('stop', state.busy);
    btn.title = state.busy ? 'Stop agent' : 'Send message';
    btn.setAttribute('aria-label', btn.title);
    btn.innerHTML = state.busy ? icon('stop') : icon('send');
  }

  function autoGrow() {
    const el = $('#prompt');
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 190) + 'px';
  }

  function submit() {
    if (state.busy) return;
    const text = $('#prompt').value.trim();
    if (!text && !state.pendingFiles.length) return;
    const attachments = state.pendingFiles.map((f) => ({
      name: f.name, path: f.path, size: f.size, type: f.type, inline: f.inline,
      data_url: f.data_url, detail: f.detail, url: f.url,
    }));
    $('#prompt').value = '';
    state.pendingFiles = [];
    renderAttachments();
    autoGrow();
    updateSendButton();
    hideSlash();
    sendMessage(text, attachments);
  }

  function renderAttachments() {
    const row = $('#attachRow');
    row.innerHTML = '';
    state.pendingFiles.forEach((file, index) => {
      const image = isImage(file);
      const chip = document.createElement('div');
      chip.className = 'attach-chip' + (image ? ' image' : '');
      const thumb = image && file.url
        ? `<img src="${esc(file.url)}" alt="" data-preview="${esc(file.url)}"
             data-name="${esc(file.name || '')}">`
        : icon('file');
      chip.innerHTML = `${thumb}<span>${esc(file.name)}</span><button>${icon('close')}</button>`;
      const preview = chip.querySelector('img[data-preview]');
      if (preview) preview.addEventListener('click', () => openLightbox(preview.dataset.preview, preview.dataset.name));
      chip.querySelector('button').addEventListener('click', () => {
        state.pendingFiles.splice(index, 1);
        renderAttachments();
        updateSendButton();
      });
      row.appendChild(chip);
    });
  }

  function isImage(file) {
    const value = String(file && (file.type || file.name) || '').toLowerCase();
    return value.startsWith('image/') || /\.(png|jpe?g|gif|webp|bmp|svg)$/i.test(value);
  }

  function openLightbox(url, name = '') {
    const box = $('#lightbox');
    if (!box || !url) return;
    $('#lightboxImg').src = url;
    $('#lightboxImg').alt = name || 'Image preview';
    box.classList.remove('hidden');
  }

  function closeLightbox() {
    const box = $('#lightbox');
    if (box) { box.classList.add('hidden'); $('#lightboxImg').removeAttribute('src'); }
  }

  function readAsBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  // Large photos make the JSON session huge. Downscale on the client before
  // upload (animated GIFs and already-small images are left untouched).
  function prepareImage(file) {
    // Always resolves: if canvas is unsupported/slow, send the original file.
    return new Promise((resolve) => {
      let done = false;
      const finish = (value) => { if (!done) { done = true; resolve(value || file); } };
      setTimeout(() => finish(file), 4000);
      try {
        if (file.type === 'image/gif' || file.size < 400_000 || typeof Image === 'undefined') {
          finish(file);
          return;
        }
        const url = URL.createObjectURL(file);
        const img = new Image();
        img.onload = () => {
          try {
            const scale = Math.min(1, 1600 / Math.max(img.width, img.height));
            if (scale === 1) { URL.revokeObjectURL(url); finish(file); return; }
            const canvas = document.createElement('canvas');
            canvas.width = Math.round(img.width * scale);
            canvas.height = Math.round(img.height * scale);
            canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
            if (typeof canvas.toBlob !== 'function') { URL.revokeObjectURL(url); finish(file); return; }
            canvas.toBlob((blob) => { URL.revokeObjectURL(url); finish(blob); }, 'image/jpeg', 0.85);
          } catch (err) { URL.revokeObjectURL(url); finish(file); }
        };
        img.onerror = () => { URL.revokeObjectURL(url); finish(file); };
        img.src = url;
      } catch (err) { finish(file); }
    });
  }

  async function uploadFiles(files) {
    if (!files.length) return;
    const incoming = Array.from(files).filter((f) => {
      if (!f.size) { toast(`Bỏ qua ${f.name}: file rỗng`); return false; }
      if (f.size > 8 * 1024 * 1024) { toast(`Bỏ qua ${f.name}: ảnh tối đa 8 MB`); return false; }
      return true;
    });
    if (!incoming.length) return;
    toast('Đang đính kèm…');
    try {
      const payload = await Promise.all(incoming.map(async (f) => {
        let prepared = f;
        if (f.type.startsWith('image/')) {
          try { prepared = await prepareImage(f); } catch (err) { prepared = f; }
        }
        const data = await readAsBase64(prepared);
        if (!data) toast(`Cảnh báo: không đọc được ${f.name}`);
        return {
          name: f.name,
          type: prepared.type || f.type || 'application/octet-stream',
          data,
        };
      }));
      const res = await api('/api/upload', {
        method: 'POST',
        body: JSON.stringify({ session_id: state.session ? state.session.id : 'shared', files: payload }),
      });
      state.pendingFiles.push(...(res.files || []));
      renderAttachments();
      updateSendButton();
      toast(`Đã đính kèm ${res.files.length} file`);
    } catch (err) {
      toast('Upload lỗi: ' + err.message, 5000);
    }
  }

  /* ----------------------------------------------------------- slash menu */
  function showSlash(query = '') {
    const term = query.toLowerCase();
    state.slashItems = state.commands.filter((c) =>
      !term || c.id.toLowerCase().includes(term) || c.label.toLowerCase().includes(term));
    state.slashIndex = 0;
    state.slashOpen = state.slashItems.length > 0;
    const menu = $('#slashMenu');
    if (!state.slashOpen) { menu.classList.add('hidden'); return; }
    menu.innerHTML = `<div class="slash-title">Commands &amp; skills</div>` + state.slashItems.map((c, i) =>
      `<div class="slash-item ${i === 0 ? 'active' : ''}" data-id="${esc(c.id)}">
        <span class="cmd">${esc(c.id)}</span><span class="desc">${esc(c.description || c.label)}</span></div>`).join('');
    menu.classList.remove('hidden');
    menu.querySelectorAll('.slash-item').forEach((el, i) => {
      el.addEventListener('mouseenter', () => { state.slashIndex = i; markSlash(); });
      el.addEventListener('click', () => runSlash(state.slashItems[i].id));
    });
  }

  function hideSlash() { $('#slashMenu').classList.add('hidden'); state.slashOpen = false; }

  function markSlash() {
    $$('#slashMenu .slash-item').forEach((el, i) => el.classList.toggle('active', i === state.slashIndex));
  }

  function runSlash(id) {
    hideSlash();
    const input = $('#prompt');
    input.value = '';
    autoGrow();
    updateSendButton();
    switch (id) {
      case '/new': newChat(); break;
      case '/clear':
        if (confirm('Xoá cuộc trò chuyện hiện tại?')) {
          const old = state.session && state.session.id;
          newChat().then(() => { if (old) api('/api/session/' + old, { method: 'DELETE' }).then(loadSessions).catch(() => {}); });
        }
        break;
      case '/connect': openConnect(); break;
      case '/settings': openSettings(); break;
      case '/model': case '/models': openModelPicker(); break;
      case '/thinking': openThinkingModal(t('thinkingLevel'), (level) => setThinking(level)); break;
      case '/stats': openStats(); break;
      case '/tools': openTools(); break;
      case '/usage': openStats(); break;
      case '/todo': {
        const activity = (state.session && state.session.activity) || [];
        const last = [...activity].reverse().find((a) => a.type === 'todos');
        toast(last ? last.text : 'Chưa có todo trong phiên này', 5000);
        break;
      }
      case '/help':
        input.value = 'Hãy liệt kê các tool bạn có, các lệnh "/" và cách dùng skill, MCP, plugin.';
        input.dispatchEvent(new Event('input'));
        input.focus();
        break;
      default:
        input.value = `Dùng skill ${id.slice(1)} để hỗ trợ tôi: `;
        input.dispatchEvent(new Event('input'));
        input.focus();
    }
  }

  /* -------------------------------------------------------------- settings */
  async function loadConfig() {
    const data = await api('/api/config');
    state.config = data.config || {};
    applyTheme(state.config.theme || 'light');
    applyI18n();
    applyBackground(state.config.background || '');
    $('#modelLabel').textContent = state.config.model || t('chooseModel');
    $('#modelLabel').title = state.config.model || '';
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme === 'light' ? 'light' : 'dark';
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = theme === 'light' ? '#ffffff' : '#171717';
    $('#themeBtn').innerHTML = icon(theme === 'light' ? 'moon' : 'sun');
  }

  function applyBackground(name) {
    const app = $('#app');
    if (name) {
      document.documentElement.style.setProperty('--chat-bg', `url('/api/background?file=${encodeURIComponent(name)}')`);
      app.classList.add('has-bg');
    } else {
      document.documentElement.style.removeProperty('--chat-bg');
      app.classList.remove('has-bg');
    }
  }

  async function loadLanguages() {
    if (state.languages.length) return;
    try {
      const res = await api('/api/languages');
      state.languages = res.languages || [];
    } catch (_) { state.languages = []; }
    const list = $('#replyLangList');
    if (list) {
      list.innerHTML = `<option value="auto" label="Auto"></option>` + state.languages.map((l) =>
        `<option value="${esc(l.en)}" label="${esc(l.vi)} (${esc(l.code)})"></option>`).join('');
    }
  }

  /* -------------------------------------------------------------- settings */
  let settingsModels = [];

  function switchSettingsTab(tab) {
    state.settingsTab = tab;
    $$('#settingsNav button').forEach((b) => b.classList.toggle('active', b.dataset.stab === tab));
    $$('#settingsModal .settings-pane').forEach((p) => p.classList.toggle('hidden', p.dataset.pane !== tab));
    if (tab === 'providers') renderConnect($('#settingsConnectBody'));
    if (tab === 'endpoints') refreshEndpoints();
    if (tab === 'rules') refreshRules();
    if (tab === 'addons') refreshAddons();
    if (tab === 'history') loadBackgroundList();
    if (tab === 'stats') refreshSettingsStats();
  }

  async function openSettings() {
    const c = state.config;
    closeModals();
    openModal('settingsModal');
    const sel = $('#cfgEndpoint');
    const eps = c.endpoints || [];
    sel.innerHTML = eps.length
      ? eps.map((e) => `<option value="${esc(e.id)}" ${e.active ? 'selected' : ''}>${esc(e.name || e.provider_name || e.id)}</option>`).join('')
      : '<option value="">(no endpoint)</option>';
    $('#cfgModel').value = c.model || '';
    $('#cfgModelCurrent').textContent = c.model || '—';
    $('#cfgModelName').value = c.model_name || 'Assistant';
    $('#cfgTemp').value = c.temperature ?? 0.7;
    $('#cfgMaxTokens').value = c.max_tokens ?? 8192;
    $('#cfgCwd').value = c.cwd || '';
    $('#cfgExtra').value = c.system_prompt_extra || '';
    $('#cfgEffort').value = c.reasoning_effort || 'medium';
    $('#cfgTheme').value = c.theme || 'light';
    $('#cfgUiLang').value = c.ui_lang === 'en' ? 'en' : 'vi';
    $('#connStatus').textContent = c.has_api_key ? 'API key saved.' : 'No API key.';
    await loadLanguages();
    $('#cfgReplyLang').value = c.reply_language || 'auto';
    await loadBackgroundList();
    await loadSettingsModels();
    switchSettingsTab(state.settingsTab || 'general');
  }

  async function loadSettingsModels() {
    const box = $('#cfgModelResults');
    box.innerHTML = `<div class="row-meta">${t('load')}</div>`;
    try {
      const res = await api('/api/models');
      settingsModels = res.models || [];
    } catch (err) {
      settingsModels = [];
      box.innerHTML = `<div class="row-error">${esc(err.message)}</div>`;
      return;
    }
    renderSettingsModelResults();
  }

  function renderSettingsModelResults() {
    const box = $('#cfgModelResults');
    const query = ($('#cfgModelSearch')?.value || '').trim();
    const current = $('#cfgModel').value || state.config.model || '';
    const ranked = rankBySearch(settingsModels, query, (m) => m);
    if (!ranked.length) {
      box.innerHTML = `<div class="row-meta">${settingsModels.length ? 'No match' : 'No models. Check the endpoint API key / base URL.'}</div>`;
      return;
    }
    box.innerHTML = ranked.map((m) => `<button type="button" class="model-result ${m === current ? 'active' : ''}" data-model="${esc(m)}">
        <span>${esc(m)}</span><small>${esc(state.config.endpoints?.find((e) => e.active)?.name || '')}</small></button>`).join('');
    box.querySelectorAll('.model-result').forEach((btn) => btn.addEventListener('click', () => {
      $('#cfgModel').value = btn.dataset.model;
      $('#cfgModelCurrent').textContent = btn.dataset.model;
      renderSettingsModelResults();
    }));
  }

  async function saveSettings() {
    const model = ($('#cfgModel').value || '').trim();
    const config = {
      model_name: $('#cfgModelName').value.trim() || 'Assistant',
      temperature: Number($('#cfgTemp').value || 0.7),
      max_tokens: Number($('#cfgMaxTokens').value || 8192),
      cwd: $('#cfgCwd').value.trim(),
      system_prompt_extra: $('#cfgExtra').value,
      theme: $('#cfgTheme').value,
      ui_lang: $('#cfgUiLang').value,
      reply_language: ($('#cfgReplyLang').value || 'auto').trim() || 'auto',
      reasoning_effort: $('#cfgEffort').value,
      background: $('#cfgBackground').value || '',
    };
    if (model) config.model = model;
    try {
      const res = await api('/api/config', { method: 'POST', body: JSON.stringify({ config }) });
      state.config = res.config;
      applyTheme(state.config.theme);
      applyI18n();
      applyBackground(state.config.background || '');
      $('#modelLabel').textContent = state.config.model || t('chooseModel');
      closeModals();
      toast(state.config.ui_lang === 'en' ? 'Settings saved' : 'Đã lưu cài đặt');
    } catch (err) { toast('Error: ' + err.message); }
  }

  /* ------------------------------------------------------------ endpoints */
  async function refreshEndpoints() {
    const list = $('#epList');
    if (!list) return;
    try {
      const res = await api('/api/endpoints');
      const eps = res.endpoints || [];
      list.innerHTML = eps.length ? eps.map((e) => `
        <div class="list-row endpoint-row ${e.active ? 'current' : ''}">
          <div class="row-title">${esc(e.name || e.provider_name || e.id)}
            ${e.active ? `<span class="pill">${t('current')}</span>` : ''}
            <span class="pill">${esc(e.provider || 'custom')}</span></div>
          <div class="row-meta">${esc(e.base_url || '(no base url)')}${e.model ? ' · ' + esc(e.model) : ''}</div>
          <div class="btn-row" style="margin-top:8px">
            ${e.active ? '' : `<button class="mini-btn" data-act="use">${t('use')}</button>`}
            <button class="mini-btn" data-act="edit">${t('edit')}</button>
            <button class="mini-btn" data-act="del">${t('del')}</button>
          </div>
        </div>`).join('') : `<div class="empty-note">No endpoints yet.</div>`;
      list.querySelectorAll('.endpoint-row').forEach((row, index) => {
        const ep = eps[index];
        row.querySelector('[data-act="use"]')?.addEventListener('click', async () => {
          await api('/api/endpoints/select', { method: 'POST', body: JSON.stringify({ id: ep.id }) });
          await afterConnect();
          await openSettings();
          toast('Endpoint: ' + (ep.name || ep.id));
        });
        row.querySelector('[data-act="edit"]').addEventListener('click', () => {
          $('#epName').value = ep.name || '';
          $('#epProvider').value = ep.provider || 'custom';
          $('#epBase').value = ep.base_url || '';
          $('#epKey').value = '';
          $('#epKey').placeholder = ep.has_api_key ? '(leave empty to keep)' : 'sk-...';
          $('#epModel').value = ep.model || '';
          $('#epSaveBtn').dataset.editing = ep.id;
        });
        row.querySelector('[data-act="del"]').addEventListener('click', async () => {
          if (!confirm('Delete endpoint ' + (ep.name || ep.id) + '?')) return;
          await api('/api/endpoints/' + encodeURIComponent(ep.id), { method: 'DELETE' });
          await afterConnect();
          refreshEndpoints();
        });
      });
    } catch (err) { list.innerHTML = `<div class="row-error">${esc(err.message)}</div>`; }
  }

  async function saveEndpointForm() {
    const status = $('#epStatus');
    const editing = $('#epSaveBtn').dataset.editing || '';
    const data = {
      name: $('#epName').value.trim() || 'My endpoint',
      provider: $('#epProvider').value,
      base_url: $('#epBase').value.trim(),
      model: $('#epModel').value.trim(),
    };
    if (editing) data.id = editing;
    const key = $('#epKey').value.trim();
    if (key || !editing) data.api_key = key;
    status.textContent = t('load');
    try {
      await api('/api/endpoints', { method: 'POST', body: JSON.stringify({ endpoint: data, select: !editing ? true : undefined }) });
      status.textContent = '';
      delete $('#epSaveBtn').dataset.editing;
      $('#epKey').value = '';
      await afterConnect();
      await openSettings();
      switchSettingsTab('endpoints');
      toast('Endpoint saved');
    } catch (err) { status.textContent = 'Error: ' + err.message; }
  }

  /* ---------------------------------------------------------------- rules */
  async function refreshRules() {
    const list = $('#ruleList');
    if (!list) return;
    try {
      const res = await api('/api/rules');
      const rules = res.rules || [];
      list.innerHTML = rules.length ? rules.map((r, i) => `
        <div class="list-row rule-row">
          <div class="row-title">${icon('file')}${esc(r.name)} <span class="pill">${esc(r.scope)}</span></div>
          <div class="btn-row" style="margin-top:8px">
            <button class="mini-btn" data-act="edit">${t('edit')}</button>
            <button class="mini-btn" data-act="del">${t('del')}</button>
          </div>
        </div>`).join('') : `<div class="empty-note">No rule files yet.</div>`;
      list.querySelectorAll('.rule-row').forEach((row, index) => {
        const rule = rules[index];
        row.querySelector('[data-act="edit"]').addEventListener('click', () => {
          $('#ruleScope').value = rule.scope;
          $('#ruleName').value = rule.name;
          $('#ruleContent').value = rule.content || '';
          $('#ruleName').disabled = rule.scope === 'workspace';
        });
        row.querySelector('[data-act="del"]').addEventListener('click', async () => {
          if (!confirm('Delete ' + rule.name + '?')) return;
          await api('/api/rules?scope=' + encodeURIComponent(rule.scope) + '&name=' + encodeURIComponent(rule.name), { method: 'DELETE' });
          refreshRules();
        });
      });
    } catch (err) { list.innerHTML = `<div class="row-error">${esc(err.message)}</div>`; }
  }

  async function saveRuleForm() {
    const scope = $('#ruleScope').value;
    const name = scope === 'workspace' ? 'AGENTS.md' : ($('#ruleName').value.trim() || 'AGENTS.md');
    try {
      const res = await api('/api/rules', { method: 'POST', body: JSON.stringify({ scope, name, content: $('#ruleContent').value }) });
      toast('Rule saved');
      renderRulesList(res.rules || []);
    } catch (err) { toast('Error: ' + err.message); }
  }

  function renderRulesList(rules) {
    const list = $('#ruleList');
    if (!list) return;
    list.dataset.rules = JSON.stringify(rules);
    refreshRules();
  }

  /* -------------------------------------------------------- skills & MCP */
  async function refreshAddons() {
    const skillsBox = $('#settingsSkillsList');
    const mcpBox = $('#settingsMcpList');
    try {
      const sk = await api('/api/skills');
      const skills = sk.skills || [];
      skillsBox.innerHTML = skills.length ? skills.map((s) => `
        <div class="list-row"><div class="row-title">${icon('spark')}${esc(s.name)}</div>
          <div class="row-meta">${esc(s.description || '')}</div>
          <div class="btn-row" style="margin-top:8px">
            <button class="mini-btn" data-act="edit" data-name="${esc(s.name)}">${t('edit')}</button>
            <button class="mini-btn" data-act="del" data-name="${esc(s.name)}">${t('del')}</button>
          </div></div>`).join('') : `<div class="empty-note">No skills yet.</div>`;
      skillsBox.querySelectorAll('[data-act="edit"]').forEach((btn) => btn.addEventListener('click', async () => {
        try {
          const res = await api('/api/skills/' + encodeURIComponent(btn.dataset.name));
          const s = res.skill;
          $('#skillName').value = s.name; $('#skillDesc').value = s.description || ''; $('#skillContent').value = s.content || '';
        } catch (err) { toast('Error: ' + err.message); }
      }));
      skillsBox.querySelectorAll('[data-act="del"]').forEach((btn) => btn.addEventListener('click', async () => {
        if (!confirm('Delete skill ' + btn.dataset.name + '?')) return;
        await api('/api/skills?name=' + encodeURIComponent(btn.dataset.name), { method: 'DELETE' });
        afterConnect(); refreshAddons();
      }));
    } catch (err) { skillsBox.innerHTML = `<div class="row-error">${esc(err.message)}</div>`; }
    try {
      const mc = await api('/api/mcp');
      const servers = mc.servers || [];
      mcpBox.innerHTML = servers.length ? servers.map((s) => `
        <div class="list-row"><div class="row-title">${icon('bolt')}${esc(s.name)} <span class="pill">${esc(s.mode)}</span>
          ${s.error ? '<span class="pill">error</span>' : ''}</div>
          <div class="row-meta">${(s.tools || []).length} tools${s.error ? ' · ' + esc(s.error) : ''}</div>
          <div class="btn-row" style="margin-top:8px"><button class="mini-btn" data-act="del" data-name="${esc(s.name)}">${t('del')}</button></div></div>`).join('')
        : `<div class="empty-note">No MCP servers yet.</div>`;
      mcpBox.querySelectorAll('[data-act="del"]').forEach((btn) => btn.addEventListener('click', async () => {
        if (!confirm('Delete MCP ' + btn.dataset.name + '?')) return;
        await api('/api/mcp?name=' + encodeURIComponent(btn.dataset.name), { method: 'DELETE' });
        afterConnect(); refreshAddons();
      }));
    } catch (err) { mcpBox.innerHTML = `<div class="row-error">${esc(err.message)}</div>`; }
  }

  /* ---------------------------------------------------------- stats views */
  function statsCards(stats, extra) {
    const s = stats || {};
    return `<div class="stats-grid">
      <div class="stat-card"><div class="s-label">Input tokens</div><div class="s-value">${fmtInt(s.input)}</div></div>
      <div class="stat-card"><div class="s-label">Output tokens</div><div class="s-value">${fmtInt(s.output)}</div></div>
      <div class="stat-card"><div class="s-label">Cache (read)</div><div class="s-value">${fmtInt(s.cache)}</div></div>
      <div class="stat-card"><div class="s-label">Cache (write)</div><div class="s-value">${fmtInt(s.cache_write)}</div></div>
      <div class="stat-card total"><div class="s-label">Total tokens</div><div class="s-value">${fmtInt(s.total)}</div></div>
      <div class="stat-card"><div class="s-label">Chats · messages</div><div class="s-value">${fmtInt(s.sessions || 0)} · ${fmtInt(s.messages || 0)}</div></div>
    </div>${extra || ''}`;
  }

  async function fetchStats() {
    const sid = state.session ? state.session.id : '';
    const res = await api('/api/stats' + (sid ? '?session_id=' + encodeURIComponent(sid) : ''));
    state.statsData = res;
    return res;
  }

  async function openStats() {
    openModal('statsModal');
    state.statsMode = 'all';
    $$('#statsTabs button').forEach((b) => b.classList.toggle('active', b.dataset.mode === 'all'));
    $('#statsBody').innerHTML = `<div class="row-meta">${t('load')}</div>`;
    try {
      const res = await fetchStats();
      renderStatsBody(res, 'all');
    } catch (err) { $('#statsBody').innerHTML = `<div class="row-error">${esc(err.message)}</div>`; }
  }

  function renderStatsBody(res, mode) {
    const data = mode === 'current' ? (res.current || {}) : (res.all || {});
    const extra = mode === 'current' && !res.current
      ? `<div class="row-meta">No chat selected.</div>` : '';
    $('#statsBody').innerHTML = statsCards(data, extra);
  }

  async function refreshSettingsStats() {
    const box = $('#settingsStats');
    if (!box) return;
    box.innerHTML = `<div class="row-meta">${t('load')}</div>`;
    try {
      const res = await fetchStats();
      box.innerHTML = `<div class="section-title">${esc(t('statsAll'))}</div>` + statsCards(res.all, '') +
        `<div class="section-title" style="margin-top:14px">${esc(t('statsCurrent'))}</div>` +
        (res.current ? statsCards(res.current, '') : `<div class="row-meta">No chat selected.</div>`);
    } catch (err) { box.innerHTML = `<div class="row-error">${esc(err.message)}</div>`; }
  }

  /* --------------------------------------------------------- backgrounds */
  async function loadBackgroundList() {
    const sel = $('#cfgBackground');
    if (!sel) return;
    const current = state.config.background || '';
    try {
      const res = await api('/api/backgrounds');
      const names = res.backgrounds || [];
      sel.innerHTML = `<option value="">None</option>` + names.map((n) =>
        `<option value="${esc(n)}" ${n === current ? 'selected' : ''}>${esc(n)}</option>`).join('');
      if (current && !names.includes(current)) {
        sel.innerHTML += `<option value="${esc(current)}" selected>${esc(current)}</option>`;
      }
    } catch (_) { /* ignore */ }
  }

  function readFileBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  async function uploadBackground(file) {
    if (!file) return;
    try {
      const data = await readFileBase64(file);
      const res = await api('/api/background', { method: 'POST', body: JSON.stringify({ name: file.name, data, select: true }) });
      state.config.background = res.background || res.name;
      applyBackground(state.config.background);
      await loadBackgroundList();
      toast('Background saved: ' + res.name);
    } catch (err) { toast('Error: ' + err.message, 5000); }
  }

  /* ------------------------------------------------------- history files */
  async function downloadExport(sessionId = '') {
    const url = '/api/export' + (sessionId ? '?session=' + encodeURIComponent(sessionId) : '');
    const res = await fetch(url);
    if (!res.ok) { toast('Export failed'); return; }
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `chat-${sessionId || 'all'}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }

  async function importHistoryFile(file) {
    const status = $('#historyStatus');
    if (!file) return;
    try {
      const text = await file.text();
      const data = JSON.parse(text);
      const res = await api('/api/import', { method: 'POST', body: JSON.stringify(data) });
      if (status) status.textContent = `Imported ${res.imported} chat(s)`;
      await loadSessions();
      renderSessionList();
      toast(`Imported ${res.imported} chat(s)`);
    } catch (err) {
      if (status) status.textContent = 'Error: ' + err.message;
      toast('Import error: ' + err.message, 5000);
    }
  }

  /* ---------------------------------------------------------- model picker */
  function openModelMenu() { openModelPicker(); }

  async function openModelPicker() {
    openModal('modelPickerModal');
    $('#modelSearch').value = '';
    const body = $('#modelPickerBody');
    body.innerHTML = `<div class="empty-note">${t('load')}</div>`;
    try {
      const res = await api('/api/models?all=1');
      state.modelGroups = res.groups || [];
    } catch (err) {
      state.modelGroups = [];
      body.innerHTML = `<div class="empty-note">${esc(err.message)}</div>`;
      return;
    }
    renderModelPicker('');
    setTimeout(() => $('#modelSearch')?.focus(), 40);
  }

  function renderModelPicker(query) {
    const body = $('#modelPickerBody');
    const q = String(query || '').trim();
    const groups = state.modelGroups.map((group, gi) => {
      const nameText = `${group.name || ''} ${group.provider || ''} ${group.base_url || ''}`;
      const groupScore = q ? fuzzyScore(nameText, q) : 1;
      const rows = (group.models || []).map((model, mi) => {
        const modelScore = q ? fuzzyScore(model, q) : 1;
        // A model match is stronger than a provider-only match.
        const score = Math.max(modelScore, groupScore > 0 ? groupScore * 0.6 : 0);
        return { model, mi, score };
      }).filter((row) => !q || row.score > 0);
      rows.sort((a, b) => (q ? b.score - a.score : a.mi - b.mi) || a.model.localeCompare(b.model));
      const best = rows.length ? Math.max(...rows.map((r) => r.score)) : 0;
      return { group, gi, rows, best };
    }).filter((entry) => entry.rows.length > 0 || entry.group.error);
    if (q) groups.sort((a, b) => b.best - a.best || a.gi - b.gi);
    if (!groups.length) {
      body.innerHTML = `<div class="empty-note">No models match "${esc(q)}".</div>`;
      return;
    }
    body.innerHTML = groups.map(({ group, rows }, idx) => `
      <div class="model-group" data-group="${idx}">
        <div class="model-group-head" data-toggle="${idx}">
          <svg class="chev"><use href="#i-chevron"/></svg>
          <span class="g-name">${esc(group.name || group.id || group.provider)}</span>
          ${group.active ? `<span class="pill">${esc(t('current'))}</span>` : ''}
          <span class="g-meta">${esc(group.provider || '')} · ${rows.length} models</span>
        </div>
        <div class="model-group-body">
          ${rows.length ? rows.map(({ model }) => `<button class="model-item ${group.active && model === (state.config.model || '') ? 'active' : ''}" data-group-id="${esc(group.id)}" data-model="${esc(model)}">
            ${icon('spark')}<span class="m-name">${esc(model)}</span>
            ${supportsThinking(model, group.provider) ? `<span class="m-tag">thinking</span>` : ''}</button>`).join('')
            : `<div class="row-meta" style="padding:10px">${esc(group.error || 'No models')}</div>`}
        </div>
      </div>`).join('');
    body.querySelectorAll('.model-group-head').forEach((head) => head.addEventListener('click', () => {
      head.parentElement.classList.toggle('collapsed');
    }));
    body.querySelectorAll('.model-item').forEach((btn) => btn.addEventListener('click', () => {
      const group = state.modelGroups.find((g) => String(g.id) === btn.dataset.groupId);
      const model = btn.dataset.model;
      if (group && supportsThinking(model, group.provider)) {
        openThinkingModal(model, (effort) => applyModel(group.id, model, effort));
      } else {
        applyModel(group ? group.id : '', model, '');
      }
    }));
  }

  async function applyModel(endpointId, model, effort) {
    const payload = { model };
    if (endpointId) payload.endpoint_id = endpointId;
    if (effort) payload.reasoning_effort = effort;
    try {
      const res = await api('/api/model', { method: 'POST', body: JSON.stringify(payload) });
      state.config = res.config || state.config;
      $('#modelLabel').textContent = model;
      closeModals();
      toast((state.config.ui_lang === 'en' ? 'Model: ' : 'Đã chọn model: ') + model + (effort ? ` · ${effort}` : ''));
    } catch (err) { toast('Error: ' + err.message); }
  }

  /* --------------------------------------------------------------- thinking */
  function openThinkingModal(title, cb) {
    state.thinkingCb = cb;
    const lang = state.config.ui_lang === 'en' ? 'en' : 'vi';
    $('#thinkingTitle').textContent = title || t('thinkingLevel');
    const current = state.config.reasoning_effort || 'medium';
    const body = $('#thinkingBody');
    body.innerHTML = THINKING_LEVELS.map((level) => `
      <button class="think-option ${level === current ? 'active' : ''}" data-level="${level}">
        <span><span class="t-name">${level.toUpperCase()}</span><br><span class="t-desc">${esc(THINKING_DESC[level][lang])}</span></span>
        ${level === current ? icon('check') : ''}
      </button>`).join('');
    body.querySelectorAll('.think-option').forEach((btn) => btn.addEventListener('click', () => {
      const level = btn.dataset.level;
      const callback = state.thinkingCb;
      state.thinkingCb = null;
      $('#thinkingModal').classList.add('hidden');
      if (callback) callback(level);
    }));
    openModal('thinkingModal');
  }

  async function setThinking(effort) {
    try {
      const res = await api('/api/thinking', { method: 'POST', body: JSON.stringify({ effort }) });
      state.config.reasoning_effort = res.reasoning_effort || effort;
      toast('Thinking: ' + (res.reasoning_effort || effort));
    } catch (err) { toast('Error: ' + err.message); }
  }

  /* --------------------------------------------------------- connect modal */
  const connectState = { pollTimer: null };

  function stopConnectPoll() {
    if (connectState.pollTimer) { clearInterval(connectState.pollTimer); connectState.pollTimer = null; }
  }

  async function openConnect() {
    stopConnectPoll();
    openModal('connectModal');
    await renderConnect($('#connectBody'));
  }

  async function renderConnect(target, providers) {
    const body = target || $('#connectBody');
    if (!providers) {
      body.innerHTML = '<div class="empty-note">Đang tải…</div>';
      try {
        const res = await api('/api/connect/providers');
        providers = res.providers || [];
      } catch (err) {
        body.innerHTML = `<div class="empty-note">${esc(err.message)}</div>`;
        return;
      }
    }
    body.innerHTML = providers.map((p) => `
      <div class="provider-card" data-id="${esc(p.id)}">
        <div class="provider-head">
          <div class="provider-info">
            <div class="row-title">${esc(p.name)}${p.connected ? ' <span class="pill">active</span>' : ''}</div>
            <div class="row-meta">${esc(p.description || '')}</div>
          </div>
          <div class="provider-actions">
            ${p.auth === 'device' ? '<button class="primary-btn" data-act="device">Đăng nhập</button>' : '<button class="ghost-btn" data-act="keyform">Nhập API key</button>'}
            ${(p.methods || []).includes('pkce') ? '<button class="primary-btn" data-act="pkce">Đăng nhập bằng trình duyệt</button>' : ''}
            ${p.connected ? '<button class="ghost-btn" data-act="disconnect">Ngắt</button>' : ''}
          </div>
        </div>
        <div class="provider-extra hidden"></div>
      </div>`).join('');
    body.querySelectorAll('.provider-card').forEach((card) => {
      const id = card.dataset.id;
      const extra = card.querySelector('.provider-extra');
      card.querySelector('[data-act="device"]')?.addEventListener('click', () => startDevice(id, extra));
      card.querySelector('[data-act="pkce"]')?.addEventListener('click', () => startPkce(id, extra));
      card.querySelector('[data-act="keyform"]')?.addEventListener('click', () => showKeyForm(id, extra));
      card.querySelector('[data-act="disconnect"]')?.addEventListener('click', async () => {
        try {
          await api('/api/connect/disconnect', { method: 'POST', body: JSON.stringify({ provider: id }) });
          toast('Đã ngắt kết nối');
          await finishConnectView();
        } catch (err) { toast('Lỗi: ' + err.message); }
      });
    });
  }

  async function afterConnect() {
    await loadConfig();
    state.commands = (await api('/api/commands')).commands || [];
  }

  async function startDevice(id, extra) {
    stopConnectPoll();
    extra.classList.remove('hidden');
    extra.innerHTML = '<div class="row-meta">Đang tạo mã đăng nhập…</div>';
    try {
      const flow = await api('/api/connect/device', { method: 'POST', body: JSON.stringify({ provider: id }) });
      extra.innerHTML = `
        <div class="device-box">
          <div class="row-meta">Mở trang dưới đây, nhập mã và làm theo hướng dẫn:</div>
          <div><a href="${esc(flow.verification_uri)}" target="_blank" rel="noreferrer">${esc(flow.verification_uri)}</a></div>
          <div class="device-code">${esc(flow.user_code || '')}</div>
          <div class="row-meta" data-role="device-status">Đang chờ bạn xác nhận…</div>
        </div>`;
      stopConnectPoll();
      connectState.pollTimer = setInterval(async () => {
        let res;
        try { res = await api('/api/connect/status?provider=' + encodeURIComponent(id)); } catch (_) { return; }
        if (res.status === 'ok') {
          stopConnectPoll();
          await finishConnectView();
        } else if (res.status === 'error' || res.status === 'expired') {
          stopConnectPoll();
          const st = extra.querySelector('[data-role="device-status"]');
          if (st) { st.textContent = 'Lỗi: ' + (res.error || res.status); st.classList.add('row-error'); }
        }
      }, 3000);
    } catch (err) {
      extra.innerHTML = `<div class="row-error">${esc(err.message)}</div>`;
    }
  }

  async function finishConnectView() {
    try { await afterConnect(); } catch (_) { /* ignore */ }
    toast('Đã kết nối. Model: ' + (state.config.model || '(chưa chọn)'));
    if (!$('#settingsModal').classList.contains('hidden')) {
      await renderConnect($('#settingsConnectBody'));
    } else {
      await renderConnect($('#connectBody'));
    }
  }

  function startConnectPoll(id, extra) {
    stopConnectPoll();
    connectState.pollTimer = setInterval(async () => {
      let res;
      try { res = await api('/api/connect/status?provider=' + encodeURIComponent(id)); } catch (_) { return; }
      if (res.status === 'ok') {
        stopConnectPoll();
        await finishConnectView();
      } else if (res.status === 'error' || res.status === 'expired') {
        stopConnectPoll();
        const st = extra.querySelector('[data-role="device-status"]');
        if (st) { st.textContent = 'Lỗi: ' + (res.error || res.status); st.classList.add('row-error'); }
      }
    }, 2500);
  }

  async function startPkce(id, extra) {
    stopConnectPoll();
    extra.classList.remove('hidden');
    extra.innerHTML = '<div class="row-meta">Đang tạo liên kết đăng nhập…</div>';
    try {
      const flow = await api('/api/connect/pkce', { method: 'POST', body: JSON.stringify({ provider: id }) });
      extra.innerHTML = `
        <div class="device-box">
          <div class="row-meta">1. Mở liên kết này, đăng nhập ChatGPT và bấm Allow (cho phép):</div>
          <div><a href="${esc(flow.url)}" target="_blank" rel="noreferrer" class="primary-btn" style="display:inline-block;text-decoration:none;margin:4px 0">Mở trang đăng nhập OpenAI</a></div>
          <div class="row-meta">2. Sau khi đăng nhập, trình duyệt về <code>localhost:1455</code> và tự hoàn tất. Nếu trang lỗi hoặc không tự chuyển, hãy dán URL trên thanh địa chỉ vào đây:</div>
          <div class="input-row"><input class="pkce-input" placeholder="http://localhost:1455/auth/callback?code=... hoặc mã code"><button class="primary-btn" data-act="sendcode">Gửi</button></div>
          <div class="row-meta" data-role="device-status">Đang chờ bạn đăng nhập…</div>
        </div>`;
      const input = extra.querySelector('.pkce-input');
      const status = extra.querySelector('[data-role="device-status"]');
      extra.querySelector('[data-act="sendcode"]').addEventListener('click', async () => {
        const value = input.value.trim();
        if (!value) { status.textContent = 'Hãy dán URL callback hoặc mã code.'; return; }
        status.textContent = 'Đang đổi mã lấy token…';
        try {
          await api('/api/connect/code', { method: 'POST', body: JSON.stringify({ provider: id, input: value }) });
          stopConnectPoll();
          await finishConnectView();
        } catch (err) { status.textContent = 'Lỗi: ' + err.message; status.classList.add('row-error'); }
      });
      startConnectPoll(id, extra);
    } catch (err) {
      extra.innerHTML = `<div class="row-error">${esc(err.message)}</div>`;
    }
  }

  function showKeyForm(id, extra) {
    extra.classList.remove('hidden');
    extra.innerHTML = `
      <div class="field"><label>API key / token</label><input type="password" class="key-input" placeholder="Dán API key hoặc token vào đây"></div>
      <div class="connect-actions"><button class="primary-btn" data-act="savekey">Kết nối</button><span class="row-meta key-status"></span></div>`;
    const input = extra.querySelector('.key-input');
    const status = extra.querySelector('.key-status');
    extra.querySelector('[data-act="savekey"]').addEventListener('click', async () => {
      const key = input.value.trim();
      if (!key) { status.textContent = 'Hãy nhập API key.'; return; }
      status.textContent = 'Đang kiểm tra kết nối…';
      try {
        await api('/api/connect/apikey', { method: 'POST', body: JSON.stringify({ provider: id, api_key: key }) });
        await finishConnectView();
      } catch (err) { status.textContent = 'Lỗi: ' + err.message; }
    });
    input.focus();
  }

  /* ----------------------------------------------------------- tools modal */
  async function openTools() {
    openModal('toolsModal');
    await renderToolsTab(state.currentToolsTab);
  }

  async function renderToolsTab(tab) {
    state.currentToolsTab = tab;
    $$('#toolTabs button').forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
    const body = $('#toolsBody');
    body.innerHTML = '<div class="empty-note">Đang tải…</div>';
    try {
      if (tab === 'tools') {
        const res = await api('/api/tools');
        body.innerHTML = `<div class="row-meta">${res.count} tools available</div>` +
          res.tools.map((t) => `<div class="list-row"><div class="row-title">${icon('terminal')}${esc(t.name)}</div>
            <div class="row-meta">${esc(t.description || '')}</div></div>`).join('');
      } else if (tab === 'skills') {
        const res = await api('/api/skills');
        body.innerHTML = res.skills.length ? res.skills.map((s) =>
          `<div class="list-row"><div class="row-title">${icon('spark')}${esc(s.name)}</div>
            <div class="row-meta">${esc(s.description || '')}</div>
            <div class="row-meta">/${esc(s.id)}</div></div>`).join('')
          : '<div class="empty-note">Chưa có skill. Tạo skills/&lt;name&gt;/SKILL.md.</div>';
        body.insertAdjacentHTML('afterbegin', '<div class="btn-row" style="margin-bottom:10px"><button class="primary-btn" data-manage="addons">Thêm / sửa skill &amp; MCP trong Cài đặt</button></div>');
      } else if (tab === 'plugins') {
        const res = await api('/api/plugins');
        body.innerHTML = res.plugins.length ? res.plugins.map((p) =>
          `<div class="list-row"><div class="row-title">${icon('tools')}${esc(p.name)}
            ${p.error ? '<span class="pill">error</span>' : '<span class="pill">loaded</span>'}</div>
            <div class="row-meta">${esc(p.description || '')}</div>
            ${p.error ? `<div class="row-error">${esc(p.error)}</div>` : ''}</div>`).join('')
          : '<div class="empty-note">Chưa có plugin. Tạo file .py trong plugins/.</div>';
      } else {
        const res = await api('/api/mcp');
        body.innerHTML = res.servers.length ? res.servers.map((s) =>
          `<div class="list-row"><div class="row-title">${icon('bolt')}${esc(s.name)}
            <span class="pill">${esc(s.mode)}</span></div>
            <div class="row-meta">${(s.tools || []).length} tools${s.error ? ' · lỗi: ' + esc(s.error) : ''}</div></div>`).join('')
          : '<div class="empty-note">Chưa có MCP server. Cấu hình trong mcp.json.</div>';
        body.insertAdjacentHTML('afterbegin', '<div class="btn-row" style="margin-bottom:10px"><button class="primary-btn" data-manage="addons">Thêm / sửa skill &amp; MCP trong Cài đặt</button></div>');
      }
      body.querySelectorAll('[data-manage="addons"]').forEach((btn) => btn.addEventListener('click', async () => {
        state.settingsTab = 'addons';
        await openSettings();
      }));
    } catch (err) { body.innerHTML = `<div class="empty-note">${esc(err.message)}</div>`; }
  }

  /* -------------------------------------------------------------- subagents */
  function subagentStatusLabel(status) {
    const en = state.config.ui_lang === 'en';
    return {
      running: en ? 'running' : 'đang chạy', done: en ? 'done' : 'xong',
      error: en ? 'error' : 'lỗi', stopped: en ? 'stopped' : 'đã dừng',
    }[status] || status;
  }

  async function fetchSubagents() {
    if (!state.session) { state.subagents = []; return []; }
    const res = await api('/api/subagents?session_id=' + encodeURIComponent(state.session.id));
    state.subagents = res.subagents || [];
    return state.subagents;
  }

  function updateAgentsBadge() {
    const badge = $('#agentsCount');
    if (!badge) return;
    const count = state.subagents.length;
    badge.textContent = String(count);
    badge.classList.toggle('hidden', !count);
  }

  async function refreshAgentsBadge() {
    try { await fetchSubagents(); } catch (_) { return; }
    updateAgentsBadge();
    if (!$('#subagentsModal').classList.contains('hidden')) renderSubagents();
  }

  function startAgentsPoll() {
    if (state.agentsPollTimer) return;
    state.agentsPollTimer = setInterval(() => {
      if (!state.busy) { stopAgentsPoll(); return; }
      refreshAgentsBadge();
    }, 2000);
  }

  function stopAgentsPoll() {
    if (state.agentsPollTimer) { clearInterval(state.agentsPollTimer); state.agentsPollTimer = null; }
  }

  function openSubagents() {
    openModal('subagentsModal');
    loadSubagents();
    if (state.subagentTimer) clearInterval(state.subagentTimer);
    state.subagentTimer = setInterval(() => {
      if ($('#subagentsModal').classList.contains('hidden')) {
        clearInterval(state.subagentTimer); state.subagentTimer = null; return;
      }
      loadSubagents();
    }, 2000);
  }

  async function loadSubagents() {
    const body = $('#subagentsBody');
    const en = state.config.ui_lang === 'en';
    $('#subagentsTitle').textContent = t('subagents');
    $('#refreshSubagents').textContent = t('retry');
    if (!state.session) { body.innerHTML = `<div class="empty-note">${en ? 'No chat selected' : 'Chưa chọn chat'}</div>`; return; }
    try { await fetchSubagents(); } catch (err) { body.innerHTML = `<div class="row-error">${esc(err.message)}</div>`; return; }
    updateAgentsBadge();
    renderSubagents();
  }

  function renderSubagents() {
    const body = $('#subagentsBody');
    const en = state.config.ui_lang === 'en';
    const subs = state.subagents || [];
    const sig = JSON.stringify(subs.map((s) => [s.id, s.status, s.message_count, (s.totals || {}).total_tokens]));
    if (sig === state.subagentsSig && body.children.length) return;
    state.subagentsSig = sig;
    if (!subs.length) {
      body.innerHTML = `<div class="empty-note">${en ? 'No subagents in this chat yet. The agent creates one with the subagent/task tool.' : 'Phiên này chưa có subagent. Agent tạo subagent bằng tool subagent/task.'}</div>`;
      return;
    }
    body.innerHTML = subs.map((s) => `
      <div class="subagent-row" data-sub="${esc(s.id)}">
        <div class="subagent-main">
          <div class="subagent-title">${icon('agents')}<span class="subagent-type">${esc(s.type)}</span>
            <span class="pill status-${esc(s.status)}">${esc(subagentStatusLabel(s.status))}</span></div>
          <div class="subagent-desc">${esc(s.description || s.title || '')}</div>
          <div class="row-meta">${fmtNum((s.totals || {}).total_tokens || 0)} tok · ${s.message_count || 0} msg${s.summary ? ' · ' + esc(s.summary.slice(0, 120)) : ''}</div>
        </div>
        <div class="btn-row">
          <button class="mini-btn" data-act="view">${esc(t('view'))}</button>
          ${s.status === 'running' ? `<button class="mini-btn" data-act="stop">${esc(t('stop'))}</button>` : ''}
          <button class="mini-btn danger" data-act="delete">${esc(t('del'))}</button>
        </div>
      </div>`).join('');
    body.querySelectorAll('.subagent-row').forEach((row) => {
      const id = row.dataset.sub;
      row.querySelectorAll('[data-act]').forEach((btn) => btn.addEventListener('click', () => subagentAction(btn.dataset.act, id)));
    });
  }

  async function subagentAction(act, id) {
    const en = state.config.ui_lang === 'en';
    if (act === 'view') return openSubagentView(id);
    if (act === 'stop') {
      await fetch('/api/stop', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: id }),
      }).catch(() => {});
      toast(en ? 'Stopping subagent…' : 'Đang dừng subagent…');
      setTimeout(loadSubagents, 500);
      return;
    }
    if (act === 'delete') {
      if (!confirm(en ? 'Delete this subagent and its history?' : 'Xoá subagent và lịch sử của nó?')) return;
      try { await api('/api/session/' + id, { method: 'DELETE' }); } catch (err) { toast('Error: ' + err.message); return; }
      toast(en ? 'Deleted subagent' : 'Đã xoá subagent');
      loadSubagents();
    }
  }

  async function openSubagentView(id) {
    let data;
    try { data = await api('/api/session/' + id); } catch (err) { toast('Error: ' + err.message); return; }
    const session = data.session || {};
    const info = session.subagent || {};
    const en = state.config.ui_lang === 'en';
    const running = info.status === 'running' || state.subagents.some((s) => s.id === id && s.status === 'running');
    $('#subagentViewTitle').textContent = `[${info.type || 'subagent'}] ${info.description || session.title || ''}`;
    const meta = $('#subagentViewMeta');
    meta.innerHTML = `
      <span class="pill status-${esc(running ? 'running' : (info.status || 'done'))}">${esc(subagentStatusLabel(running ? 'running' : (info.status || 'done')))}</span>
      <span class="row-meta">${fmtNum((session.totals || {}).total_tokens || 0)} tok · ${(session.messages || []).length} msg${session.model ? ' · ' + esc(session.model) : ''}</span>
      <span style="flex:1"></span>
      ${running ? `<button class="mini-btn" id="subagentViewStop">${esc(t('stop'))}</button>` : ''}
      <button class="mini-btn" id="subagentViewRefresh">${esc(t('retry'))}</button>
      <button class="mini-btn danger" id="subagentViewDelete">${esc(t('del'))}</button>`;
    $('#subagentViewStop')?.addEventListener('click', async () => {
      await fetch('/api/stop', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: id }),
      }).catch(() => {});
      toast(en ? 'Stopping subagent…' : 'Đang dừng subagent…');
      setTimeout(() => openSubagentView(id), 600);
    });
    $('#subagentViewRefresh').addEventListener('click', () => openSubagentView(id));
    $('#subagentViewDelete').addEventListener('click', async () => {
      if (!confirm(en ? 'Delete this subagent and its history?' : 'Xoá subagent và lịch sử của nó?')) return;
      try { await api('/api/session/' + id, { method: 'DELETE' }); } catch (err) { toast('Error: ' + err.message); return; }
      closeModals();
      toast(en ? 'Deleted subagent' : 'Đã xoá subagent');
      refreshAgentsBadge();
    });
    const body = $('#subagentViewBody');
    body.innerHTML = '';
    const messages = session.messages || [];
    if (!messages.length) body.innerHTML = `<div class="empty-note">${en ? 'No messages yet.' : 'Chưa có tin nhắn.'}</div>`;
    else messages.forEach((m) => body.appendChild(renderStoredMessage(m)));
    openModal('subagentViewModal');
  }

  /* --------------------------------------------------------------- modals */
  function openModal(id) {
    closeModals();
    $('#' + id).classList.remove('hidden');
    $('#backdrop').classList.remove('hidden');
  }
  function closeModals() {
    stopConnectPoll();
    if (state.subagentTimer) { clearInterval(state.subagentTimer); state.subagentTimer = null; }
    ['settingsModal', 'toolsModal', 'connectModal', 'modelPickerModal', 'thinkingModal', 'statsModal',
      'subagentsModal', 'subagentViewModal']
      .forEach((id) => $('#' + id)?.classList.add('hidden'));
    $('#backdrop').classList.add('hidden');
    $('#activityDrawer').classList.add('hidden');
    $('#fileMenu').classList.add('hidden');
  }

  /* ---------------------------------------------------------------- events */
  function bindSettings() {
    $$('#settingsNav button').forEach((btn) => btn.addEventListener('click', () => switchSettingsTab(btn.dataset.stab)));
    $('#cfgEndpoint').addEventListener('change', async (e) => {
      if (!e.target.value) return;
      try {
        const res = await api('/api/endpoints/select', { method: 'POST', body: JSON.stringify({ id: e.target.value }) });
        state.config = res.config || state.config;
        $('#modelLabel').textContent = state.config.model || t('chooseModel');
        $('#cfgModel').value = state.config.model || '';
        $('#cfgModelCurrent').textContent = state.config.model || '—';
        $('#cfgModelSearch').value = '';
        await loadSettingsModels();
      } catch (err) { toast('Error: ' + err.message); }
    });
    $('#cfgModelSearch').addEventListener('input', renderSettingsModelResults);
    $('#cfgLoadModels').addEventListener('click', loadSettingsModels);
    $('#saveConfigBtn').addEventListener('click', saveSettings);
    $('#testBtn').addEventListener('click', async () => {
      const status = $('#connStatus');
      status.textContent = 'Đang kiểm tra…';
      try {
        const res = await api('/api/test', { method: 'POST', body: JSON.stringify({ config: {
          base_url: state.config.base_url || '', api_key: state.config.api_key || '',
          model: $('#cfgModel').value.trim() || state.config.model || '', provider: state.config.provider || 'custom',
        } }) });
        status.textContent = 'Kết nối OK: ' + (res.reply || '(empty)');
      } catch (err) { status.textContent = 'Lỗi: ' + err.message; }
    });
    $('#cfgTheme').addEventListener('change', (e) => applyTheme(e.target.value));
    $('#cfgUiLang').addEventListener('change', (e) => { state.config.ui_lang = e.target.value; applyI18n(); });
    $('#cfgBackground').addEventListener('change', (e) => { state.config.background = e.target.value; applyBackground(e.target.value); });
    $('#bgUploadBtn').addEventListener('click', () => $('#bgFileInput').click());
    $('#bgFileInput').addEventListener('change', (e) => { uploadBackground(e.target.files[0]); e.target.value = ''; });

    $('#epSaveBtn').addEventListener('click', saveEndpointForm);
    $('#epResetBtn').addEventListener('click', () => {
      ['epName', 'epBase', 'epKey', 'epModel'].forEach((id) => { $('#' + id).value = ''; });
      $('#epProvider').value = 'custom';
      delete $('#epSaveBtn').dataset.editing;
      $('#epKey').placeholder = 'sk-...';
      $('#epStatus').textContent = '';
    });
    $('#epProvider').addEventListener('change', (e) => {
      const defaults = { openai: 'https://api.openai.com/v1', gemini: 'https://generativelanguage.googleapis.com/v1beta/openai', 'openai-codex': 'https://chatgpt.com/backend-api/codex', 'github-copilot': 'https://api.githubcopilot.com' };
      if (defaults[e.target.value] && !$('#epBase').value.trim()) $('#epBase').value = defaults[e.target.value];
    });

    $('#ruleScope').addEventListener('change', (e) => {
      const ws = e.target.value === 'workspace';
      $('#ruleName').disabled = ws;
      if (ws) $('#ruleName').value = 'AGENTS.md';
    });
    $('#ruleSaveBtn').addEventListener('click', saveRuleForm);
    $('#ruleNewBtn').addEventListener('click', () => {
      $('#ruleScope').value = 'rules'; $('#ruleName').disabled = false; $('#ruleName').value = ''; $('#ruleContent').value = '';
    });

    $('#skillSaveBtn').addEventListener('click', async () => {
      try {
        await api('/api/skills', { method: 'POST', body: JSON.stringify({
          name: $('#skillName').value.trim(), description: $('#skillDesc').value.trim(), content: $('#skillContent').value,
        }) });
        toast('Skill saved');
        await afterConnect();
        refreshAddons();
      } catch (err) { toast('Error: ' + err.message, 5000); }
    });
    $('#skillResetBtn').addEventListener('click', () => {
      ['skillName', 'skillDesc', 'skillContent'].forEach((id) => { $('#' + id).value = ''; });
    });
    $('#mcpSaveBtn').addEventListener('click', async () => {
      try {
        await api('/api/mcp', { method: 'POST', body: JSON.stringify({
          name: $('#mcpName').value.trim(), url: $('#mcpUrl').value.trim(),
          command: $('#mcpCommand').value.trim(), args: $('#mcpArgs').value.trim(),
        }) });
        toast('MCP server saved');
        await afterConnect();
        refreshAddons();
      } catch (err) { toast('Error: ' + err.message, 5000); }
    });

    $('#exportAllBtn').addEventListener('click', () => downloadExport(''));
    $('#exportCurrentBtn').addEventListener('click', () => {
      if (!state.session) { toast('No chat selected'); return; }
      downloadExport(state.session.id);
    });
    $('#importBtn').addEventListener('click', () => $('#importFileInput').click());
    $('#importFileInput').addEventListener('change', (e) => { importHistoryFile(e.target.files[0]); e.target.value = ''; });
  }

  function bind() {
    bindSettings();
    $('#newChatBtn').addEventListener('click', () => newChat(true));
    $('#searchInput').addEventListener('input', renderSessionList);
    $('#jumpLatest').addEventListener('click', jumpToLatest);
    $('#scroll').addEventListener('scroll', updateJumpButton);
    $('#statsBtn').addEventListener('click', openStats);
    $('#agentsBtn').addEventListener('click', openSubagents);
    $('#refreshSubagents').addEventListener('click', loadSubagents);
    $$('#statsTabs button').forEach((btn) => btn.addEventListener('click', () => {
      state.statsMode = btn.dataset.mode;
      $$('#statsTabs button').forEach((b) => b.classList.toggle('active', b === btn));
      if (state.statsData) renderStatsBody(state.statsData, state.statsMode);
      else openStats();
    }));
    $('#modelSearch').addEventListener('input', (e) => renderModelPicker(e.target.value));
    $('#sendBtn').addEventListener('click', () => {
      // Same button: send when idle, stop the running agent when busy.
      if (state.busy) stopAgent();
      else submit();
    });
    $('#prompt').addEventListener('input', () => {
      autoGrow();
      updateSendButton();
      const value = $('#prompt').value;
      if (/^\/[^\s]*$/.test(value)) showSlash(value.slice(1)); else hideSlash();
    });
    $('#prompt').addEventListener('keydown', (e) => {
      if (state.slashOpen && ['ArrowDown', 'ArrowUp', 'Enter', 'Escape'].includes(e.key)) {
        if (e.key === 'ArrowDown') { state.slashIndex = (state.slashIndex + 1) % state.slashItems.length; markSlash(); e.preventDefault(); return; }
        if (e.key === 'ArrowUp') { state.slashIndex = (state.slashIndex - 1 + state.slashItems.length) % state.slashItems.length; markSlash(); e.preventDefault(); return; }
        if (e.key === 'Enter') { runSlash(state.slashItems[state.slashIndex].id); e.preventDefault(); return; }
        if (e.key === 'Escape') { hideSlash(); e.preventDefault(); return; }
      }
      // Mobile: Enter inserts a newline (send with the button).
      // Desktop: Enter sends, Shift+Enter inserts a newline.
      if (e.key === 'Enter' && !e.shiftKey && !isMobileDevice()) {
        e.preventDefault();
        submit();
      }
    });

    $('#attachBtn').addEventListener('click', (e) => {
      e.stopPropagation();
      $('#fileMenu').classList.toggle('hidden');
    });
    // Both menu items reuse the same file input: that path is known to work on
    // mobile browsers, where clicking a separate hidden input can be ignored.
    const pickFiles = (imagesOnly) => {
      const input = $('#fileInput');
      input.accept = imagesOnly ? 'image/*' : '';
      $('#fileMenu').classList.add('hidden');
      input.click();
    };
    $('#uploadOption').addEventListener('click', () => pickFiles(false));
    $('#imageOption').addEventListener('click', () => pickFiles(true));
    // Direct camera/images shortcut: no menu, works with one tap on mobile.
    $('#imageBtn')?.addEventListener('click', (e) => { e.stopPropagation(); pickFiles(true); });
    $('#modelOption').addEventListener('click', () => { $('#fileMenu').classList.add('hidden'); openModelMenu(); });
    $('#fileInput').addEventListener('change', (e) => { uploadFiles(e.target.files); e.target.value = ''; });
    $('#lightboxClose').addEventListener('click', closeLightbox);
    $('#lightbox').addEventListener('click', (e) => { if (e.target.id === 'lightbox') closeLightbox(); });
    document.addEventListener('click', (e) => {
      if (!e.target.closest('#fileMenu') && !e.target.closest('#attachBtn')) $('#fileMenu').classList.add('hidden');
      // Mobile hamburger sidebar: tapping outside closes it.
      if (window.innerWidth <= 720 && !$('#app').classList.contains('sidebar-closed')
          && !e.target.closest('#sidebar') && !e.target.closest('#openSidebar')) {
        $('#app').classList.add('sidebar-closed');
      }
    });
    // Esc interrupts the running agent, like the CLI shortcut.
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && state.busy) { stopAgent(); e.preventDefault(); }
    });

    $('#modelBtn').addEventListener('click', openModelPicker);
    $('#settingsBtn').addEventListener('click', openSettings);
    $('#sideSettingsBtn').addEventListener('click', openSettings);
    $('#toolsBtn').addEventListener('click', openTools);
    $('#activityBtn').addEventListener('click', () => {
      const drawer = $('#activityDrawer');
      if (!drawer.classList.contains('hidden')) { drawer.classList.add('hidden'); return; }
      closeModals();
      drawer.classList.remove('hidden');
    });
    $('#themeBtn').addEventListener('click', async () => {
      const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      applyTheme(theme);
      state.config.theme = theme;
      try { await api('/api/config', { method: 'POST', body: JSON.stringify({ config: { theme } }) }); } catch (_) {}
    });
    $('#reloadBtn').addEventListener('click', async () => {
      await api('/api/reload', { method: 'POST', body: '{}' });
      state.commands = (await api('/api/commands')).commands || [];
      toast('Đã reload skills, plugins, MCP');
    });
    $$('[data-close]').forEach((btn) => btn.addEventListener('click', closeModals));
    $('#backdrop').addEventListener('click', closeModals);
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeLightbox(); });
    $$('#toolTabs button').forEach((btn) => btn.addEventListener('click', () => renderToolsTab(btn.dataset.tab)));

    $('#openSidebar').addEventListener('click', () => $('#app').classList.remove('sidebar-closed'));
    $('#closeSidebar').addEventListener('click', () => $('#app').classList.add('sidebar-closed'));
    $('#showSidebar').addEventListener('click', () => $('#app').classList.toggle('sidebar-closed'));
    $('#micBtn').addEventListener('click', () => {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) { toast('Trình duyệt không hỗ trợ voice input'); return; }
      const rec = new SR();
      rec.lang = 'vi-VN';
      rec.onresult = (e) => {
        const text = e.results[0][0].transcript;
        $('#prompt').value = (($('#prompt').value || '') + ' ' + text).trim();
        $('#prompt').dispatchEvent(new Event('input'));
        $('#prompt').focus();
      };
      rec.start();
      toast('Đang nghe…');
    });
  }

  async function init() {
    bind();
    await loadConfig();
    await loadLanguages();
    state.commands = (await api('/api/commands')).commands || [];
    await loadSessions();
    if (state.sessions.length) await loadSession(state.sessions[0].id);
    else await newChat();
    updateSendButton();
  }

  init().catch((err) => toast('Khởi tạo lỗi: ' + err.message, 6000));
})();
