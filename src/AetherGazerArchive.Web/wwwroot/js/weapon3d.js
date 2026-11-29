import * as THREE from '../vendor/three/three.module.min.js';
import { GLTFLoader } from '../vendor/three/GLTFLoader.js';
import { OrbitControls } from '../vendor/three/OrbitControls.js';
import { RoomEnvironment } from '../vendor/three/RoomEnvironment.js';

const viewers = new Map();
const loader = new GLTFLoader();

export function unmountWeapon3D(containerId) {
  const v = viewers.get(containerId);
  if (!v) return;
  viewers.delete(containerId);
  v.disposed = true;
  if (v.raf) cancelAnimationFrame(v.raf);
  if (v.ro) v.ro.disconnect();
  if (v.controls) v.controls.dispose();
  if (v.scene) {
    v.scene.traverse((obj) => {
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

  const w = Math.max(240, host.clientWidth || 480);
  const h = Math.max(240, host.clientHeight || 440);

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
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;

  const amb = new THREE.AmbientLight(0xffffff, 0.55);
  const key = new THREE.DirectionalLight(0xfff6e5, 1.8);
  key.position.set(3, 5, 4);
  const rim = new THREE.DirectionalLight(0x7ad9ff, 1.1);
  rim.position.set(-4, -2, -3);
  scene.add(amb, key, rim);

  const camera = new THREE.PerspectiveCamera(40, w / h, 0.05, 100);
  camera.position.set(1.6, 0.7, 2.4);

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
    glbUrl,
    (gltf) => {
      if (state.disposed) return;
      loading.remove();
      const root = gltf.scene;
      scene.add(root);

      const box = new THREE.Box3().setFromObject(root);
      const center = box.getCenter(new THREE.Vector3());
      const sphere = box.getBoundingSphere(new THREE.Sphere());
      root.position.sub(center);

      const r = Math.max(sphere.radius, 0.5);
      camera.position.set(r * 1.4, r * 0.55, r * 2.1);
      controls.target.set(0, 0, 0);
      controls.minDistance = r * 0.7;
      controls.maxDistance = r * 5.0;
      controls.update();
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
