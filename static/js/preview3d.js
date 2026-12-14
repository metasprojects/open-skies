/* Open Skies 3D preview: the box's real terrain in 3D before building, with the chosen airbases as pins.
   Heights come from /api/preview3d (open terrain tiles, a few hundred samples across). three.js, MIT. */
import * as THREE from "three";
import { OrbitControls } from "/static/vendor/three/OrbitControls.js";

const BLUE = 0x5b9be6, RED = 0xff4538;
let view = null;

// Height tints (metres): sea by depth, then lowland to snow. A preview palette, not the build's land cover.
const SEA = [[-6000, [16, 42, 84]], [-200, [36, 86, 140]], [0, [84, 150, 196]]];
const LAND = [[0, [176, 166, 128]], [400, [196, 180, 138]], [1200, [166, 150, 108]], [2000, [134, 112, 86]],
              [2800, [150, 144, 138]], [3400, [236, 236, 240]]];
const SALT = [222, 214, 196];
function tint(h, hasSea) {
  if (!hasSea && h <= 0) return SALT;   // an inland basin below sea level: dry flats, not water
  const ramp = h <= 0 ? SEA : LAND;
  if (h <= ramp[0][0]) return ramp[0][1];
  for (let i = 1; i < ramp.length; i++) {
    if (h <= ramp[i][0]) {
      const [h0, c0] = ramp[i - 1], [h1, c1] = ramp[i], t = (h - h0) / (h1 - h0);
      return c0.map((v, k) => v + (c1[k] - v) * t);
    }
  }
  return ramp[ramp.length - 1][1];
}

function label(text, color) {
  const c = document.createElement("canvas"), g = c.getContext("2d"), f = 44;
  g.font = `600 ${f}px "Segoe UI", sans-serif`;
  const w = Math.ceil(g.measureText(text).width) + 36;
  c.width = w; c.height = f + 28;
  g.font = `600 ${f}px "Segoe UI", sans-serif`;
  g.fillStyle = "rgba(10,10,12,0.82)"; g.fillRect(0, 0, w, c.height);
  g.fillStyle = color; g.fillRect(0, 0, 8, c.height);
  g.fillStyle = "#fff"; g.textBaseline = "middle"; g.fillText(text, 22, c.height / 2 + 2);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true }));
  s.renderOrder = 10;
  s.userData.aspect = w / c.height;
  return s;
}

function close() {
  if (!view) return;
  cancelAnimationFrame(view.raf);
  view.ro.disconnect();
  view.renderer.dispose();
  view.el.remove();
  view = null;
}

/* data: /api/preview3d answer; opts: {title, airports: [{name, x, z, side}]} (x east, z north, metres from centre) */
function open(data, opts = {}) {
  close();
  const host = document.getElementById("map");
  const el = document.createElement("div");
  el.id = "preview3d";
  el.innerHTML = `
    <div class="p3-bar">
      <b>3D PREVIEW</b><span class="p3-info"></span>
      <label>Height <input type="range" class="p3-ex" min="1" max="4" step="0.5" value="2"><span class="p3-exv">2x</span></label>
      <label class="check small"><input type="checkbox" class="p3-spin" checked> spin</label>
      <button type="button" class="btn small p3-close">Close</button>
    </div>
    <div class="p3-note">Real heights from open terrain tiles. The build adds 30 m terrain, land cover, towns, roads and trees.</div>`;
  host.parentElement.appendChild(el);
  const n = data.samples, sizeKm = data.sizeM / 1000;
  const km = Math.round(sizeKm);
  el.querySelector(".p3-info").textContent =
    `${opts.title ? opts.title + " · " : ""}${km} x ${km} km · lowest ${Math.round(data.min).toLocaleString()} m · highest ${Math.round(data.max).toLocaleString()} m`;

  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  el.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0b0d10);
  scene.fog = new THREE.Fog(0x0b0d10, sizeKm * 2.2, sizeKm * 4.5);
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, sizeKm * 10);

  // Terrain: a grid in km, x east, z south (three.js), y up; heights in km times the exaggeration.
  const raw = Uint8Array.from(atob(data.heights), (ch) => ch.charCodeAt(0));
  const h = new Int16Array(raw.buffer);
  const geo = new THREE.PlaneGeometry(sizeKm, sizeKm, n - 1, n - 1);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position, col = new Float32Array(n * n * 3);
  // Sea only where there is real ocean: inland basins below sea level (Death Valley) are land.
  const hasSea = data.land < 0.97 || data.min < -300;
  for (let i = 0; i < n * n; i++) {
    const c = tint(h[i], hasSea);
    col[i * 3] = Math.pow(c[0] / 255, 2.2); col[i * 3 + 1] = Math.pow(c[1] / 255, 2.2); col[i * 3 + 2] = Math.pow(c[2] / 255, 2.2);
  }
  geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, metalness: 0 });
  const terrain = new THREE.Mesh(geo, mat);
  scene.add(terrain);
  // Skirt: a dark frame under the edges so the box reads as a block of land.
  const base = new THREE.Mesh(new THREE.BoxGeometry(sizeKm, 1, sizeKm), new THREE.MeshStandardMaterial({ color: 0x15181c }));
  scene.add(base);
  let sea = null;
  if (hasSea) {
    sea = new THREE.Mesh(new THREE.PlaneGeometry(sizeKm, sizeKm),
      new THREE.MeshStandardMaterial({ color: 0x2a6fa8, transparent: true, opacity: 0.55, roughness: 0.3 }));
    sea.rotateX(-Math.PI / 2);
    scene.add(sea);
  }
  scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x2a2520, 0.9));
  const sun = new THREE.DirectionalLight(0xfff1dc, 2.6);
  sun.position.set(-sizeKm, sizeKm * 0.55, -sizeKm * 0.6);   // low sun from the north-west: long relief shadows
  scene.add(sun);

  // Airbase pins.
  const pins = [];
  for (const a of opts.airports || []) {
    const c = a.side === "Boscali" ? BLUE : RED;
    const g = new THREE.Group();
    const stick = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 1, 8), new THREE.MeshBasicMaterial({ color: c }));
    const head = new THREE.Mesh(new THREE.SphereGeometry(1.1, 16, 12), new THREE.MeshBasicMaterial({ color: c }));
    const tag = label(a.name, a.side === "Boscali" ? "#5B9BE6" : "#FF4538");
    g.add(stick, head, tag);
    const gi = Math.min(n - 1, Math.max(0, Math.round((a.x / 1000 + sizeKm / 2) / sizeKm * n - 0.5)));
    const gj = Math.min(n - 1, Math.max(0, Math.round((sizeKm / 2 - a.z / 1000) / sizeKm * n - 0.5)));
    g.userData = { x: a.x / 1000, z: -a.z / 1000, ground: Math.max(0, h[gj * n + gi]) / 1000, stick, head, tag, row: pins.length % 3 };
    scene.add(g);
    pins.push(g);
  }

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.maxPolarAngle = Math.PI * 0.47;
  controls.minDistance = sizeKm * 0.25;
  controls.maxDistance = sizeKm * 8;
  controls.autoRotate = true;
  controls.autoRotateSpeed = 1.5;   // one turn in 40 s
  const home = new THREE.Vector3(sizeKm * 0.75, sizeKm * 0.62, sizeKm * 0.95);
  camera.position.copy(home);
  controls.target.set(0, 0, 0);
  let userMoved = false;
  controls.addEventListener("start", () => { userMoved = true; });

  const view3d = { pin: 1 };          // pins and labels grow when the camera pulls back (tall windows)
  let ex = 2, rise = 0, last = performance.now();
  const t0 = last;
  const TS = window.OS3D_TIME_SCALE || 1;   // < 1 slows the rise and the spin (slow-capture filming)
  function shape() {
    const k = ex * rise / 1000;
    for (let i = 0; i < n * n; i++) pos.setY(i, h[i] * k);
    pos.needsUpdate = true;
    geo.computeVertexNormals();
    const low = Math.min(0, data.min) * k;
    base.scale.y = Math.max(0.2, -low + 0.6);
    base.position.y = low - base.scale.y / 2 - 0.4;   // just under the lowest ground (no z-fighting)
    if (sea) sea.position.y = 0.02;
    for (const p of pins) {
      const u = p.userData, top = u.ground * k + sizeKm * 0.06;
      p.position.set(u.x, 0, u.z);
      u.stick.scale.y = Math.max(0.01, top - u.ground * k);
      u.stick.position.y = u.ground * k + u.stick.scale.y / 2;
      u.head.position.y = top;
      u.head.scale.setScalar(sizeKm / 230 * Math.sqrt(view3d.pin));
      u.tag.position.y = top + sizeKm * 0.028 * view3d.pin * (1 + u.row * 0.85);   // staggered: near fields don't overlap
      const s = sizeKm * 0.016 * view3d.pin;
      u.tag.scale.set(s * u.tag.userData.aspect, s, 1);
      p.visible = rise > 0.6;
    }
  }
  el.querySelector(".p3-ex").addEventListener("input", (e) => {
    ex = +e.target.value; el.querySelector(".p3-exv").textContent = `${ex}x`; shape();
  });
  el.querySelector(".p3-spin").addEventListener("change", (e) => { controls.autoRotate = e.target.checked; });
  el.querySelector(".p3-close").addEventListener("click", close);
  const ro = new ResizeObserver(() => {
    const w = el.clientWidth, hh = el.clientHeight;
    renderer.setSize(w, hh, false);
    renderer.domElement.style.width = w + "px"; renderer.domElement.style.height = hh + "px";
    camera.aspect = w / hh; camera.updateProjectionMatrix();
    // A tall window sees less across: pull back so the whole box fits the width (phones, narrow panes).
    if (!userMoved) camera.position.copy(home).multiplyScalar(Math.max(1, Math.pow(1.35 / camera.aspect, 0.9)));
  });
  ro.observe(el);

  view = { el, renderer, ro, raf: 0 };
  // One step of the view: the rise, the spin, fog and pin size, then a render. dt in seconds of view time.
  let clock = 0;
  function step(dt) {
    clock += dt;
    if (rise < 1) {
      const t = Math.min(1, Math.max(0, clock / 2.2));
      rise = t < 1 ? 1 - Math.pow(1 - t, 3) : 1;   // the land rises out of the flat box
      shape();
    }
    controls.update(dt);
    // Fog and pin size follow the camera distance, so a pulled-back camera (tall windows) still sees the land.
    const d = camera.position.distanceTo(controls.target), hd = home.length();
    scene.fog.near = d * 0.95; scene.fog.far = d * 2.6;
    const pin = Math.max(1, Math.sqrt(d / hd) * 1.2);
    if (Math.abs(pin - view3d.pin) > 0.02) { view3d.pin = pin; shape(); }
    renderer.render(scene, camera);
  }
  function frame() {
    const now = performance.now();   // one clock for everything (the rAF timestamp can run on another timeline)
    const dt = Math.min(0.1, Math.max(0, now - last) / 1000) * TS;
    last = now;
    step(dt);
    if (view) view.raf = requestAnimationFrame(frame);
  }
  // Frame-by-frame filming: stop the live loop, render at a fixed size and step exactly dt per frame, so a slow
  // renderer still gives every frame of a smooth 60 fps video. Used only by the footage scripts.
  view.film = {
    // o: {dist: x home distance, phi: camera angle from straight down (radians)}; default fits the width
    start(w, hgt, o = {}) {
      cancelAnimationFrame(view.raf); view.raf = 0;
      ro.disconnect();
      renderer.setPixelRatio(1); renderer.setSize(w, hgt, false);
      camera.aspect = w / hgt; camera.updateProjectionMatrix();
      const sph = new THREE.Spherical().setFromVector3(home);
      if (o.phi) sph.phi = o.phi;
      sph.radius = home.length() * (o.dist || Math.max(1, Math.pow(1.35 / camera.aspect, 0.9)));
      camera.position.setFromSpherical(sph);
      controls.update(0);
      clock = 0; rise = 0; shape();
    },
    // opts: {height: x (exaggeration), spin: deg/s, tilt: radians to lower the camera by this step}
    frame(dt, opts = {}) {
      if (opts.height !== undefined && opts.height !== ex) { ex = opts.height; shape(); }
      if (opts.spin !== undefined) { controls.autoRotate = opts.spin !== 0; controls.autoRotateSpeed = opts.spin / 6; }
      if (opts.tilt) {
        const off = camera.position.clone().sub(controls.target);
        const sph = new THREE.Spherical().setFromVector3(off);
        sph.phi = Math.min(controls.maxPolarAngle, Math.max(0.15, sph.phi + opts.tilt));
        camera.position.copy(controls.target).add(new THREE.Vector3().setFromSpherical(sph));
      }
      if (opts.zoom) camera.position.sub(controls.target).multiplyScalar(opts.zoom).add(controls.target);
      step(dt);
      return renderer.domElement.toDataURL("image/jpeg", 0.93);
    },
  };
  shape();
  view.raf = requestAnimationFrame(frame);
}

window.OpenSkies3D = { open, close, film: () => view && view.film };
