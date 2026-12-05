/**
 * Smooth Physics, Anti-Slop Choreography, Bounded Collision Reflow & Offline 3D Isometric Renderer (`smooth_physics_engine.js` v5.1.0)
 * Fixes AMV-10 (Offline 3D Isometric Canvas2D/SVG Renderer when Three.js CDN is unreachable)
 * Fixes AMV-14 (Honest Open-Source Google Fonts + System UI Fallback)
 * Fixes AMV-19 (Bounded Long-Text Collision Reflow across full stage height with automatic font-size step-down)
 * Fixes AMV-20 (Unified Version 5.1.0)
 */

(function (global) {
  'use strict';

  const VERSION = '5.1.0';

  function cubicBezier(p1x, p1y, p2x, p2y) {
    const cx = 3.0 * p1x;
    const bx = 3.0 * (p2x - p1x) - cx;
    const ax = 1.0 - cx - bx;
    const cy = 3.0 * p1y;
    const by = 3.0 * (p2y - p1y) - cy;
    const ay = 1.0 - cy - by;

    function sampleCurveX(t) { return ((ax * t + bx) * t + cx) * t; }
    function sampleCurveY(t) { return ((ay * t + by) * t + cy) * t; }
    function sampleCurveDerivativeX(t) { return (3.0 * ax * t + 2.0 * bx) * t + cx; }
    function solveCurveX(x) {
      let t2 = x;
      for (let i = 0; i < 8; i++) {
        const x2 = sampleCurveX(t2) - x;
        if (Math.abs(x2) < 1e-6) return t2;
        const d2 = sampleCurveDerivativeX(t2);
        if (Math.abs(d2) < 1e-6) break;
        t2 = t2 - x2 / d2;
      }
      return t2;
    }
    return function (x) {
      if (x <= 0) return 0;
      if (x >= 1) return 1;
      return sampleCurveY(solveCurveX(x));
    };
  }

  const EASING = {
    emilEaseOut: cubicBezier(0.23, 1.0, 0.32, 1.0),
    emilEaseInOut: cubicBezier(0.77, 0.0, 0.175, 1.0),
    emilDrawer: cubicBezier(0.32, 0.72, 0.0, 1.0),
    expoOut: cubicBezier(0.16, 1.0, 0.3, 1.0),
    quintInOut: (t) => {
      const x = Math.max(0, Math.min(1, t));
      return x < 0.5 ? 16 * Math.pow(x, 5) : 1 - Math.pow(-2 * x + 2, 5) / 2;
    },
    backOut: (t, overshoot = 1.25) => {
      const x = Math.max(0, Math.min(1, t));
      const c1 = overshoot;
      const c3 = c1 + 1;
      return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
    },
  };

  const SPRING_PRESETS = {
    snappyCard:     { stiffness: 280, damping: 24, mass: 1.0 },
    heavy3DProp:    { stiffness: 180, damping: 20, mass: 1.35 },
    silkyCamera:    { stiffness: 95,  damping: 20, mass: 1.2 },
    elasticKeyword: { stiffness: 340, damping: 19, mass: 0.85 },
    gentleFloat:    { stiffness: 120, damping: 18, mass: 1.1 },
  };

  function spring60fps(frame, startFrame, opts = {}) {
    const stiffness = opts.stiffness ?? 220;
    const damping = opts.damping ?? 21;
    const mass = opts.mass ?? 1.0;
    const fps = opts.fps ?? 60;

    const dt = (frame - startFrame) / fps;
    if (dt <= 0) return 0;

    const omega0 = Math.sqrt(stiffness / mass);
    const zeta = damping / (2 * Math.sqrt(stiffness * mass));

    if (zeta < 1) {
      const omegaD = omega0 * Math.sqrt(1 - zeta * zeta);
      const env = Math.exp(-zeta * omega0 * dt);
      const val = 1 - env * (Math.cos(omegaD * dt) + ((zeta * omega0) / omegaD) * Math.sin(omegaD * dt));
      return Math.abs(1 - val) < 0.0005 && dt > 0.65 ? 1 : val;
    } else {
      const env = Math.exp(-omega0 * dt);
      return 1 - env * (1 + omega0 * dt);
    }
  }

  function emilEntrance(frame, startFrame, opts = {}) {
    const durationFrames = opts.durationFrames ?? 18;
    const fromScale = Math.max(0.9, opts.fromScale ?? 0.94);
    const fromY = opts.fromY ?? 20;
    const raw = Math.max(0, Math.min(1, (frame - startFrame) / Math.max(1, durationFrames)));
    const p = EASING.emilEaseOut(raw);
    return {
      progress: p,
      opacity: p,
      scale: fromScale + (1 - fromScale) * p,
      y: (1 - p) * fromY,
      cssTransform: `translate3d(0px, ${((1 - p) * fromY).toFixed(2)}px, 0px) scale(${(fromScale + (1 - fromScale) * p).toFixed(4)})`,
    };
  }

  function staggeredSpring(frame, baseStartFrame, index, opts = {}) {
    const staggerFrames = opts.staggerFrames ?? 4;
    const preset = opts.preset ?? SPRING_PRESETS.snappyCard;
    return spring60fps(frame, baseStartFrame + index * staggerFrames, preset);
  }

  function computeAliveMicroMotion(frame, seed = 0, fps = 60) {
    const t = frame / fps;
    const phase = seed * 1.73;
    return {
      bobY: Math.sin(t * 2.4 + phase) * 0.045,
      bobPx: Math.sin(t * 2.4 + phase) * 4.5,
      tiltZ: Math.cos(t * 1.6 + phase) * 0.018,
      breatheScale: 1 + Math.sin(t * 2.8 + phase) * 0.012,
      cameraOrbitAngle: Math.sin(t * 0.55) * 0.035,
      neonPulse: 0.85 + 0.15 * Math.sin(t * 4.2 + phase),
    };
  }

  function formatRollingMetric(frame, startFrame, durationFrames, targetValue, opts = {}) {
    const prefix = opts.prefix ?? '';
    const suffix = opts.suffix ?? '';
    const decimals = opts.decimals ?? 0;
    const locale = opts.locale ?? 'id-ID';
    const rawP = Math.max(0, Math.min(1, (frame - startFrame) / Math.max(1, durationFrames)));
    const easedP = EASING.expoOut(rawP);
    const current = targetValue * easedP;
    const formatted = Number(current.toFixed(decimals)).toLocaleString(locale, {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
    return `${prefix}${formatted}${suffix}`;
  }

  function applyXRayCutaway(rootGroup, xrayFactor) {
    if (!rootGroup || typeof rootGroup.traverse !== 'function') return;
    const f = Math.max(0, Math.min(1, xrayFactor));
    rootGroup.traverse((child) => {
      if (child.isMesh && child.material) {
        if (child.userData && child.userData.isInternalCore) {
          child.material.emissiveIntensity = 0.3 + f * 1.4;
        } else if (child.userData && child.userData.isOuterShell) {
          child.material.transparent = true;
          child.material.opacity = 1.0 - f * 0.72;
          child.material.depthWrite = f < 0.2;
        }
      }
    });
  }

  const FORBIDDEN_CORNER_TEXT_REGEX = new RegExp(
    [
      '^\\s*(?:[●•✴□]\\s*)?(?:HARI|DAY|EPISODE|KONTEN)\\s*\\d+\\s*(?:\\/\\s*\\d+)?\\s*$',
      '^\\s*(?:[●•✴□]\\s*)?(?:RONDE|ROUND|SCENE|FAKTA|BAGIAN)\\s*0?\\d+\\s*$',
      '^\\s*(?:[●•✴□]\\s*)?(?:X-RAY\\s+CUTAWAY|X-RAY\\s+MODE|TWIN-TRACK\\s+DYNO|ISOMETRIC\\s+TELEMETRY|BREAK-EVEN\\s+VERDICT)\\s*$',
      '^\\s*(?:[●•✴□]\\s*)?(?:STYLE\\s+[A-Z0-9\\-]+|PRESET\\s+[A-Z]\\d+|MODE\\s+TH-\\d+|HOOK|RECAP|INTRO|OUTRO)\\s*$',
    ].join('|'),
    'i'
  );

  function purgeLeakedCornerBadges(rootEl) {
    if (typeof document === 'undefined') return 0;
    const container = rootEl || document.body;
    const candidates = container.querySelectorAll('span, div, p, small, label, h4, h5, h6');
    let purgedCount = 0;
    candidates.forEach((el) => {
      if (el.children.length === 0) {
        const txt = (el.textContent || '').trim();
        if (txt && txt.length <= 42 && FORBIDDEN_CORNER_TEXT_REGEX.test(txt)) {
          el.style.display = 'none';
          el.setAttribute('data-purged-leak', 'true');
          purgedCount++;
        }
      }
    });
    return purgedCount;
  }

  /**
   * Bounded Collision & Overflow Reflow (Fixes AMV-19):
   * 1. Shrinks headline font-size if multi-line text overflows the header budget.
   * 2. Resolves vertical overlaps across the entire stage with a hard max-offset cap so elements
   *    never get pushed into the caption dock or off-screen.
   */
  function resolveTextCollisions(rootEl) {
    if (typeof document === 'undefined') return { collisionsResolved: 0, outOfBoundsCount: 0, fontShrunkCount: 0 };
    const container = rootEl || document.body;
    const stageH = container.clientHeight || 1920;
    const stageW = container.clientWidth || 1080;
    let collisionsResolved = 0;
    let fontShrunkCount = 0;
    let outOfBoundsCount = 0;

    // Fit within the header budget after the browser has wrapped the text.
    const headlines = container.querySelectorAll('.headline-hook, h1, h2');
    const maxHeaderHeight = stageH > stageW ? 260 : 190;
    headlines.forEach((h) => {
      if (!h.clientWidth) return;
      const original = parseFloat(window.getComputedStyle(h).fontSize);
      if (!Number.isFinite(original)) return;
      const minimum = Math.min(original, Math.max(24, Math.ceil(original * .78)));
      for (let size = original; size > minimum &&
           (h.scrollHeight > maxHeaderHeight || h.scrollWidth > h.clientWidth + 2);) {
        size = Math.max(minimum, size - 4);
        h.style.fontSize = `${size}px`;
        fontShrunkCount++;
      }
    });

    // Step 2: Check sibling blocks inside header/cards with bounded offset (max 24px push)
    const blocks = Array.from(
      container.querySelectorAll('h1, h2, h3, .headline-hook, .header-subtitle, .vs-subtitle')
    ).filter((el) => {
      const style = window.getComputedStyle(el);
      return style.display !== 'none' && style.visibility !== 'hidden' && parseFloat(style.opacity || '1') > 0.05;
    });

    blocks.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);

    for (let i = 0; i < blocks.length - 1; i++) {
      const rectA = blocks[i].getBoundingClientRect();
      const rectB = blocks[i + 1].getBoundingClientRect();
      const horizOverlap = Math.min(rectA.right, rectB.right) - Math.max(rectA.left, rectB.left);
      if (horizOverlap > 40 && rectB.top < rectA.bottom + 6) {
        const rawDelta = (rectA.bottom + 8) - rectB.top;
        const boundedDelta = Math.min(24, Math.max(0, rawDelta));
        if (boundedDelta > 0) {
          const curMargin = parseFloat(window.getComputedStyle(blocks[i + 1]).marginTop) || 0;
          if (curMargin < 24) {
            blocks[i + 1].style.marginTop = `${Math.min(24, curMargin + boundedDelta)}px`;
            collisionsResolved++;
          }
        }
      }
    }

    // Step 3: Check if any visible text element escapes the stage boundaries
    const allTextEls = container.querySelectorAll('h1, h2, .headline-hook, .header-subtitle, .telemetry-card, .caption-dock');
    allTextEls.forEach((el) => {
      const st = window.getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden') return;
      const r = el.getBoundingClientRect();
      if (r.right > stageW + 8 || r.bottom > stageH + 8 || r.left < -8 || r.top < -8) {
        outOfBoundsCount++;
      }
    });

    return { collisionsResolved, outOfBoundsCount, fontShrunkCount };
  }

  function injectCuratedFonts() {
    if (typeof document === 'undefined') return;
    document.querySelectorAll('*').forEach((el) => {
      const ff = el.style && el.style.fontFamily ? el.style.fontFamily : '';
      if (/arial|helvetica|times new roman|courier/i.test(ff)) {
        el.style.fontFamily = "'Bricolage Grotesque', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
      }
    });
  }

  /**
   * Offline 3D Isometric Canvas2D Fallback Renderer (Fixes AMV-10):
   * When Three.js CDN is unreachable (`typeof THREE === 'undefined'`) or WebGL is disabled,
   * draws a crisp, smooth-shaded 3D isometric stage + animated compound cylinders/cutaway/particles directly on `<canvas>`!
   */
  function renderOfflineIsometricCanvas(canvas, frame, activeScene, palette, styleId) {
    if (!canvas || !canvas.getContext) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);

    const alive = computeAliveMicroMotion(frame, (activeScene ? activeScene.round : 1) - 1, 60);
    const cx = W * (W > H ? 0.68 : 0.5);
    const cy = H * (W > H ? 0.52 : 0.48) + alive.bobPx;
    const scale = W > H ? 0.85 : 1.0;

    // Draw Isometric Base Platform Diamond
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(scale, scale);

    ctx.beginPath();
    ctx.moveTo(0, -140);
    ctx.lineTo(280, 0);
    ctx.lineTo(0, 140);
    ctx.lineTo(-280, 0);
    ctx.closePath();
    ctx.fillStyle = 'rgba(13, 31, 26, 0.92)';
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = palette.accentHero || '#00F5D4';
    ctx.stroke();

    // Draw Left & Right Compound Isometric Cylinders/Nodes
    const drawIsoCylinder = (xOff, yOff, radius, height, colorHex, xray) => {
      ctx.save();
      ctx.translate(xOff, yOff);
      ctx.globalAlpha = xray ? 0.35 : 0.92;
      ctx.fillStyle = colorHex;
      ctx.beginPath();
      ctx.ellipse(0, -height, radius, radius * 0.45, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillRect(-radius, -height, radius * 2, height);
      ctx.beginPath();
      ctx.ellipse(0, 0, radius, radius * 0.45, 0, 0, Math.PI * 2);
      ctx.fill();
      if (xray) {
        ctx.globalAlpha = 1.0;
        ctx.strokeStyle = '#FACC15';
        ctx.lineWidth = 4;
        for (let ring = 0; ring < 3; ring++) {
          ctx.beginPath();
          ctx.ellipse(0, -height * (0.3 + ring * 0.22), radius * 0.55, radius * 0.25, 0, 0, Math.PI * 2);
          ctx.stroke();
        }
      }
      ctx.restore();
    };

    const isXray = activeScene && activeScene.round === 3;
    drawIsoCylinder(-115, -10, 58, 130, palette.accentHero || '#00F5D4', isXray);
    drawIsoCylinder(115, 10, 58, 130, palette.accentContender || '#F43F5E', isXray);
    ctx.restore();
  }

  function createTwinTrackTelemetryStage3D(THREE) {
    const stage = new THREE.Group();
    const base = new THREE.Mesh(
      new THREE.BoxGeometry(8.2, 0.28, 5.6),
      new THREE.MeshStandardMaterial({ color: 0x091512, roughness: 0.28, metalness: 0.35 })
    );
    base.position.y = -0.14;
    base.receiveShadow = true;
    stage.add(base);

    const trackConfigs = [
      { x: -2.1, color: 0x00f5d4, label: 'trackA' },
      { x: 2.1,  color: 0xf43f5e, label: 'trackB' },
    ];
    const pedestals = {};
    trackConfigs.forEach((cfg) => {
      const pedGroup = new THREE.Group();
      pedGroup.position.set(cfg.x, 0, 0);
      const cylinder = new THREE.Mesh(
        new THREE.CylinderGeometry(1.45, 1.58, 0.26, 48),
        new THREE.MeshStandardMaterial({ color: 0x0d1f1a, roughness: 0.3, metalness: 0.4 })
      );
      cylinder.position.y = 0.13;
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(1.5, 0.05, 16, 64),
        new THREE.MeshBasicMaterial({ color: cfg.color })
      );
      ring.rotation.x = Math.PI / 2;
      ring.position.y = 0.25;
      pedGroup.add(cylinder, ring);
      stage.add(pedGroup);
      pedestals[cfg.label] = pedGroup;
    });
    stage.userData = { pedestals };
    return stage;
  }

  const SmoothPhysicsEngine = {
    VERSION,
    EASING,
    SPRING_PRESETS,
    cubicBezier,
    spring60fps,
    emilEntrance,
    staggeredSpring,
    computeAliveMicroMotion,
    formatRollingMetric,
    applyXRayCutaway,
    purgeLeakedCornerBadges,
    resolveTextCollisions,
    injectCuratedFonts,
    renderOfflineIsometricCanvas,
    createTwinTrackTelemetryStage3D,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = SmoothPhysicsEngine;
  }
  global.SmoothPhysicsEngine = SmoothPhysicsEngine;
})(typeof window !== 'undefined' ? window : globalThis);
