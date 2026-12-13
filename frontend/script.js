/* ============================================================
   FILE 3 OF 3:  script.js   (the BRAIN of the website)
   ============================================================
   JavaScript makes the page DO things: move, click, update.
   There is NO real AI or real camera here. This is a front-end DEMO,
   so the cameras are little animated scenes drawn by code,
   and all the data (plates, cameras, alerts) is made-up sample data.

   Reading order:
     1. Sample data          5. Drawing the camera scenes
     2. Small helper tools   6. Sidebar (tracer, alerts, filter)
     3. Tabs + on/off switch 7. The other pages (tables, chart, log)
     4. Map                  8. Pop-up forms, then START
   ============================================================ */


/* ---------- 0. SETTINGS: MAP API KEY ----------
   PASTE YOUR KEY BETWEEN THE QUOTES BELOW.
   - Empty ('')  -> uses the free dark map (no key needed).
   - With a key  -> uses MapTiler's dark map (get a free key at https://cloud.maptiler.com/account/keys/).
   Safety tip: a key in front-end code can be seen by anyone who opens the site.
   In your MapTiler account, limit the key to your own website address. */
const MAP_API_KEY = '';

/* ---------- 1. SAMPLE DATA ----------
   A list [ ... ] holds many items. Each { ... } is one item with fields. */

// Cameras. "theme" only changes how the drawn scene looks.
let cameras = [
  { id: 'GJ-AHM-001', name: 'SG Highway - Pakwan',      location: 'SG Highway - Pakwan Cross Road',   dept: 'Home (Police)', type: 'PTZ Dome',        vendor: 'Hikvision',  storage: 'Edge SSD',    retention: '15 days', lat: 23.0489, lng: 72.5085, theme: 'dusk'  },
  { id: 'GJ-AHM-002', name: 'ISKCON Flyover',           location: 'SG Highway - ISKCON Cross Road',   dept: 'Home (Police)', type: 'Bullet ANPR',     vendor: 'CP Plus',    storage: 'Edge SSD',    retention: '15 days', lat: 23.0286, lng: 72.5067, theme: 'night' },
  { id: 'GJ-AHM-003', name: 'Income Tax Circle',        location: 'Income Tax Circle, Ashram Road',   dept: 'Home (Police)', type: 'Fixed 4K',        vendor: 'Dahua',      storage: 'Local NVR',   retention: '30 days', lat: 23.0402, lng: 72.5699, theme: 'day'   },
  { id: 'GJ-AHM-007', name: 'Subhash Bridge RTO',       location: 'Subhash Bridge RTO Checkpoint',    dept: 'RTO',           type: 'ANPR Dual-Sensor',vendor: 'Honeywell',  storage: 'Edge SSD',    retention: '30 days', lat: 23.0618, lng: 72.5833, theme: 'day'   },
  { id: 'GJ-GNR-011', name: 'CHH-0 Circle, Gandhinagar',location: 'Chh-0 Circle, Gandhinagar',        dept: 'Home (Police)', type: 'PTZ Dome',        vendor: 'CP Plus',    storage: 'Edge SSD',    retention: '15 days', lat: 23.2156, lng: 72.6369, theme: 'dusk'  },
  { id: 'GJ-GNR-013', name: 'GIFT City Toll',           location: 'GIFT City Main Expressway Toll',   dept: 'Home (Police)', type: 'Bullet ANPR',     vendor: 'Hikvision',  storage: 'Local NVR',   retention: '30 days', lat: 23.1610, lng: 72.6840, theme: 'night' },
  { id: 'GJ-SUR-017', name: 'Athwa Gate, Surat',        location: 'Athwa Gate Junction, Surat',       dept: 'Municipal Corp',type: 'Dome 360',        vendor: 'Axis',       storage: 'Central SAN', retention: '45 days', lat: 21.1834, lng: 72.8055, theme: 'night' },
  { id: 'GJ-VAD-022', name: 'Sayajigunj Circle',        location: 'Sayajigunj Circle, Vadodara',      dept: 'Home (Police)', type: 'Fixed 4K',        vendor: 'CP Plus',    storage: 'Local NVR',   retention: '15 days', lat: 22.3107, lng: 73.1812, theme: 'dusk'  }
];

// Wanted vehicles (the watchlist)
let watchlist = [
  { plate: 'GJ01AB1234', reason: 'Stolen Vehicle (FIR #102/2026)',    sev: 'HIGH' },
  { plate: 'GJ05XX9999', reason: 'Wanted in hit-and-run',             sev: 'CRITICAL' },
  { plate: 'GJ27CD5555', reason: 'Expired Fitness Certificate (VAHAN)',sev: 'LOW' },
  { plate: 'GJ01DX5432', reason: 'Suspect in gold smuggling (FIR #412)',sev: 'HIGH' },
  { plate: 'GJ18BC1122', reason: 'Interpol Red Notice Suspect',       sev: 'CRITICAL' },
  { plate: 'GJ01HQ8822', reason: 'Stolen from SG Highway',            sev: 'HIGH' },
  { plate: 'GJ03WX7777', reason: 'Involved in Bank Robbery',          sev: 'CRITICAL' },
  { plate: 'GJ09KL3456', reason: 'Missing Person Alert (AMBER)',      sev: 'CRITICAL' },
  { plate: 'GJ02ZA1111', reason: 'Narcotics Smuggling',               sev: 'HIGH' },
  { plate: 'GJ06PQ9090', reason: 'Unpaid Toll Violations (>50)',      sev: 'LOW' },
  { plate: 'GJ12MM8765', reason: 'Fake Registration Plate',           sev: 'HIGH' },
  { plate: 'GJ21RS2345', reason: 'Suspended Driving License (SARTHI)',sev: 'MEDIUM' },
  { plate: 'GJ04DD5555', reason: 'Hit and Run (FIR #883)',            sev: 'HIGH' },
  { plate: 'GJ07BB2222', reason: 'Stolen Vehicle (Navsari)',          sev: 'HIGH' }
];

const departments = ['All', 'Home (Police)', 'RTO', 'Municipal Corp'];
const vendors = [
  { name: 'Vendor Adapter: Hikvision VMS',        dept: 'Home (Police), RTO',              status: 'Connected', cams: '24,500', color: '#2fd47a' },
  { name: 'Vendor Adapter: CP Plus (IndigoVision)',dept: 'Municipal Corp, Food & Civil',   status: 'Connected', cams: '18,200', color: '#ff9f2e' },
  { name: 'Vendor Adapter: Dahua SmartPSS',       dept: 'Revenue, Ports & Transport',      status: 'Connected', cams: '12,050', color: '#4c8dff' },
  { name: 'Generic ONVIF Discovery Engine',       dept: 'Various Independent Sites',       status: 'Active',    cams: '25,250', color: '#ff4d5e' }
];

// Counters and settings that change while the site runs
let systemOn = true;          // the top-right switch
let currentPage = 'dashboard';
let deptFilter = 'All';
let detections = 0, hits = 0;
let sightings = [];           // every plate every camera has seen
let events = [];              // rows for the Analytics table
let map, markerLayer, traceLayer;
let modalCam = null;          // which camera is open in the big pop-up


/* ---------- 2. SMALL HELPER TOOLS ---------- */
const $ = (id) => document.getElementById(id);                   // shortcut: $('x') = find element with id x
const rand = (a, b) => a + Math.random() * (b - a);              // random decimal between a and b
const randInt = (a, b) => Math.floor(rand(a, b + 1));            // random whole number
const pick = (list) => list[Math.floor(Math.random() * list.length)]; // random item from a list
const pad = (n) => String(n).padStart(2, '0');                   // 5 -> "05"
const clock = (d = new Date()) => `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;

// Stops people from typing HTML into our tables (basic safety)
function esc(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function randomPlate() {
  const letters = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
  return `GJ${pad(randInt(1, 38))}${pick(letters)}${pick(letters)}${randInt(1000, 9999)}`;
}

function deptBadge(dept) {
  const cls = dept === 'RTO' ? 'b-rto' : dept === 'Municipal Corp' ? 'b-muni' : 'b-home';
  return `<span class="badge ${cls}">${esc(dept)}</span>`;
}
function sevBadge(sev) { return `<span class="badge b-${sev.toLowerCase()}">${esc(sev)}</span>`; }

let toastTimer;
function toast(message) {                      // small message at the bottom
  const t = $('toast');
  t.textContent = message;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 2400);
}

function visibleCameras() {                    // cameras that pass the department filter
  return cameras.filter((c) => deptFilter === 'All' || c.dept === deptFilter);
}


/* ---------- 3. TABS + ON/OFF SWITCH ---------- */
$('tabs').addEventListener('click', (e) => {
  const tab = e.target.closest('.tab');
  if (tab) showPage(tab.dataset.page);
});

function showPage(name) {
  currentPage = name;
  document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t.dataset.page === name));
  document.querySelectorAll('.page').forEach((p) => p.classList.toggle('active', p.id === 'page-' + name));
  if (name === 'dashboard' && map) setTimeout(() => map.invalidateSize(), 50); // map needs a nudge when shown
  if (name === 'analytics') setTimeout(drawChart, 30);
}

$('systemSwitch').addEventListener('change', (e) => {
  systemOn = e.target.checked;
  document.querySelector('.status-switch').classList.toggle('off', !systemOn);
  $('statusText').textContent = systemOn ? 'System Online' : 'System Paused';
  toast(systemOn ? 'Live system resumed' : 'Live system paused');
});


/* ---------- 4. MAP (Leaflet) ---------- */
function setupMap() {
  if (typeof L === 'undefined') {                 // no internet = no map library
    $('map').innerHTML = '<p class="muted" style="padding:20px">Map needs internet to load.</p>';
    return;
  }
  map = L.map('map', { zoomControl: true }).setView([22.6, 72.4], 7);
  // Choose the map tiles: MapTiler if you pasted a key, otherwise the free CARTO map
  if (MAP_API_KEY.trim()) {
    L.tileLayer(`https://api.maptiler.com/maps/streets-v2-dark/{z}/{x}/{y}.png?key=${MAP_API_KEY.trim()}`, {
      maxZoom: 18,
      attribution: '&copy; MapTiler &copy; OpenStreetMap contributors | Gujarat Police SENTINEL 2026'
    }).addTo(map);
  } else {
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      maxZoom: 18,
      attribution: '&copy; OpenStreetMap contributors &copy; CARTO | Gujarat Police SENTINEL 2026'
    }).addTo(map);
  }
  markerLayer = L.layerGroup().addTo(map);
  traceLayer = L.layerGroup().addTo(map);
  drawMarkers();
}

function drawMarkers() {                           // one glowing dot per camera
  if (!map) return;
  markerLayer.clearLayers();
  cameras.forEach((c) => {
    const icon = L.divIcon({ className: '', html: '<div class="cam-marker"></div>', iconSize: [14, 14] });
    L.marker([c.lat, c.lng], { icon })
      .bindPopup(`<b>${esc(c.id)}</b><br>${esc(c.location)}<br><span style="color:#8b94a9">${esc(c.type)} - ${esc(c.vendor)}</span>`)
      .addTo(markerLayer);
  });
}


/* ---------- 5. DRAWING THE CAMERA SCENES ----------
   Each camera is a <canvas> (a blank drawing board).
   We draw a road, buildings and moving cars 60 times a second.
   Each car gets a green AI box and a yellow number-plate box, like the video. */

const sceneThemes = {
  night: { sky: ['#04050b', '#13203f'], road: ['#161a24', '#0d1017'], side: '#090b11', win: '#ffd98a' },
  dusk:  { sky: ['#151a30', '#8a4a4a'], road: ['#20242e', '#12151c'], side: '#0d0f16', win: '#ffd98a' },
  day:   { sky: ['#2b3a52', '#9fb4c8'], road: ['#3b3f47', '#24272d'], side: '#1a1e25', win: '#cfd8e6' }
};
const carColors = ['#c8202e', '#e8e8ea', '#9aa3ad', '#16181d', '#2a5fc4', '#e2b422', '#e8e8ea'];

function shade(hex, f) {                           // make a color darker (f < 1)
  const n = parseInt(hex.slice(1), 16);
  const r = Math.round(((n >> 16) & 255) * f), g = Math.round(((n >> 8) & 255) * f), b = Math.round((n & 255) * f);
  return `rgb(${r},${g},${b})`;
}

// Give every camera its own cars list and buildings
function initCameraScene(cam) {
  cam.cars = [];
  cam.spawnIn = rand(0.2, 1.5);
  cam.dash = 0;
  cam.buildings = Array.from({ length: 14 }, (_, i) => ({
    x: i / 14, w: rand(0.05, 0.1), h: rand(0.06, 0.2),
    wins: Array.from({ length: 6 }, () => [rand(0.1, 0.9), rand(0.15, 0.85)])
  }));
}

function spawnCar(cam) {
  const lane = randInt(0, 2);
  if (cam.cars.some((c) => c.lane === lane && c.z < 0.16)) return;   // lane busy, try later
  const isWatch = Math.random() < 0.14;
  const kind = pick(['car', 'car', 'car', 'truck', 'bus']);
  cam.cars.push({
    lane, z: 0.02, speed: rand(0.12, 0.26), color: pick(carColors), kind,
    plate: isWatch ? pick(watchlist).plate : randomPlate(), isWatch,
    conf: randInt(52, 96), pconf: randInt(55, 98), counted: false
  });
}

// Move all cars a little (dt = seconds since last frame)
function updateCamera(cam, dt) {
  cam.dash = (cam.dash + dt * 0.35) % 1;
  cam.spawnIn -= dt;
  if (cam.spawnIn <= 0) { spawnCar(cam); cam.spawnIn = rand(1.2, 3.4); }

  cam.cars.sort((a, b) => b.z - a.z);              // nearest car first
  const front = {};                                // nearest car in each lane
  cam.cars.forEach((car) => {
    car.z += car.speed * dt;
    const ahead = front[car.lane];
    if (ahead && car.z > ahead.z - 0.11) { car.z = ahead.z - 0.11; car.speed = Math.min(car.speed, ahead.speed); }
    front[car.lane] = car;
    if (!car.counted && car.z > 0.5) { car.counted = true; carDetected(cam, car); }
  });
  cam.cars = cam.cars.filter((c) => c.z < 1.15);   // forget cars that drove past
}

// Called once when a car is "read" by the AI
function carDetected(cam, car) {
  detections++;
  sightings.push({ time: new Date(), plate: car.plate, cam, conf: car.pconf });
  if (sightings.length > 600) sightings.shift();
  if (car.isWatch) {
    const entry = watchlist.find((w) => w.plate === car.plate);
    if (entry) { hits++; pushAlert(entry, cam); }
  }
}

function drawCamera(ctx, w, h, cam, t) {
  const th = sceneThemes[cam.theme], sc = w / 480;       // sc = scale so big view looks the same
  const hor = h * 0.38, vpx = w / 2;                     // horizon line and center point
  const halfW = (p) => w * (0.06 + 0.6 * p);             // road half-width at depth p
  const yAt = (p) => hor + (h - hor) * p;                // screen y at depth p

  // Sky
  let g = ctx.createLinearGradient(0, 0, 0, hor);
  g.addColorStop(0, th.sky[0]); g.addColorStop(1, th.sky[1]);
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, hor + 1);
  // Ground beside the road
  ctx.fillStyle = th.side; ctx.fillRect(0, hor, w, h - hor);
  // Buildings and lit windows
  cam.buildings.forEach((b) => {
    const bx = b.x * w, bw = b.w * w, bh = b.h * h;
    ctx.fillStyle = shade('#222b3d', 0.7); ctx.fillRect(bx, hor - bh, bw, bh);
    ctx.fillStyle = th.win;
    b.wins.forEach(([wx, wy]) => ctx.fillRect(bx + wx * bw, hor - bh + wy * bh, 2 * sc, 2 * sc));
  });
  // Road shape
  g = ctx.createLinearGradient(0, hor, 0, h);
  g.addColorStop(0, th.road[1]); g.addColorStop(1, th.road[0]);
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.moveTo(vpx - halfW(0), hor); ctx.lineTo(vpx + halfW(0), hor);
  ctx.lineTo(vpx + halfW(1), h);   ctx.lineTo(vpx - halfW(1), h);
  ctx.closePath(); ctx.fill();
  // Yellow road edges
  ctx.strokeStyle = '#d9b020'; ctx.lineWidth = 2 * sc;
  [-1, 1].forEach((s) => { ctx.beginPath(); ctx.moveTo(vpx + s * halfW(0), hor); ctx.lineTo(vpx + s * halfW(1), h); ctx.stroke(); });
  // Moving white dashes between lanes
  ctx.strokeStyle = 'rgba(235,235,225,.8)';
  for (let i = 0; i < 12; i++) {
    const z0 = ((i / 12) + cam.dash) % 1, z1 = z0 + 0.03;
    [-0.33, 0.33].forEach((s) => {
      const p0 = z0 * z0, p1 = Math.min(1, z1 * z1);
      ctx.lineWidth = Math.max(0.6, 3 * p1) * sc;
      ctx.beginPath();
      ctx.moveTo(vpx + s * halfW(p0), yAt(p0)); ctx.lineTo(vpx + s * halfW(p1), yAt(p1)); ctx.stroke();
    });
  }

  // Cars: far ones first so near ones cover them
  [...cam.cars].sort((a, b) => a.z - b.z).forEach((car) => drawCar(ctx, car, vpx, halfW, yAt, sc));

  // Dark corners
  g = ctx.createRadialGradient(w / 2, h / 2, h * 0.45, w / 2, h / 2, h * 1.05);
  g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.55)');
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);

  // Text on top of the picture
  ctx.font = `700 ${Math.max(9, 11 * sc)}px "JetBrains Mono", monospace`;
  ctx.fillStyle = '#7dff3a'; ctx.textBaseline = 'top';
  ctx.fillText(`CAM: ${cam.id} | AI ENGINE: YOLOv11 + LPRNet [M4 MPS]`, 8 * sc, 7 * sc);
  ctx.fillStyle = 'rgba(231,235,244,.85)'; ctx.textAlign = 'right';
  const now = new Date();
  ctx.fillText(`${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${clock(now)}`, w - 8 * sc, h - 16 * sc);
  if (Math.floor(t / 600) % 2 === 0) { ctx.fillStyle = '#ff4d5e'; ctx.beginPath(); ctx.arc(w - 14 * sc, 14 * sc, 3.5 * sc, 0, 7); ctx.fill(); }
  ctx.textAlign = 'left';
}

function drawCar(ctx, car, vpx, halfW, yAt, sc) {
  const p = car.z * car.z;
  if (p < 0.02) return;                                        // too far away to see
  const hw = halfW(p), cx = vpx + (car.lane - 1) * 0.62 * hw, yb = yAt(p);
  const big = car.kind === 'bus' ? 1.3 : car.kind === 'truck' ? 1.15 : 1;
  const cw = hw * 0.4 * (car.kind === 'car' ? 1 : 1.12), ch = cw * 0.8 * big;

  ctx.fillStyle = 'rgba(0,0,0,.5)';                            // shadow
  ctx.beginPath(); ctx.ellipse(cx, yb, cw * 0.62, cw * 0.08, 0, 0, 7); ctx.fill();
  ctx.fillStyle = car.color;                                   // body
  ctx.beginPath(); ctx.roundRect(cx - cw / 2, yb - ch * 0.55, cw, ch * 0.55, cw * 0.06); ctx.fill();
  ctx.fillStyle = shade(car.color.length === 7 ? car.color : '#888888', 0.75);   // roof part
  ctx.beginPath(); ctx.roundRect(cx - cw * 0.4, yb - ch, cw * 0.8, ch * 0.5, cw * 0.08); ctx.fill();
  ctx.fillStyle = 'rgba(10,18,35,.9)';                         // rear window
  ctx.fillRect(cx - cw * 0.32, yb - ch * 0.93, cw * 0.64, ch * 0.3);
  ctx.fillStyle = '#ff3a3a';                                   // tail lights
  ctx.fillRect(cx - cw * 0.48, yb - ch * 0.5, cw * 0.14, ch * 0.09);
  ctx.fillRect(cx + cw * 0.34, yb - ch * 0.5, cw * 0.14, ch * 0.09);
  ctx.fillStyle = '#ece6a6';                                   // number plate
  ctx.fillRect(cx - cw * 0.17, yb - ch * 0.3, cw * 0.34, ch * 0.1);

  if (p < 0.06) return;                                        // tiny cars get no label
  const bx = cx - cw * 0.62, by = yb - ch * 1.08, bw = cw * 1.24, bh = ch * 1.14;
  ctx.lineWidth = Math.max(1, 1.6 * sc);
  ctx.strokeStyle = '#7dff3a'; ctx.strokeRect(bx, by, bw, bh);   // green AI box
  ctx.font = `700 ${Math.max(8, 10 * sc)}px "JetBrains Mono", monospace`;
  ctx.fillStyle = '#7dff3a'; ctx.textBaseline = 'bottom';
  ctx.fillText(`${car.kind} ${car.conf}%`, bx, by - 2);
  if (p > 0.22) {                                              // plate box + reading
    const col = car.isWatch ? '#ff4d5e' : '#ffe14d';
    ctx.strokeStyle = col; ctx.strokeRect(cx - cw * 0.2, yb - ch * 0.33, cw * 0.4, ch * 0.16);
    ctx.fillStyle = col; ctx.textBaseline = 'top';
    ctx.fillText(`ANPR: ${car.plate} (${car.pconf}%)${car.isWatch ? ' !WATCH' : ''}`, bx, by + bh + 3);
  }
  ctx.textBaseline = 'top';
}

// The grid of small camera windows on the dashboard
function renderGrid() {
  const grid = $('cameraGrid');
  grid.innerHTML = '';
  cameras.forEach((c) => (c.ctx = null));
  visibleCameras().forEach((c) => {
    const card = document.createElement('div');
    card.className = 'cam-card';
    card.innerHTML = `
      <div class="cam-head">
        <span class="cam-name">${esc(c.name)}</span>
        <span class="live-pill"><i class="dot dot-green pulse"></i>LIVE</span>
        <button class="expand-btn" data-id="${esc(c.id)}">&#x26F6; EXPAND</button>
      </div>
      <div class="cam-frame"><canvas width="480" height="270"></canvas></div>`;
    grid.appendChild(card);
    c.ctx = card.querySelector('canvas').getContext('2d');
  });
}
$('cameraGrid').addEventListener('click', (e) => {
  const btn = e.target.closest('.expand-btn');
  if (btn) openCamera(btn.dataset.id);
});

// Big pop-up view
function openCamera(id) {
  modalCam = cameras.find((c) => c.id === id);
  if (!modalCam) return;
  $('camModalTitle').textContent = modalCam.name.toUpperCase();
  $('camModal').hidden = false;
}
function closeCamera() { modalCam = null; $('camModal').hidden = true; }
$('camModalClose').addEventListener('click', closeCamera);
$('camModal').addEventListener('click', (e) => { if (e.target.id === 'camModal') closeCamera(); });

// The main loop: runs every frame, moves the cars and draws everything
let lastTime = performance.now(), lastStats = 0;
function loop(now) {
  const dt = Math.min(0.05, (now - lastTime) / 1000);
  lastTime = now;
  if (systemOn) cameras.forEach((c) => updateCamera(c, dt));
  if (currentPage === 'dashboard') cameras.forEach((c) => c.ctx && drawCamera(c.ctx, 480, 270, c, now));
  if (modalCam) drawCamera($('bigCanvas').getContext('2d'), 1120, 630, modalCam, now);
  if (now - lastStats > 500) { lastStats = now; updateStats(); }
  requestAnimationFrame(loop);
}

function updateStats() {
  $('statCameras').textContent = cameras.length;
  $('statOnline').textContent = cameras.length;
  $('statDetections').textContent = detections;
  $('statHits').textContent = hits;
}


/* ---------- 6. SIDEBAR: TRACER, ALERTS, FILTER ---------- */

// Fake history so tracing works from the very first second
function seedHistory() {
  watchlist.forEach((w) => {
    const count = randInt(3, 5);
    for (let i = 0; i < count; i++) {
      sightings.push({ time: new Date(Date.now() - rand(0.3, 9) * 3600e3), plate: w.plate, cam: pick(cameras), conf: randInt(88, 99) });
    }
  });
}

function runTrace(plate) {
  plate = plate.trim().toUpperCase();
  $('plateInput').value = plate;
  traceLayer && traceLayer.clearLayers();
  $('traceList').innerHTML = '';
  if (!plate) { $('traceText').textContent = 'Type a plate number first'; return; }

  const found = sightings.filter((s) => s.plate === plate).sort((a, b) => a.time - b.time).slice(-6);
  if (!found.length) { $('traceText').textContent = `No sightings found for ${plate}`; return; }

  $('traceText').textContent = `${found.length} sightings for ${plate}`;
  $('traceList').innerHTML = found.map((s, i) =>
    `<li><span class="num">${i + 1}</span><span>${esc(s.cam.name)}</span><time>${clock(s.time)}</time></li>`).join('');

  if (map) {                                       // draw the path on the map
    const points = found.map((s) => [s.cam.lat, s.cam.lng]);
    L.polyline(points, { color: '#4c8dff', weight: 3, dashArray: '8 8' }).addTo(traceLayer);
    found.forEach((s, i) => {
      const icon = L.divIcon({ className: '', html: `<div class="trace-marker">${i + 1}</div>`, iconSize: [22, 22] });
      L.marker([s.cam.lat, s.cam.lng], { icon }).addTo(traceLayer);
    });
    map.fitBounds(points, { padding: [50, 50], maxZoom: 11 });
  }
  if (currentPage !== 'dashboard') showPage('dashboard');
}
$('traceBtn').addEventListener('click', () => runTrace($('plateInput').value));
$('plateInput').addEventListener('keydown', (e) => { if (e.key === 'Enter') runTrace(e.target.value); });

$('quickChips').innerHTML = ['GJ01DX5432', 'GJ01AB1234', 'GJ05XX9999', 'GJ27CD5555']
  .map((p) => `<button class="chip" data-plate="${p}">${p}</button>`).join('');
$('quickChips').addEventListener('click', (e) => {
  const chip = e.target.closest('.chip');
  if (chip) runTrace(chip.dataset.plate);
});

// Download a CSV file of everything seen (opens in Excel)
$('csvBtn').addEventListener('click', () => {
  const rows = ['Timestamp,Plate,Camera,Location,Confidence,OnWatchlist'];
  sightings.forEach((s) => rows.push([s.time.toISOString(), s.plate, s.cam.id, `"${s.cam.location}"`, s.conf + '%', watchlist.some((w) => w.plate === s.plate) ? 'YES' : 'NO'].join(',')));
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([rows.join('\n')], { type: 'text/csv' }));
  link.download = 'sentinel-evaluation.csv';
  link.click();
  toast(`Downloaded ${sightings.length} rows`);
});

// Department filter chips
function renderDeptChips() {
  $('deptChips').innerHTML = departments.map((d) =>
    `<button class="chip ${d === deptFilter ? 'active' : ''}" data-dept="${d}">${d}</button>`).join('');
}
$('deptChips').addEventListener('click', (e) => {
  const chip = e.target.closest('.chip');
  if (!chip) return;
  deptFilter = chip.dataset.dept;
  renderDeptChips(); renderGrid(); renderRegistry();
});

// New alert at the top of the list
function pushAlert(entry, cam) {
  const list = $('alertList'), sev = entry.sev.toLowerCase();
  const el = document.createElement('div');
  el.className = `alert sev-${sev}`;
  el.innerHTML = `<span class="sev">${esc(entry.sev)}</span><span class="plate">${esc(entry.plate)}</span>
    <span class="why">${esc(entry.reason)}</span><span class="meta">${clock()}</span>
    <span class="where">${esc(cam.id)}</span>`;
  list.prepend(el);
  while (list.children.length > 40) list.lastChild.remove();
}


/* ---------- 7. THE OTHER PAGES ---------- */

// Camera registry table (with search box)
function renderRegistry() {
  const q = $('camSearch').value.trim().toLowerCase();
  $('registryBody').innerHTML = visibleCameras()
    .filter((c) => !q || `${c.id} ${c.location} ${c.vendor} ${c.type}`.toLowerCase().includes(q))
    .map((c) => `<tr>
      <td class="id">${esc(c.id)}</td><td>${esc(c.location)}</td><td>${deptBadge(c.dept)}</td>
      <td>${esc(c.type)}</td><td>${esc(c.vendor)}</td><td>${esc(c.storage)}</td><td>${esc(c.retention)}</td>
      <td class="coord">${(+c.lat).toFixed(4)}, ${(+c.lng).toFixed(4)}</td>
      <td><span class="badge b-online">&#9679; Online</span></td>
      <td><button class="btn btn-primary btn-sm" data-watch="${esc(c.id)}">&#9654; Watch</button></td></tr>`).join('');
}
$('camSearch').addEventListener('input', renderRegistry);
$('registryBody').addEventListener('click', (e) => {
  const btn = e.target.closest('[data-watch]');
  if (btn) openCamera(btn.dataset.watch);
});

// VMS federation cards + fake Kafka log
function renderVendors() {
  $('vendorGrid').innerHTML = vendors.map((v) => `
    <div class="vendor" style="--vc:${v.color}">
      <h4>${esc(v.name)}</h4>
      <p><b>Departments:</b> ${esc(v.dept)}</p>
      <p>Status: <span class="ok">&#9679; ${esc(v.status)}</span> &nbsp; Cameras: ${v.cams}</p>
      <div class="bar"></div>
    </div>`).join('');
}
function logLine(text, dim) {
  const box = $('kafkaLog'), line = document.createElement('div');
  if (dim) line.className = 'dimline';
  line.textContent = '> ' + text;
  box.appendChild(line);
  box.scrollTop = box.scrollHeight;
  while (box.children.length > 80) box.firstChild.remove();
}
function kafkaTick() {
  if (!systemOn) return;
  const ev = pick(['Wrong Way', 'Crowd Density', 'Intrusion', 'Speed Violation', 'ANPR']);
  const cam = pick(['DAH-RTO-81', 'ONVIF-PUB-13', 'HIK-FC-61', 'ONVIF-PUB-6', 'CP-MC-71']);
  const ts = new Date().toISOString();
  logLine(ev === 'ANPR'
    ? `Received: {"event":"ANPR","camera":"${cam}","plate":"${randomPlate()}","ts":"${ts}"} -> Correlated with State DB`
    : `Received: {"event":"${ev}","camera":"${cam}","ts":"${ts}"}`);
}
$('syncBtn').addEventListener('click', () => { toast('Federation API Sync Triggered!'); logLine('Manual sync requested... OK (14ms latency)', true); });

// Analytics: event table + bar chart
function buildEvents() {
  events = Array.from({ length: 11 }, (_, i) => {
    const w = pick(watchlist), c = pick(cameras);
    return { time: new Date(Date.now() - (i * 17 + randInt(2, 14)) * 60e3), plate: w.plate, cam: c, conf: (rand(91, 99)).toFixed(1), sev: w.sev, reason: w.reason };
  });
}
function renderEvents() {
  const q = $('plateFilter').value.trim().toUpperCase();
  const rows = events.filter((e) => !q || e.plate.includes(q));
  $('eventBody').innerHTML = rows.length ? rows.map((e) => `<tr>
    <td class="coord">${e.time.toLocaleString('en-GB')}</td><td class="plate">${esc(e.plate)}</td>
    <td class="id">${esc(e.cam.id)}</td><td>${esc(e.cam.location)}</td>
    <td style="color:#46e08e;font-weight:700">${e.conf}%</td><td>${sevBadge(e.sev)}</td><td>${esc(e.reason)}</td></tr>`).join('')
    : '<tr><td colspan="7" class="muted">No events match that plate.</td></tr>';
}
$('filterBtn').addEventListener('click', renderEvents);
$('plateFilter').addEventListener('keydown', (e) => { if (e.key === 'Enter') renderEvents(); });
$('refreshBtn').addEventListener('click', () => { buildEvents(); chartData = makeChartData(); renderEvents(); drawChart(); toast('Data refreshed'); });

function makeChartData() {
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(Date.now() - (6 - i) * 864e5);
    return { label: d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }), police: randInt(2900, 4600), rto: randInt(900, 1500) };
  });
}
let chartData = makeChartData();

function drawChart() {                              // bars drawn by hand on a canvas
  const cv = $('trafficChart');
  const w = cv.clientWidth, h = 230, dpr = window.devicePixelRatio || 1;
  if (!w) return;                                   // page hidden
  cv.width = w * dpr; cv.height = h * dpr;
  const ctx = cv.getContext('2d');
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);
  const L = 44, R = 10, T = 10, B = 30, max = 5000, ph = h - T - B, pw = w - L - R;
  ctx.font = '10px Inter, sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
  for (let v = 0; v <= max; v += 1000) {             // grid lines + numbers on the left
    const y = T + ph - (v / max) * ph;
    ctx.strokeStyle = '#1c2130'; ctx.beginPath(); ctx.moveTo(L, y); ctx.lineTo(w - R, y); ctx.stroke();
    ctx.fillStyle = '#5d667b'; ctx.fillText(v.toLocaleString(), L - 6, y);
  }
  const slot = pw / chartData.length, bw = Math.min(28, slot * 0.28);
  chartData.forEach((d, i) => {
    const cx = L + slot * (i + 0.5);
    [[d.police, '#4c8dff', -bw - 2], [d.rto, '#ff9f2e', 2]].forEach(([val, color, dx]) => {
      const bh = (val / max) * ph;
      ctx.fillStyle = color; ctx.beginPath(); ctx.roundRect(cx + dx, T + ph - bh, bw, bh, [4, 4, 0, 0]); ctx.fill();
    });
    ctx.fillStyle = '#8b94a9'; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
    ctx.fillText(d.label, cx, h - B + 8);
  });
}
window.addEventListener('resize', () => { if (currentPage === 'analytics') drawChart(); });

// Watchlist table
function renderWatchlist() {
  $('watchBody').innerHTML = watchlist.map((w) =>
    `<tr><td class="plate">${esc(w.plate)}</td><td>${esc(w.reason)}</td><td>${sevBadge(w.sev)}</td></tr>`).join('');
}


/* ---------- 8. POP-UP FORMS ---------- */
function openModal(id) { $(id).hidden = false; }
function closeModal(id) { $(id).hidden = true; }

$('addCamBtn').addEventListener('click', () => openModal('addCamModal'));
$('addCamCancel').addEventListener('click', () => closeModal('addCamModal'));
$('addCamForm').addEventListener('submit', (e) => {
  e.preventDefault();                              // stop the page from reloading
  const cam = {
    id: $('fCamId').value.trim().toUpperCase(), name: $('fCamLoc').value.trim(), location: $('fCamLoc').value.trim(),
    dept: $('fCamDept').value, type: 'Fixed 4K', vendor: 'Generic ONVIF', storage: 'Local NVR', retention: '15 days',
    lat: parseFloat($('fCamLat').value), lng: parseFloat($('fCamLng').value), theme: pick(['night', 'dusk', 'day'])
  };
  initCameraScene(cam);
  cameras.push(cam);
  renderGrid(); renderRegistry(); drawMarkers();
  e.target.reset(); closeModal('addCamModal');
  toast(`Camera ${cam.id} onboarded`);
});

$('addWatchBtn').addEventListener('click', () => openModal('addWatchModal'));
$('addWatchCancel').addEventListener('click', () => closeModal('addWatchModal'));
$('addWatchForm').addEventListener('submit', (e) => {
  e.preventDefault();
  watchlist.unshift({ plate: $('fWPlate').value.trim().toUpperCase(), reason: $('fWReason').value.trim(), sev: $('fWSev').value });
  renderWatchlist();
  e.target.reset(); closeModal('addWatchModal');
  toast('Vehicle added to watchlist');
});

// Esc key closes any pop-up
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  closeCamera(); closeModal('addCamModal'); closeModal('addWatchModal');
});


/* ---------- START EVERYTHING ---------- */
cameras.forEach(initCameraScene);
seedHistory();
buildEvents();
renderDeptChips(); renderGrid(); renderRegistry(); renderVendors(); renderEvents(); renderWatchlist();
setupMap();
logLine("[Kafka Consumer] Connected to topic 'vms-federated-events'", true);
logLine('Polling 26 connected VMS databases... OK (14ms latency)', true);
setInterval(kafkaTick, 2200);
// A few starting alerts so the panel is not empty
[watchlist[3], watchlist[1], watchlist[0]].forEach((w) => pushAlert(w, pick(cameras)));
requestAnimationFrame(loop);
