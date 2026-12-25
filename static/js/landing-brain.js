/**
 * EduMind AI — Single Three.js Hero Scene
 * Renders a glowing indigo/violet/cyan particle + neural-connection 3D brain
 * with traveling action-potential signals (using static/3d/brain.glb if present,
 * otherwise a procedural folded brain geometry), plus a floating graduation cap
 * and four glowing books inside the same single scene.
 */
import * as THREE from 'three';
import { GLTFLoader } from './three/GLTFLoader.js';

const PALETTE = [
  new THREE.Color('#4F46E5'), // Indigo
  new THREE.Color('#818CF8'), // Soft Indigo
  new THREE.Color('#7C3AED'), // Violet
  new THREE.Color('#D2BBFF'), // Soft Violet
  new THREE.Color('#06B6D4'), // Cyan
  new THREE.Color('#4CD7F6'), // Bright Cyan
];

function createGlowTexture() {
  const size = 64;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const ctx = c.getContext('2d');
  const grad = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  grad.addColorStop(0.0, 'rgba(255, 255, 255, 1)');
  grad.addColorStop(0.25, 'rgba(220, 235, 255, 0.9)');
  grad.addColorStop(0.55, 'rgba(130, 140, 248, 0.35)');
  grad.addColorStop(1.0, 'rgba(0, 0, 0, 0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const texture = new THREE.CanvasTexture(c);
  texture.needsUpdate = true;
  return texture;
}

/**
 * Generates anatomically-inspired folded cerebral hemispheres, cerebellum, and brainstem.
 */
function buildProceduralBrainPoints(targetCount) {
  const points = [];
  const cortexCount = Math.floor(targetCount * 0.8);
  const cerebellumCount = Math.floor(targetCount * 0.14);
  const stemCount = targetCount - cortexCount - cerebellumCount;

  let seed = 4219;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };

  // Cerebral hemispheres (left & right with longitudinal fissure + cortical gyri/sulci)
  for (let i = 0; i < cortexCount; i++) {
    const side = i % 2 === 0 ? -1 : 1;
    const u = rand();
    const v = rand();
    const theta = u * Math.PI * 2;
    const phi = Math.acos(2 * v - 1);

    let nx = Math.sin(phi) * Math.cos(theta);
    let ny = Math.cos(phi);
    let nz = Math.sin(phi) * Math.sin(theta);

    nx = side * Math.abs(nx);

    const fold =
      0.065 * Math.sin(nx * 9.5 + nz * 7.2) +
      0.045 * Math.cos(ny * 10.5 - nz * 8.1) +
      0.03 * Math.sin(nx * 15.0 + ny * 12.0);

    const shell = rand() < 0.78 ? 0.92 + rand() * 0.1 + fold : 0.42 + rand() * 0.48;

    const zPos = nz * 1.18;
    const frontalTaper = zPos > 0 ? 1 - zPos * 0.14 : 1 + zPos * 0.05;
    const x = side * 0.085 + nx * 0.72 * frontalTaper * shell;
    let y = ny * 0.78 * shell + 0.14;
    if (y < -0.18) y = -0.18 + (y + 0.18) * 0.45;
    if (Math.abs(nx) > 0.55 && nz > -0.2 && nz < 0.55 && ny < 0.1) {
      y -= 0.14 * shell;
    }

    points.push(new THREE.Vector3(x, y, zPos * shell));
  }

  // Cerebellum tucked at the lower back
  for (let i = 0; i < cerebellumCount; i++) {
    const side = i % 2 === 0 ? -1 : 1;
    const theta = rand() * Math.PI * 2;
    const phi = Math.acos(2 * rand() - 1);
    const r = 0.78 + rand() * 0.24;
    const x = side * 0.04 + Math.sin(phi) * Math.cos(theta) * 0.46 * r;
    const y = -0.44 + Math.cos(phi) * 0.26 * r + 0.02 * Math.sin(theta * 12);
    const z = -0.64 + Math.sin(phi) * Math.sin(theta) * 0.34 * r;
    points.push(new THREE.Vector3(x, y, z));
  }

  // Brainstem tapering downward
  for (let i = 0; i < stemCount; i++) {
    const t = rand();
    const angle = rand() * Math.PI * 2;
    const radius = (0.14 - t * 0.05) * (0.75 + rand() * 0.3);
    const x = Math.cos(angle) * radius;
    const y = -0.35 - t * 0.52;
    const z = -0.22 - t * 0.12 + Math.sin(angle) * radius;
    points.push(new THREE.Vector3(x, y, z));
  }

  return points;
}

/**
 * Samples vertices from an uploaded GLB model and normalizes them to fit the brain stage.
 */
async function loadPointsFromGLB(glbUrl, targetCount) {
  const res = await fetch(glbUrl, { method: 'HEAD' });
  if (!res.ok) return null;

  const loader = new GLTFLoader();
  const gltf = await loader.loadAsync(glbUrl);
  gltf.scene.updateMatrixWorld(true);

  const rawPoints = [];
  const tempVec = new THREE.Vector3();

  gltf.scene.traverse((child) => {
    if (child.isMesh && child.geometry && child.geometry.attributes.position) {
      const posAttr = child.geometry.attributes.position;
      for (let i = 0; i < posAttr.count; i++) {
        tempVec.fromBufferAttribute(posAttr, i).applyMatrix4(child.matrixWorld);
        rawPoints.push(tempVec.clone());
      }
    }
  });

  if (rawPoints.length < 30) return null;

  const box = new THREE.Box3().setFromPoints(rawPoints);
  const center = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  const maxDim = Math.max(size.x, size.y, size.z) || 1;
  const scale = 2.35 / maxDim;

  const sampled = [];
  if (rawPoints.length >= targetCount) {
    const step = rawPoints.length / targetCount;
    for (let i = 0; i < targetCount; i++) {
      const p = rawPoints[Math.floor(i * step)].clone();
      p.sub(center).multiplyScalar(scale);
      sampled.push(p);
    }
  } else {
    for (let i = 0; i < targetCount; i++) {
      const base = rawPoints[i % rawPoints.length].clone();
      base.sub(center).multiplyScalar(scale);
      if (i >= rawPoints.length) {
        base.x += (Math.random() - 0.5) * 0.04;
        base.y += (Math.random() - 0.5) * 0.04;
        base.z += (Math.random() - 0.5) * 0.04;
      }
      sampled.push(base);
    }
  }

  return sampled;
}

/**
 * Builds glowing particles, neural connections, and moving traveling neural signals.
 */
function createBrainNeuralMesh(points, maxConnections, signalCount, glowTexture) {
  const group = new THREE.Group();
  const count = points.length;

  const positions = new Float32Array(count * 3);
  const colors = new Float32Array(count * 3);
  const baseColors = new Float32Array(count * 3);
  const phases = new Float32Array(count);

  for (let i = 0; i < count; i++) {
    const p = points[i];
    positions[i * 3] = p.x;
    positions[i * 3 + 1] = p.y;
    positions[i * 3 + 2] = p.z;

    const t = THREE.MathUtils.clamp((p.x + 1.2) / 2.4, 0, 1);
    const colIndex = Math.min(PALETTE.length - 1, Math.floor(t * (PALETTE.length - 1)));
    const nextIndex = Math.min(PALETTE.length - 1, colIndex + 1);
    const col = PALETTE[colIndex].clone().lerp(PALETTE[nextIndex], (i % 7) / 7);

    colors[i * 3] = col.r;
    colors[i * 3 + 1] = col.g;
    colors[i * 3 + 2] = col.b;
    baseColors[i * 3] = col.r;
    baseColors[i * 3 + 1] = col.g;
    baseColors[i * 3 + 2] = col.b;
    phases[i] = p.x * 2.1 + p.y * 1.7 + p.z * 2.3 + (i % 13) * 0.25;
  }

  const particleGeo = new THREE.BufferGeometry();
  particleGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  particleGeo.setAttribute('color', new THREE.BufferAttribute(colors, 3));

  const particleMat = new THREE.PointsMaterial({
    size: 0.09,
    map: glowTexture,
    vertexColors: true,
    transparent: true,
    opacity: 0.95,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    sizeAttenuation: true,
  });

  const particles = new THREE.Points(particleGeo, particleMat);
  group.add(particles);

  // Build nearby neural connections and keep edge list for moving signal pulses
  const linePositions = [];
  const lineColors = [];
  const edges = [];
  const maxDistSq = 0.28 * 0.28;
  let edgeCount = 0;

  for (let i = 0; i < count && edgeCount < maxConnections; i++) {
    const a = points[i];
    let linksForNode = 0;
    for (let j = i + 1; j < count && linksForNode < 3 && edgeCount < maxConnections; j++) {
      const b = points[j];
      const dx = a.x - b.x;
      const dy = a.y - b.y;
      const dz = a.z - b.z;
      const d2 = dx * dx + dy * dy + dz * dz;
      if (d2 > 0.002 && d2 < maxDistSq) {
        linePositions.push(a.x, a.y, a.z, b.x, b.y, b.z);
        lineColors.push(
          baseColors[i * 3] * 0.85,
          baseColors[i * 3 + 1] * 0.85,
          baseColors[i * 3 + 2] * 0.95,
          baseColors[j * 3] * 0.85,
          baseColors[j * 3 + 1] * 0.85,
          baseColors[j * 3 + 2] * 0.95
        );
        edges.push({ a, b });
        linksForNode++;
        edgeCount++;
      }
    }
  }

  const lineGeo = new THREE.BufferGeometry();
  lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(linePositions, 3));
  lineGeo.setAttribute('color', new THREE.Float32BufferAttribute(lineColors, 3));

  const lineMat = new THREE.LineBasicMaterial({
    vertexColors: true,
    transparent: true,
    opacity: 0.4,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });

  const connections = new THREE.LineSegments(lineGeo, lineMat);
  group.add(connections);

  // Moving neural signal pulses traveling along active connection edges
  const activeSignals = Math.min(signalCount, Math.max(1, edges.length));
  const sigPositions = new Float32Array(activeSignals * 3);
  const sigColors = new Float32Array(activeSignals * 3);
  const sigState = [];

  for (let i = 0; i < activeSignals; i++) {
    const edgeIdx = edges.length ? Math.floor((i / activeSignals) * edges.length) : 0;
    const col = i % 2 === 0 ? new THREE.Color('#4CD7F6') : new THREE.Color('#E0D7FF');
    sigColors[i * 3] = col.r;
    sigColors[i * 3 + 1] = col.g;
    sigColors[i * 3 + 2] = col.b;
    sigState.push({
      edgeIdx,
      progress: (i * 0.37) % 1,
      speed: 0.65 + (i % 5) * 0.22,
      reverse: i % 2 === 1,
      baseColor: col,
    });
  }

  const sigGeo = new THREE.BufferGeometry();
  sigGeo.setAttribute('position', new THREE.BufferAttribute(sigPositions, 3));
  sigGeo.setAttribute('color', new THREE.BufferAttribute(sigColors, 3));

  const sigMat = new THREE.PointsMaterial({
    size: 0.16,
    map: glowTexture,
    vertexColors: true,
    transparent: true,
    opacity: 0.98,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    sizeAttenuation: true,
  });

  const signals = new THREE.Points(sigGeo, sigMat);
  group.add(signals);

  // Inner soft volumetric core glow
  const coreGeo = new THREE.SphereGeometry(0.64, 20, 16);
  const coreMat = new THREE.MeshBasicMaterial({
    color: new THREE.Color('#4F46E5'),
    transparent: true,
    opacity: 0.1,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const core = new THREE.Mesh(coreGeo, coreMat);
  core.scale.set(1.15, 0.88, 1.35);
  group.add(core);

  return {
    group,
    particleMat,
    lineMat,
    particleGeo,
    baseColors,
    phases,
    edges,
    sigGeo,
    sigState,
    coreMat,
  };
}

/**
 * Creates a holographic glowing graduation cap hovering above the brain.
 */
function createGraduationCap(glowTexture) {
  const capGroup = new THREE.Group();

  const boardGeo = new THREE.BoxGeometry(0.98, 0.04, 0.98);
  const boardFill = new THREE.Mesh(
    boardGeo,
    new THREE.MeshBasicMaterial({
      color: '#4F46E5',
      transparent: true,
      opacity: 0.16,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    })
  );
  const boardEdges = new THREE.LineSegments(
    new THREE.EdgesGeometry(boardGeo),
    new THREE.LineBasicMaterial({
      color: '#4CD7F6',
      transparent: true,
      opacity: 0.8,
      blending: THREE.AdditiveBlending,
    })
  );
  boardFill.rotation.y = Math.PI / 4;
  boardEdges.rotation.y = Math.PI / 4;
  capGroup.add(boardFill, boardEdges);

  const gridPoints = [];
  for (let gx = -4; gx <= 4; gx++) {
    for (let gz = -4; gz <= 4; gz++) {
      gridPoints.push(gx * 0.11, 0.025, gz * 0.11);
    }
  }
  const boardPtsGeo = new THREE.BufferGeometry();
  boardPtsGeo.setAttribute('position', new THREE.Float32BufferAttribute(gridPoints, 3));
  const boardPts = new THREE.Points(
    boardPtsGeo,
    new THREE.PointsMaterial({
      color: '#C3C0FF',
      size: 0.036,
      map: glowTexture,
      transparent: true,
      opacity: 0.85,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  boardPts.rotation.y = Math.PI / 4;
  capGroup.add(boardPts);

  const crownGeo = new THREE.CylinderGeometry(0.3, 0.35, 0.26, 22, 1, true);
  const crownMesh = new THREE.Mesh(
    crownGeo,
    new THREE.MeshBasicMaterial({
      color: '#7C3AED',
      transparent: true,
      opacity: 0.14,
      side: THREE.DoubleSide,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    })
  );
  const crownEdges = new THREE.LineSegments(
    new THREE.EdgesGeometry(crownGeo),
    new THREE.LineBasicMaterial({
      color: '#C3C0FF',
      transparent: true,
      opacity: 0.45,
      blending: THREE.AdditiveBlending,
    })
  );
  crownMesh.position.y = -0.14;
  crownEdges.position.y = -0.14;
  capGroup.add(crownMesh, crownEdges);

  const tasselGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(0, 0.03, 0),
    new THREE.Vector3(0.54, 0.02, 0),
    new THREE.Vector3(0.56, -0.32, 0),
  ]);
  const tassel = new THREE.Line(
    tasselGeo,
    new THREE.LineBasicMaterial({
      color: '#4CD7F6',
      transparent: true,
      opacity: 0.85,
    })
  );
  capGroup.add(tassel);

  capGroup.position.set(0, 1.44, 0);
  capGroup.rotation.set(0.14, 0.22, -0.05);
  return capGroup;
}

/**
 * Creates a floating holographic open book with glowing edges and page lines.
 */
function createFloatingBook(colorHex, position, rotation) {
  const bookGroup = new THREE.Group();
  const accent = new THREE.Color(colorHex);

  const pageGeo = new THREE.BoxGeometry(0.45, 0.6, 0.024);
  const fillMat = new THREE.MeshBasicMaterial({
    color: accent,
    transparent: true,
    opacity: 0.14,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const edgeMat = new THREE.LineBasicMaterial({
    color: accent,
    transparent: true,
    opacity: 0.8,
    blending: THREE.AdditiveBlending,
  });

  const leftPage = new THREE.Mesh(pageGeo, fillMat);
  const leftEdges = new THREE.LineSegments(new THREE.EdgesGeometry(pageGeo), edgeMat);
  const leftWing = new THREE.Group();
  leftWing.add(leftPage, leftEdges);
  leftPage.position.x = -0.225;
  leftEdges.position.x = -0.225;
  leftWing.rotation.y = 0.38;

  const rightPage = new THREE.Mesh(pageGeo, fillMat);
  const rightEdges = new THREE.LineSegments(new THREE.EdgesGeometry(pageGeo), edgeMat);
  const rightWing = new THREE.Group();
  rightWing.add(rightPage, rightEdges);
  rightPage.position.x = 0.225;
  rightEdges.position.x = 0.225;
  rightWing.rotation.y = -0.38;

  const leftLinesPts = [];
  const rightLinesPts = [];
  for (let row = 0; row < 4; row++) {
    const y = 0.17 - row * 0.11;
    leftLinesPts.push(new THREE.Vector3(-0.35, y, 0.02), new THREE.Vector3(-0.1, y, 0.02));
    rightLinesPts.push(new THREE.Vector3(0.1, y, 0.02), new THREE.Vector3(0.35, y, 0.02));
  }
  const lineMat = new THREE.LineBasicMaterial({
    color: '#C3C0FF',
    transparent: true,
    opacity: 0.55,
    blending: THREE.AdditiveBlending,
  });
  leftWing.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(leftLinesPts), lineMat));
  rightWing.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(rightLinesPts), lineMat));

  bookGroup.add(leftWing, rightWing);
  bookGroup.position.copy(position);
  bookGroup.rotation.set(rotation.x, rotation.y, rotation.z);
  return bookGroup;
}

export async function initBrainScene({ stage, canvas, fallbackImg, glbUrl, reducedMotion = false }) {
  const isMobile =
    window.innerWidth < 768 || window.matchMedia('(pointer: coarse)').matches;
  const particleCount = isMobile ? 540 : 1400;
  const maxConnections = isMobile ? 460 : 1350;
  const signalCount = isMobile ? 45 : 110;

  const width = stage.clientWidth || 520;
  const height = stage.clientHeight || 520;

  const renderer = new THREE.WebGLRenderer({
    canvas: canvas,
    alpha: true,
    antialias: !isMobile,
    powerPreference: 'high-performance',
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.5 : 2));
  renderer.setSize(width, height, false);
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 50);
  camera.position.set(0, 0.15, 5.75);

  const glowTexture = createGlowTexture();

  let brainPoints = null;
  if (glbUrl) {
    try {
      brainPoints = await loadPointsFromGLB(glbUrl, particleCount);
    } catch (err) {
      console.warn('[EduMind 3D] Falling back to procedural brain shape:', err);
      brainPoints = null;
    }
  }
  if (!brainPoints) {
    brainPoints = buildProceduralBrainPoints(particleCount);
  }

  const rootAssembly = new THREE.Group();
  scene.add(rootAssembly);

  const brain = createBrainNeuralMesh(brainPoints, maxConnections, signalCount, glowTexture);
  brain.group.position.set(0, -0.1, 0);
  brain.group.rotation.y = 0.45;
  rootAssembly.add(brain.group);

  const cap = createGraduationCap(glowTexture);
  const capBaseY = cap.position.y;
  rootAssembly.add(cap);

  const bookSpecs = [
    { color: '#4CD7F6', pos: new THREE.Vector3(-1.7, 0.52, -0.25), rot: new THREE.Euler(0.2, 0.5, -0.25), phase: 0.0 },
    { color: '#818CF8', pos: new THREE.Vector3(1.72, 0.58, -0.2), rot: new THREE.Euler(0.18, -0.55, 0.22), phase: 1.4 },
    { color: '#7C3AED', pos: new THREE.Vector3(-1.6, -0.8, 0.12), rot: new THREE.Euler(-0.15, 0.45, 0.28), phase: 2.7 },
    { color: '#06B6D4', pos: new THREE.Vector3(1.64, -0.76, 0.15), rot: new THREE.Euler(-0.18, -0.42, -0.24), phase: 4.1 },
  ];

  const books = bookSpecs.map((spec) => {
    const book = createFloatingBook(spec.color, spec.pos, spec.rot);
    book.userData = {
      baseY: spec.pos.y,
      baseRotZ: spec.rot.z,
      phase: spec.phase,
    };
    rootAssembly.add(book);
    return book;
  });

  let targetTiltX = 0;
  let targetTiltY = 0;

  function onPointerMove(e) {
    const nx = (e.clientX / window.innerWidth) * 2 - 1;
    const ny = (e.clientY / window.innerHeight) * 2 - 1;
    targetTiltY = THREE.MathUtils.clamp(nx * 0.3, -0.3, 0.3);
    targetTiltX = THREE.MathUtils.clamp(ny * 0.22, -0.22, 0.22);
  }

  if (!isMobile) {
    window.addEventListener('pointermove', onPointerMove, { passive: true });
  }

  const resizeObserver = new ResizeObserver((entries) => {
    for (const entry of entries) {
      const w = entry.contentRect.width;
      const h = entry.contentRect.height;
      if (w > 0 && h > 0) {
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        renderer.setSize(w, h, false);
      }
    }
  });
  resizeObserver.observe(stage);

  canvas.style.display = 'block';
  canvas.classList.add('is-ready');
  fallbackImg.classList.add('is-hidden');

  let isReducedMotion = Boolean(reducedMotion);
  let paused = false;
  let disposed = false;
  let rafId = 0;
  let lastTime = performance.now();
  let elapsed = 0;
  const tempSigPos = new THREE.Vector3();

  function animate(now) {
    if (disposed || paused) return;
    rafId = requestAnimationFrame(animate);

    const dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;

    // Gentle calm speed when prefers-reduced-motion is enabled, full motion otherwise
    const motionScale = isReducedMotion ? 0.45 : 1.0;
    elapsed += dt * motionScale;

    // 1. Slow brain rotation & gentle neural breathing pulse
    brain.group.rotation.y += dt * 0.22 * motionScale;
    const pulseAmp = isReducedMotion ? 0.015 : 0.032;
    const pulse = 1 + Math.sin(elapsed * 1.7) * pulseAmp;
    brain.group.scale.setScalar(pulse);
    brain.lineMat.opacity = 0.35 + Math.sin(elapsed * 2.2) * 0.1;
    brain.particleMat.size = 0.086 + Math.sin(elapsed * 1.9) * 0.01;
    brain.coreMat.opacity = 0.08 + Math.sin(elapsed * 1.7) * 0.04;

    // 2. Synaptic shimmer across particle colors
    const colorAttr = brain.particleGeo.attributes.color;
    const arr = colorAttr.array;
    const base = brain.baseColors;
    const phases = brain.phases;
    for (let i = 0; i < phases.length; i++) {
      const shimmer = 0.84 + 0.26 * Math.sin(elapsed * 2.5 + phases[i]);
      const idx = i * 3;
      arr[idx] = Math.min(1, base[idx] * shimmer);
      arr[idx + 1] = Math.min(1, base[idx + 1] * shimmer);
      arr[idx + 2] = Math.min(1, base[idx + 2] * shimmer);
    }
    colorAttr.needsUpdate = true;

    // 3. Moving neural signals firing along connection edges
    if (brain.edges.length > 0) {
      const sigPosAttr = brain.sigGeo.attributes.position;
      const sigColAttr = brain.sigGeo.attributes.color;
      const posArr = sigPosAttr.array;
      const colArr = sigColAttr.array;

      for (let i = 0; i < brain.sigState.length; i++) {
        const s = brain.sigState[i];
        s.progress += dt * s.speed * motionScale;
        if (s.progress >= 1) {
          s.progress -= 1;
          s.edgeIdx = (s.edgeIdx + 17 + i) % brain.edges.length;
        }
        const edge = brain.edges[s.edgeIdx];
        const t = s.reverse ? 1 - s.progress : s.progress;
        tempSigPos.lerpVectors(edge.a, edge.b, t);

        const idx = i * 3;
        posArr[idx] = tempSigPos.x;
        posArr[idx + 1] = tempSigPos.y;
        posArr[idx + 2] = tempSigPos.z;

        // Smooth arc fade-in / fade-out along the axon segment
        const intensity = Math.sin(s.progress * Math.PI);
        colArr[idx] = s.baseColor.r * intensity;
        colArr[idx + 1] = s.baseColor.g * intensity;
        colArr[idx + 2] = s.baseColor.b * intensity;
      }
      sigPosAttr.needsUpdate = true;
      sigColAttr.needsUpdate = true;
    }

    // 4. Smooth tilt toward mouse
    const lerpFactor = Math.min(1, dt * 4.5);
    const tiltScale = isReducedMotion ? 0.35 : 1.0;
    rootAssembly.rotation.x += (targetTiltX * tiltScale - rootAssembly.rotation.x) * lerpFactor;
    rootAssembly.rotation.y += (targetTiltY * tiltScale - rootAssembly.rotation.y) * lerpFactor;

    // 5. Gentle floating for graduation cap & books
    const floatScale = isReducedMotion ? 0.3 : 1.0;
    cap.position.y = capBaseY + Math.sin(elapsed * 1.25) * 0.08 * floatScale;
    cap.rotation.z = -0.05 + Math.sin(elapsed * 0.9) * 0.035 * floatScale;
    cap.rotation.y = 0.22 + Math.cos(elapsed * 0.7) * 0.08 * floatScale;

    for (let i = 0; i < books.length; i++) {
      const b = books[i];
      const { baseY, baseRotZ, phase } = b.userData;
      b.position.y = baseY + Math.sin(elapsed * 1.35 + phase) * 0.09 * floatScale;
      b.rotation.z = baseRotZ + Math.sin(elapsed * 0.95 + phase) * 0.05 * floatScale;
    }

    renderer.render(scene, camera);
  }

  rafId = requestAnimationFrame(animate);

  return {
    setPaused(nextPaused) {
      if (disposed || nextPaused === paused) return;
      paused = nextPaused;
      if (paused) {
        if (rafId) cancelAnimationFrame(rafId);
        rafId = 0;
      } else {
        lastTime = performance.now();
        rafId = requestAnimationFrame(animate);
      }
    },
    setReducedMotion(nextReduced) {
      isReducedMotion = Boolean(nextReduced);
    },
    dispose() {
      disposed = true;
      paused = true;
      if (rafId) cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      window.removeEventListener('pointermove', onPointerMove);
      glowTexture.dispose();
      renderer.dispose();
    },
  };
}
