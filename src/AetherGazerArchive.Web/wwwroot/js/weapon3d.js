import * as THREE from '../vendor/three/three.module.min.js';
import { GLTFLoader } from '../vendor/three/GLTFLoader.js';
import { OrbitControls } from '../vendor/three/OrbitControls.js';
import { RoomEnvironment } from '../vendor/three/RoomEnvironment.js';

const viewers = new Map();
const loader = new GLTFLoader();
const thumbCache = new Map();
const thumbQueue = [];
let thumbBusy = false;
let thumbObserver = null;
let sharedThumbCtx = null;
let thumbIdleTimer = 0;

function versionedUrl(url) {
  if (!url) return url;
  return url.includes('?') ? url : url + '?v=2';
}

function disposeSceneObjects(root) {
  if (!root) return;
  root.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose();
    if (obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      mats.forEach((m) => {
        if (m.map) m.map.dispose();
        m.dispose();
      });
    }
  });
}

function addStudioLights(scene) {
  const amb = new THREE.AmbientLight(0xffffff, 0.58);
  const key = new THREE.DirectionalLight(0xfff6e5, 1.85);
  key.position.set(3, 5, 4);
  const rim = new THREE.DirectionalLight(0x7ad9ff, 1.15);
  rim.position.set(-4, -2, -3);
  scene.add(amb, key, rim);
}

function frameCameraTight(camera, root, aspect, padding, controls) {
  const box = new THREE.Box3().setFromObject(root);
  const center = box.getCenter(new THREE.Vector3());
  root.position.sub(center);

  const size = box.getSize(new THREE.Vector3());
  const halfTan = Math.tan(((camera.fov * Math.PI) / 180) / 2);
  const fitH = (size.y * 0.5) / halfTan;
  const fitW = (Math.max(size.x, size.z) * 0.5) / (halfTan * Math.max(aspect, 0.55));
  const dist = Math.max(fitH, fitW, 0.5) * padding;

  camera.position.set(dist * 0.34, dist * 0.16, dist * 0.92);
  camera.lookAt(0, 0, 0);
  if (controls) {
    controls.target.set(0, 0, 0);
    controls.minDistance = dist * 0.35;
    controls.maxDistance = dist * 3.0;
    controls.update();
  }
}

export function unmountWeapon3D(containerId) {
  const v = viewers.get(containerId);
  if (!v) return;
  viewers.delete(containerId);
  v.disposed = true;
  if (v.raf) cancelAnimationFrame(v.raf);
  if (v.ro) v.ro.disconnect();
  if (v.controls) v.controls.dispose();
  disposeSceneObjects(v.scene);
  if (v.pmrem) v.pmrem.dispose();
  if (v.renderer) {
    v.renderer.dispose();
    if (v.renderer.domElement && v.renderer.domElement.parentNode) {
      v.renderer.domElement.parentNode.removeChild(v.renderer.domElement);
    }
  }
}

export function mountWeapon3D(containerId, glbUrl) {
  const host = document.getElementById(containerId);
  if (!host || !glbUrl) return;
  unmountWeapon3D(containerId);
  host.textContent = '';

  const loading = document.createElement('div');
  loading.className = 'w3d-loading';
  loading.textContent = '正在加载 3D 彩色模型…';
  host.appendChild(loading);

  const w = Math.max(280, host.clientWidth || 540);
  const h = Math.max(280, host.clientHeight || 540);

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  } catch (err) {
    loading.textContent = '当前浏览器不支持 WebGL 3D 渲染';
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(w, h);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  addStudioLights(scene);

  const camera = new THREE.PerspectiveCamera(34, w / h, 0.05, 100);
  camera.position.set(0.9, 0.4, 2.2);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.07;
  controls.autoRotate = true;
  controls.autoRotateSpeed = 1.6;
  controls.addEventListener('start', () => {
    controls.autoRotate = false;
  });

  const state = {
    disposed: false,
    raf: 0,
    ro: null,
    controls,
    scene,
    pmrem,
    renderer,
  };
  viewers.set(containerId, state);

  const ro = new ResizeObserver(() => {
    if (state.disposed) return;
    const nw = host.clientWidth;
    const nh = host.clientHeight;
    if (nw > 10 && nh > 10) {
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    }
  });
  ro.observe(host);
  state.ro = ro;

  loader.load(
    versionedUrl(glbUrl),
    (gltf) => {
      if (state.disposed) {
        disposeSceneObjects(gltf.scene);
        return;
      }
      loading.remove();
      const root = gltf.scene;
      scene.add(root);
      frameCameraTight(camera, root, camera.aspect, 1.08, controls);
    },
    undefined,
    () => {
      if (!state.disposed) loading.textContent = '3D 模型加载失败，请重试';
    }
  );

  function tick() {
    if (state.disposed) return;
    controls.update();
    renderer.render(scene, camera);
    state.raf = requestAnimationFrame(tick);
  }
  tick();
}

function getSharedThumbContext() {
  if (sharedThumbCtx) return sharedThumbCtx;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(420, 420);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  addStudioLights(scene);

  const camera = new THREE.PerspectiveCamera(34, 1, 0.05, 100);
  sharedThumbCtx = { renderer, scene, pmrem, camera };
  return sharedThumbCtx;
}

function scheduleThumbCleanup() {
  clearTimeout(thumbIdleTimer);
  thumbIdleTimer = setTimeout(() => {
    if (thumbQueue.length === 0 && !thumbBusy && sharedThumbCtx) {
      const ctx = sharedThumbCtx;
      sharedThumbCtx = null;
      ctx.pmrem.dispose();
      ctx.renderer.dispose();
    }
  }, 2500);
}

function applyThumbImage(el, dataUrl) {
  el.dataset.w3dDone = '1';
  el.textContent = '';
  const img = document.createElement('img');
  img.className = 'functor-3d-img';
  img.src = dataUrl;
  img.alt = el.getAttribute('data-w3d-alt') || '权钥 3D 模型';
  el.appendChild(img);
}

function pumpThumbQueue() {
  if (thumbBusy) return;
  const next = thumbQueue.shift();
  if (!next) {
    scheduleThumbCleanup();
    return;
  }
  const { el, url } = next;
  if (!el.isConnected || el.dataset.w3dDone === '1') {
    pumpThumbQueue();
    return;
  }
  if (thumbCache.has(url)) {
    applyThumbImage(el, thumbCache.get(url));
    pumpThumbQueue();
    return;
  }

  thumbBusy = true;
  clearTimeout(thumbIdleTimer);
  const fullUrl = versionedUrl(url);
  loader.load(
    fullUrl,
    (gltf) => {
      try {
        const ctx = getSharedThumbContext();
        const root = gltf.scene;
        root.rotation.y = 0.28;
        ctx.scene.add(root);
        frameCameraTight(ctx.camera, root, 1, 1.06, null);
        ctx.renderer.render(ctx.scene, ctx.camera);
        let dataUrl = ctx.renderer.domElement.toDataURL('image/webp', 0.88);
        if (!dataUrl || dataUrl.indexOf('data:image/webp') !== 0) {
          dataUrl = ctx.renderer.domElement.toDataURL('image/png');
        }
        ctx.scene.remove(root);
        disposeSceneObjects(root);
        thumbCache.set(url, dataUrl);
        if (el.isConnected) applyThumbImage(el, dataUrl);
      } catch (_) {
        if (el.isConnected) el.textContent = '3D 预览不可用';
      }
      thumbBusy = false;
      pumpThumbQueue();
    },
    undefined,
    () => {
      if (el.isConnected) {
        const ph = el.querySelector('.w3d-thumb-ph');
        if (ph) ph.textContent = '3D 加载失败';
      }
      thumbBusy = false;
      pumpThumbQueue();
    }
  );
}

export function initWeapon3DThumbs() {
  const els = document.querySelectorAll('[data-w3d-thumb]:not([data-w3d-done])');
  if (!els.length) return;

  if (!thumbObserver && typeof IntersectionObserver !== 'undefined') {
    thumbObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const el = entry.target;
          thumbObserver.unobserve(el);
          const url = el.getAttribute('data-w3d-thumb');
          if (!url || el.dataset.w3dDone === '1') return;
          if (thumbCache.has(url)) {
            applyThumbImage(el, thumbCache.get(url));
          } else {
            thumbQueue.push({ el, url });
            pumpThumbQueue();
          }
        });
      },
      { rootMargin: '240px' }
    );
  }

  els.forEach((el) => {
    const url = el.getAttribute('data-w3d-thumb');
    if (!url) return;
    if (thumbCache.has(url)) {
      applyThumbImage(el, thumbCache.get(url));
      return;
    }
    if (thumbObserver) {
      thumbObserver.unobserve(el);
      thumbObserver.observe(el);
    } else {
      thumbQueue.push({ el, url });
      pumpThumbQueue();
    }
  });
}

export function openWeapon3DModal(glbUrl, title) {
  const modal = document.getElementById('weapon-3d-modal');
  const titleEl = document.getElementById('w3d-modal-title');
  if (!modal) return;
  if (titleEl) titleEl.textContent = (title || '权钥') + ' · 3D 彩色模型';
  modal.classList.add('open');
  mountWeapon3D('weapon-3d-modal-stage', glbUrl);
}

export function closeWeapon3DModal() {
  const modal = document.getElementById('weapon-3d-modal');
  if (modal) modal.classList.remove('open');
  unmountWeapon3D('weapon-3d-modal-stage');
}
