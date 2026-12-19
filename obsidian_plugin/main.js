const { Plugin, ItemView, PluginSettingTab, Setting, Notice, requestUrl } = require('obsidian');

const VIEW_TYPE = 'resource-manager-ai-view';
const DEFAULTS = {
  serverUrl: 'http://127.0.0.1:8787',
  fastMode: false, autoOpen: true, topK: 8,
  scope: 'ask', group: ''
};
const SCOPES = [
  ['ask', 'AI 问答 · 全部资料'],
  ['all', '全部资料清单'],
  ['vault', '仅已导入正文']
];

class QQAIView extends ItemView {
  constructor(leaf, plugin) { super(leaf); this.plugin = plugin; this.history = []; }
  getViewType() { return VIEW_TYPE; }
  getDisplayText() { return '资源 AI 搜索'; }
  getIcon() { return 'search'; }

  async onOpen() {
    const c = this.containerEl.children[1];
    c.empty(); c.addClass('rm-ai-root');
    c.createEl('div', { cls: 'rm-ai-head', text: '资源 AI 搜索 · Obsidian 知识库' });
    this.status = c.createDiv({ cls: 'rm-ai-status' });
    // 范围控件：群聊 + 库内检索开关
    const filters = c.createDiv({ cls: 'rm-ai-filters' });
    this.dimSel = filters.createEl('select', { cls: 'rm-ai-select' });
    [['subject', '按学科'], ['kind', '按类型'], ['source', '按来源']].forEach(([v, t]) =>
      this.dimSel.createEl('option', { value: v, text: t }));
    this.groupSel = filters.createEl('select', { cls: 'rm-ai-select' });
    this.groupSel.createEl('option', { value: '', text: '全部群聊' });
    this.groupSel.onchange = () => { this.plugin.settings.group = this.groupSel.value; this.plugin.save(); };
    this.scopeSel = filters.createEl('select', { cls: 'rm-ai-select' });
    SCOPES.forEach(([v, t]) => this.scopeSel.createEl('option', { value: v, text: t }));
    // 兼容旧版 vaultOnly 设置
    const saved = this.plugin.settings.scope || (this.plugin.settings.vaultOnly ? 'vault' : 'ask');
    this.scopeSel.value = saved;
    this.scopeSel.onchange = () => { this.plugin.settings.scope = this.scopeSel.value; this.plugin.save(); };
    this.log = c.createDiv({ cls: 'rm-ai-log' });
    this.addMsg('ai', '口语提问即可，如「罗尔中值定理有哪些资料」。AI 检索全部目录，并读取已导入文件的抽取正文；PDF 阅读区保持原版嵌入，回答下方可点击源索引或读取全文。查不到会如实说明，不编造。', []);
    const bar = c.createDiv({ cls: 'rm-ai-bar' });
    this.input = bar.createEl('textarea', { cls: 'rm-ai-input', attr: { placeholder: '例如：给我找一套四六级真题', rows: '2' } });
    this.input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); this.ask(this.input.value); }
    });
    const send = bar.createEl('button', { cls: 'rm-ai-send', text: '提问' });
    send.onclick = () => this.ask(this.input.value);
    const chips = c.createDiv({ cls: 'rm-ai-chips' });
    ['给我找一套四六级真题', '有哪些高数真题？', '复变函数怎么复习？'].forEach(q => {
      const b = chips.createEl('button', { cls: 'rm-ai-chip', text: q });
      b.onclick = () => this.ask(q);
    });
    this.check();
  }

  async check() {
    const base = this.plugin.settings.serverUrl;
    try {
      const r = await requestUrl({ url: base + '/api/vault/status', method: 'GET' });
      const v = JSON.parse(r.text);
      this.status.textContent = `本库已导入 ${v.downloaded}/${v.total} 份 · 独立笔记 ${v.notes} 篇 · 学科导航 ${v.outlines} 页`
        + (v.report_exists ? ` · 导入报告已就绪（🆕 ${v.recent} 份）` : '');
      const cur = this.plugin.settings.group;
      this.groupSel.empty();
      this.groupSel.createEl('option', { value: '', text: '全部群聊' });
      try {
        const g = await requestUrl({ url: base + '/api/groups', method: 'GET' });
        const gd = JSON.parse(g.text);
        (gd.configured || []).forEach(x => this.groupSel.createEl('option', { value: x.display, text: x.display }));
      } catch (e) { /* 群列表不可用时保持「全部群聊」 */ }
      this.groupSel.value = cur || '';
    } catch (e) {
      this.status.textContent = '服务未连接（请先运行 start.bat）';
    }
  }

  addMsg(role, text, sources) {
    const wrap = this.log.createDiv({ cls: 'rm-ai-msg ' + (role === 'me' ? 'me' : 'ai') });
    wrap.createDiv({ cls: 'rm-ai-text', text: text });
    if (sources && sources.length) {
      const box = wrap.createDiv({ cls: 'rm-ai-sources' });
      box.createDiv({ cls: 'rm-ai-srchead', text: '源文件索引' });
      sources.forEach((s) => {
        const row = box.createDiv({ cls: 'rm-ai-source' });
        const tag = s.tag || (s.downloaded ? '已下载' : '仅元数据');
        const title = row.createDiv({ cls: 'rm-ai-srcname', text: `${s.n}. ${s.name} · ${tag}` });
        title.onclick = () => { if (s.note) this.openNote(s.note); else new Notice('该条目尚未下载，无预览笔记'); };
        row.createEl('span', { cls: 'rm-ai-srcpath', text: `${s.domain} / ${s.subject} · ${s.path}` });
        const ops = row.createDiv({ cls: 'rm-ai-ops' });
        const b1 = ops.createEl('button', { text: '打开笔记' });
        b1.onclick = () => s.note ? this.openNote(s.note) : new Notice('尚未下载，无笔记');
        const b2 = ops.createEl('button', { text: '复制路径' });
        b2.onclick = () => { navigator.clipboard.writeText(s.path); new Notice('已复制群内路径'); };
        if (s.id && s.downloaded) {
          const b3 = ops.createEl('button', { text: '读取全文' });
          b3.onclick = () => this.readFull(s.id, s.name);
        }
      });
    }
    this.log.scrollTop = this.log.scrollHeight;
    return wrap;
  }

  openNote(rel) {
    const p = String(rel).replace(/\.md$/, '');
    this.app.workspace.openLinkText(p, '', false).catch(() => new Notice('无法打开笔记：' + rel));
  }

  async readFull(id, name) {
    const pending = this.addMsg('ai', '正在读取全文…', []);
    try {
      const r = await requestUrl({
        url: this.plugin.settings.serverUrl + '/api/vault/content?id=' + encodeURIComponent(id), method: 'GET'
      });
      const d = JSON.parse(r.text);
      pending.remove();
      const body = d.body || d.note_text || '（无正文）';
      this.addMsg('ai', `【${d.name || name} · 全文 ${d.body_chars || 0} 字】\n\n` + body.slice(0, 6000), []);
    } catch (e) {
      pending.remove();
      this.addMsg('ai', '读取全文失败：' + (e && e.message ? e.message : e), []);
    }
  }

  async ask(q) {
    q = (q || '').trim();
    if (!q) return;
    this.input.value = '';
    if (this.groupSel && this.plugin.settings.group) this.groupSel.value = this.plugin.settings.group;
    this.addMsg('me', q, []);
    const pending = this.addMsg('ai', '检索中…', []);
    const base = this.plugin.settings.serverUrl;
    const group = this.plugin.settings.group || this.groupSel.value || '';
    const scope = this.scopeSel ? this.scopeSel.value : (this.plugin.settings.scope || 'ask');
    try {
      if (scope === 'ask') {
        // AI 问答：语料自适应词典召回全部目录 + 已导入正文，交给模型概括
        const url = base + '/api/ask?q=' + encodeURIComponent(q) +
          (this.plugin.settings.fastMode ? '&fast=1' : '') +
          '&group=' + encodeURIComponent(group) + '&dim=' + encodeURIComponent(this.dimSel ? this.dimSel.value : 'subject');
        const r = await requestUrl({ url, method: 'GET' });
        const d = JSON.parse(r.text);
        pending.remove();
        const extra = d.relaxed ? ` · ${d.relaxed}` : '';
        const more = d.total_matched ? ` · 共命中 ${d.total_matched} 份` : '';
        this.addMsg('ai', d.answer + `\n\n[${d.mode} · ${d.took_ms} ms${d.found ? '' : ' · 未命中'}${more}${extra}]`, d.sources || []);
      } else {
        // 清单检索：全部资料（含元数据）或仅已导入正文，命中项可一键读取全文
        const url = base + '/api/vault/search?q=' + encodeURIComponent(q) +
          '&scope=' + (scope === 'vault' ? 'vault' : 'all') +
          '&group=' + encodeURIComponent(group) + '&limit=20';
        const r = await requestUrl({ url, method: 'GET' });
        const d = JSON.parse(r.text);
        pending.remove();
        const srcs = (d.items || []).map((x, i) => ({
          n: i + 1, name: x.name, note: x.note, path: x.path || x.chain,
          domain: x.domain, subject: x.subject, downloaded: !!x.downloaded,
          id: x.id, excerpt: x.excerpt,
          tag: x.has_body ? `含正文 ${x.body_chars} 字` : '仅元数据'
        }));
        this.addMsg('ai', d.answer + `\n\n[${scope === 'vault' ? '仅已导入' : '全部资料'} · 命中 ${d.matched || 0} 份`
          + (d.scanned ? ` / 共 ${d.scanned} 份` : '') + ']', srcs);
      }
    } catch (e) {
      pending.remove();
      this.addMsg('ai', '无法连接本地服务：' + (e && e.message ? e.message : e) + '\n请先双击项目里的 start.bat。', []);
    }
  }
}

module.exports = class ResourceManagerAI extends Plugin {
  async onload() {
    this.settings = Object.assign({}, DEFAULTS, await this.loadData());
    this.registerView(VIEW_TYPE, (leaf) => new QQAIView(leaf, this));
    this.addRibbonIcon('search', '资源 AI 搜索', () => this.activate());
    this.addCommand({ id: 'open-rm-ai', name: '打开资源 AI 搜索', callback: () => this.activate() });
    this.addCommand({ id: 'ask-rm-selection', name: '用选中的文字提问资源库', callback: () => {
      const sel = this.app.workspace.activeEditor?.editor?.getSelection?.() || '';
      this.activate().then(() => {
        const view = this.app.workspace.getLeavesOfType(VIEW_TYPE)[0]?.view;
        if (view) view.ask(sel);
      });
    }});
    this.addSettingTab(new RMSettingTab(this.app, this));
    if (this.settings.autoOpen) this.app.workspace.onLayoutReady(() => this.activate());
  }
  async activate() {
    let leaf = this.app.workspace.getLeavesOfType(VIEW_TYPE)[0];
    if (!leaf) leaf = this.app.workspace.getRightLeaf(false);
    await leaf.setViewState({ type: VIEW_TYPE, active: true });
    this.app.workspace.revealLeaf(leaf);
  }
  async save() { await this.saveData(this.settings); }
  onunload() { this.app.workspace.detachLeavesOfType(VIEW_TYPE); }
};

class RMSettingTab extends PluginSettingTab {
  constructor(app, plugin) { super(app, plugin); this.plugin = plugin; }
  display() {
    const { containerEl } = this; containerEl.empty();
    new Setting(containerEl).setName('本地服务地址').setDesc('仅本机回环地址，默认 http://127.0.0.1:8787')
      .addText(t => t.setValue(this.plugin.settings.serverUrl).onChange(async v => { this.plugin.settings.serverUrl = v; await this.plugin.save(); }));
    new Setting(containerEl).setName('快速模式').setDesc('跳过模型，只用本地检索/摘录，约 0.1 秒')
      .addToggle(t => t.setValue(this.plugin.settings.fastMode).onChange(async v => { this.plugin.settings.fastMode = v; await this.plugin.save(); }));
    new Setting(containerEl).setName('默认检索范围').setDesc('AI 问答覆盖全部目录并读取已导入正文；两种清单模式可直接读取全文')
      .addDropdown(d => {
        SCOPES.forEach(([v, t]) => d.addOption(v, t));
        d.setValue(this.plugin.settings.scope || 'ask');
        d.onChange(async v => { this.plugin.settings.scope = v; await this.plugin.save(); });
      });
    new Setting(containerEl).setName('AI 读取全文').setDesc('抽取正文独立保存供 AI 与检索；PDF 笔记原生嵌入，不会把乱码写进阅读区')
      .addButton(b => b.setButtonText('测试读取').onClick(async () => {
        try {
          const r = await requestUrl({ url: this.plugin.settings.serverUrl + '/api/vault/status', method: 'GET' });
          const v = JSON.parse(r.text);
          new Notice(`AI 可读取 ${v.downloaded} 份已导入资料的抽取正文；独立笔记 ${v.notes} 篇`, 8000);
        } catch (e) { new Notice('服务未连接，请先运行 start.bat'); }
      }));
    new Setting(containerEl).setName('默认群聊范围').setDesc('留空表示全部群聊')
      .addText(t => t.setValue(this.plugin.settings.group).onChange(async v => { this.plugin.settings.group = v.trim(); await this.plugin.save(); }));
    new Setting(containerEl).setName('Obsidian 库状态').setDesc('查看本库路径、已导入数量、独立笔记与学科导航页数')
      .addButton(b => b.setButtonText('查看').onClick(async () => {
        try {
          const r = await requestUrl({ url: this.plugin.settings.serverUrl + '/api/vault/status', method: 'GET' });
          const v = JSON.parse(r.text);
          new Notice(`库：${v.path}\n已导入 ${v.downloaded}/${v.total} 份 · 独立笔记 ${v.notes} 篇 · 学科导航 ${v.outlines} 页`, 10000);
        } catch (e) { new Notice('服务未连接，请先运行 start.bat'); }
      }));
    new Setting(containerEl).setName('启动时自动打开').addToggle(t => t.setValue(this.plugin.settings.autoOpen)
      .onChange(async v => { this.plugin.settings.autoOpen = v; await this.plugin.save(); }));
    new Setting(containerEl).setName('AI 模型设置').setDesc('外部 API / 本地模型在可视化界面的「设置」中配置')
      .addButton(b => b.setButtonText('打开界面').onClick(() => window.open(this.plugin.settings.serverUrl)));
  }
}
