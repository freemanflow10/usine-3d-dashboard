import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const ROOT = document.getElementById('canvas-root');
const STATUS = document.getElementById('pilote-status');

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0e1116);

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setClearColor(0x0e1116, 1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
ROOT.appendChild(renderer.domElement);

const frustumHalf = 6.2;
function createCamera() {
  const aspect = window.innerWidth / Math.max(window.innerHeight, 1);
  const cam = new THREE.OrthographicCamera(
    -frustumHalf * aspect,
    frustumHalf * aspect,
    frustumHalf,
    -frustumHalf,
    0.1,
    100
  );
  cam.position.set(8.2, 6.2, 8.2);
  cam.lookAt(0.25, 1.0, 0.25);
  return cam;
}

const camera = createCamera();

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0.25, 1.0, 0.25);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.enablePan = false;
controls.minZoom = 0.75;
controls.maxZoom = 1.65;

// Azimut initial ~45° (iso), limite strictement à ±30° (pi/6) autour de cet axe
const baseAzimuth = Math.PI / 4;
const deltaAzimuth = Math.PI / 6;
controls.minAzimuthAngle = baseAzimuth - deltaAzimuth;
controls.maxAzimuthAngle = baseAzimuth + deltaAzimuth;
controls.minPolarAngle = THREE.MathUtils.degToRad(42);
controls.maxPolarAngle = THREE.MathUtils.degToRad(68);
controls.update();

// Lumières d'appoint studio chaud / froid fidèles au rendu Blender
const hemi = new THREE.HemisphereLight(0x88ccee, 0x161b24, 0.65);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0x9ee5ff, 1.35);
keyLight.position.set(-6, 8, 6);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
keyLight.shadow.bias = -0.0005;
keyLight.shadow.normalBias = 0.02;
scene.add(keyLight);

const warmLight = new THREE.DirectionalLight(0xffd27a, 1.05);
warmLight.position.set(7, 6, -4);
scene.add(warmLight);

const holoLight = new THREE.PointLight(0x57c8e2, 2.2, 5.5, 2.0);
holoLight.position.set(2.45, 1.55, -1.55);
scene.add(holoLight);

const glbUrl = new URL('./pilote.glb', import.meta.url).href;
const loader = new GLTFLoader();
const brainNodes = [];
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

loader.load(
  glbUrl,
  (gltf) => {
    gltf.scene.traverse((child) => {
      if (child.isMesh) {
        child.castShadow = true;
        child.receiveShadow = true;
      }
      if (child.name && child.name.startsWith('Cerveau_')) {
        brainNodes.push({ obj: child, baseY: child.position.y });
      }
    });

    scene.add(gltf.scene);

    // Recentrage précis sur l'emprise réelle du modèle exporté
    const box = new THREE.Box3().setFromObject(gltf.scene);
    const center = box.getCenter(new THREE.Vector3());
    controls.target.set(center.x, center.y + 0.25, center.z);
    camera.position.set(center.x + 8.0, center.y + 5.9, center.z + 8.0);
    controls.update();

    if (STATUS) STATUS.textContent = 'pilote.glb chargé';
  },
  undefined,
  (err) => {
    console.error('Erreur de chargement pilote.glb :', err);
    if (STATUS) STATUS.textContent = 'Erreur de chargement du modèle';
  }
);

window.addEventListener('resize', () => {
  const aspect = window.innerWidth / Math.max(window.innerHeight, 1);
  camera.left = -frustumHalf * aspect;
  camera.right = frustumHalf * aspect;
  camera.top = frustumHalf;
  camera.bottom = -frustumHalf;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const t = clock.getElapsedTime();
  if (!reducedMotion && brainNodes.length > 0) {
    for (const item of brainNodes) {
      item.obj.position.y = item.baseY + Math.sin(t * 2.1) * 0.05;
    }
  }
  controls.update();
  renderer.render(scene, camera);
}

animate();
