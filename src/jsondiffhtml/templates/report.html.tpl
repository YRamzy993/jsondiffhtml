<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>%TITLE%</title>
  <style>%STYLES%</style>
</head>
<body data-report-title="%TITLE%">
<div class="app">
  <aside class="sidebar">
    %LOGO%
    <h1>%TITLE%</h1>
    <div class="stats">
      <div class="stat changed"><span>Changed</span><span>%CHANGED_LEN%</span></div>
      <div class="stat added"><span>Added</span><span>%ADDED_LEN%</span></div>
      <div class="stat removed"><span>Removed</span><span>%REMOVED_LEN%</span></div>
      <div class="stat ignored" id="stat-ignored"><span>Ignored</span><span id="ignored-count">0</span></div>
    </div>
    <nav>
      <ul>
        <li><a href="#changed">Changed values</a></li>
        <li><a href="#added">Added objects</a></li>
        <li><a href="#removed">Removed objects</a></li>
      </ul>
    </nav>
    <div class="sidebar-actions">
      <button type="button" class="sidebar-btn" id="export-btn" title="Download all annotations as JSON">Export annotations</button>
      <button type="button" class="sidebar-btn sidebar-btn--danger" id="clear-btn" title="Clear ignore marks and comments for this report">Clear annotations</button>
    </div>
  </aside>

  <main class="main">
    <header class="page-header">
      <h1>%TITLE%</h1>
      <div class="subtitle">%SUBTITLE%</div>
    </header>

    <div class="toolbar">
      <input type="search" id="search" placeholder="Filter by path, value, or label..." aria-label="Filter diff items">
      <button class="filter-btn active" data-filter="all">All</button>
      <button class="filter-btn" data-filter="changed">Changed</button>
      <button class="filter-btn" data-filter="added">Added</button>
      <button class="filter-btn" data-filter="removed">Removed</button>
      <label class="hide-ignored-toggle">
        <input type="checkbox" id="hide-ignored">
        <span>Hide ignored</span>
      </label>
    </div>

    %CONTENT%
  </main>
</div>

<script>
(function () {
  // ---------- Persistence ----------
  var TITLE = document.body.dataset.reportTitle || "JSON Diff Report";
  var STORAGE_KEY = "jsondiffhtml::annotations::" + TITLE;

  function loadState() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return {};
      var parsed = JSON.parse(raw);
      return (parsed && typeof parsed === "object") ? parsed : {};
    } catch (e) { return {}; }
  }
  function saveState(state) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }
    catch (e) { /* quota / disabled storage — silently degrade */ }
  }

  var state = loadState();

  // ---------- Filter buttons ----------
  var filterButtons = document.querySelectorAll('.filter-btn');
  filterButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      filterButtons.forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      var f = btn.dataset.filter;
      document.querySelectorAll('.section').forEach(function (s) {
        s.style.display = (f === 'all' || s.classList.contains(f)) ? '' : 'none';
      });
    });
  });

  // ---------- Search ----------
  var search = document.getElementById('search');
  if (search) {
    search.addEventListener('input', function () {
      var q = search.value.toLowerCase();
      document.querySelectorAll('.diff-item').forEach(function (item) {
        if (!q) { item.classList.remove('hidden-by-search'); return; }
        var text = item.textContent.toLowerCase();
        item.classList.toggle('hidden-by-search', text.indexOf(q) === -1);
      });
    });
  }

  // ---------- Annotations ----------
  var items = document.querySelectorAll('.diff-item[data-item-key]');
  var ignoredCountEl = document.getElementById('ignored-count');

  function updateIgnoredCount() {
    if (!ignoredCountEl) return;
    var n = document.querySelectorAll('.diff-item.ignored').length;
    ignoredCountEl.textContent = String(n);
  }

  function applyItemState(item) {
    var key = item.dataset.itemKey;
    var entry = state[key] || {};
    var checkbox = item.querySelector('.ignore-checkbox');
    var comment = item.querySelector('.comment-box');
    if (checkbox) checkbox.checked = !!entry.ignored;
    item.classList.toggle('ignored', !!entry.ignored);
    if (comment) comment.value = entry.comment || "";
    item.classList.toggle('has-comment', !!(entry.comment && entry.comment.trim()));
  }

  // Hydrate each item from storage and attach listeners
  items.forEach(function (item) {
    applyItemState(item);

    var checkbox = item.querySelector('.ignore-checkbox');
    if (checkbox) {
      checkbox.addEventListener('change', function () {
        var key = item.dataset.itemKey;
        state[key] = state[key] || {};
        state[key].ignored = checkbox.checked;
        // Tidy up: drop empty entries so export stays clean
        if (!state[key].ignored && !state[key].comment) delete state[key];
        saveState(state);
        item.classList.toggle('ignored', checkbox.checked);
        updateIgnoredCount();
      });
    }

    var comment = item.querySelector('.comment-box');
    if (comment) {
      var debounce = null;
      comment.addEventListener('input', function () {
        if (debounce) clearTimeout(debounce);
        debounce = setTimeout(function () {
          var key = item.dataset.itemKey;
          state[key] = state[key] || {};
          state[key].comment = comment.value;
          if (!state[key].ignored && !state[key].comment) delete state[key];
          saveState(state);
          item.classList.toggle('has-comment', !!comment.value.trim());
        }, 150);
      });
    }
  });

  updateIgnoredCount();

  // ---------- Hide ignored toggle ----------
  var hideIgnored = document.getElementById('hide-ignored');
  if (hideIgnored) {
    // Restore toggle state (per-report)
    var hideKey = STORAGE_KEY + "::hide-ignored";
    hideIgnored.checked = localStorage.getItem(hideKey) === "1";
    document.body.classList.toggle('hide-ignored-mode', hideIgnored.checked);
    hideIgnored.addEventListener('change', function () {
      document.body.classList.toggle('hide-ignored-mode', hideIgnored.checked);
      try { localStorage.setItem(hideKey, hideIgnored.checked ? "1" : "0"); }
      catch (e) {}
    });
  }

  // ---------- Export annotations ----------
  var exportBtn = document.getElementById('export-btn');
  if (exportBtn) {
    exportBtn.addEventListener('click', function () {
      var payload = {
        report_title: TITLE,
        exported_at: new Date().toISOString(),
        annotations: state,
      };
      var blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      var safeName = TITLE.replace(/[^a-z0-9_\-]+/gi, '_').replace(/^_+|_+$/g, '') || 'report';
      a.download = safeName + '_annotations.json';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    });
  }

  // ---------- Clear annotations ----------
  var clearBtn = document.getElementById('clear-btn');
  if (clearBtn) {
    clearBtn.addEventListener('click', function () {
      if (!confirm('Clear all ignore marks and comments for this report?')) return;
      state = {};
      saveState(state);
      items.forEach(function (item) {
        var cb = item.querySelector('.ignore-checkbox');
        var cm = item.querySelector('.comment-box');
        if (cb) cb.checked = false;
        if (cm) cm.value = "";
        item.classList.remove('ignored', 'has-comment');
      });
      updateIgnoredCount();
    });
  }
})();
</script>
</body>
</html>
