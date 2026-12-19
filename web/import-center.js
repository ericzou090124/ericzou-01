/* Obsidian 导入中心：全量清单、显式多选、服务端计划、后台任务进度。 */
(function () {
  'use strict';

  const ic = {
    inv: null, targets: null, live: null, jobs: [], selected: new Set(),
    q: '', status: 'all', group: '', subject: '', kind: '', page: 1, pageSize: 40,
    channel: 'auto', openAfter: true, confirm: false, plan: null, planLoading: false,
    planError: '', planSeq: 0, planTimer: null, starting: false, mode: 'loading',
    job: null, pollTimer: null, statusTimer: null, lastJobKey: '', finishedHandled: '',
    inventoryBusy: false,
  };

  const STATE_LABEL = {
    imported: '已入库', ready: '可导入', repair: '可修复', missing: '资产缺失',
    unavailable: '暂不可用',
  };
  const JOB_LABEL = {
    queued: '排队中', running: '导入中', completed: '全部完成', partial: '部分完成',
    failed: '未能导入', cancelled: '已取消', interrupted: '已中断',
  };
  const REASON_LABEL = {
    qq_offline_no_local: 'QQ 离线且没有本机副本', local_copy_missing: '本机副本不可用',
    no_available_channel: '当前没有可用来源', not_in_catalog: '已不在当前抓取目录',
    qq_file_unavailable: 'QQ 文件 UUID 已失效，需重新分享或用本机副本',
    already_imported: '目标库中已完整入库',
  };
  const CHANNEL_LABEL = { local: '本机副本', qq: 'QQ 下载', vault: '库内原文件修复' };

  function icById(id) {
    const items = (ic.inv && ic.inv.items) || [];
    return items.find(function (x) { return x.id === id; });
  }
  function icBytes(n) {
    n = Number(n || 0);
    if (n < 1024) return n + ' B';
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
    if (n < 1024 * 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + ' MB';
    return (n / 1024 / 1024 / 1024).toFixed(2) + ' GB';
  }
  function icStopTimers() {
    if (ic.pollTimer) clearTimeout(ic.pollTimer);
    if (ic.statusTimer) clearInterval(ic.statusTimer);
    if (ic.planTimer) clearTimeout(ic.planTimer);
    ic.pollTimer = null; ic.statusTimer = null; ic.planTimer = null;
  }
  window.importCenterOnClose = icStopTimers;

  function icShell() {
    return [
      '<div class="ic-head">',
      '  <div class="ic-title-wrap"><span class="eyebrow">OBSIDIAN · IMPORT CENTER</span>',
      '    <h2>导入中心 <span>从已抓取资料中自由选择</span></h2>',
      '    <p>逐项查看来源与目标库健康度，确认后生成可追踪任务；不会自动替你补选文件。</p></div>',
      '  <div class="ic-head-actions"><button class="btn small" id="ic-refresh">刷新状态</button>',
      '    <button class="btn small btn-quiet" id="ic-close">关闭 ✕</button></div>',
      '</div><div id="ic-status" class="ic-status"></div><div id="ic-body" class="ic-body"></div>',
    ].join('');
  }

  function icStatusHtml() {
    if (!ic.inv) return '';
    const s = (ic.live && ic.live.source) || ic.inv.source || {};
    const q = (ic.live && ic.live.login) || ic.inv.qq || {};
    const sm = ic.inv.summary || {};
    const t = ic.inv.target || {};
    let tone = 'off', label = 'QQ 离线 · 可使用本机副本';
    if (q.account_conflict) { tone = 'danger'; label = '账号冲突 · 等待处理'; }
    else if (s.mode === 'live' && s.qq_online) { tone = 'ok'; label = 'QQ 在线 · 群文件接口就绪'; }
    else if (q.is_login && !q.onebot_online) { tone = 'warn'; label = 'QQ 已登录 · 接口启动中'; }
    else if (s.mode === 'snapshot') { tone = 'warn'; label = '离线快照 · 仅本机副本可导入'; }
    const updated = ic.inv.generated_at ? ic.inv.generated_at.replace('T', ' ').slice(0, 19) : '';
    return [
      '<div class="ic-live ' + tone + '"><span class="ic-pulse"></span><div><strong>', esc(label), '</strong>',
      '<small>', s.mode === 'live' ? '实时来源' : '目录快照', ' · 清单读取 ', esc(updated), '</small></div></div>',
      '<div class="ic-metrics">',
      '<div class="ic-metric"><b>', sm.total || 0, '</b><span>已抓取</span></div>',
      '<div class="ic-metric ok"><b>', sm.imported || 0, '</b><span>库内完整</span></div>',
      '<div class="ic-metric local"><b>', sm.local_ready || 0, '</b><span>本机可导入</span></div>',
      '<div class="ic-metric qq"><b>', sm.qq_ready || 0, '</b><span>QQ 可下载</span></div>',
      ((sm.missing || 0) > 0 ? '<div class="ic-metric danger"><b>' + (sm.missing || 0) + '</b><span>资产缺失</span></div>' : ''),
      '</div>',
      '<div class="ic-target-chip" title="' + esc(t.path || '') + '"><span>目标库</span><b>', esc(t.name || ''), '</b>',
      '<small>', t.plugin ? 'AI 插件就绪' : '待部署插件', ' · ', esc(t.path || ''), '</small></div>',
    ].join('');
  }
  function icRenderStatus() {
    const el = $('#ic-status');
    if (el) el.innerHTML = icStatusHtml();
  }

  function icFacet(field) {
    const map = {};
    ((ic.inv && ic.inv.items) || []).forEach(function (x) { if (x[field]) map[x[field]] = (map[x[field]] || 0) + 1; });
    return Object.keys(map).sort(function (a, b) { return b.length - a.length || a.localeCompare(b, 'zh-CN'); })
      .map(function (k) { return { name: k, count: map[k] }; });
  }
  function icOptions(list, current, allLabel) {
    return '<option value="">' + esc(allLabel) + '</option>' + list.map(function (o) {
      return '<option value="' + esc(o.name) + '"' + (o.name === current ? ' selected' : '') + '>' + esc(o.name) + ' · ' + o.count + '</option>';
    }).join('');
  }
  function icFiltered() {
    const key = ic.q.trim().toLowerCase();
    const terms = key ? key.split(/\s+/) : [];
    return ((ic.inv && ic.inv.items) || []).filter(function (x) {
      if (ic.group && x.group !== ic.group) return false;
      if (ic.subject && x.subject !== ic.subject) return false;
      if (ic.kind && x.kind !== ic.kind) return false;
      if (ic.status === 'selectable' && !x.selectable) return false;
      if (ic.status === 'ready' && !(x.status === 'ready' || x.status === 'missing')) return false;
      if (ic.status === 'local' && !x.local_ready) return false;
      if (ic.status === 'qq' && !x.qq_ready) return false;
      if (ic.status === 'repair' && x.status !== 'repair') return false;
      if (ic.status === 'missing' && x.status !== 'missing') return false;
      if (ic.status === 'imported' && x.status !== 'imported') return false;
      if (ic.status === 'unavailable' && x.status !== 'unavailable') return false;
      if (terms.length) {
        const hay = [x.name, x.group, x.subject, x.kind, x.id].join(' ').toLowerCase();
        if (!terms.every(function (t) { return hay.indexOf(t) >= 0; })) return false;
      }
      return true;
    });
  }
  function icAvailability(x) {
    const a = [];
    if (x.status === 'imported') a.push('<span class="ic-badge ok">已入库</span>');
    if (x.status === 'repair') a.push('<span class="ic-badge repair">仅重建笔记</span>');
    if (x.status === 'missing') a.push('<span class="ic-badge danger">资产缺失</span>');
    if (x.qq_unavailable && !x.qq_ready) a.push('<span class="ic-badge danger" title="QQ 返回 real fileUUID not found；刷新拿到同一 file_id 时不会再次误报可下载">QQ 文件已失效</span>');
    (x.channels || []).forEach(function (c) {
      if (c === 'local') a.push('<span class="ic-badge local" title="白名单目录中文件名精确匹配">本机副本</span>');
      if (c === 'qq') a.push('<span class="ic-badge qq" title="QQ 在线，可尝试获取直链">QQ 下载</span>');
    });
    if (x.status === 'unavailable') a.push('<span class="ic-badge off">暂无来源</span>');
    if (x.status === 'repair') a.push('<span class="ic-badge off">无需重新下载</span>');
    return a.join('');
  }

  function icRenderCenter() {
    ic.mode = 'center'; icRenderStatus();
    const body = $('#ic-body');
    if (!body || !ic.inv) return;
    const sm = ic.inv.summary || {};
    const target = ic.inv.target || {};
    const vaults = (ic.targets && ic.targets.vaults) || [];
    const targetOpts = vaults.map(function (v) {
      const selected = String(v.path).toLowerCase() === String(target.path || '').toLowerCase();
      return '<option value="' + esc(v.path) + '"' + (selected ? ' selected' : '') + '>' + esc(v.name) + ' · ' + esc(v.path) + '</option>';
    }).join('') + '<option value="__new__">＋ 新建一个 Obsidian 库…</option>';
    const statusOpts = [
      ['all', '全部状态'], ['selectable', '尚可导入 / 修复'], ['ready', '待导入'], ['local', '本机副本可用'],
      ['qq', 'QQ 可下载'], ['repair', '仅重建笔记'], ['missing', '资产缺失'], ['imported', '已入库'], ['unavailable', '暂不可用'],
    ].map(function (o) { return '<option value="' + o[0] + '"' + (ic.status === o[0] ? ' selected' : '') + '>' + o[1] + '</option>'; }).join('');
    const recent = ic.jobs && ic.jobs.length ? ic.jobs[0] : null;
    const recentHtml = recent ? [
      '<div class="ic-recent"><span>最近任务 · ', esc(JOB_LABEL[recent.state] || recent.state), ' · ',
      Number((recent.progress && recent.progress.succeeded) || 0), '/', Number((recent.progress && recent.progress.total) || 0),
      ' 成功</span><button class="link" id="ic-view-last">查看逐项结果</button></div>',
    ].join('') : '';
    body.innerHTML = [
      '<div class="ic-layout"><section class="ic-main">',
      '<div class="ic-tools">',
      '<label class="ic-search"><span>⌕</span><input id="ic-q" value="', esc(ic.q), '" placeholder="搜文件名、群聊、学科、类型或编号…"></label>',
      '<select id="ic-status">', statusOpts, '</select>',
      '<select id="ic-group">', icOptions(icFacet('group'), ic.group, '全部群聊'), '</select>',
      '<select id="ic-subject">', icOptions(icFacet('subject'), ic.subject, '全部学科'), '</select>',
      '<select id="ic-kind">', icOptions(icFacet('kind'), ic.kind, '全部类型'), '</select>',
      '</div>', recentHtml,
      '<div class="ic-selectbar"><div><strong id="ic-filter-count">—</strong><span class="ic-selected-count">已选 <b id="ic-sel-count">0</b> 项</span></div>',
      '<div class="ic-select-actions"><button class="btn small" id="ic-select-filter">追加选择当前筛选</button>',
      '<button class="btn small btn-quiet" id="ic-clear">清空选择</button></div></div>',
      '<div id="ic-list" class="ic-list"></div><div id="ic-pager" class="ic-pager"></div>',
      '</section><aside class="ic-side">',
      '<section class="ic-side-card ic-dest"><div class="ic-side-title"><span>01</span><div><b>导入目标库</b><small>真实写入这个 Obsidian 库</small></div></div>',
      '<div class="ic-vault-path" title="', esc(target.path || ''), '"><b>', esc(target.name || ''), '</b><small>', esc(target.path || ''), '</small></div>',
      '<div class="ic-health-row"><span class="', target.exists ? 'ok' : 'bad', '">', target.exists ? '目录存在' : '目录缺失', '</span>',
      '<span class="', target.plugin ? 'ok' : 'warn', '">', target.plugin ? 'AI 插件就绪' : '插件待部署', '</span></div>',
      '<details class="ic-target-change"><summary>更换已有库或新建库</summary>',
      '<select id="ic-target-select">', targetOpts, '</select><input id="ic-new-name" placeholder="新库名称（选“新建”时填写）">',
      '<button class="btn small" id="ic-target-apply">切换并迁移到该库</button>',
      '<p>切换到另一库时会把当前已入库资料迁移过去；不会删除旧库里的手工笔记。</p></details></section>',
      '<section class="ic-side-card"><div class="ic-side-title"><span>02</span><div><b>选择读取通道</b><small>不可用的条目会在计划里明确拦截</small></div></div>',
      '<label class="ic-radio"><input type="radio" name="ic-channel" value="auto"' + (ic.channel === 'auto' ? ' checked' : '') + '><span><b>智能选择</b><small>本机副本优先；没有副本或副本失败时才用 QQ 下载</small></span></label>',
      '<label class="ic-radio"><input type="radio" name="ic-channel" value="local"' + (ic.channel === 'local' ? ' checked' : '') + '><span><b>仅本机副本</b><small>只读白名单目录，稳定、无需联网</small></span></label>',
      '<label class="ic-radio"><input type="radio" name="ic-channel" value="qq"' + (ic.channel === 'qq' ? ' checked' : '') + '><span><b>仅 QQ 在线下载</b><small>离线时不会执行，也不会偷偷换来源</small></span></label></section>',
      '<section class="ic-side-card ic-plan-card"><div class="ic-side-title"><span>03</span><div><b>核对计划并确认</b><small>计划只读；确认后才创建后台任务</small></div></div>',
      '<div id="ic-plan" class="ic-plan"></div>',
      '<label class="ic-check-line"><input type="checkbox" id="ic-open-after"' + (ic.openAfter ? ' checked' : '') + '><span>完成后自动在 Obsidian 打开本次报告</span></label>',
      '<label class="ic-check-line ic-confirm"><input type="checkbox" id="ic-confirm"' + (ic.confirm ? ' checked' : '') + '><span>我已核对选中的文件和目标库，确认真实写入本机 Obsidian</span></label>',
      '<button class="btn primary ic-start" id="ic-start" disabled>请选择要导入的文件</button>',
      '<div class="ic-target-note">本工具只会处理这里明确选择的条目；不会自动取前 30 个，也不会导入未勾选文件。</div>',
      '</section></aside></div>',
    ].join('');
    $('#ic-q').oninput = function (e) { ic.q = e.target.value || ''; ic.page = 1; icRenderList(); };
    $('#ic-status').onchange = function (e) { ic.status = e.target.value; ic.page = 1; icRenderList(); };
    $('#ic-group').onchange = function (e) { ic.group = e.target.value; ic.page = 1; icRenderList(); };
    $('#ic-subject').onchange = function (e) { ic.subject = e.target.value; ic.page = 1; icRenderList(); };
    $('#ic-kind').onchange = function (e) { ic.kind = e.target.value; ic.page = 1; icRenderList(); };
    $('#ic-clear').onclick = function () { ic.selected.clear(); icInvalidatePlan(); icRenderList(); };
    $('#ic-refresh2') && ($('#ic-refresh2').onclick = function () { icReloadInventory(true); });
    $('#ic-view-last') && ($('#ic-view-last').onclick = function () { if (recent) icShowJob(recent); });
    document.querySelectorAll('input[name="ic-channel"]').forEach(function (el) {
      el.onchange = function () { ic.channel = el.value; icInvalidatePlan(); icSchedulePlan(260); };
    });
    $('#ic-open-after').onchange = function (e) { ic.openAfter = e.target.checked; };
    $('#ic-confirm').onchange = function (e) { ic.confirm = e.target.checked; icRenderPlan(); };
    $('#ic-start').onclick = icStartJob;
    $('#ic-target-apply').onclick = icChangeTarget;
    $('#ic-target-select').onchange = function () {
      const isNew = $('#ic-target-select').value === '__new__';
      $('#ic-new-name').style.display = isNew ? '' : 'none';
      if (isNew) $('#ic-new-name').focus();
    };
    $('#ic-target-select').onchange();
    icRenderList();
  }

  function icRenderList() {
    if (ic.mode !== 'center' || !ic.inv) return;
    const xs = icFiltered();
    const pages = Math.max(1, Math.ceil(xs.length / ic.pageSize));
    ic.page = Math.max(1, Math.min(ic.page, pages));
    const start = (ic.page - 1) * ic.pageSize;
    const rows = xs.slice(start, start + ic.pageSize);
    $('#ic-filter-count').innerHTML = '筛选出 <b>' + xs.length + '</b> / ' + ((ic.inv.items || []).length) + ' 条已抓取资料';
    const list = $('#ic-list');
    if (!rows.length) {
      list.innerHTML = '<div class="ic-empty"><b>没有符合条件的资料</b><span>可以清空搜索或切换筛选条件；已选文件不会因筛选改变而丢失。</span></div>';
    } else {
      list.innerHTML = rows.map(function (x, i) {
        const checked = ic.selected.has(x.id);
        const ext = String(x.ext || '').replace(/^\./, '').slice(0, 5).toUpperCase() || 'FILE';
        const cls = String(x.ext || '').replace(/^\./, '').replace(/[^a-z0-9]/g, '').slice(0, 5) || 'file';
        return [
          '<div class="ic-row', checked ? ' selected' : '', ' s-', x.status, '" data-id="', esc(x.id), '">',
          '<input type="checkbox" data-ic-id="', esc(x.id), '" aria-label="选择 ', esc(x.name), '"', checked ? ' checked' : '', x.selectable ? '' : ' disabled', '>',
          '<span class="ic-fileicon ic-ft-', esc(cls), '">', esc(ext), '</span>',
          '<div class="ic-info"><div class="ic-name" title="', esc(x.name), '">', esc(x.name), '</div>',
          '<div class="ic-meta"><span>', esc(x.subject || '综合'), '</span><i>·</i><span>', esc(x.kind || '其他资料'), '</span><i>·</i><span>', esc(x.group || '未知来源'), '</span><i>·</i><span>', esc(x.size || ''), '</span></div></div>',
          '<div class="ic-avail">', icAvailability(x), '</div><span class="ic-row-no">', start + i + 1, '</span></div>',
        ].join('');
      }).join('');
      list.querySelectorAll('input[data-ic-id]').forEach(function (el) {
        el.onchange = function () {
          const id = el.dataset.icId;
          if (el.checked) ic.selected.add(id); else ic.selected.delete(id);
          const row = el.closest('.ic-row'); if (row) row.classList.toggle('selected', el.checked);
          icInvalidatePlan(); icRenderSelection(); icSchedulePlan(160);
        };
      });
    }
    $('#ic-pager').innerHTML = xs.length ? [
      '<button class="btn small" id="ic-prev"', ic.page <= 1 ? ' disabled' : '', '>上一页</button>',
      '<span>第 <b>', ic.page, '</b> / ', pages, ' 页 · 本页 ', rows.length, ' 条</span>',
      '<button class="btn small" id="ic-next"', ic.page >= pages ? ' disabled' : '', '>下一页</button>',
    ].join('') : '';
    if ($('#ic-prev')) $('#ic-prev').onclick = function () { ic.page -= 1; icRenderList(); $('.ic-main').scrollTop = 0; };
    if ($('#ic-next')) $('#ic-next').onclick = function () { ic.page += 1; icRenderList(); $('.ic-main').scrollTop = 0; };
    icRenderSelection();
  }

  function icRenderSelection() {
    if (!$('#ic-sel-count')) return;
    $('#ic-sel-count').textContent = String(ic.selected.size);
    const candidates = icFiltered().filter(function (x) { return x.selectable; });
    const addable = candidates.filter(function (x) { return !ic.selected.has(x.id); }).length;
    const btn = $('#ic-select-filter');
    btn.disabled = addable === 0;
    btn.textContent = addable ? '追加选择当前筛选 · ' + addable : '当前筛选已全选';
    btn.onclick = function () {
      if (!addable) return;
      candidates.forEach(function (x) { ic.selected.add(x.id); });
      icInvalidatePlan(); icRenderList(); icSchedulePlan(160);
    };
    $('#ic-clear').disabled = ic.selected.size === 0;
    icRenderPlan();
  }

  function icInvalidatePlan() {
    ic.plan = null; ic.planError = ''; ic.planLoading = false; ic.confirm = false;
    const c = $('#ic-confirm'); if (c) c.checked = false;
    if (ic.planTimer) { clearTimeout(ic.planTimer); ic.planTimer = null; }
  }
  function icSchedulePlan(delay) {
    if (ic.planTimer) clearTimeout(ic.planTimer);
    ic.planTimer = setTimeout(icRequestPlan, delay == null ? 160 : delay);
  }
  async function icRequestPlan() {
    ic.planTimer = null;
    const seq = ++ic.planSeq;
    const ids = Array.from(ic.selected);
    if (!ids.length) { ic.plan = null; ic.planLoading = false; ic.planError = ''; icRenderPlan(); return; }
    ic.plan = null; ic.planLoading = true; ic.planError = ''; icRenderPlan();
    try {
      const r = await api('/api/vault/import/plan', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: ids, channel: ic.channel }) });
      if (seq !== ic.planSeq || ic.mode !== 'center') return;
      ic.plan = r; ic.planLoading = false; ic.planError = '';
    } catch (e) {
      if (seq !== ic.planSeq || ic.mode !== 'center') return;
      ic.plan = null; ic.planLoading = false; ic.planError = e.message || '计划生成失败';
    }
    icRenderPlan();
  }

  function icBlockedHtml(plan) {
    const rows = (plan.blocked || []).slice(0, 4).map(function (b) {
      const x = icById(b.id) || { name: b.id };
      return '<div><span>' + esc(x.name) + '</span><small>' + esc(REASON_LABEL[b.reason_code] || b.reason_code) + '</small></div>';
    }).join('');
    const more = (plan.blocked || []).length > 4 ? '<p>另有 ' + ((plan.blocked || []).length - 4) + ' 项被阻止</p>' : '';
    return rows + more;
  }
  function icRenderPlan() {
    const box = $('#ic-plan'), btn = $('#ic-start');
    if (!box || !btn || ic.mode !== 'center') return;
    if (!ic.selected.size) {
      box.innerHTML = '<div class="ic-plan-empty">尚未选择文件。可在左侧搜索、筛选后逐项勾选，或追加选择当前筛选。</div>';
      btn.disabled = true; btn.textContent = '请先选择文件'; return;
    }
    if (ic.planLoading) {
      box.innerHTML = '<div class="ic-plan-wait"><span class="ic-spin"></span>正在逐项核对来源与目标库…</div>';
      btn.disabled = true; btn.textContent = '正在生成只读计划…'; return;
    }
    if (ic.planError) {
      box.innerHTML = '<div class="ic-plan-error">计划失败：' + esc(ic.planError) + '</div>';
      btn.disabled = true; btn.textContent = '重新选择后重试'; return;
    }
    if (!ic.plan) { btn.disabled = true; btn.textContent = '请核对计划'; return; }
    const sm = ic.plan.summary || {}, rep = Number(sm.repair || 0), fresh = Math.max(0, Number(sm.planned || 0) - rep);
    const parts = [
      '<div class="ic-plan-big"><b>' + Number(sm.planned || 0) + '</b><span>项将进入任务</span><small>约 ' + icBytes(sm.total_bytes) + '</small></div>',
      '<div class="ic-plan-grid">',
      '<span><i class="ok"></i>导入 / 修复 <b>' + Number(sm.planned || 0) + '</b></span>',
      '<span><i class="local"></i>普通导入 <b>' + fresh + '</b></span>',
      '<span><i class="repair"></i>仅重建笔记 <b>' + rep + '</b></span>',
      '<span><i class="off"></i>已入库跳过 <b>' + Number(sm.skipped || 0) + '</b></span>',
      '<span class="' + (Number(sm.blocked || 0) ? 'bad' : '') + '"><i class="off"></i>不可用拦截 <b>' + Number(sm.blocked || 0) + '</b></span>',
      '</div>',
    ];
    if ((ic.plan.blocked || []).length) parts.push('<div class="ic-blocked"><b>这些选择不会执行</b>' + icBlockedHtml(ic.plan) + '</div>');
    if ((ic.plan.skipped || []).length) parts.push('<p class="ic-plan-hint">' + ic.plan.skipped.length + ' 项在目标库中已有原文件、正文和笔记，不会重复写入。</p>');
    parts.push('<p class="ic-plan-hint">通道：' + esc(ic.plan.channel_label || '') + '。实际采用的通道会逐项显示在任务结果里。</p>');
    box.innerHTML = parts.join('');
    const planned = Number(sm.planned || 0);
    btn.disabled = planned <= 0 || !ic.confirm || ic.starting;
    btn.textContent = ic.starting ? '正在创建任务…' : (planned ? '确认并开始导入 · ' + planned + ' 项' : '计划中没有可执行项');
  }

  async function icStartJob() {
    if (!ic.confirm) return toast('请先勾选确认，明确真实写入目标库');
    if (!ic.plan || !ic.plan.plan_id || !Number(ic.plan.summary && ic.plan.summary.planned)) return;
    if (ic.starting) return;
    ic.starting = true; icRenderPlan();
    try {
      const r = await api('/api/vault/import/start', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan_id: ic.plan.plan_id, confirm: true, options: { open_after: ic.openAfter } }) });
      ic.starting = false; ic.plan = null; ic.confirm = false;
      ic.lastJobKey = ''; ic.finishedHandled = ''; icShowJob(r.job); icPollJob(r.job.id);
    } catch (e) {
      ic.starting = false; icRenderPlan(); toast('创建导入任务失败：' + (e.message || '未知原因'), 8000);
    }
  }

  function icResultHtml(res) {
    const ok = !!res.ok, ch = CHANNEL_LABEL[res.channel] || res.channel || '—';
    const action = res.action === 'repair' ? '重建笔记与正文' : '导入';
    const attempts = (res.attempts || []).map(function (a) {
      return (CHANNEL_LABEL[a.channel] || a.channel) + (a.ok ? ' 成功' : ' 失败');
    }).join(' → ');
    return [
      '<div class="ic-result ', ok ? 'ok' : 'bad', '"><span class="ic-result-mark">', ok ? '✓' : '!', '</span>',
      '<div class="ic-result-copy"><b>', esc(res.name || res.id || '未知条目'), '</b><small>', action, ' · ', esc(ch),
      (attempts ? ' · ' + esc(attempts) : ''), '</small>',
      (!ok && res.error ? '<p>' + esc(res.error) + '</p>' : ''), '</div>',
      '<span class="ic-result-state">', ok ? '已写入' : '未写入', '</span></div>',
    ].join('');
  }
  function icShowJob(job) {
    ic.mode = 'job'; ic.job = job; icRenderStatus();
    const body = $('#ic-body'); if (!body) return;
    const p = job.progress || {}, results = job.results || [], terminal = ['completed', 'partial', 'failed', 'cancelled', 'interrupted'].indexOf(job.state) >= 0;
    const shown = terminal ? results : results.slice(-80).reverse();
    const failed = results.filter(function (r) { return !r.ok; });
    const cur = job.current;
    const finish = job.finish || null;
    const open = finish && finish.open ? finish.open : null;
    const openText = open ? (open.opened ? (open.method === 'obsidian_uri' ? '已在 Obsidian 打开本次报告' : '已打开库文件夹（可在 Obsidian 中打开报告）') : '已按选择跳过自动打开') : '';
    body.innerHTML = [
      '<div class="ic-job"><section class="ic-job-card">',
      '<div class="ic-job-head"><div><span class="ic-state-badge ', job.state, '">', esc(JOB_LABEL[job.state] || job.state), '</span>',
      '<h3>', esc(job.target && job.target.name ? job.target.name : 'Obsidian'), ' · 导入任务</h3><p>', esc(job.id), ' · ', esc(job.channel_label || ''), '</p></div>',
      '<div class="ic-job-stats"><span>成功 <b class="ok">', Number(p.succeeded || 0), '</b></span><span>失败 <b class="bad">', Number(p.failed || 0), '</b></span><span>未处理 <b>', Math.max(0, Number(p.total || 0) - Number(p.done || 0)), '</b></span></div></div>',
      '<div class="ic-progress" role="progressbar" aria-valuenow="', Number(p.percent || 0), '" aria-valuemin="0" aria-valuemax="100"><span style="width:', Number(p.percent || 0), '%"></span></div>',
      '<div class="ic-progress-copy"><b>', Number(p.done || 0), ' / ', Number(p.total || 0), ' · ', Number(p.percent || 0), '%</b>',
      '<span>', cur ? '正在处理：' + esc(cur.name || cur.id) : (terminal ? '任务已结束' : '准备下一项…'), '</span></div>',
      (job.error ? '<div class="ic-job-error">' + esc(job.error) + '</div>' : ''),
      (terminal ? [
        '<div class="ic-finish"><div><b>', finish ? ('实际写入 ' + Number(finish.imported || p.succeeded || 0) + ' 份') : ('实际写入 ' + Number(p.succeeded || 0) + ' 份'), '</b>',
        '<span>', openText || '任务结果与逐项记录已保存在本机 state。', '</span>',
        (finish && finish.report ? '<small>本次报告：' + esc(finish.report) + '</small>' : ''), '</div>',
        '<div class="ic-finish-actions">',
        (failed.length ? '<button class="btn small" id="ic-retry">重试失败项 · ' + failed.length + '</button>' : ''),
        (finish && finish.report ? '<button class="btn small" id="ic-job-open">在 Obsidian 打开报告</button>' : ''),
        '<button class="btn small" id="ic-job-folder">打开库文件夹</button>',
        '<button class="btn primary small" id="ic-job-continue">继续选择其他文件</button></div></div>',
      ].join('') : '<div class="ic-job-actions"><button class="btn small warn" id="ic-cancel-job">取消任务（当前文件完成后停止）</button></div>'),
      '</section><section class="ic-results-card"><div class="ic-results-head"><b>逐项结果</b><span>',
      terminal ? ('共 ' + results.length + ' 条') : (results.length ? ('最近完成的 ' + shown.length + ' 条，最新在上') : '等待第一项完成'),
      '</span></div><div class="ic-results">',
      shown.length ? (terminal ? shown : shown).map(icResultHtml).join('') : '<div class="ic-empty"><b>任务已开始</b><span>每完成一项就会在这里写入真实通道与结果。</span></div>',
      '</div></section></div>',
    ].join('');
    if ($('#ic-cancel-job')) $('#ic-cancel-job').onclick = async function () {
      const b = $('#ic-cancel-job'); b.disabled = true; b.textContent = '正在请求取消…';
      try { await api('/api/vault/import/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: job.id }) }); }
      catch (e) { toast('取消失败：' + e.message, 7000); b.disabled = false; b.textContent = '取消任务（当前文件完成后停止）'; }
    };
    if ($('#ic-job-open')) $('#ic-job-open').onclick = async function () {
      try {
        const d = await api('/api/vault/open-obsidian', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ file: finish.report || '' }) });
        toast(d.opened ? '已在 Obsidian 打开本次报告' : ('请手动打开：' + d.path), 7000);
      } catch (e) { toast('打开失败：' + e.message); }
    };
    if ($('#ic-job-folder')) $('#ic-job-folder').onclick = async function () {
      try { const d = await api('/api/vault/open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); toast(d.opened ? '已打开库文件夹：' + d.path : '库路径：' + d.path, 7000); }
      catch (e) { toast('打开失败：' + e.message); }
    };
    if ($('#ic-job-continue')) $('#ic-job-continue').onclick = function () { ic.selected.clear(); ic.confirm = false; icOpenCenterData(false); };
    if ($('#ic-retry')) $('#ic-retry').onclick = function () {
      ic.selected = new Set(failed.map(function (r) { return r.id; }).filter(function (id) { return !!icById(id); }));
      ic.q = ''; ic.status = 'all'; ic.group = ''; ic.subject = ''; ic.kind = ''; ic.page = 1; ic.confirm = false; ic.plan = null;
      icOpenCenterData(false);
    };
  }

  async function icHandleFinished(job) {
    if (ic.finishedHandled === job.id) return;
    ic.finishedHandled = job.id;
    try { await Promise.all([loadState(), reload(), loadVault()]); } catch (_) { /* 主页面刷新失败不抹掉任务结果 */ }
  }
  function icPollJob(id) {
    if (ic.pollTimer) clearTimeout(ic.pollTimer);
    async function tick() {
      if ($('#modal').classList.contains('hidden') || !ic.job || ic.job.id !== id) return;
      try {
        const r = await api('/api/vault/import/job?id=' + encodeURIComponent(id));
        const job = r.job, key = job.state + '|' + JSON.stringify(job.progress || {}) + '|' + JSON.stringify(job.current || null) + '|' + String(job.error || '');
        ic.job = job;
        if (key !== ic.lastJobKey) { ic.lastJobKey = key; if (ic.mode === 'job') icShowJob(job); }
        const terminal = ['completed', 'partial', 'failed', 'cancelled', 'interrupted'].indexOf(job.state) >= 0;
        if (terminal) { icHandleFinished(job); return; }
        ic.pollTimer = setTimeout(tick, 650);
      } catch (e) { ic.pollTimer = setTimeout(tick, 1800); }
    }
    tick();
  }

  async function icSyncLive() {
    if (!ic.inv || $('#modal').classList.contains('hidden')) return;
    try {
      const pair = await Promise.all([api('/api/state'), api('/api/qqlogin/status')]);
      const old = ic.live || {};
      const oldSource = old.source || {}, oldLogin = old.login || {};
      ic.live = { source: pair[0].source || {}, login: pair[1] || {} };
      icRenderStatus();
      const modeChanged = String(oldSource.mode || '') !== String(ic.live.source.mode || '') ||
        Boolean(oldSource.qq_online) !== Boolean(ic.live.source.qq_online) ||
        Boolean(oldLogin.onebot_online) !== Boolean(ic.live.login.onebot_online) ||
        Boolean(oldLogin.account_conflict) !== Boolean(ic.live.login.account_conflict);
      if (modeChanged && ic.mode === 'center' && !ic.inventoryBusy) icReloadInventory(false);
    } catch (_) { /* 状态轮询失败保留上一份并等待下次 */ }
  }
  function icStartStatusPoll() {
    if (ic.statusTimer) clearInterval(ic.statusTimer);
    ic.statusTimer = setInterval(icSyncLive, 5000);
  }

  async function icReloadInventory(showToast) {
    if (ic.inventoryBusy) return;
    ic.inventoryBusy = true;
    const rb = $('#ic-refresh'); if (rb) { rb.disabled = true; rb.textContent = '扫描中…'; }
    try {
      const pair = await Promise.all([api('/api/vault/import/catalog'), api('/api/vault/targets')]);
      ic.inv = pair[0]; ic.targets = pair[1]; ic.live = { source: ic.inv.source, login: ic.inv.qq };
      const selectable = {}; ic.inv.items.forEach(function (x) { if (x.selectable) selectable[x.id] = 1; });
      ic.selected.forEach(function (id) { if (!selectable[id]) ic.selected.delete(id); });
      icRenderStatus();
      if (ic.mode === 'center') { icRenderCenter(); icSchedulePlan(20); }
      if (showToast) toast('已重新扫描：' + ic.inv.summary.total + ' 条已抓取资料');
    } catch (e) { toast('刷新导入清单失败：' + e.message, 8000); }
    finally { ic.inventoryBusy = false; const b = $('#ic-refresh'); if (b) { b.disabled = false; b.textContent = '刷新状态'; } }
  }

  async function icChangeTarget() {
    if (!ic.inv || !ic.inv.target) return;
    const select = $('#ic-target-select'), name = ($('#ic-new-name').value || '').trim();
    const current = ic.inv.target.path || '';
    let target = null;
    if (name) target = { kind: 'new', name: name };
    else if (select.value === '__new__') return toast('请填写新库名称');
    else if (select.value && select.value.toLowerCase() !== String(current).toLowerCase()) target = { kind: 'existing', path: select.value };
    if (!target) return toast('请选择另一个已有库或填写新库名称');
    const btn = $('#ic-target-apply'); btn.disabled = true; btn.textContent = '正在准备并迁移…';
    try {
      const r = await api('/api/vault/target', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ target: target, open: false }) });
      if (!r.ok) throw new Error(r.error || '切换失败');
      toast('已切换到「' + r.name + '」' + (r.migrated ? '，迁移 ' + r.migrated + ' 份资料' : '')
        + (r.missing_reset ? '，校正 ' + r.missing_reset + ' 条缺失资产标记' : ''), 7000);
      ic.selected.clear(); ic.confirm = false; ic.plan = null;
      await Promise.allSettled([loadVault(), loadState(), reload()]);
      await icReloadInventory(false);
    } catch (e) { btn.disabled = false; btn.textContent = '切换并迁移到该库'; toast('目标库切换失败：' + e.message, 8000); }
  }

  async function icOpenCenterData(reset) {
    ic.mode = 'loading'; icRenderStatus();
    const body = $('#ic-body');
    if (body) body.innerHTML = '<div class="ic-loading"><span class="ic-spin"></span><b>正在同步 QQ、扫描本机副本并核对目标库…</b><small>全量清单只读，不会写入任何文件</small></div>';
    try {
      const rs = await Promise.all([api('/api/vault/import/catalog'), api('/api/vault/import/jobs?limit=12'), api('/api/vault/targets')]);
      ic.inv = rs[0]; ic.jobs = rs[1].jobs || []; ic.targets = rs[2];
      ic.live = { source: ic.inv.source, login: ic.inv.qq };
      if (reset) ic.selected.clear();
      const active = ic.jobs.find(function (j) { return j.state === 'running' || j.state === 'queued'; });
      if (active) { ic.lastJobKey = ''; ic.mode = 'job'; icShowJob(active); icPollJob(active.id); }
      else { ic.mode = 'center'; icRenderCenter(); icSchedulePlan(30); }
      icStartStatusPoll();
    } catch (e) {
      if (body) body.innerHTML = '<div class="ic-load-error"><b>导入中心读取失败</b><span>' + esc(e.message || '未知错误') + '</span><button class="btn" id="ic-retry-load">重试</button></div>';
      if ($('#ic-retry-load')) $('#ic-retry-load').onclick = function () { icOpenCenterData(false); };
    }
  }

  window.vaultImportModal = async function (reset) {
    icStopTimers();
    if (reset !== false) {
      ic.selected = new Set(); ic.q = ''; ic.status = 'all'; ic.group = ''; ic.subject = ''; ic.kind = '';
      ic.page = 1; ic.channel = 'auto'; ic.openAfter = true; ic.confirm = false; ic.plan = null;
      ic.planLoading = false; ic.planError = ''; ic.starting = false; ic.job = null; ic.lastJobKey = '';
      ic.finishedHandled = '';
    }
    modal(icShell(), 'import-center');
    $('#ic-close').onclick = closeModal;
    $('#ic-refresh').onclick = function () { icReloadInventory(true); };
    await icOpenCenterData(false);
  };

  const mainImport = document.getElementById('btn-vault-import');
  if (mainImport) mainImport.onclick = function () { window.vaultImportModal(true); };
  // 可收藏的直达入口：主页地址加 #import 会在加载后直接打开导入中心。
  if (location.hash === '#import') setTimeout(function () { window.vaultImportModal(true); }, 0);
})();
