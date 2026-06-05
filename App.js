/* ══════════════════════════════════════════════════════════════
   AGRIGUARD v2.1 — Full JavaScript
   ══════════════════════════════════════════════════════════════ */

/* ── PAGE NAVIGATION ── */
function showPage(id) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  const target = document.getElementById('page-' + id);
  if (target) {
    target.classList.add('active');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
  // Update active nav link
  document.querySelectorAll('.ag-nav-links a').forEach(a => {
    a.classList.toggle('active', a.dataset.page === id);
  });
  // Close mobile menu
  document.getElementById('nav-links-list').classList.remove('open');

  // Trigger page-specific init
  if (id === 'diagnose') initDiagnose();
  if (id === 'weather')  initWeather();
  if (id === 'market' || id === 'mandi') initMandi();
  if (id === 'iot') initIoT();
}

/* ── HAMBURGER ── */
document.getElementById('hamburger-btn').addEventListener('click', () => {
  document.getElementById('nav-links-list').classList.toggle('open');
});

/* ── DISEASE DATA ── */
const DISEASE_DATA = {
  'Apple': [
    { name:'Apple Scab', pathogen:'Venturia inaequalis', confidence:89, severity:'moderate',
      treatments:['<strong>Captan 50% WP</strong> — 2g/L preventive spray.', 'Remove and destroy fallen leaves.'],
      prevention:['Use resistant varieties.', 'Prune trees to improve air circulation.'] },
  ],
  'Corn': [
    { name:'Northern Leaf Blight', pathogen:'Exserohilum turcicum', confidence:85, severity:'moderate',
      treatments:['<strong>Propiconazole 25% EC</strong> — 0.1% spray. Apply at tasseling.',
                  '<strong>Mancozeb 75% WP</strong> — 2g/L every 10 days preventive.',
                  '<strong>Remove crop debris</strong> post-harvest to reduce inoculum.'],
      prevention:['Use resistant hybrids with Ht1 gene.',
                  'Avoid continuous corn — rotate with soybean or wheat.'] },
  ],
  'Grape': [
    { name:'Black Rot', pathogen:'Guignardia bidwellii', confidence:88, severity:'high',
      treatments:['<strong>Mancozeb 75% WP</strong> — 2g/L preventive spray.', 'Remove infected mummies.'],
      prevention:['Prune to improve air circulation.', 'Ensure proper drainage.'] },
  ],
  'Pepper': [
    { name:'Bacterial Spot', pathogen:'Xanthomonas campestris', confidence:82, severity:'moderate',
      treatments:['<strong>Copper Oxychloride 50% WP</strong> — 3g/L spray.', 'Avoid overhead watering.'],
      prevention:['Use disease-free seeds.', 'Rotate crops.'] },
  ],
  'Potato': [
    { name:'Late Blight', pathogen:'Phytophthora infestans', confidence:94, severity:'high',
      treatments:['<strong>Mancozeb 75% WP</strong> — 2.5g/L immediately.', 'Destroy infected plants.'],
      prevention:['Plant certified seed potatoes.', 'Monitor weather for Smith periods.'] },
  ],
  'Strawberry': [
    { name:'Leaf Scorch', pathogen:'Diplocarpon earlianum', confidence:86, severity:'moderate',
      treatments:['<strong>Captan 50% WP</strong> — 2g/L spray.', 'Remove infected leaves.'],
      prevention:['Ensure good spacing.', 'Avoid overhead irrigation.'] },
  ],
  'Tomato': [
    { name:'Early Blight', pathogen:'Alternaria solani', confidence:87, severity:'high',
      treatments:['<strong>Chlorothalonil 75% WP</strong> — 2g/L every 7 days.', 'Remove infected foliage.'],
      prevention:['Rotate crops.', 'Drip irrigate at soil level.'] },
  ]
};

let selectedCrop = 'Apple';

function selectCrop(el) {
  document.querySelectorAll('.crop-chip').forEach(c => c.classList.remove('active'));
  el.classList.add('active');
  selectedCrop = el.textContent.trim().replace(/^[^\w]+/, '').split(' ')[0];
  
  // Re-run diagnosis if a file is already selected/uploaded
  if (window._currentFile) {
    processFile(window._currentFile);
  }
}

function handleDragOver(e) { e.preventDefault(); document.getElementById('upload-zone').classList.add('drag-over'); }
function handleDragLeave()  { document.getElementById('upload-zone').classList.remove('drag-over'); }
function handleDrop(e) { e.preventDefault(); handleDragLeave(); if (e.dataTransfer.files[0]) processFile(e.dataTransfer.files[0]); }
function handleFileSelect(e) { if (e.target.files[0]) processFile(e.target.files[0]); }

// Global AbortController and request tracking for cancelable requests
window._activeScanController = null;
window._scanRequestId = 0;

async function processFile(file) {
  window._currentFile = file;
  const currentReqId = ++window._scanRequestId;

  // Abort any active scan request
  if (window._activeScanController) {
    window._activeScanController.abort();
  }
  window._activeScanController = new AbortController();
  const signal = window._activeScanController.signal;

  const zone = document.getElementById('upload-zone');
  const overlay = document.getElementById('processing-overlay');
  const preview = document.getElementById('preview-img');
  const defContent = document.getElementById('upload-default-content');

  const reader = new FileReader();
  reader.onload = e => {
    preview.src = e.target.result;
    preview.style.display = 'block';
    defContent.style.display = 'none';
  };
  reader.readAsDataURL(file);

  overlay.classList.add('active');
  const steps = ['step1','step2','step3','step4'];
  steps.forEach((s,i) => {
    setTimeout(() => {
      if (currentReqId !== window._scanRequestId) return;
      document.querySelectorAll('.scan-step').forEach(el => el.classList.remove('active'));
      const stp = document.getElementById(s);
      if (stp) stp.classList.add('active');
    }, i * 700);
  });

  try {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('cropType', selectedCrop);
    
    const response = await fetch('http://localhost:8000/api/diagnose', {
      method: 'POST',
      body: formData,
      signal: signal
    });
    
    if (!response.ok) throw new Error('API Error');
    const result = await response.json();
    
    setTimeout(() => {
      if (currentReqId !== window._scanRequestId) return;
      overlay.classList.remove('active');
      showResultFromAPI(result);
    }, 2800);
  } catch (err) {
    if (err.name === 'AbortError') {
      // Ignore aborted requests, a newer request is running
      return;
    }
    console.error(err);
    setTimeout(() => {
      if (currentReqId !== window._scanRequestId) return;
      overlay.classList.remove('active');
      alert('Failed to connect to backend.');
      showResult(); // fallback
    }, 2800);
  }
}

function showResultFromAPI(d) {
  const panel = document.getElementById('result-panel');
  const emptyState = document.getElementById('result-empty-state');
  panel.style.display = 'block';
  if (emptyState) emptyState.style.display = 'none';

  // Normalize confidence
  let confidence = d.confidence;
  if (confidence <= 1.0) confidence = Math.round(confidence * 100);
  else confidence = Math.round(confidence * 100) / 100;

  const crop = d.crop || selectedCrop;
  const severity = d.severity || (confidence >= 85 ? 'high' : confidence >= 60 ? 'moderate' : 'low');
  const disease = d.disease || 'Unknown Disease';
  
  let displayName = d.display_name || disease.replace(/__/g, ' — ').replace(/_/g, ' ');
  // Strip crop name prefix if present (e.g., "Apple Scab" -> "Scab", "Tomato Mosaic Virus" -> "Mosaic Virus")
  const cropPrefix = crop + ' ';
  if (displayName.toLowerCase().startsWith(cropPrefix.toLowerCase())) {
    displayName = displayName.substring(cropPrefix.length);
  }
  if (displayName.toLowerCase().includes('healthy')) {
    displayName = 'Healthy';
  }

  const iconMap = { 'Apple': '🍎', 'Corn': '🌽', 'Grape': '🍇', 'Pepper': '🫑', 'Potato': '🥔', 'Strawberry': '🍓', 'Tomato': '🍅' };
  const resultIcon = document.getElementById('result-icon');
  if (resultIcon) resultIcon.textContent = iconMap[crop] || '🍃';

  document.getElementById('result-disease').textContent = displayName;
  document.getElementById('result-crop').textContent = d.pathogen ? `${crop} · ${d.pathogen}` : `${crop} · Diagnosed via AI`;

  // Model tag
  const modelTag = document.getElementById('result-model-tag');
  if (modelTag) modelTag.textContent = `ResNet-50 · ${crop} model`;

  // ── Confidence Gauge ──
  updateConfidenceGauge(confidence, severity);

  // ── Severity ──
  const sev = document.getElementById('severity-row');
  sev.className = 'severity-indicator ' + severity;
  sev.querySelector('.severity-text').textContent = severity.toUpperCase() + ' SEVERITY';
  sev.querySelector('.severity-desc').textContent = severity === 'high' ? 'Act immediately' : severity === 'moderate' ? 'Act within 3–5 days' : 'Monitor closely';
  sev.querySelector('.severity-dot').style.background = severity === 'high' ? '#ef5350' : severity === 'moderate' ? 'var(--amber)' : 'var(--fern)';

  // ── Low Confidence Warning ──
  const confWarning = document.getElementById('confidence-warning');
  if (confWarning) {
    if (d.low_confidence && d.confidence_warning) {
      confWarning.style.display = 'flex';
      confWarning.innerHTML = `<span class="conf-warn-icon">⚠️</span><span class="conf-warn-text">${d.confidence_warning}</span>`;
    } else {
      confWarning.style.display = 'none';
    }
  }

  // ── Top-5 Predictions Chart ──
  const top5Panel = document.getElementById('top5-panel');
  const top5Chart = document.getElementById('top5-chart');
  if (d.top_5 && d.top_5.length > 0 && top5Panel && top5Chart) {
    top5Panel.style.display = 'block';
    const maxConf = Math.max(...d.top_5.map(t => t.confidence));
    top5Chart.innerHTML = d.top_5.map((t, i) => {
      const pct = maxConf > 0 ? (t.confidence / maxConf) * 100 : 0;
      const rankClass = i === 0 ? 'rank-1' : i === 1 ? 'rank-2' : 'rank-other';
      let name = t.display_name || t.disease.replace(/__/g, ' — ').replace(/_/g, ' ');
      // Strip crop name prefix if present
      if (name.toLowerCase().startsWith(cropPrefix.toLowerCase())) {
        name = name.substring(cropPrefix.length);
      }
      if (name.toLowerCase().includes('healthy')) {
        name = 'Healthy';
      }
      return `<div class="top5-row">
        <div class="top5-rank">#${i+1}</div>
        <div class="top5-name">${name}</div>
        <div class="top5-bar-track"><div class="top5-bar-fill ${rankClass}" style="width:0%"></div></div>
        <div class="top5-conf">${t.confidence}%</div>
      </div>`;
    }).join('');
    // Animate bars
    setTimeout(() => {
      top5Chart.querySelectorAll('.top5-bar-fill').forEach((bar, i) => {
        const pct = maxConf > 0 ? (d.top_5[i].confidence / maxConf) * 100 : 0;
        bar.style.width = pct + '%';
      });
    }, 100);
  } else if (top5Panel) {
    top5Panel.style.display = 'none';
  }

  // ── Disease Information Card ──
  updateDiseaseInfo(disease, crop);

  // ── Treatments ──
  const treatments = d.treatments || ['Apply recommended treatment as per local guidelines.'];
  const prevention = d.prevention || ['Practice crop rotation.', 'Avoid overhead watering.'];

  document.getElementById('treatment-list').innerHTML = treatments.map(t =>
    `<div class="treatment-item"><div class="treatment-dot"></div><div class="treatment-text">${t}</div></div>`).join('');
  document.getElementById('prevention-list').innerHTML = prevention.map(t =>
    `<div class="treatment-item"><div class="treatment-dot" style="background:var(--amber)"></div><div class="treatment-text">${t}</div></div>`).join('');

  // ── AI Advice ──
  const adviceBox = document.getElementById('ai-advice-box');
  if (adviceBox) {
    adviceBox.style.display = 'none';
  }

  // ── Save to Scan History ──
  saveScanHistory({ disease: displayName, crop, confidence, severity, timestamp: Date.now() });

  // Store last result for download
  window._lastDiagResult = { ...d, displayName, crop, confidence, severity, treatments, prevention };

  panel.style.animation = 'none';
  panel.offsetHeight;
  panel.style.animation = 'fadeInUp 0.4s ease both';
}

function updateConfidenceGauge(confidence, severity) {
  const circumference = 2 * Math.PI * 52; // r=52
  const offset = circumference * (1 - confidence / 100);
  const fill = document.getElementById('gauge-fill');
  const text = document.getElementById('gauge-text');
  if (fill) {
    fill.style.strokeDashoffset = offset;
    fill.style.stroke = severity === 'high' ? '#ef5350' : severity === 'moderate' ? '#E8A020' : '#5EAB7A';
  }
  if (text) text.textContent = Math.round(confidence) + '%';
}

const DISEASE_INFO_DB = {
  'Apple Scab':         { pathogen: 'Venturia inaequalis',     type: 'Fungal',    spread: 'Wind, rain splash',      season: 'Spring, Monsoon' },
  'Black Rot':          { pathogen: 'Guignardia bidwellii',    type: 'Fungal',    spread: 'Rain, insects',          season: 'Summer, Monsoon' },
  'Cedar Apple Rust':   { pathogen: 'Gymnosporangium juniperi-virginianae', type: 'Fungal', spread: 'Wind-borne spores', season: 'Spring' },
  'Common Rust':        { pathogen: 'Puccinia sorghi',         type: 'Fungal',    spread: 'Wind-borne spores',      season: 'Monsoon' },
  'Northern Leaf Blight':{ pathogen: 'Exserohilum turcicum',   type: 'Fungal',    spread: 'Wind, rain splash',      season: 'Monsoon, Late summer' },
  'Cercospora Leaf Spot':{ pathogen: 'Cercospora zeae-maydis', type: 'Fungal',    spread: 'Wind, residue',          season: 'Summer, Monsoon' },
  'Leaf Blight':        { pathogen: 'Isariopsis / Pseudocercospora', type: 'Fungal', spread: 'Wind, humidity',     season: 'Monsoon' },
  'Esca':               { pathogen: 'Phaeomoniella, Phaeoacremonium', type: 'Fungal', spread: 'Pruning wounds',   season: 'Summer' },
  'Bacterial Spot':     { pathogen: 'Xanthomonas campestris',  type: 'Bacterial', spread: 'Water splash, contact',  season: 'Warm, humid' },
  'Early Blight':       { pathogen: 'Alternaria solani',       type: 'Fungal',    spread: 'Soil, rain splash',      season: 'All year' },
  'Late Blight':        { pathogen: 'Phytophthora infestans',  type: 'Oomycete',  spread: 'Wind-borne sporangia',   season: 'Cool, wet' },
  'Leaf Scorch':        { pathogen: 'Diplocarpon earlianum',   type: 'Fungal',    spread: 'Rain, overhead water',   season: 'Summer' },
  'Septoria Leaf Spot': { pathogen: 'Septoria lycopersici',    type: 'Fungal',    spread: 'Water splash, contact',  season: 'Monsoon' },
  'Target Spot':        { pathogen: 'Corynespora cassiicola',  type: 'Fungal',    spread: 'Air, contact',           season: 'Warm, humid' },
  'Yellow Leaf Curl':   { pathogen: 'Begomovirus (TYLCV)',     type: 'Viral',     spread: 'Whitefly vector',        season: 'Summer' },
  'Mosaic Virus':       { pathogen: 'Tomato mosaic virus',     type: 'Viral',     spread: 'Contact, seeds',         season: 'All year' },
  'Spider Mites':       { pathogen: 'Tetranychus urticae',     type: 'Pest',      spread: 'Wind, plant contact',    season: 'Hot, dry' },
  'Healthy':            { pathogen: 'None — plant is healthy', type: 'N/A',       spread: 'N/A',                    season: 'N/A' },
};

function updateDiseaseInfo(diseaseKey, crop) {
  const card = document.getElementById('disease-info-card');
  if (!card) return;

  // Try to find a matching entry (case-insensitive)
  const displayName = diseaseKey.replace(/__/g, ' — ').replace(/_/g, ' ');
  const cleanName = displayName.split(' — ').pop().trim();
  
  // Case-insensitive lookup
  const dbKeys = Object.keys(DISEASE_INFO_DB);
  const matchKey = dbKeys.find(k => k.toLowerCase() === cleanName.toLowerCase())
                || dbKeys.find(k => k.toLowerCase() === displayName.toLowerCase());
  const info = matchKey ? DISEASE_INFO_DB[matchKey] : null;

  if (info) {
    card.style.display = 'block';
    document.getElementById('info-pathogen').textContent = info.pathogen;
    document.getElementById('info-type').textContent = info.type;
    document.getElementById('info-spread').textContent = info.spread;
    document.getElementById('info-season').textContent = info.season;
  } else {
    card.style.display = 'none';
  }
}

function saveScanHistory(entry) {
  try {
    let history = JSON.parse(localStorage.getItem('ag_scan_history') || '[]');
    history.unshift(entry);
    if (history.length > 5) history = history.slice(0, 5);
    localStorage.setItem('ag_scan_history', JSON.stringify(history));
    renderScanHistory();
  } catch (e) { /* localStorage not available */ }
}

function renderScanHistory() {
  try {
    const history = JSON.parse(localStorage.getItem('ag_scan_history') || '[]');
    const panel = document.getElementById('scan-history-panel');
    const list = document.getElementById('scan-history-list');
    if (!panel || !list || history.length === 0) return;
    panel.style.display = 'block';
    const iconMap = { 'Apple': '🍎', 'Corn': '🌽', 'Grape': '🍇', 'Pepper': '🫑', 'Potato': '🥔', 'Strawberry': '🍓', 'Tomato': '🍅' };
    list.innerHTML = history.map(h => {
      const ago = getTimeAgo(h.timestamp);
      return `<div class="scan-history-item">
        <div class="shi-icon">${iconMap[h.crop] || '🍃'}</div>
        <div class="shi-info">
          <div class="shi-disease">${h.disease}</div>
          <div class="shi-meta">${h.crop} · ${ago}</div>
        </div>
        <div class="shi-conf">${Math.round(h.confidence)}%</div>
      </div>`;
    }).join('');
  } catch (e) { /* ignore */ }
}

function getTimeAgo(ts) {
  const diff = Date.now() - ts;
  if (diff < 60000) return 'Just now';
  if (diff < 3600000) return Math.floor(diff / 60000) + 'm ago';
  if (diff < 86400000) return Math.floor(diff / 3600000) + 'h ago';
  return Math.floor(diff / 86400000) + 'd ago';
}

function downloadReport() {
  const r = window._lastDiagResult;
  if (!r) { alert('No diagnosis result to download.'); return; }
  const lines = [
    '═══════════════════════════════════════════',
    '          AGRIGUARD — DIAGNOSIS REPORT',
    '═══════════════════════════════════════════',
    '',
    `Date:        ${new Date().toLocaleDateString('en-IN', { year:'numeric', month:'long', day:'numeric', hour:'2-digit', minute:'2-digit' })}`,
    `Crop:        ${r.crop}`,
    `Disease:     ${r.displayName}`,
    `Confidence:  ${Math.round(r.confidence)}%`,
    `Severity:    ${(r.severity || 'unknown').toUpperCase()}`,
    `Model:       ResNet-50 (crop-specific)`,
    '',
    '───────────────────────────────────────────',
    '  TREATMENT PROTOCOL',
    '───────────────────────────────────────────',
    ...r.treatments.map((t, i) => `  ${i+1}. ${t.replace(/<[^>]+>/g, '')}`),
    '',
    '───────────────────────────────────────────',
    '  PREVENTION TIPS',
    '───────────────────────────────────────────',
    ...r.prevention.map((t, i) => `  ${i+1}. ${t.replace(/<[^>]+>/g, '')}`),
    '',
  ];
  if (r.top_5) {
    lines.push('───────────────────────────────────────────');
    lines.push('  ALL PREDICTIONS');
    lines.push('───────────────────────────────────────────');
    r.top_5.forEach((t, i) => {
      const name = t.display_name || t.disease.replace(/__/g, ' — ').replace(/_/g, ' ');
      lines.push(`  #${i+1}  ${name.padEnd(30)} ${t.confidence}%`);
    });
    lines.push('');
  }
  lines.push('═══════════════════════════════════════════');
  lines.push('  Generated by AgriGuard — agriguard.io');
  lines.push('  Free for all Indian farmers');
  lines.push('═══════════════════════════════════════════');

  const blob = new Blob([lines.join('\n')], { type: 'text/plain' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `AgriGuard_Report_${r.crop}_${new Date().toISOString().slice(0,10)}.txt`;
  a.click();
  URL.revokeObjectURL(url);
}

function showResult() {
  const diseases = DISEASE_DATA[selectedCrop] || DISEASE_DATA['Apple'];
  const d = diseases[Math.floor(Math.random() * diseases.length)];
  showResultFromAPI({
    disease: d.name,
    display_name: d.name,
    confidence: d.confidence,
    severity: d.severity,
    crop: selectedCrop,
    pathogen: d.pathogen,
    treatments: d.treatments,
    prevention: d.prevention,
    top_5: [
      { disease: d.name, display_name: d.name, confidence: d.confidence },
      { disease: 'Healthy', display_name: 'Healthy', confidence: Math.max(5, 100 - d.confidence - Math.random()*20) },
    ]
  });
}

function newScan() {
  window._currentFile = null;
  if (window._activeScanController) {
    window._activeScanController.abort();
    window._activeScanController = null;
  }
  document.getElementById('preview-img').style.display = 'none';
  document.getElementById('upload-default-content').style.display = '';
  document.getElementById('file-input').value = '';
  document.getElementById('result-panel').style.display = 'none';
  const emptyState = document.getElementById('result-empty-state');
  if (emptyState) emptyState.style.display = 'flex';
  // Reset gauge
  const fill = document.getElementById('gauge-fill');
  if (fill) fill.style.strokeDashoffset = 326.73;
  // Reset top5
  const top5 = document.getElementById('top5-panel');
  if (top5) top5.style.display = 'none';
  const diseaseInfo = document.getElementById('disease-info-card');
  if (diseaseInfo) diseaseInfo.style.display = 'none';
  // Hide mismatch banner
  const mismatchBanner = document.getElementById('crop-mismatch-banner');
  if (mismatchBanner) mismatchBanner.style.display = 'none';
  // Hide confidence warning
  const confWarning = document.getElementById('confidence-warning');
  if (confWarning) confWarning.style.display = 'none';
}

function rescanWithSuggestedCrop() {
  const suggestedCrop = window._suggestedCrop;
  if (!suggestedCrop) { alert('No suggested crop available.'); return; }

  // Auto-select the correct crop chip
  const chips = document.querySelectorAll('.crop-chip');
  chips.forEach(chip => {
    const chipText = chip.textContent.trim().replace(/^[^\w]+/, '').split(' ')[0];
    if (chipText.toLowerCase() === suggestedCrop.toLowerCase()) {
      chip.classList.add('active');
      selectedCrop = chipText;
    } else {
      chip.classList.remove('active');
    }
  });

  // Re-submit the currently uploaded file
  const fileInput = document.getElementById('file-input');
  if (fileInput && fileInput.files && fileInput.files[0]) {
    processFile(fileInput.files[0]);
  } else {
    // If no file in input (e.g. dropped file), prompt user to re-upload
    alert(`Crop switched to ${suggestedCrop}. Please re-upload your leaf photo.`);
    newScan();
  }
}

function shareResult() {
  const disease = document.getElementById('result-disease').textContent;
  const crop = document.getElementById('result-crop').textContent;
  const conf = document.getElementById('gauge-text')?.textContent || '';
  const shareText = `🌿 AgriGuard Diagnosis\n\n🔬 ${disease}\n🌱 ${crop}\n📊 Confidence: ${conf}\n\nScanned with AgriGuard — Free AI farm disease detection\nhttps://agriguard.io`;

  if (navigator.share) {
    navigator.share({ title: 'AgriGuard Diagnosis', text: shareText }).catch(() => {});
  } else {
    navigator.clipboard.writeText(shareText).then(() => {
      alert('📋 Diagnosis copied to clipboard!');
    }).catch(() => {
      alert(shareText);
    });
  }
}

/* ── WEATHER ── */
const INDIA_STATES = [
  {name:'Maharashtra',loc:'Nagpur'},  {name:'Pune',loc:'Pune'},
  {name:'Nashik',loc:'Nashik'},   {name:'Amravati',loc:'Amravati'},
  {name:'Mumbai',loc:'Mumbai'},  {name:'Aurangabad',loc:'Aurangabad'},
];

const WEATHER_PRESETS = {
  default: {
    location:'Vidarbha, Maharashtra', temp:31, condition:'Partly Cloudy', icon:'⛅',
    feels:'34', humidity:72, dew:22, wind:'14 km/h NW', rain:62, vis:'8 km',
    uv:'UV 6 High', sun:'6:12 / 18:44', pressure:'1008 hPa', aqi:'AQI 42 Good',
    alertTitle:'High Disease Risk — Smith Period Active',
    alertText:'Humidity 72% + temp 31°C + 62% rain = Smith Period active. <strong>Potato and tomato farmers</strong>: apply Mancozeb 75% WP within 24h.',
    riskLevel:'HIGH',
    spray:'Tomorrow 6–9 AM', irrig:'Moderate', gdd:'GDD 18.4', rain_mo:'142 mm', frost:'NONE — Safe',
    forecast:[{day:'Today',icon:'⛅',hi:31,lo:22,rain:'62%'},{day:'Sun',icon:'🌧️',hi:28,lo:21,rain:'78%'},{day:'Mon',icon:'🌧️',hi:26,lo:20,rain:'85%'},{day:'Tue',icon:'⛅',hi:29,lo:21,rain:'40%'},{day:'Wed',icon:'☀️',hi:33,lo:22,rain:'8%'},{day:'Thu',icon:'☀️',hi:34,lo:23,rain:'5%'},{day:'Fri',icon:'🌤️',hi:32,lo:22,rain:'20%'}],
    hourly:[22,24,26,28,30,31,31,30,29,27,25,24],
    rainfall:[12,18,15,3,0,0,4],
  },
  pune: {
    location:'Pune, Maharashtra', temp:28, condition:'Sunny', icon:'☀️',
    feels:'30', humidity:55, dew:18, wind:'10 km/h W', rain:20, vis:'12 km',
    uv:'UV 7 High', sun:'6:18 / 18:40', pressure:'1010 hPa', aqi:'AQI 38 Good',
    alertTitle:'Low Disease Risk',
    alertText:'Conditions currently favorable for crop growth. Spray window: Tomorrow 6–9 AM.',
    riskLevel:'LOW',
    spray:'Tomorrow 6–9 AM', irrig:'Low', gdd:'GDD 16.2', rain_mo:'88 mm', frost:'NONE — Safe',
    forecast:[{day:'Today',icon:'☀️',hi:28,lo:18,rain:'20%'},{day:'Sun',icon:'🌤️',hi:29,lo:19,rain:'15%'},{day:'Mon',icon:'⛅',hi:27,lo:18,rain:'35%'},{day:'Tue',icon:'🌧️',hi:25,lo:17,rain:'65%'},{day:'Wed',icon:'⛅',hi:27,lo:18,rain:'30%'},{day:'Thu',icon:'☀️',hi:30,lo:19,rain:'5%'},{day:'Fri',icon:'☀️',hi:31,lo:20,rain:'5%'}],
    hourly:[18,20,23,26,28,28,27,26,25,23,21,19],
    rainfall:[2,6,0,12,0,0,1],
  },
  lucknow: {
    location:'Lucknow, Uttar Pradesh', temp:26, condition:'Haze', icon:'🌫️',
    feels:'28', humidity:65, dew:19, wind:'8 km/h SE', rain:30, vis:'5 km',
    uv:'UV 5 Moderate', sun:'6:25 / 18:35', pressure:'1012 hPa', aqi:'AQI 118 Unhealthy',
    alertTitle:'Moderate Disease Risk',
    alertText:'Moderate humidity and temperature conditions. Monitor wheat for rust. Apply preventive fungicide if rain forecast exceeds 40%.',
    riskLevel:'MODERATE',
    spray:'Today 6–8 AM', irrig:'Moderate', gdd:'GDD 14.8', rain_mo:'22 mm', frost:'NONE — Safe',
    forecast:[{day:'Today',icon:'🌫️',hi:26,lo:16,rain:'30%'},{day:'Sun',icon:'⛅',hi:28,lo:17,rain:'20%'},{day:'Mon',icon:'☀️',hi:30,lo:18,rain:'5%'},{day:'Tue',icon:'☀️',hi:32,lo:19,rain:'5%'},{day:'Wed',icon:'⛅',hi:29,lo:18,rain:'25%'},{day:'Thu',icon:'🌧️',hi:25,lo:16,rain:'70%'},{day:'Fri',icon:'⛅',hi:27,lo:17,rain:'25%'}],
    hourly:[16,18,21,24,26,26,25,24,23,21,19,17],
    rainfall:[0,0,4,0,6,18,0],
  },
};

function getWeatherPreset(loc) {
  const key = loc.toLowerCase().replace(/\s+/g,'');
  return WEATHER_PRESETS[key] || WEATHER_PRESETS[Object.keys(WEATHER_PRESETS).find(k => key.includes(k) || k.includes(key))] || WEATHER_PRESETS.default;
}

function initWeather() {
  buildStateChips();
  const data = WEATHER_PRESETS.default;
  applyWeatherData(data);
}

function toggleDiagnosticIntegration() {
  const diagIntegration = document.getElementById('iot-diagnostic-integration');
  if (diagIntegration) {
    diagIntegration.style.display = (connectedDevices.length > 0) ? 'block' : 'none';
  }
}



function buildStateChips() {
  const row = document.getElementById('india-states-row');
  if (!row || row.children.length > 0) return;
  INDIA_STATES.forEach(s => {
    const chip = document.createElement('button');
    chip.className = 'india-state-chip';
    chip.textContent = s.name;
    chip.onclick = () => {
      document.querySelectorAll('.india-state-chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      document.getElementById('wx-location-input').value = s.loc + ', ' + s.name;
      // Use preset if available, else default
      const data = getWeatherPreset(s.loc) || WEATHER_PRESETS.default;
      data.location = s.loc + ', ' + s.name;
      applyWeatherData(data);
    };
    row.appendChild(chip);
  });
  // Set Maharashtra active by default
  row.children[0].classList.add('active');
}

async function fetchWeather() {
  const input = document.getElementById('wx-location-input').value.trim();
  if (!input) return;
  try {
    const res = await fetch(`http://localhost:8000/api/weather?location=${encodeURIComponent(input)}`);
    if (!res.ok) throw new Error("API Error");
    const d = await res.json();
    const data = WEATHER_PRESETS.default;
    data.location = d.location;
    data.temp = d.temp;
    data.condition = d.condition;
    data.humidity = d.humidity;
    data.wind = d.wind;
    data.rain = d.rain;
    data.alertTitle = d.alertTitle;
    data.alertText = d.alertText;
    data.riskLevel = d.riskLevel;
    applyWeatherData(data);
  } catch(e) {
    console.error(e);
    // fallback
    const data = getWeatherPreset(input);
    data.location = input;
    applyWeatherData(data);
  }
}

function applyWeatherData(d) {
  const set = (id,val) => { const el = document.getElementById(id); if(el) el.innerHTML = val; };
  set('wx-location', d.location);
  set('wx-updated', 'Updated: Today, ' + new Date().toLocaleTimeString('en-IN', {hour:'2-digit',minute:'2-digit'}) + ' · Source: IMD / OpenWeather API');
  set('wx-icon', d.icon);
  set('wx-temp', d.temp + '<span class="wx-unit">°C</span>');
  set('wx-condition', d.condition);
  set('wx-feels', `Feels like ${d.feels}°C · Humidity ${d.humidity}%`);
  set('wx-wind', d.wind); set('wx-rain', d.rain + '%');
  set('wx-vis', d.vis); set('wx-dew', d.dew + '°C');
  set('wx-uv', d.uv); set('wx-sun', d.sun);
  set('wx-humidity', d.humidity + '%'); set('wx-pressure', d.pressure);
  set('wx-aqi', d.aqi);
  const alert = document.getElementById('wx-alert');
  if (alert) {
    set('wx-alert-text', d.alertText);
    alert.querySelector('.wx-alert-title').textContent = d.alertTitle;
    const badge = document.getElementById('wx-risk-level');
    if (badge) { badge.textContent = d.riskLevel; badge.style.color = d.riskLevel === 'HIGH' ? '#ef5350' : d.riskLevel === 'MODERATE' ? 'var(--amber)' : 'var(--sage)'; }
    alert.style.display = d.riskLevel === 'LOW' ? 'none' : 'flex';
  }
  set('wx-spray', d.spray); set('wx-irrig', d.irrig);
  set('wx-gdd', d.gdd); set('wx-monthly-rain', d.rain_mo);
  const frost = document.getElementById('wx-frost');
  if (frost) { frost.textContent = d.frost; frost.className = 'wx-ext-val ' + (d.frost.includes('NONE') ? 'wx-risk-ok' : 'wx-risk-high'); }
  buildForecastStrip(d.forecast);
  buildHourlyChart(d.hourly);
  buildRainfallBars(d.rainfall, d.forecast);
}

function buildForecastStrip(forecast) {
  const strip = document.getElementById('forecast-strip');
  if (!strip) return;
  strip.innerHTML = forecast.map(f => `
    <div class="forecast-day">
      <div class="fd-day">${f.day}</div>
      <div class="fd-icon">${f.icon}</div>
      <div class="fd-hi">${f.hi}°</div>
      <div class="fd-lo">${f.lo}°</div>
      <div class="fd-rain">${f.rain}</div>
    </div>`).join('');
}

function buildHourlyChart(temps) {
  const el = document.getElementById('hourly-chart');
  if (!el) return;
  const max = Math.max(...temps), min = Math.min(...temps);
  const labels = ['6A','7A','8A','9A','10A','11A','12P','1P','2P','3P','4P','5P'];
  el.innerHTML = temps.map((t,i) => {
    const h = Math.round(((t - min) / (max - min + 1)) * 80 + 15);
    return `<div class="hourly-bar" style="height:${h}%" title="${t}°C"><div class="bar-label">${labels[i]||''}</div></div>`;
  }).join('');
}

function buildRainfallBars(rain, forecast) {
  const el = document.getElementById('rainfall-bars');
  if (!el) return;
  const maxR = Math.max(...rain, 1);
  el.innerHTML = rain.map((r,i) => {
    const h = Math.round((r / maxR) * 80 + 5);
    const day = forecast ? forecast[i]?.day : '';
    return `<div class="rain-bar" style="height:${h}%" title="${r}mm"><div class="rain-bar-label">${day}</div></div>`;
  }).join('');
}

let wxTicker;
function startWeatherTicker() {
  clearInterval(wxTicker);
  wxTicker = setInterval(() => {
    const t = document.getElementById('wx-temp');
    if (!t) return;
    const current = parseInt(t.textContent);
    const jitter = (Math.random() - 0.5) * 0.6;
    t.innerHTML = (current + jitter).toFixed(1) + '<span class="wx-unit">°C</span>';
    const h = document.getElementById('wx-humidity');
    if (h) { const hv = parseInt(h.textContent); h.textContent = Math.min(100, Math.max(30, hv + Math.round((Math.random()-0.5)*2))) + '%'; }
  }, 30000);
}

/* ── MANDI / LIVE API ── */
const DATA_GOV_API_KEY = 'YOUR_API_KEY'; // Replace with actual data.gov.in API key

let marketDataCache = [];

const MANDI_DATA = {
  nagpur: [
    { crop:'🌾 Wheat',    mandi:'Nagpur APMC', modal:'₹2,320', min:'₹2,200', max:'₹2,450', msp:'₹2,275', trend:'up',     change:'+₹45 (+1.9%)' },
    { crop:'🥔 Potato',   mandi:'Nagpur APMC', modal:'₹1,180', min:'₹980',   max:'₹1,350', msp:'—',      trend:'down',   change:'-₹60 (-4.8%)' },
    { crop:'🍅 Tomato',   mandi:'Nagpur APMC', modal:'₹2,800', min:'₹2,400', max:'₹3,200', msp:'—',      trend:'up',     change:'+₹220 (+8.5%)'},
    { crop:'🌿 Cotton',   mandi:'Nagpur APMC', modal:'₹6,850', min:'₹6,500', max:'₹7,100', msp:'₹6,620', trend:'up',     change:'+₹130 (+1.9%)'},
    { crop:'🌾 Soybean',  mandi:'Nagpur APMC', modal:'₹4,200', min:'₹3,950', max:'₹4,400', msp:'₹4,600', trend:'neutral',change:'₹0 (0.0%)'  },
    { crop:'🌽 Corn',     mandi:'Nagpur APMC', modal:'₹2,150', min:'₹2,000', max:'₹2,280', msp:'₹2,090', trend:'up',     change:'+₹80 (+3.9%)'},
    { crop:'🧅 Onion',    mandi:'Nagpur APMC', modal:'₹1,950', min:'₹1,700', max:'₹2,200', msp:'—',      trend:'down',   change:'-₹100 (-4.9%)'},
    { crop:'🌾 Rice',     mandi:'Nagpur APMC', modal:'₹2,300', min:'₹2,183', max:'₹2,450', msp:'₹2,183', trend:'up',     change:'+₹55 (+2.4%)' },
  ],
  pune: [
    { crop:'🍅 Tomato',   mandi:'Pune APMC',   modal:'₹2,400', min:'₹2,000', max:'₹2,800', msp:'—',      trend:'up',     change:'+₹180 (+8.1%)' },
    { crop:'🧅 Onion',    mandi:'Pune APMC',   modal:'₹2,100', min:'₹1,800', max:'₹2,400', msp:'—',      trend:'up',     change:'+₹120 (+6.1%)' },
    { crop:'🥔 Potato',   mandi:'Pune APMC',   modal:'₹1,050', min:'₹900',   max:'₹1,200', msp:'—',      trend:'down',   change:'-₹80 (-7.1%)'  },
    { crop:'🍇 Grape',    mandi:'Nashik APMC', modal:'₹6,200', min:'₹5,800', max:'₹6,600', msp:'—',      trend:'up',     change:'+₹300 (+5.1%)' },
  ],
};

async function fetchLiveMandiPrices(state, district) {
  const dot   = document.getElementById('market-api-dot') || document.getElementById('mandi-api-dot');
  const status= document.getElementById('market-api-status') || document.getElementById('mandi-api-status');
  if (dot)    dot.className = 'api-src-dot loading';
  if (status) status.textContent = 'Fetching live prices from backend…';

  try {
    const url = `http://localhost:8000/api/market?district=${encodeURIComponent(district)}`;
    const response = await fetch(url);
    if (!response.ok) throw new Error('API response: ' + response.status);
    const records = await response.json();

    if (records && records.length > 0) {
      if (dot) dot.className = 'api-src-dot';
      if (status) status.innerHTML = `Live data from <strong>AgriGuard Backend</strong> · ${records.length} records · Updated ${new Date().toLocaleTimeString('en-IN')}`;
      return records;
    }
    throw new Error('No records returned');
  } catch (err) {
    if (dot)    dot.className = 'api-src-dot error';
    if (status) status.innerHTML = `Backend API unavailable · Showing <strong>offline data</strong>`;
    return null; // fall back to static data
  }
}

function renderMandiTable(rows) {
  marketDataCache = rows;
  const tbody = document.getElementById('market-tbody') || document.getElementById('mandi-tbody');
  if (!tbody) return;
  if (!rows || rows.length===0) {
    tbody.innerHTML = '<tr><td colspan="8" style="text-align:center; padding:16px;color:var(--bark);">No records found for this filter.</td></tr>';
    updateMarketSummary([]);
    return;
  }
  tbody.innerHTML = rows.map(r => `
    <tr>
      <td><span class="mandi-crop-name">${r.crop}</span></td>
      <td>${r.mandi}</td>
      <td class="price-modal">${r.modal}/qtl</td>
      <td>${r.min}</td><td>${r.max}</td>
      <td class="msp-col">${r.msp}</td>
      <td><span class="trend-${r.trend}">${r.trend==='up'?'↑':r.trend==='down'?'↓':'→'}</span></td>
      <td class="change-${r.trend==='neutral'?'neutral':r.trend}">${r.change}</td>
    </tr>`).join('');
  updateMarketSummary(rows);
}

function updateMarketSummary(rows) {
  const topGainerEl = document.getElementById('market-top-gainer');
  const topLoserEl  = document.getElementById('market-top-loser');
  const avgModalEl  = document.getElementById('market-average-modal');
  const fastEl      = document.getElementById('market-fast-changing');

  if (!rows || rows.length===0) {
    if (topGainerEl) topGainerEl.textContent = '—';
    if (topLoserEl) topLoserEl.textContent = '—';
    if (avgModalEl) avgModalEl.textContent = '—';
    if (fastEl) fastEl.textContent = '—';
    return;
  }

  const normalized = rows.map(r => {
    const val = parseInt((r.modal||'').replace(/[₹,]/g,''));
    const delta = parseFloat((r.change||'').replace(/[^0-9.-]/g,''));
    return { ...r, modalVal: isNaN(val) ? 0 : val, changeVal: isNaN(delta) ? 0 : delta };
  });

  const average = Math.round(normalized.reduce((sum,r)=>sum+r.modalVal,0) / normalized.length);
  const sortedByChange = [...normalized].sort((a,b)=>b.changeVal-a.changeVal);

  if (topGainerEl) topGainerEl.textContent = `${sortedByChange[0].crop} ${sortedByChange[0].change}`;
  if (topLoserEl) topLoserEl.textContent = `${sortedByChange[sortedByChange.length-1].crop} ${sortedByChange[sortedByChange.length-1].change}`;
  if (avgModalEl) avgModalEl.textContent = `₹${average.toLocaleString('en-IN')}`;
  if (fastEl) fastEl.textContent = `${sortedByChange[0].crop} / ${sortedByChange[sortedByChange.length-1].crop}`;
}

function searchMarket(query) {
  const q = (query||'').trim().toLowerCase();
  const rows = marketDataCache.filter(r => (
    r.crop.toLowerCase().includes(q) ||
    r.mandi.toLowerCase().includes(q) ||
    (r.msp || '').toLowerCase().includes(q)
  ));
  renderMandiTable(q ? rows : marketDataCache);
}

async function updateMandi() {
  const districtEl = document.getElementById('market-district') || document.getElementById('mandi-district');
  const district = districtEl?.value || 'nagpur';
  // Try live API first
  const liveData = await fetchLiveMandiPrices('Maharashtra', district);
  const fallback = MANDI_DATA[district] || MANDI_DATA.nagpur;
  renderMandiTable(liveData || fallback);
}

function initMandi() {
  const today = new Date().toLocaleDateString('en-IN', {year:'numeric',month:'long',day:'numeric'});
  const el = document.getElementById('market-date') || document.getElementById('mandi-date');
  if (el) el.textContent = today;
  updateMandi();
}

/* ── MARKETPLACE ── */
let cart = [];

function filterProducts(btn, cat) {
  document.querySelectorAll('.market-cat-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.product-card').forEach(card => {
    card.classList.toggle('hidden', cat !== 'all' && card.dataset.cat !== cat);
  });
}

function searchProducts(q) {
  const query = q.toLowerCase();
  document.querySelectorAll('.product-card').forEach(card => {
    card.classList.toggle('hidden', query.length > 1 && !card.textContent.toLowerCase().includes(query));
  });
}

function addToCart(name, price) {
  const existing = cart.find(i => i.name === name);
  if (existing) existing.qty += 1;
  else cart.push({ name, price, qty: 1 });
  updateCartUI();
}

function updateCartUI() {
  const summary = document.getElementById('cart-summary');
  if (!summary) return;
  const totalItems = cart.reduce((s,i) => s + i.qty, 0);
  const totalPrice = cart.reduce((s,i) => s + i.price * i.qty, 0);
  const cc = document.getElementById('cart-count');
  const ct = document.getElementById('cart-total');
  if (cc) cc.textContent = `${totalItems} item${totalItems!==1?'s':''}`;
  if (ct) ct.textContent = `₹${totalPrice.toLocaleString('en-IN')}`;
  summary.style.display = totalItems > 0 ? 'flex' : 'none';
}

function checkout() {
  const total = cart.reduce((s,i) => s + i.price * i.qty, 0);
  alert(`🛒 Order Summary:\n\n${cart.map(i=>`• ${i.name} × ${i.qty} = ₹${(i.price*i.qty).toLocaleString('en-IN')}`).join('\n')}\n\nTotal: ₹${total.toLocaleString('en-IN')}\n\nPayment gateway coming soon!`);
}

/* ── FARM TOOLS ── */
const CROP_CALENDARS = {
  corn:   [{m:'Jun',a:'Sow'},{m:'Jul',a:'Irrigate'},{m:'Aug',a:'Fertilize'},{m:'Sep',a:'Spray'},{m:'Oct',a:'Harvest'},{m:'Nov',a:'Store'}],
  rice:   [{m:'Jun',a:'Sow'},{m:'Jul',a:'Transplant'},{m:'Aug',a:'Weed'},{m:'Sep',a:'Fertilize'},{m:'Oct',a:'Harvest'},{m:'Nov',a:'Thresh'}],
  mango:  [{m:'Dec',a:'Flower'},{m:'Jan',a:'Thin'},{m:'Feb',a:'Spray'},{m:'Mar',a:'Irrigate'},{m:'Apr',a:'Harvest'},{m:'May',a:'Prune'}],
  banana: [{m:'Jun',a:'Plant'},{m:'Jul',a:'Irrigate'},{m:'Aug',a:'Fertilize'},{m:'Sep',a:'Weed'},{m:'Oct',a:'Support'},{m:'Nov',a:'Harvest'}],
};

function updateCalendar(crop) {
  const months = CROP_CALENDARS[crop] || CROP_CALENDARS.corn;
  const grid   = document.getElementById('crop-calendar-grid');
  if (!grid) return;
  grid.innerHTML = months.map((m,i) => `
    <div class="cal-month ${i<2?'done':i===2?'active':''}">
      ${m.m}<div class="cal-act">${m.a}</div>
    </div>`).join('');
}

function checkSoil() {
  const ph = parseFloat(document.getElementById('soil-ph')?.value);
  const n  = parseFloat(document.getElementById('soil-n')?.value);
  const p  = parseFloat(document.getElementById('soil-p')?.value);
  const k  = parseFloat(document.getElementById('soil-k')?.value);
  const el = document.getElementById('soil-result');
  if (!el) return;
  const msgs = [];
  if (!isNaN(ph)) msgs.push(ph<5.5?'⚠️ Acidic — apply lime 2t/ha':ph>7.5?'⚠️ Alkaline — apply gypsum':'✅ pH optimal ('+ph+')');
  if (!isNaN(n))  msgs.push(n<140?'⚠️ Low N — add Urea 120kg/ha':n>280?'⚠️ Excess N — reduce':'✅ N adequate');
  if (!isNaN(p))  msgs.push(p<15?'⚠️ Low P — add DAP 100kg/ha':'✅ P adequate');
  if (!isNaN(k))  msgs.push(k<120?'⚠️ Low K — add MOP 60kg/ha':'✅ K adequate');
  el.textContent = msgs.length ? msgs.join(' · ') : 'Enter values to get recommendations';
}

function calcDose() {
  const area = parseFloat(document.getElementById('calc-area')?.value);
  const dose = parseFloat(document.getElementById('calc-dose')?.value);
  const tank = parseFloat(document.getElementById('calc-tank')?.value);
  const el   = document.getElementById('dose-result');
  if (!el) return;
  if (isNaN(area)||isNaN(dose)||isNaN(tank)) { el.textContent = 'Enter all values above'; return; }
  const tanks = Math.ceil((area*200)/tank);
  const totalW = tanks*tank;
  const prod = (totalW*dose/1000).toFixed(2);
  el.textContent = `${tanks} tanks · ${prod} kg/L of product · Total water: ${totalW}L`;
}

function calcLoan() {
  const land = parseFloat(document.getElementById('loan-land')?.value);
  const crop = document.getElementById('loan-crop')?.value;
  const el   = document.getElementById('loan-result');
  if (!el) return;
  if (isNaN(land)||land<=0) { el.textContent = 'Enter land size to check eligibility'; return; }
  const SCALE = {corn:15000,rice:14000,mango:25000,banana:20000};
  const eligible = Math.min(land*(SCALE[crop]||14000),300000);
  const emi = Math.round((eligible*0.04/12)*(1+0.04/12));
  el.textContent = `Eligible: ₹${eligible.toLocaleString('en-IN')} KCC limit @ 4% p.a. · Est. monthly interest: ₹${emi.toLocaleString('en-IN')}`;
}

/* ── IoT SPARKLINES ── */
const SENSOR_CONFIG = [
  {id:'temp-spark',   base:28, range:3,  color:'rgba(232,160,32,0.5)'},
  {id:'humid-spark',  base:76, range:8,  color:'rgba(74,144,217,0.5)'},
  {id:'soil-spark',   base:42, range:5,  color:'rgba(46,139,87,0.5)'},
  {id:'light-spark',  base:4800,range:800,color:'rgba(244,200,66,0.5)'},
];

function buildSparklines() {
  SENSOR_CONFIG.forEach(cfg => {
    const el = document.getElementById(cfg.id);
    if (!el) return;
    const vals = Array.from({length:12}, () => cfg.base + (Math.random()-0.5)*cfg.range);
    const max = Math.max(...vals), min = Math.min(...vals);
    el.innerHTML = vals.map(v => {
      const h = Math.round(((v-min)/(max-min+1))*22+4);
      return `<div class="spark-bar" style="height:${h}px;background:${cfg.color}"></div>`;
    }).join('');
  });
}

function initDiagnose() {
  setTimeout(buildSparklines, 100);
  renderScanHistory();
}

/* ── SCROLL REVEAL ── */
const revealObs = new IntersectionObserver(entries => {
  entries.forEach(e => { if(e.isIntersecting) { e.target.classList.add('revealed'); revealObs.unobserve(e.target); } });
}, { threshold: 0.08 });

/* ── INIT ── */
document.addEventListener('DOMContentLoaded', () => {
  // Bootstrap tooltips
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el => {
    try { new bootstrap.Tooltip(el); } catch(e) {}
  });

  // Toast
  const toastEl = document.getElementById('launch-toast');
  if (toastEl && !sessionStorage.getItem('ag-toast-v21')) {
    setTimeout(() => {
      try {
        const t = new bootstrap.Toast(toastEl, { delay: 4500 });
        t.show();
        sessionStorage.setItem('ag-toast-v21', '1');
      } catch(e){}
    }, 1800);
  }

  // Reveal observer
  document.querySelectorAll('.home-nav-card,.feature-card-sm,.pricing-card').forEach(el => revealObs.observe(el));

  // Show home page
  showPage('home');
});

// CSS for fadeInUp
const style = document.createElement('style');
style.textContent = `
  @keyframes fadeInUp { from { opacity:0; transform:translateY(20px); } to { opacity:1; transform:translateY(0); } }
  .home-nav-card, .feature-card-sm, .pricing-card { opacity:0; animation: none; }
  .home-nav-card.revealed, .feature-card-sm.revealed, .pricing-card.revealed {
    animation: fadeInUp 0.5s ease both;
  }
`;
document.head.appendChild(style);

/* ── IoT FUNCTIONS ── */
let connectedDevices = [];
let wifiNetworks = [];
let sensorUpdateIntervalId = null;

function initIoT() {
  // Clear any existing sensor update intervals before starting fresh
  if (sensorUpdateIntervalId !== null) {
    clearInterval(sensorUpdateIntervalId);
    sensorUpdateIntervalId = null;
  }

  // Reset IoT page state
  const wifiNetEl = document.getElementById('wifi-networks');
  const deviceEl = document.getElementById('iot-device-list');
  const predEl = document.getElementById('iot-disease-prediction');
  
  if (wifiNetEl) wifiNetEl.style.display = 'none';
  if (deviceEl) deviceEl.style.display = 'none';
  if (predEl) predEl.style.display = 'none';
  
  const statusEl = document.getElementById('iot-status');
  if (statusEl) {
    statusEl.innerHTML = `
      <div class="iot-status-icon">📡</div>
      <div class="iot-status-text">Not Connected</div>
      <div class="iot-status-desc">Scan for available IoT devices</div>
    `;
  }
  
  const tempEl = document.getElementById('temp-value');
  const moistEl = document.getElementById('moisture-value');
  const lightEl = document.getElementById('light-value');
  const diseaseEl = document.getElementById('iot-disease');
  const confEl = document.getElementById('iot-confidence');
  
  if (tempEl) tempEl.textContent = '--°C';
  if (moistEl) moistEl.textContent = '--%';
  if (lightEl) lightEl.textContent = '-- lux';
  if (diseaseEl) diseaseEl.textContent = 'Analyzing...';
  if (confEl) confEl.textContent = 'Based on sensor data';
}

function scanIoTDevices() {
  // Clear any existing sensor update intervals before scanning
  if (sensorUpdateIntervalId !== null) {
    clearInterval(sensorUpdateIntervalId);
    sensorUpdateIntervalId = null;
  }

  // Simulate scanning for WiFi networks and IoT devices
  const statusEl = document.getElementById('iot-status');
  const networksEl = document.getElementById('wifi-networks');
  const devicesEl = document.getElementById('iot-device-list');

  if (!statusEl) return;

  // Update status
  statusEl.innerHTML = `
    <div class="iot-status-icon">🔄</div>
    <div class="iot-status-text">Scanning...</div>
    <div class="iot-status-desc">Looking for WiFi networks and IoT devices</div>
  `;

  // Simulate network scan
  setTimeout(() => {
    wifiNetworks = [
      { name: 'Home WiFi', signal: 'Strong', security: 'WPA2' },
      { name: 'Office Network', signal: 'Good', security: 'WPA3' },
      { name: 'Farm Sensors', signal: 'Weak', security: 'Open' }
    ];

    const networkList = document.getElementById('network-list');
    if (networkList) {
      networkList.innerHTML = wifiNetworks.map(network => `
        <div class="network-item" onclick="connectToNetwork('${network.name}')">
          <div class="network-name">${network.name}</div>
          <div class="network-signal">${network.signal}</div>
        </div>
      `).join('');
    }

    if (networksEl) networksEl.style.display = 'block';

    // Simulate device discovery
    setTimeout(() => {
      connectedDevices = [
        { name: 'ESP32-Sensor-01', type: 'Temperature/Moisture', status: 'Connected' },
        { name: 'NodeMCU-Light-02', type: 'Light Sensor', status: 'Connected' }
      ];

      const deviceList = document.getElementById('device-list');
      if (deviceList) {
        deviceList.innerHTML = connectedDevices.map(device => `
          <div class="device-item">
            <div class="device-name">${device.name}</div>
            <div class="device-status">${device.status}</div>
          </div>
        `).join('');
      }

      if (devicesEl) devicesEl.style.display = 'block';

      // Update status
      statusEl.innerHTML = `
        <div class="iot-status-icon">✅</div>
        <div class="iot-status-text">Connected</div>
        <div class="iot-status-desc">${connectedDevices.length} device(s) found and connected</div>
      `;

      // Start updating sensor values
      startSensorUpdates();

      // Show disease prediction section
      const predEl = document.getElementById('iot-disease-prediction');
      if (predEl) predEl.style.display = 'block';
    }, 2000);
  }, 2000);
}

function connectToNetwork(networkName) {
  alert(`Connecting to ${networkName}...\n\nIn a real implementation, this would:\n1. Prompt for WiFi password\n2. Send credentials to IoT device\n3. Establish connection\n4. Configure device settings`);
}

async function startSensorUpdates() {
  if (sensorUpdateIntervalId !== null) {
    clearInterval(sensorUpdateIntervalId);
  }

  sensorUpdateIntervalId = setInterval(async () => {
    if (connectedDevices.length === 0) return;

    try {
      const deviceId = connectedDevices[0].id || 'ESP32-01';
      const response = await fetch(`http://localhost:8000/api/iot/data?deviceId=${deviceId}`);
      if (!response.ok) throw new Error('API Error');
      const data = await response.json();

      const tempEl = document.getElementById('temp-value');
      const moistEl = document.getElementById('moisture-value');
      const lightEl = document.getElementById('light-value');

      if (tempEl) tempEl.textContent = `${data.temperature}°C`;
      if (moistEl) moistEl.textContent = `${data.soil_moisture}%`;
      if (lightEl) lightEl.textContent = `${data.light} lux`;

      if (Math.random() < 0.1) {
        runDiseasePrediction();
      }
    } catch (e) {
      console.error('Failed to fetch IoT data', e);
    }
  }, 3000);
}

function runDiseasePrediction() {
  // Get current sensor values
  const tempText = document.getElementById('temp-value')?.textContent || '28°C';
  const moistureText = document.getElementById('moisture-value')?.textContent || '45%';
  const lightText = document.getElementById('light-value')?.textContent || '3000 lux';

  const temp = parseFloat(tempText.replace('°C', ''));
  const moisture = parseFloat(moistureText.replace('%', ''));
  const light = parseFloat(lightText.replace(' lux', ''));

  // Handle NaN values
  if (isNaN(temp) || isNaN(moisture) || isNaN(light)) {
    return;
  }

  // Analyze sensor data for disease prediction
  let predictedDisease = null;
  let confidence = 0;
  let severity = 'low';

  // Disease prediction logic based on sensor readings
  if (temp > 32 && moisture > 70) {
    predictedDisease = 'Rice Blast';
    confidence = 85;
    severity = 'high';
  } else if (temp > 30 && moisture < 30) {
    predictedDisease = 'Bacterial Spot';
    confidence = 78;
    severity = 'moderate';
  } else if (light < 1000 && moisture > 60) {
    predictedDisease = 'Anthracnose';
    confidence = 72;
    severity = 'moderate';
  } else if (temp < 20 && moisture > 75) {
    predictedDisease = 'Northern Leaf Blight';
    confidence = 68;
    severity = 'moderate';
  } else if (temp > 35) {
    predictedDisease = 'Heat Stress Damage';
    confidence = 65;
    severity = 'high';
  } else {
    predictedDisease = 'No Disease Detected';
    confidence = 45;
    severity = 'low';
  }

  // Update the prediction display
  const diseaseEl = document.getElementById('iot-disease');
  const confEl = document.getElementById('iot-confidence');
  
  if (diseaseEl) diseaseEl.textContent = predictedDisease;
  if (confEl) confEl.textContent = `${confidence}% confidence · Sensor analysis`;

  const sevRow = document.getElementById('iot-severity-row');
  if (sevRow) {
    sevRow.className = 'severity-indicator ' + severity;
    const sevText = sevRow.querySelector('.severity-text');
    const sevDesc = sevRow.querySelector('.severity-desc');
    const sevDot = sevRow.querySelector('.severity-dot');
    
    if (sevText) sevText.textContent = severity.toUpperCase() + ' RISK';
    if (sevDesc) {
      sevDesc.textContent =
        severity === 'high' ? 'Immediate attention required' :
        severity === 'moderate' ? 'Monitor and take preventive measures' :
        'Conditions are favorable';
    }
    if (sevDot) {
      sevDot.style.background =
        severity === 'high' ? '#ef5350' :
        severity === 'moderate' ? 'var(--amber)' :
        'var(--fern)';
    }
  }
}

function viewFullDiagnosis() {
  const disease = document.getElementById('iot-disease')?.textContent || 'No Disease';
  const confidence = document.getElementById('iot-confidence')?.textContent || '0%';
  const temp = document.getElementById('temp-value')?.textContent || '--°C';
  const moisture = document.getElementById('moisture-value')?.textContent || '--%';
  const light = document.getElementById('light-value')?.textContent || '-- lux';

  alert(`🔬 IoT Disease Analysis Report\n\nDisease Detected: ${disease}\nConfidence: ${confidence}\n\nSensor Readings:\n🌡️ Temperature: ${temp}\n💧 Soil Moisture: ${moisture}\n💡 Light Level: ${light}\n\nRecommendations:\n• Monitor conditions closely\n• Implement preventive measures\n• Consult local agricultural extension\n\nFull diagnosis requires integration with image analysis.`);
}

function openIntegratedDiagnostic() {
  // Switch to diagnose page with IoT context
  alert('📷🔬 Integrated Diagnostic Mode\n\nThis will combine image analysis with real-time IoT sensor data for a comprehensive diagnosis.\n\nSteps:\n1. Upload a leaf photo on the Diagnose page\n2. IoT sensor data will automatically be included\n3. Get combined AI + Sensor analysis\n\nRedirecting to Diagnose page...');
  showPage('diagnose');
}

function viewSensorHistory() {
  const temp = document.getElementById('temp-value')?.textContent || '--°C';
  const moisture = document.getElementById('moisture-value')?.textContent || '--%';
  const light = document.getElementById('light-value')?.textContent || '-- lux';
  
  alert(`📊 Sensor History (Last 24 Hours)\n\nCurrent Readings:\n🌡️ Temperature: ${temp}\n💧 Soil Moisture: ${moisture}\n💡 Light Level: ${light}\n\n📈 Trends:\n• Temperature: Stable (±2°C variation)\n• Soil Moisture: Decreasing trend\n• Light: Normal diurnal cycle\n\nDetailed historical charts require backend TimescaleDB integration.`);
}

/* ── QR CODE SCANNING FUNCTIONS ── */
let qrScanner = null;
let qrStream = null;

function startQRScan() {
  const scannerContainer = document.getElementById('qr-scanner-container');
  const video = document.getElementById('qr-video');
  const canvas = document.getElementById('qr-canvas');
  const overlay = document.getElementById('qr-overlay');
  const startBtn = document.getElementById('start-qr-btn');
  const stopBtn = document.getElementById('stop-qr-btn');

  if (!scannerContainer || !video || !canvas) {
    alert('QR scanner components not found. Please refresh the page.');
    return;
  }

  // Show scanner
  scannerContainer.style.display = 'block';
  scannerContainer.scrollIntoView({ behavior: 'smooth', block: 'center' });

  // Update buttons
  if (startBtn) startBtn.style.display = 'none';
  if (stopBtn) stopBtn.style.display = 'inline-block';

  // Start camera
  navigator.mediaDevices.getUserMedia({
    video: { facingMode: 'environment' }
  })
  .then(stream => {
    qrStream = stream;
    video.srcObject = stream;
    video.play();

    // Initialize QR scanner
    qrScanner = new QrScanner(video, result => {
      // Handle successful QR scan
      handleQRCodeResult(result);
    }, {
      highlightScanRegion: true,
      highlightCodeOutline: true,
    });

    qrScanner.start();
  })
  .catch(err => {
    console.error('Camera access denied:', err);
    alert('Camera access is required for QR scanning. Please allow camera permissions and try again.');
    stopQRScan();
  });
}

function stopQRScan() {
  const scannerContainer = document.getElementById('qr-scanner-container');
  const startBtn = document.getElementById('start-qr-btn');
  const stopBtn = document.getElementById('stop-qr-btn');

  // Hide scanner
  if (scannerContainer) scannerContainer.style.display = 'none';

  // Update buttons
  if (startBtn) startBtn.style.display = 'inline-block';
  if (stopBtn) stopBtn.style.display = 'none';

  // Stop scanner
  if (qrScanner) {
    qrScanner.stop();
    qrScanner = null;
  }

  // Stop camera stream
  if (qrStream) {
    qrStream.getTracks().forEach(track => track.stop());
    qrStream = null;
  }
}

function handleQRCodeResult(result) {
  try {
    // Parse QR code data (expected format: JSON with ESP32 device info)
    const deviceData = JSON.parse(result.data);

    if (deviceData.type === 'esp32-agri-sensor') {
      // Valid ESP32 device QR code
      alert(`✅ ESP32 Device Connected!\n\nDevice ID: ${deviceData.deviceId}\nLocation: ${deviceData.location}\nSensors: ${deviceData.sensors.join(', ')}\n\nThe device will now start sending sensor data to your dashboard.`);

      // Update IoT status
      updateIoTConnectionStatus(deviceData);

      // Stop scanning
      stopQRScan();

      // Switch to IoT page to show connection
      setTimeout(() => {
        showPage('iot');
      }, 1000);
    } else {
      alert('Invalid QR code. Please scan a valid ESP32 AgriGuard device QR code.');
    }
  } catch (e) {
    alert('Invalid QR code format. Please scan a valid ESP32 AgriGuard device QR code.');
    console.error('QR parsing error:', e);
  }
}

function updateIoTConnectionStatus(deviceData) {
  // Clear any existing sensor update intervals before starting fresh
  if (sensorUpdateIntervalId !== null) {
    clearInterval(sensorUpdateIntervalId);
    sensorUpdateIntervalId = null;
  }

  // Update IoT page status
  const statusEl = document.getElementById('iot-status');
  if (statusEl) {
    statusEl.innerHTML = `
      <div class="iot-status-icon">🔗</div>
      <div class="iot-status-text">Connected to ${deviceData.deviceId}</div>
      <div class="iot-status-desc">${deviceData.location} · ${deviceData.sensors.length} sensors active</div>
    `;
  }

  // Simulate sensor data updates
  if (deviceData.sensors.includes('temperature')) {
    const tempEl = document.getElementById('temp-value');
    if (tempEl) tempEl.textContent = '28.4°C';
  }
  if (deviceData.sensors.includes('humidity')) {
    const humidEl = document.getElementById('moisture-value');
    if (humidEl) humidEl.textContent = '76%';
  }
  if (deviceData.sensors.includes('soil-moisture')) {
    const soilEl = document.getElementById('soil-moisture-value');
    if (soilEl) soilEl.textContent = '0.42 VWC';
  }
  if (deviceData.sensors.includes('light')) {
    const lightEl = document.getElementById('light-value');
    if (lightEl) lightEl.textContent = '4820 lux';
  }

  // Add to connected devices (clear old ones first)
  connectedDevices = [{
    id: deviceData.deviceId,
    name: deviceData.location,
    sensors: deviceData.sensors,
    status: 'connected'
  }];

  // Start sensor updates with clean state
  startSensorUpdates();
}