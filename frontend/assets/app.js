/* =========================================================
   NutriScan AI – app.js
   ========================================================= */
// API base: empty = relative to current host (works locally AND on Cloud Run)
const API = '';

// ── State ──────────────────────────────────────────────────
let currentUser = null;
let authToken   = null;
let todayData   = null;

// ── Bootstrap ──────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  authToken   = localStorage.getItem('ns_token');
  currentUser = JSON.parse(localStorage.getItem('ns_user') || 'null');
  updateGreetingTime();
  if (authToken && currentUser) {
    if (!currentUser.age) { showView('profileSetup'); }
    else                   { showView('app'); initApp(); }
  } else {
    showView('auth');
  }
});

function showView(v) {
  document.getElementById('authView').classList.add('hidden');
  document.getElementById('profileSetupView').classList.add('hidden');
  document.getElementById('appView').classList.add('hidden');
  if (v === 'auth')         document.getElementById('authView').classList.remove('hidden');
  else if (v === 'profileSetup') document.getElementById('profileSetupView').classList.remove('hidden');
  else                      document.getElementById('appView').classList.remove('hidden');
}

// ── Greeting ───────────────────────────────────────────────
function updateGreetingTime() {
  const h = new Date().getHours();
  const g = h < 12 ? 'Good Morning' : h < 17 ? 'Good Afternoon' : 'Good Evening';
  const el = document.getElementById('dashGreetName');
  if (el) el.textContent = (currentUser?.full_name || currentUser?.username || 'User') + '!';
  const dt = document.getElementById('dashDate');
  if (dt) dt.textContent = new Date().toLocaleDateString('en-US',{weekday:'long',year:'numeric',month:'long',day:'numeric'});
}

// ── API helper ─────────────────────────────────────────────
async function apiFetch(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
  if (authToken) headers['Authorization'] = 'Bearer ' + authToken;
  if (opts.body instanceof FormData) delete headers['Content-Type'];
  const res = await fetch(API + path, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || 'Request failed');
  return data;
}

// ── Auth Tab ───────────────────────────────────────────────
function switchTab(tab) {
  document.getElementById('loginForm').classList.toggle('hidden', tab !== 'login');
  document.getElementById('registerForm').classList.toggle('hidden', tab !== 'register');
  document.getElementById('tabLogin').classList.toggle('active', tab === 'login');
  document.getElementById('tabRegister').classList.toggle('active', tab === 'register');
}

async function handleLogin(e) {
  e.preventDefault();
  const btn = document.getElementById('loginBtn');
  setLoading(btn, 'loginBtnText', 'Signing in…');
  try {
    const data = await apiFetch('/api/auth/login', {
      method:'POST',
      body: JSON.stringify({ email: v('loginEmail'), password: v('loginPassword') })
    });
    saveSession(data);
  } catch(err) { toast(err.message, 'error'); }
  finally { setLoading(btn, 'loginBtnText', 'Sign In', false); }
}

async function handleRegister(e) {
  e.preventDefault();
  const btn = document.getElementById('registerBtn');
  setLoading(btn, 'registerBtnText', 'Creating account…');
  try {
    const data = await apiFetch('/api/auth/register', {
      method:'POST',
      body: JSON.stringify({
        email: v('regEmail'), username: v('regUsername'),
        password: v('regPassword'), full_name: v('regFullName')
      })
    });
    saveSession(data);
  } catch(err) { toast(err.message, 'error'); }
  finally { setLoading(btn, 'registerBtnText', 'Create Account', false); }
}

function saveSession(data) {
  authToken   = data.access_token;
  currentUser = data.user;
  localStorage.setItem('ns_token', authToken);
  localStorage.setItem('ns_user', JSON.stringify(currentUser));
  if (!currentUser.age) { showView('profileSetup'); }
  else { showView('app'); initApp(); }
}

function handleLogout() {
  authToken = null; currentUser = null;
  localStorage.removeItem('ns_token');
  localStorage.removeItem('ns_user');
  showView('auth');
}

// ── Profile Setup ──────────────────────────────────────────
function selectProfile(type) {
  document.querySelectorAll('.profile-card-option').forEach(c => c.classList.remove('selected'));
  document.querySelector(`[data-type="${type}"]`).classList.add('selected');
  document.getElementById('profileType').value = type;
}

async function handleProfileSetup(e) {
  e.preventDefault();
  const btn = document.getElementById('profileBtn');
  setLoading(btn, 'profileBtnText', 'Calculating…');
  try {
    const user = await apiFetch('/api/auth/profile', {
      method:'PUT',
      body: JSON.stringify({
        profile_type: v('profileType'),
        age: parseInt(v('profileAge')),
        gender: v('profileGender'),
        weight_kg: parseFloat(v('profileWeight')),
        height_cm: parseFloat(v('profileHeight')),
        activity_level: v('profileActivity')
      })
    });
    currentUser = user;
    localStorage.setItem('ns_user', JSON.stringify(user));
    toast('Profile set up successfully! 🎉', 'success');
    showView('app'); initApp();
  } catch(err) { toast(err.message, 'error'); }
  finally { setLoading(btn, 'profileBtnText', 'Calculate My Goals 🎯', false); }
}

function showPage(page) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  const pg = document.getElementById('page-' + page);
  if (pg) pg.classList.add('active');
  const nav = document.getElementById('nav-' + page);
  if (nav) nav.classList.add('active');
  closeSidebar(); // close on mobile after nav
  if (page === 'dashboard') loadDashboard();
  if (page === 'history')   loadHistory();
  if (page === 'profile')   renderProfilePage();
  if (page === 'log')       renderLogPage();
}

// ── App Init ───────────────────────────────────────────────
function initApp() {
  updateGreetingTime();
  renderSidebar();
  loadDashboard();
}

// ── Sidebar toggle (mobile) ────────────────────────────────
function toggleSidebar() {
  const sidebar  = document.getElementById('sidebar');
  const overlay  = document.getElementById('sidebarOverlay');
  const hamburger= document.getElementById('hamburgerBtn');
  const isOpen   = sidebar.classList.contains('open');
  if (isOpen) { closeSidebar(); }
  else {
    sidebar.classList.add('open');
    overlay.classList.add('visible');
    hamburger.classList.add('open');
  }
}
function closeSidebar() {
  document.getElementById('sidebar')?.classList.remove('open');
  document.getElementById('sidebarOverlay')?.classList.remove('visible');
  document.getElementById('hamburgerBtn')?.classList.remove('open');
}

function renderSidebar() {
  const u = currentUser;
  if (!u) return;
  const av = document.getElementById('sidebarAvatar');
  const nm = document.getElementById('sidebarName');
  const ty = document.getElementById('sidebarType');
  const ta = document.getElementById('topbarAvatar');
  const initial = (u.full_name || u.username || 'U')[0].toUpperCase();
  if (av) av.textContent = initial;
  if (ta) ta.textContent = initial;
  if (nm) nm.textContent = u.full_name || u.username;
  const types = { general:'🌿 General', diabetic:'💉 Diabetic', gym:'🏋️ Gym/Fitness' };
  if (ty) ty.textContent = types[u.profile_type] || 'General';
}


// ── Dashboard ──────────────────────────────────────────────
async function loadDashboard() {
  try {
    todayData = await apiFetch('/api/food/logs/today');
    renderDashboard(todayData);
  } catch(err) { toast('Could not load today\'s data', 'error'); }
}

function renderDashboard(d) {
  if (!d) return;
  const pct = p => Math.min(Math.round(p), 999);

  // Calorie bar
  const calPct = Math.min((d.total_calories / d.calorie_goal) * 100, 100);
  setEl('dashCalConsumed', Math.round(d.total_calories));
  setEl('dashCalGoal', Math.round(d.calorie_goal));
  setEl('dashCalRemaining', Math.max(0, Math.round(d.calorie_goal - d.total_calories)));
  const bar = document.getElementById('calProgressBar');
  if (bar) { setTimeout(() => bar.style.width = calPct + '%', 100); }

  // Stats
  setEl('statCalories', Math.round(d.total_calories));
  setEl('statCalGoal', Math.round(d.calorie_goal));
  setEl('statProtein', Math.round(d.total_protein_g) + 'g');
  setEl('statProteinGoal', Math.round(d.protein_goal_g));
  setEl('statCarbs', Math.round(d.total_carbs_g) + 'g');
  setEl('statCarbGoal', Math.round(d.carb_goal_g));
  setEl('statFat', Math.round(d.total_fat_g) + 'g');
  setEl('statFatGoal', Math.round(d.fat_goal_g));

  // Rings
  animateRing('ringProtein', d.protein_percentage, '#22d3a0');
  setEl('ringProteinPct', pct(d.protein_percentage) + '%');
  setEl('ringProteinG', Math.round(d.total_protein_g));
  setEl('ringProteinGoal', Math.round(d.protein_goal_g));

  animateRing('ringCarbs', d.carb_percentage, '#38bdf8');
  setEl('ringCarbsPct', pct(d.carb_percentage) + '%');
  setEl('ringCarbsG', Math.round(d.total_carbs_g));
  setEl('ringCarbsGoal', Math.round(d.carb_goal_g));

  animateRing('ringFat', d.fat_percentage, '#fb923c');
  setEl('ringFatPct', pct(d.fat_percentage) + '%');
  setEl('ringFatG', Math.round(d.total_fat_g));
  setEl('ringFatGoal', Math.round(d.fat_goal_g));

  // Meals list
  renderMealList(d.meals, 'dashMealList');

  // Recommendations
  const recEl = document.getElementById('dashRecommendations');
  if (recEl) {
    if (d.recommendations && d.recommendations.length) {
      recEl.innerHTML = d.recommendations.map(r => `<div class="rec-item">${r}</div>`).join('');
    } else {
      recEl.innerHTML = '<div class="rec-item">Log your meals to get personalised AI recommendations! 💡</div>';
    }
  }

  // Profile badge
  const badge = document.getElementById('profileBadge');
  if (badge && currentUser) {
    const bMap = { general:'badge-general', diabetic:'badge-diabetic', gym:'badge-gym' };
    const lMap = { general:'🌿 General', diabetic:'💉 Diabetic', gym:'🏋️ Gym' };
    badge.className = 'badge ' + (bMap[currentUser.profile_type] || 'badge-general');
    badge.textContent = lMap[currentUser.profile_type] || 'General';
  }
}

function animateRing(id, pct, color) {
  const el = document.getElementById(id);
  if (!el) return;
  const r = 46, circ = 2 * Math.PI * r;
  const offset = circ - (Math.min(pct, 100) / 100) * circ;
  el.style.strokeDasharray = circ;
  setTimeout(() => el.style.strokeDashoffset = offset, 100);
}

function renderMealList(meals, containerId) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!meals || !meals.length) {
    el.innerHTML = '<div class="empty-state"><div class="empty-icon">🍽️</div><p>No food logged yet today.<br/>Scan or add food to get started!</p></div>';
    return;
  }
  const icons = { breakfast:'🌅', lunch:'☀️', dinner:'🌙', snack:'🍎' };
  el.innerHTML = meals.map(m => `
    <div class="food-entry">
      <div class="food-entry-icon">${icons[m.meal_type] || '🍽️'}</div>
      <div class="food-entry-info">
        <div class="food-entry-name">${m.food_name}</div>
        <div class="food-entry-meta">${m.portion_size || ''} • P:${Math.round(m.protein_g)}g C:${Math.round(m.carbs_g)}g F:${Math.round(m.fat_g)}g ${m.ai_recognized ? '🤖' : ''}</div>
      </div>
      <div class="food-entry-cal">${Math.round(m.calories)} kcal</div>
      <button class="food-entry-del" onclick="deleteLog(${m.id})" title="Delete">🗑️</button>
    </div>`).join('');
}

async function deleteLog(id) {
  try {
    await apiFetch('/api/food/log/' + id, { method:'DELETE' });
    toast('Entry removed', 'info');
    await loadDashboard();
    renderLogPage();
  } catch(err) { toast(err.message, 'error'); }
}

// ── Food Scanner ───────────────────────────────────────────
let selectedFile = null;

function onDragOver(e) { e.preventDefault(); document.getElementById('uploadZone').classList.add('dragover'); }
function onDrop(e) {
  e.preventDefault();
  document.getElementById('uploadZone').classList.remove('dragover');
  const f = e.dataTransfer.files[0];
  if (f && f.type.startsWith('image/')) loadPreview(f);
}
function onFileSelect(e) { const f = e.target.files[0]; if (f) loadPreview(f); }

function loadPreview(file) {
  selectedFile = file;
  const reader = new FileReader();
  reader.onload = ev => {
    document.getElementById('previewImg').src = ev.target.result;
    document.getElementById('uploadZone').style.display = 'none';
    document.getElementById('scanPreview').style.display = 'block';
  };
  reader.readAsDataURL(file);
}

function resetScan() {
  selectedFile = null;
  document.getElementById('fileInput').value = '';
  document.getElementById('uploadZone').style.display = 'block';
  document.getElementById('scanPreview').style.display = 'none';
  document.getElementById('scanResultArea').innerHTML = `
    <div class="scan-result" style="text-align:center;padding:3rem 2rem;opacity:.5">
      <div style="font-size:3rem;margin-bottom:1rem">🔍</div><p>Scan result will appear here</p>
    </div>`;
}

async function analyzeFood() {
  if (!selectedFile) return;
  const btn = document.getElementById('analyzeBtn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Analyzing…';
  try {
    const fd = new FormData();
    fd.append('file', selectedFile);
    const res = await fetch(API + '/api/food/scan', {
      method:'POST', headers:{ Authorization:'Bearer '+authToken }, body:fd
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Scan failed');
    renderScanResult(data);
  } catch(err) {
    toast(err.message, 'error');
    document.getElementById('scanResultArea').innerHTML = `
      <div class="scan-result"><p style="color:var(--red)">❌ ${err.message}</p>
      <p style="color:var(--text-secondary);font-size:.85rem;margin-top:.5rem">Try searching the food database below.</p></div>`;
  } finally {
    btn.disabled = false; btn.innerHTML = '🔍 Analyze Food';
  }
}

function renderScanResult(data) {
  const area = document.getElementById('scanResultArea');
  if (!data.recognized || !data.items.length) {
    area.innerHTML = `<div class="scan-result">
      <p style="color:var(--orange)">⚠️ Could not identify food automatically.</p>
      <p style="color:var(--text-secondary);font-size:.85rem;margin-top:.5rem">Please search the food database below or add manually.</p>
    </div>`; return;
  }
  const itemsHtml = data.items.map(it => `
    <div class="scan-result-item">
      <div>
        <div style="font-weight:600">${it.name}</div>
        <div style="font-size:.78rem;color:var(--text-secondary)">${it.portion_size} • Confidence: ${Math.round((it.confidence||0.85)*100)}%</div>
      </div>
      <div style="text-align:right">
        <div style="font-weight:700;color:var(--accent-2)">${Math.round(it.calories)} kcal</div>
        <button class="btn btn-green btn-sm" style="margin-top:.3rem" onclick='logScannedItem(${JSON.stringify(it)})'>+ Log</button>
      </div>
    </div>`).join('');

  area.innerHTML = `<div class="scan-result">
    <div style="font-weight:600;margin-bottom:.75rem">🤖 ${data.description}</div>
    ${itemsHtml}
    <div class="scan-macro-grid">
      <div class="scan-macro"><div class="val" style="color:#22d3a0">${Math.round(data.total_protein_g)}g</div><div class="lbl">Protein</div></div>
      <div class="scan-macro"><div class="val" style="color:#38bdf8">${Math.round(data.total_carbs_g)}g</div><div class="lbl">Carbs</div></div>
      <div class="scan-macro"><div class="val" style="color:#fb923c">${Math.round(data.total_fat_g)}g</div><div class="lbl">Fat</div></div>
    </div>
    <button class="btn btn-primary btn-full" style="margin-top:1rem" onclick='logAllScanned(${JSON.stringify(data)})'>+ Log All Items</button>
  </div>`;
}

async function logScannedItem(item) {
  try {
    await apiFetch('/api/food/log', { method:'POST', body: JSON.stringify({
      food_name: item.name, portion_size: item.portion_size, portion_grams: item.portion_grams,
      calories: item.calories, protein_g: item.protein_g, carbs_g: item.carbs_g,
      fat_g: item.fat_g, fiber_g: item.fiber_g||0, sugar_g: item.sugar_g||0,
      sodium_mg: item.sodium_mg||0, meal_type: 'snack'
    })});
    toast(item.name + ' logged! ✅', 'success');
    loadDashboard();
  } catch(err) { toast(err.message, 'error'); }
}

async function logAllScanned(data) {
  for (const item of data.items) await logScannedItem(item);
}

async function searchFood() {
  const name = document.getElementById('foodSearchInput').value.trim();
  if (!name) return;
  const el = document.getElementById('searchResult');
  el.innerHTML = '<div class="spinner" style="margin:1rem auto;display:block"></div>';
  try {
    const data = await apiFetch('/api/food/lookup?food_name=' + encodeURIComponent(name));
    const src = data.source === 'ai' ? '<span style="font-size:.7rem;background:var(--accent);color:#000;padding:.1rem .4rem;border-radius:6px;margin-left:.4rem">🤖 AI</span>' : '';
    el.innerHTML = `
      <div class="scan-result-item" style="margin-top:.5rem">
        <div>
          <div style="font-weight:600">${data.food_name}${src}</div>
          <div style="font-size:.78rem;color:var(--text-secondary)">${data.portion || data.portion_size || ''}</div>
          <div style="font-size:.75rem;margin-top:.2rem">P:<b>${data.protein_g}g</b> C:<b>${data.carbs_g}g</b> F:<b>${data.fat_g}g</b> Fiber:<b>${data.fiber_g||0}g</b> Sugar:<b>${data.sugar_g||0}g</b></div>
        </div>
        <div style="text-align:right">
          <div style="font-weight:700;color:var(--accent-2)">${data.calories} kcal</div>
          <button class="btn btn-green btn-sm" style="margin-top:.3rem" onclick='prefillModal(${JSON.stringify(data)})'>+ Log</button>
        </div>
      </div>`;
  } catch(err) {
    el.innerHTML = `<p style="color:var(--red);font-size:.85rem;padding:.5rem">❌ ${err.message}</p>`;
  }
}

// Store base nutrition per 100g after AI lookup for auto-recalc
let _baseNutrition = null;

async function aiLookupModal() {
  const name = document.getElementById('mFoodName').value.trim();
  const portion = document.getElementById('mPortion').value.trim() || '100g';
  if (!name) { toast('Enter a food name first', 'error'); return; }
  const statusEl = document.getElementById('aiLookupStatus');
  const btn = document.getElementById('aiLookupBtn');
  btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Looking up…';
  statusEl.textContent = '';
  try {
    const data = await apiFetch('/api/food/ai-lookup', {
      method: 'POST',
      body: JSON.stringify({ food_name: name, portion_size: portion })
    });
    const grams = data.portion_grams || 100;
    // Store per-gram base so we can rescale to any portion
    _baseNutrition = {
      per_gram: {
        calories:  (data.calories  || 0) / grams,
        protein_g: (data.protein_g || 0) / grams,
        carbs_g:   (data.carbs_g   || 0) / grams,
        fat_g:     (data.fat_g     || 0) / grams,
        fiber_g:   (data.fiber_g   || 0) / grams,
        sugar_g:   (data.sugar_g   || 0) / grams,
      },
      grams
    };
    sv('mCalories', (data.calories  || 0).toFixed(1));
    sv('mProtein',  (data.protein_g || 0).toFixed(1));
    sv('mCarbs',    (data.carbs_g   || 0).toFixed(1));
    sv('mFat',      (data.fat_g     || 0).toFixed(1));
    sv('mFiber',    (data.fiber_g   || 0).toFixed(1));
    sv('mSugar',    (data.sugar_g   || 0).toFixed(1));
    if (data.portion_size) sv('mPortion', data.portion_size);
    sv('mQuantity', 1);
    sv('mPortionGrams', grams);
    const src = data.source === 'ai' ? '🤖 AI-estimated' : '📂 From database';
    statusEl.textContent = `✅ ${src} — edit Quantity or Weight to auto-recalculate`;
    statusEl.style.color = 'var(--accent)';
  } catch(err) {
    statusEl.textContent = '❌ ' + err.message;
    statusEl.style.color = 'var(--red)';
  } finally {
    btn.disabled = false; btn.innerHTML = '🤖 AI Lookup';
  }
}

function recalcFromGrams() {
  if (!_baseNutrition) return;
  const grams = parseFloat(document.getElementById('mPortionGrams').value) || 0;
  // Update the quantity field automatically based on original base grams
  const q = grams / _baseNutrition.grams;
  sv('mQuantity', q.toFixed(q % 1 === 0 ? 0 : 2));
  _applyNutritionGrams(grams);
}

function recalcFromQuantity() {
  if (!_baseNutrition) return;
  const qty = parseFloat(document.getElementById('mQuantity').value) || 0;
  // Update the grams field automatically based on multiplier
  const grams = qty * _baseNutrition.grams;
  sv('mPortionGrams', Math.round(grams));
  _applyNutritionGrams(grams);
}

function _applyNutritionGrams(grams) {
  const b = _baseNutrition.per_gram;
  sv('mCalories', (b.calories  * grams).toFixed(1));
  sv('mProtein',  (b.protein_g * grams).toFixed(1));
  sv('mCarbs',    (b.carbs_g   * grams).toFixed(1));
  sv('mFat',      (b.fat_g     * grams).toFixed(1));
  sv('mFiber',    (b.fiber_g   * grams).toFixed(1));
  sv('mSugar',    (b.sugar_g   * grams).toFixed(1));
}

// ── Log Page ───────────────────────────────────────────────
function renderLogPage() {
  const meals = todayData?.meals || [];
  const el = document.getElementById('logMealList');
  if (!el) return;
  if (!meals.length) {
    el.innerHTML = '<div class="empty-state"><div class="empty-icon">📝</div><p>No food logged yet. Start scanning or add manually!</p></div>';
    return;
  }
  const groups = {};
  meals.forEach(m => { (groups[m.meal_type] = groups[m.meal_type]||[]).push(m); });
  const icons = { breakfast:'🌅 Breakfast', lunch:'☀️ Lunch', dinner:'🌙 Dinner', snack:'🍎 Snack' };
  el.innerHTML = Object.entries(groups).map(([type, items]) => `
    <div class="meal-section">
      <div class="meal-section-header">
        <span class="meal-section-title">${icons[type]||type}</span>
        <span style="font-size:.8rem;color:var(--text-secondary)">${Math.round(items.reduce((a,i)=>a+i.calories,0))} kcal</span>
      </div>
      ${items.map(m => `
        <div class="food-entry">
          <div class="food-entry-icon">🍽️</div>
          <div class="food-entry-info">
            <div class="food-entry-name">${m.food_name}</div>
            <div class="food-entry-meta">${m.portion_size||''} • P:${Math.round(m.protein_g)}g C:${Math.round(m.carbs_g)}g F:${Math.round(m.fat_g)}g</div>
          </div>
          <div class="food-entry-cal">${Math.round(m.calories)} kcal</div>
          <button class="food-entry-del" onclick="deleteLog(${m.id})">🗑️</button>
        </div>`).join('')}
    </div>`).join('');
}

// ── History ────────────────────────────────────────────────
async function loadHistory() {
  try {
    const data = await apiFetch('/api/food/history?days=7');
    renderHistory(data);
  } catch(err) { toast('Could not load history', 'error'); }
}

function renderHistory(data) {
  const chart = document.getElementById('historyChart');
  const list  = document.getElementById('historyList');
  if (!data.history || !data.history.length) return;
  const goal = data.calorie_goal || 2000;
  const max  = Math.max(...data.history.map(d=>d.calories), goal);
  chart.innerHTML = [...data.history].reverse().map(d => {
    const h = Math.round((d.calories / max) * 100);
    return `<div class="bar-wrap">
      <div class="bar" style="height:${h}%">
        <div class="bar-tooltip">${Math.round(d.calories)} kcal</div>
      </div>
      <span class="bar-label">${d.date.slice(5)}</span>
    </div>`;
  }).join('');
  list.innerHTML = data.history.map(d => `
    <div class="food-entry">
      <div class="food-entry-icon">📅</div>
      <div class="food-entry-info">
        <div class="food-entry-name">${d.date}</div>
        <div class="food-entry-meta">P:${Math.round(d.protein_g)}g C:${Math.round(d.carbs_g)}g F:${Math.round(d.fat_g)}g • ${d.entries} entries</div>
      </div>
      <div class="food-entry-cal">${Math.round(d.calories)} kcal</div>
    </div>`).join('');
}

// ── Profile Page ───────────────────────────────────────────
function renderProfilePage() {
  const u = currentUser; if (!u) return;
  const info = document.getElementById('profileInfoCard');
  const goals = document.getElementById('profileGoalsCard');
  const typeMap = { general:'🌿 General', diabetic:'💉 Diabetic', gym:'🏋️ Gym/Fitness' };
  const actMap  = { sedentary:'Sedentary', light:'Light', moderate:'Moderate', active:'Active', very_active:'Very Active' };
  if (info) info.innerHTML = `
    <div class="food-entry"><div class="food-entry-icon">👤</div><div class="food-entry-info"><div class="food-entry-name">Name</div><div class="food-entry-meta">${u.full_name||'—'}</div></div></div>
    <div class="food-entry"><div class="food-entry-icon">📧</div><div class="food-entry-info"><div class="food-entry-name">Email</div><div class="food-entry-meta">${u.email}</div></div></div>
    <div class="food-entry"><div class="food-entry-icon">🏷️</div><div class="food-entry-info"><div class="food-entry-name">Profile Type</div><div class="food-entry-meta">${typeMap[u.profile_type]||'General'}</div></div></div>
    <div class="food-entry"><div class="food-entry-icon">⚖️</div><div class="food-entry-info"><div class="food-entry-name">Weight / Height</div><div class="food-entry-meta">${u.weight_kg||'—'} kg / ${u.height_cm||'—'} cm</div></div></div>
    <div class="food-entry"><div class="food-entry-icon">🏃</div><div class="food-entry-info"><div class="food-entry-name">Activity Level</div><div class="food-entry-meta">${actMap[u.activity_level]||'—'}</div></div></div>`;
  if (goals) goals.innerHTML = `
    <div class="food-entry"><div class="food-entry-icon">🔥</div><div class="food-entry-info"><div class="food-entry-name">Daily Calories</div><div class="food-entry-meta">Target</div></div><div class="food-entry-cal">${Math.round(u.daily_calorie_goal||0)} kcal</div></div>
    <div class="food-entry"><div class="food-entry-icon">🥩</div><div class="food-entry-info"><div class="food-entry-name">Protein</div><div class="food-entry-meta">Daily goal</div></div><div class="food-entry-cal">${Math.round(u.protein_goal_g||0)}g</div></div>
    <div class="food-entry"><div class="food-entry-icon">🌾</div><div class="food-entry-info"><div class="food-entry-name">Carbohydrates</div><div class="food-entry-meta">Daily goal</div></div><div class="food-entry-cal">${Math.round(u.carb_goal_g||0)}g</div></div>
    <div class="food-entry"><div class="food-entry-icon">🥑</div><div class="food-entry-info"><div class="food-entry-name">Fats</div><div class="food-entry-meta">Daily goal</div></div><div class="food-entry-cal">${Math.round(u.fat_goal_g||0)}g</div></div>`;
}

// ── Add Food Modal ─────────────────────────────────────────
function openAddFoodModal() {
  document.getElementById('addFoodModal').classList.remove('hidden');
}
function closeAddFoodModal() {
  _baseNutrition = null;
  const statusEl = document.getElementById('aiLookupStatus');
  if (statusEl) { statusEl.textContent = ''; }
  const hint = document.getElementById('portionHint');
  if (hint) hint.textContent = '';
  document.getElementById('addFoodModal').classList.add('hidden');
}

function prefillModal(data) {
  openAddFoodModal();
  const grams = data.grams || data.portion_grams || 100;
  _baseNutrition = {
    per_gram: {
      calories:  (data.calories  || 0) / grams,
      protein_g: (data.protein_g || 0) / grams,
      carbs_g:   (data.carbs_g   || 0) / grams,
      fat_g:     (data.fat_g     || 0) / grams,
      fiber_g:   (data.fiber_g   || 0) / grams,
      sugar_g:   (data.sugar_g   || 0) / grams,
    },
    grams
  };
  sv('mFoodName', data.food_name || data.name || '');
  sv('mPortion',  data.portion || data.portion_size || '');
  sv('mQuantity', 1);
  sv('mPortionGrams', grams);
  sv('mCalories', (data.calories  || 0).toFixed(1));
  sv('mProtein',  (data.protein_g || 0).toFixed(1));
  sv('mCarbs',    (data.carbs_g   || 0).toFixed(1));
  sv('mFat',      (data.fat_g     || 0).toFixed(1));
  sv('mFiber',    (data.fiber_g   || 0).toFixed(1));
  sv('mSugar',    (data.sugar_g   || 0).toFixed(1));
  const statusEl = document.getElementById('aiLookupStatus');
  if (statusEl) {
    statusEl.textContent = '✅ Edit "Quantity" or "Weight" to auto-adjust all macros';
    statusEl.style.color = 'var(--accent)';
  }
}

async function handleAddFood(e) {
  e.preventDefault();
  try {
    await apiFetch('/api/food/log', { method:'POST', body: JSON.stringify({
      food_name: v('mFoodName'), portion_size: v('mPortion'),
      calories: parseFloat(v('mCalories')), protein_g: parseFloat(v('mProtein')),
      carbs_g: parseFloat(v('mCarbs')), fat_g: parseFloat(v('mFat')),
      fiber_g: parseFloat(v('mFiber')||0), sugar_g: parseFloat(v('mSugar')||0),
      meal_type: v('mMealType')
    })});
    closeAddFoodModal();
    toast(v('mFoodName') + ' logged! ✅', 'success');
    e.target.reset();
    await loadDashboard();
    renderLogPage();
  } catch(err) { toast(err.message, 'error'); }
}

// ── Toast ──────────────────────────────────────────────────
function toast(msg, type = 'info') {
  const icons = { success:'✅', error:'❌', info:'ℹ️' };
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `<span>${icons[type]||'ℹ️'}</span><span>${msg}</span>`;
  document.getElementById('toastContainer').prepend(el);
  setTimeout(() => el.remove(), 4000);
}

// ── Utilities ──────────────────────────────────────────────
const v  = id => document.getElementById(id)?.value || '';
const sv = (id, val) => { const el = document.getElementById(id); if (el) el.value = val; };
const setEl = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };

function setLoading(btn, txtId, msg, loading = true) {
  btn.disabled = loading;
  const span = document.getElementById(txtId);
  if (span) span.innerHTML = loading ? `<span class="spinner"></span> ${msg}` : msg;
}

// Close modal on backdrop click
document.addEventListener('click', e => {
  if (e.target.id === 'addFoodModal') closeAddFoodModal();
});
