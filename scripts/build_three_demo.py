from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"


def build_html(data: dict) -> str:
    json_data = json.dumps(data, ensure_ascii=False)
    template = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>上海洋山四期泊位-岸桥三维调度演示</title>
  <style>
    :root { color-scheme: light; --ink:#102033; --muted:#617184; --line:#d6e0ed; --bg:#eef3f8; --panel:#ffffff; --blue:#1d4ed8; --red:#b91c1c; --green:#047857; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif; background: var(--bg); color: var(--ink); }
    header { height: 74px; padding: 16px 22px 10px; background: #fff; border-bottom: 1px solid var(--line); }
    h1 { margin: 0 0 5px; font-size: 23px; letter-spacing: 0; }
    .subtitle { color: var(--muted); font-size: 13px; }
    main { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 12px; padding: 12px; min-height: calc(100vh - 74px); }
    .stage, aside, .toolbar, .panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; }
    .stage { min-width: 0; display: grid; grid-template-rows: auto minmax(520px, 1fr); overflow: hidden; }
    .toolbar { border-width: 0 0 1px 0; border-radius: 8px 8px 0 0; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 11px 12px; }
    label { color: var(--muted); font-size: 13px; }
    select, button, input { font: inherit; border: 1px solid #c6d2e1; border-radius: 6px; background: #fff; color: var(--ink); padding: 7px 9px; }
    button { background: var(--blue); border-color: var(--blue); color: #fff; cursor: pointer; }
    input[type=range] { width: min(460px, 42vw); padding-inline: 0; }
    #viewport { position: relative; min-height: 560px; background: linear-gradient(#dce9f7 0%, #eef5fb 48%, #e8edf3 49%, #e8edf3 100%); }
    #threeCanvas { width: 100%; height: 100%; display: block; min-height: 560px; }
    .hud { position: absolute; left: 14px; bottom: 12px; display: flex; gap: 8px; flex-wrap: wrap; pointer-events: none; }
    .badge { background: rgba(255,255,255,.9); border: 1px solid var(--line); border-radius: 6px; padding: 6px 8px; font-size: 12px; color: var(--muted); }
    aside { padding: 12px; display: grid; gap: 12px; align-content: start; }
    .cards { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .card { border: 1px solid var(--line); border-radius: 8px; padding: 10px; min-width: 0; }
    .card span { color: var(--muted); font-size: 12px; }
    .card strong { display:block; margin-top: 5px; font-size: 21px; }
    .panel { padding: 12px; }
    .panel h2 { margin: 0 0 9px; font-size: 16px; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td { border-bottom: 1px solid #ebf0f6; padding: 7px 4px; text-align: left; vertical-align: top; }
    th { color: var(--muted); font-weight: 600; }
    tr.active { background: #eef6ff; }
    .small { color: var(--muted); font-size: 12px; }
    .legend { display: grid; gap: 7px; font-size: 12px; color: var(--muted); }
    .legend i { display: inline-block; width: 12px; height: 8px; border-radius: 2px; margin-right: 6px; }
    @media (max-width: 1120px) { main { grid-template-columns: 1fr; } aside { grid-template-columns: 1fr; } input[type=range] { width: min(520px, 70vw); } }
    @media (max-width: 640px) { header { height: auto; } main { min-height: auto; padding: 8px; } .cards { grid-template-columns: 1fr; } input[type=range] { width: 100%; } }
  </style>
  <script type="importmap">
    {
      "imports": {
        "three": "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
        "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"
      }
    }
  </script>
</head>
<body>
  <header>
    <h1>上海洋山四期泊位-岸桥三维调度演示</h1>
    <div class="subtitle">三维场景展示船舶靠泊、岸桥分配和集装箱吊装过程；右侧保留算法指标与船舶作业表</div>
  </header>
  <main>
    <section class="stage">
      <div class="toolbar">
        <label>场景 <select id="scenario"></select></label>
        <label>算法 <select id="algorithm"></select></label>
        <button id="play" type="button">播放</button>
        <label>时间 <input id="time" type="range" min="0" max="100" value="0" step="0.25"></label>
        <strong id="timeLabel">+0h</strong>
        <span class="small" id="dateLabel"></span>
      </div>
      <div id="viewport">
        <canvas id="threeCanvas"></canvas>
        <div class="hud">
          <div class="badge" id="activeBadge">当前作业船舶 0 艘</div>
          <div class="badge" id="qcBadge">岸桥占用 0 / 20 台</div>
          <div class="badge" id="modelStatus">模型状态：未检测</div>
          <div class="badge">岸线长度 2350 m</div>
        </div>
      </div>
    </section>
    <aside>
      <section class="cards" id="cards"></section>
      <section class="panel">
        <h2>当前作业</h2>
        <table>
          <thead><tr><th>船舶</th><th>窗口</th><th>泊位</th><th>QC</th></tr></thead>
          <tbody id="shipRows"></tbody>
        </table>
      </section>
      <section class="panel">
        <h2>图例</h2>
        <div class="legend">
          <div><i style="background:#2563eb"></i>蓝色岸桥：当前激活作业</div>
          <div><i style="background:#d97706"></i>橙色箱体：吊具搬运中的集装箱</div>
          <div><i style="background:#64748b"></i>灰色船舶：已排程但非当前时刻作业</div>
        </div>
      </section>
    </aside>
  </main>
  <script type="module">
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { FBXLoader } from "three/addons/loaders/FBXLoader.js";

const DATA = __DATA__;
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xeaf2fb);
const canvas = document.getElementById("threeCanvas");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 3000);
camera.position.set(0, 330, 680);
const controls = new OrbitControls(camera, canvas);
controls.target.set(0, 16, 0);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.48;
controls.minDistance = 120;
controls.maxDistance = 900;

const root = new THREE.Group();
scene.add(root);

const hemi = new THREE.HemisphereLight(0xffffff, 0x617184, 2.2);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xffffff, 2.8);
sun.position.set(-180, 260, 160);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = -620;
sun.shadow.camera.right = 620;
sun.shadow.camera.top = 420;
sun.shadow.camera.bottom = -420;
scene.add(sun);

const materials = {
  quay: new THREE.MeshStandardMaterial({ color: 0x9aa6b2, roughness: 0.82 }),
  water: new THREE.MeshStandardMaterial({ color: 0x4d9ed6, roughness: 0.55, metalness: 0.02, transparent: true, opacity: 0.82 }),
  yard: new THREE.MeshStandardMaterial({ color: 0xd5dbe3, roughness: 0.88 }),
  rail: new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.7 }),
  shipActive: new THREE.MeshStandardMaterial({ color: 0x1f4f88, roughness: 0.76 }),
  shipIdle: new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.8, transparent: true, opacity: 0.55 }),
  shipDeck: new THREE.MeshStandardMaterial({ color: 0xe7edf3, roughness: 0.8 }),
  crane: new THREE.MeshStandardMaterial({ color: 0x2563eb, roughness: 0.58, metalness: 0.18 }),
  craneIdle: new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.7, transparent: true, opacity: 0.48 }),
  craneDark: new THREE.MeshStandardMaterial({ color: 0x0f2f5f, roughness: 0.54, metalness: 0.2 }),
  craneWhite: new THREE.MeshStandardMaterial({ color: 0xf7fbff, roughness: 0.62, metalness: 0.05 }),
  craneCable: new THREE.MeshStandardMaterial({ color: 0x111827, roughness: 0.42, metalness: 0.3 }),
  glass: new THREE.MeshStandardMaterial({ color: 0x9bd4ff, roughness: 0.16, metalness: 0.02, transparent: true, opacity: 0.62 }),
  hazard: new THREE.MeshStandardMaterial({ color: 0xffcc33, roughness: 0.7 }),
  tire: new THREE.MeshStandardMaterial({ color: 0x111827, roughness: 0.85 }),
  trolley: new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.48 }),
  spreader: new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.45 }),
  containerA: new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.58 }),
  containerB: new THREE.MeshStandardMaterial({ color: 0x059669, roughness: 0.58 }),
  containerC: new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.58 }),
};

const scenarioSel = document.getElementById("scenario");
const algorithmSel = document.getElementById("algorithm");
const timeSlider = document.getElementById("time");
const timeLabel = document.getElementById("timeLabel");
const dateLabel = document.getElementById("dateLabel");
const cards = document.getElementById("cards");
const shipRows = document.getElementById("shipRows");
const activeBadge = document.getElementById("activeBadge");
const qcBadge = document.getElementById("qcBadge");
let timer = null;
let currentSceneObjects = [];
let lastKey = "";
let wavePhase = 0;
let frameCount = 0;
let externalCraneTemplate = null;
let externalCraneSource = "";
let externalCraneStatus = "未检测到可直接加载的 GLB/GLTF/FBX；当前压缩包仅含 .max/.vrmesh，浏览器无法直载";

for (const key of Object.keys(DATA.scenarios)) scenarioSel.add(new Option(DATA.scenarios[key].label, key));
fillAlgorithms();
scenarioSel.onchange = () => { fillAlgorithms(); setInitialTime(); drawDynamicScene(true); renderPanels(); };
algorithmSel.onchange = () => { setInitialTime(); drawDynamicScene(true); renderPanels(); };
timeSlider.oninput = () => { drawDynamicScene(true); renderPanels(); };
document.getElementById("play").onclick = () => {
  if (timer) { clearInterval(timer); timer = null; document.getElementById("play").textContent = "播放"; return; }
  document.getElementById("play").textContent = "暂停";
  timer = setInterval(() => {
    const max = Number(timeSlider.max);
    let next = Number(timeSlider.value) + Math.max(0.5, max / 360);
    if (next > max) next = 0;
    timeSlider.value = next.toFixed(2);
    drawDynamicScene(false);
    renderPanels();
  }, 120);
};

function scenario() { return DATA.scenarios[scenarioSel.value]; }
function entries() { return scenario().schedules[algorithmSel.value] || []; }
function metrics() { return scenario().metrics.find(m => m.algorithm === algorithmSel.value); }
function fillAlgorithms() {
  algorithmSel.innerHTML = "";
  for (const key of Object.keys(scenario().schedules)) algorithmSel.add(new Option(key, key));
  if (scenario().schedules.MULTI_BAH_GA) algorithmSel.value = "MULTI_BAH_GA";
}
function setInitialTime() {
  const list = entries();
  const maxH = Math.max(1, ...list.map(e => Number(e.end_h)));
  timeSlider.max = Math.ceil(maxH);
  const first = Math.min(...list.map(e => Number(e.start_h)));
  timeSlider.value = Math.max(0, first).toFixed(2);
}
function esc(s) {
  const repl = {"&":"&amp;","<":"&lt;",">":"&gt;"};
  repl[String.fromCharCode(34)] = "&quot;";
  repl[String.fromCharCode(39)] = "&#039;";
  return String(s ?? "").replace(/[&<>"']/g, m => repl[m]);
}
function dateAt(h) {
  const d = new Date(scenario().horizon_start.replace(" ", "T") + ":00");
  d.setMinutes(d.getMinutes() + Math.round(h * 60));
  return `${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")} ${String(d.getHours()).padStart(2,"0")}:${String(d.getMinutes()).padStart(2,"0")}`;
}
const QUAY_VIEW_WIDTH = 650;
function mapX(m) { return (Number(m) / DATA.terminal.quay_length_m - 0.5) * QUAY_VIEW_WIDTH; }
function mapLen(m) { return Number(m) / DATA.terminal.quay_length_m * QUAY_VIEW_WIDTH; }

function box(w, h, d, mat, x, y, z, cast=true) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  mesh.position.set(x, y, z);
  mesh.castShadow = cast;
  mesh.receiveShadow = true;
  return mesh;
}

function cylinder(radius, length, mat, x, y, z, axis="y", cast=true) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, length, 14), mat);
  if (axis === "x") mesh.rotation.z = Math.PI / 2;
  if (axis === "z") mesh.rotation.x = Math.PI / 2;
  mesh.position.set(x, y, z);
  mesh.castShadow = cast;
  mesh.receiveShadow = true;
  return mesh;
}

function rod(x1, y1, z1, x2, y2, z2, radius, mat, cast=true) {
  const start = new THREE.Vector3(x1, y1, z1);
  const end = new THREE.Vector3(x2, y2, z2);
  const mid = start.clone().add(end).multiplyScalar(0.5);
  const dir = end.clone().sub(start);
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, dir.length(), 8), mat);
  mesh.position.copy(mid);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  mesh.castShadow = cast;
  mesh.receiveShadow = true;
  return mesh;
}

function buildStaticWorld() {
  const water = box(860, 2, 170, materials.water, 0, -1, -75, false);
  root.add(water);
  const quay = box(860, 4, 34, materials.quay, 0, 1, 0, false);
  root.add(quay);
  const yard = box(860, 3, 190, materials.yard, 0, 0, 110, false);
  root.add(yard);
  const railA = box(820, 2, 2.5, materials.rail, 0, 4, 14, false);
  const railB = box(820, 2, 2.5, materials.rail, 0, 4, 33, false);
  root.add(railA, railB);
  for (let i = 0; i <= 10; i += 1) {
    const x = -410 + i * 82;
    const tick = box(1.4, 4, 28, materials.rail, x, 4, 23.5, false);
    root.add(tick);
  }
  for (let i = 0; i < 32; i += 1) {
    const x = -390 + (i % 16) * 50;
    const z = 70 + Math.floor(i / 16) * 34;
    const mat = [materials.containerA, materials.containerB, materials.containerC][i % 3];
    root.add(box(22, 8, 10, mat, x, 7, z));
  }
}

function clearDynamic() {
  for (const obj of currentSceneObjects) root.remove(obj);
  currentSceneObjects = [];
}

function addDynamic(obj) {
  root.add(obj);
  currentSceneObjects.push(obj);
  return obj;
}

function createShip(entry, active) {
  const group = new THREE.Group();
  const len = Math.max(55, mapLen(Number(entry.berth_end_m) - Number(entry.berth_start_m)));
  const x = mapX((Number(entry.berth_start_m) + Number(entry.berth_end_m)) / 2);
  group.position.set(x, 7, -46);
  group.add(box(len, 14, 34, active ? materials.shipActive : materials.shipIdle, 0, 0, 0));
  group.add(box(len * 0.82, 4, 26, materials.shipDeck, 0, 9, 0));
  const bow = new THREE.Mesh(new THREE.ConeGeometry(17, 28, 4), active ? materials.shipActive : materials.shipIdle);
  bow.rotation.z = Math.PI / 2;
  bow.rotation.y = Math.PI / 4;
  bow.position.set(len / 2 + 7, 0, 0);
  bow.castShadow = true;
  bow.receiveShadow = true;
  group.add(bow);
  for (let i = 0; i < Math.min(10, Math.ceil(Number(entry.estimated_moves) / 300)); i += 1) {
    const cx = -len * 0.38 + i * Math.min(18, len * 0.76 / 9);
    const mat = [materials.containerA, materials.containerB, materials.containerC][i % 3];
    group.add(box(13, 5, 8, mat, cx, 13, -6 + (i % 2) * 12));
  }
  return group;
}

function createCrane(x, phase, active=true) {
  if (externalCraneTemplate) return createExternalCrane(x, phase, active);
  const group = new THREE.Group();
  group.position.set(x, 0, 18);
  const mat = active ? materials.crane : materials.craneIdle;
  const secondary = active ? materials.craneDark : materials.craneIdle;
  const trolleyZ = -36 + ((phase % 1) * 78);
  const cableH = 36 + Math.sin(phase * Math.PI * 2) * 9;

  // Four-leg portal frame, boom, backreach, diagonal trusses and wheel bogies.
  for (const legX of [-18, 18]) {
    for (const legZ of [-2, 26]) {
      group.add(box(5, 58, 5, mat, legX, 32, legZ));
      group.add(box(10, 4, 8, secondary, legX, 5, legZ));
      group.add(cylinder(3.2, 4, materials.tire, legX - 5, 3, legZ, "x"));
      group.add(cylinder(3.2, 4, materials.tire, legX + 5, 3, legZ, "x"));
    }
    group.add(rod(legX, 8, -2, legX, 56, 26, 1.1, secondary));
    group.add(rod(legX, 8, 26, legX, 56, -2, 1.1, secondary));
  }
  group.add(box(44, 5, 36, mat, 0, 62, 12));
  group.add(box(106, 4, 4, mat, -22, 64, -36));
  group.add(box(70, 4, 4, mat, 31, 64, 42));
  group.add(box(102, 3, 3, secondary, -22, 69, -36));
  group.add(box(70, 3, 3, secondary, 31, 69, 42));
  group.add(rod(-18, 62, 12, -71, 66, -36, 1, secondary));
  group.add(rod(18, 62, 12, 31, 66, 42, 1, secondary));
  group.add(rod(-71, 66, -36, -18, 76, 12, 0.8, secondary));
  group.add(rod(31, 66, 42, 18, 76, 12, 0.8, secondary));

  group.add(box(24, 14, 18, materials.craneWhite, 21, 72, 24));
  group.add(box(16, 10, 12, materials.glass, -23, 54, -20));
  group.add(box(12, 5, 10, materials.hazard, -21, 48, -20));
  for (let i = 0; i < 7; i += 1) {
    group.add(box(1.4, 5, 18, materials.craneCable, -34 + i * 4, 45 - i * 3, 29, false));
  }

  group.add(box(13, 6, 10, materials.trolley, -12, 61, trolleyZ));
  group.add(cylinder(2.2, 16, materials.tire, -18, 59, trolleyZ - 5, "x"));
  group.add(cylinder(2.2, 16, materials.tire, -6, 59, trolleyZ + 5, "x"));
  for (const dx of [-5, 5]) {
    for (const dz of [-3, 3]) {
      group.add(box(0.8, cableH, 0.8, materials.craneCable, -12 + dx, 58 - cableH / 2, trolleyZ + dz, false));
    }
  }
  group.add(box(22, 4, 9, materials.spreader, -12, 58 - cableH, trolleyZ));
  group.add(box(20, 8, 8, materials.containerA, -12, 50 - cableH, trolleyZ));
  return group;
}

function createExternalCrane(x, phase, active=true) {
  const group = new THREE.Group();
  group.position.set(x, 0, 18);
  const model = externalCraneTemplate.clone(true);
  model.traverse(obj => {
    if (obj.isMesh) {
      obj.castShadow = true;
      obj.receiveShadow = true;
      if (!active && obj.material) {
        obj.material = obj.material.clone();
        obj.material.transparent = true;
        obj.material.opacity = 0.42;
      }
    }
  });
  group.add(model);
  const trolleyZ = -30 + ((phase % 1) * 72);
  const cableH = 38 + Math.sin(phase * Math.PI * 2) * 8;
  group.add(box(1.2, cableH, 1.2, materials.trolley, -12, 58 - cableH / 2, trolleyZ, false));
  group.add(box(16, 4, 7, materials.spreader, -12, 58 - cableH, trolleyZ));
  group.add(box(18, 8, 8, materials.containerA, -12, 50 - cableH, trolleyZ));
  return group;
}

async function tryLoadExternalCrane() {
  const candidates = [
    { url: "assets/models/23520388/3d66.com_23520388.glb", type: "gltf" },
    { url: "assets/models/23520388/model.glb", type: "gltf" },
    { url: "assets/models/23520388/3d66.com_23520388.gltf", type: "gltf" },
    { url: "assets/models/23520388/model.gltf", type: "gltf" },
    { url: "assets/models/23520388/3d66.com_23520388.fbx", type: "fbx" },
    { url: "assets/models/23520388/model.fbx", type: "fbx" },
  ];
  const gltfLoader = new GLTFLoader();
  const fbxLoader = new FBXLoader();
  for (const candidate of candidates) {
    try {
      const loaded = candidate.type === "fbx"
        ? await fbxLoader.loadAsync(candidate.url)
        : (await gltfLoader.loadAsync(candidate.url)).scene;
      const source = loaded;
      const box3 = new THREE.Box3().setFromObject(source);
      const size = new THREE.Vector3();
      const center = new THREE.Vector3();
      box3.getSize(size);
      box3.getCenter(center);
      const maxDim = Math.max(size.x, size.y, size.z, 1);
      const scale = 85 / maxDim;
      const normalized = new THREE.Group();
      source.position.sub(center);
      source.scale.setScalar(scale);
      source.rotation.y = Math.PI / 2;
      source.traverse(obj => {
        if (obj.isMesh) {
          obj.castShadow = true;
          obj.receiveShadow = true;
        }
      });
      normalized.add(source);
      externalCraneTemplate = normalized;
      externalCraneSource = candidate.url;
      externalCraneStatus = `已加载成品岸桥模型：${candidate.url}`;
      drawDynamicScene(true);
      renderPanels();
      return;
    } catch (err) {
      externalCraneStatus = `未找到可直载模型（${candidate.url}）；.max/.vrmesh 需先导出为 GLB/FBX`;
    }
  }
  externalCraneStatus = "当前压缩包仅含 .max/.vrmesh，Three.js 不能直接加载；请先导出 GLB/FBX 后放入模型目录";
  renderPanels();
}

function drawDynamicScene(force) {
  const list = entries();
  const t = Number(timeSlider.value);
  const key = `${scenarioSel.value}|${algorithmSel.value}|${Math.floor(t * 4) / 4}`;
  if (!force && key === lastKey) return;
  lastKey = key;
  clearDynamic();

  let activeQc = 0;
  let activeCount = 0;
  const visible = list.filter(e => Number(e.end_h) >= t - 18 && Number(e.start_h) <= t + 72);
  for (const entry of visible) {
    const active = Number(entry.start_h) <= t && t <= Number(entry.end_h);
    if (active) {
      activeCount += 1;
      activeQc += Number(entry.qc_count);
    }
    addDynamic(createShip(entry, active));
    if (active) {
      const qc = Number(entry.qc_count);
      const start = Number(entry.berth_start_m);
      const end = Number(entry.berth_end_m);
      const span = Math.max(1, end - start);
      const localProgress = (t - Number(entry.start_h)) / Math.max(1, Number(entry.end_h) - Number(entry.start_h));
      for (let i = 0; i < qc; i += 1) {
        const ratio = (i + 0.5) / qc;
        const x = mapX(start + span * ratio);
        addDynamic(createCrane(x, (localProgress * 2 + i * 0.17 + wavePhase) % 1, true));
      }
    }
  }
  activeBadge.textContent = `当前作业船舶 ${activeCount} 艘`;
  qcBadge.textContent = `岸桥占用 ${activeQc} / ${scenario().available_qc} 台`;
  timeLabel.textContent = `+${t.toFixed(1)}h`;
  dateLabel.textContent = dateAt(t);
}

function renderPanels() {
  const m = metrics();
  const list = entries();
  const t = Number(timeSlider.value);
  const items = [
    ["总离港延误", `${Number(m.total_delay_h).toFixed(1)} h`],
    ["计划跨度", `${Number(m.schedule_makespan_h).toFixed(1)} h`],
    ["岸桥利用率", `${(Number(m.qc_utilization) * 100).toFixed(1)}%`],
    ["平均岸桥数", Number(m.avg_qc_count).toFixed(2)],
  ];
  cards.innerHTML = items.map(([k,v]) => `<div class="card"><span>${k}</span><strong>${v}</strong></div>`).join("");
  document.getElementById("modelStatus").textContent = externalCraneStatus;
  shipRows.innerHTML = list.map(e => {
    const active = Number(e.start_h) <= t && t <= Number(e.end_h);
    return `<tr class="${active ? "active" : ""}"><td>${esc(e.vessel_name)}<br><span class="small">${esc(e.call_id)}</span></td><td>${Number(e.start_h).toFixed(1)}-${Number(e.end_h).toFixed(1)}h</td><td>${Number(e.berth_start_m).toFixed(0)}-${Number(e.berth_end_m).toFixed(0)}m</td><td>${e.qc_count}</td></tr>`;
  }).join("");
}

function resize() {
  const rect = canvas.parentElement.getBoundingClientRect();
  const width = Math.max(320, rect.width);
  const height = Math.max(560, rect.height);
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
}

function animate() {
  wavePhase = (wavePhase + 0.004) % 1;
  frameCount += 1;
  if (frameCount % 8 === 0) drawDynamicScene(true);
  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(animate);
}

window.addEventListener("resize", resize);
buildStaticWorld();
setInitialTime();
resize();
drawDynamicScene(true);
renderPanels();
tryLoadExternalCrane();
animate();
  </script>
</body>
</html>
"""
    return template.replace("__DATA__", json_data)


def main() -> int:
    data_path = OUTPUTS / "batch_scheduler_dashboard_data.json"
    if not data_path.exists():
        raise FileNotFoundError(data_path)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    html_path = OUTPUTS / "three_scheduler_demo.html"
    html_path.write_text(build_html(data), encoding="utf-8")
    print(html_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
