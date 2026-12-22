import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

interface SculpturalSceneProps {
  transitionPulse: number;
  reducedMotion: boolean;
}

interface PointerState {
  x: number;
  y: number;
  vx: number;
  vy: number;
  lastX: number;
  lastY: number;
}

function HeavySculptures({ transitionPulse, reducedMotion }: SculpturalSceneProps) {
  const { camera } = useThree();
  const pointer = useRef<PointerState>({
    x: 0,
    y: 0,
    vx: 0,
    vy: 0,
    lastX: 0,
    lastY: 0,
  });
  const cursorLightRef = useRef<THREE.PointLight>(null);
  const trailLightRef = useRef<THREE.PointLight>(null);
  const pulseRef = useRef(0);
  const lastPulseVal = useRef(transitionPulse);

  const slabRef = useRef<THREE.Group>(null);
  const barsGroupRef = useRef<THREE.Group>(null);
  const torusRef = useRef<THREE.Mesh>(null);
  const polyRef = useRef<THREE.Group>(null);
  const knotRef = useRef<THREE.Mesh>(null);
  const ringFrameRef = useRef<THREE.Mesh>(null);

  useEffect(() => {
    if (transitionPulse !== lastPulseVal.current) {
      lastPulseVal.current = transitionPulse;
      pulseRef.current = 1;
    }
  }, [transitionPulse]);

  useEffect(() => {
    if (reducedMotion) return;
    const onMove = (e: MouseEvent) => {
      const nx = (e.clientX / window.innerWidth) * 2 - 1;
      const ny = -(e.clientY / window.innerHeight) * 2 + 1;
      pointer.current.vx = nx - pointer.current.lastX;
      pointer.current.vy = ny - pointer.current.lastY;
      pointer.current.lastX = nx;
      pointer.current.lastY = ny;
      pointer.current.x = nx;
      pointer.current.y = ny;
    };
    window.addEventListener("mousemove", onMove, { passive: true });
    return () => window.removeEventListener("mousemove", onMove);
  }, [reducedMotion]);

  const obsidianMat = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: "#0b110f",
        roughness: 0.22,
        metalness: 0.88,
        emissive: "#052e16",
        emissiveIntensity: 0.3,
      }),
    []
  );

  const emeraldRimMat = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: "#111917",
        roughness: 0.18,
        metalness: 0.92,
        emissive: "#22c55e",
        emissiveIntensity: 0.22,
      }),
    []
  );

  const wireEdgeMat = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        color: "#22c55e",
        wireframe: true,
        transparent: true,
        opacity: 0.22,
      }),
    []
  );

  useFrame((state, delta) => {
    if (typeof document !== "undefined" && document.hidden) return;
    const dt = Math.min(delta, 0.05);
    const t = state.clock.elapsedTime;
    const p = pointer.current;

    p.vx *= 0.92;
    p.vy *= 0.92;

    if (pulseRef.current > 0.001) {
      pulseRef.current *= 0.88;
      camera.position.z = 6.8 - pulseRef.current * 0.95;
    } else {
      camera.position.z = THREE.MathUtils.lerp(camera.position.z, 6.8, 0.1);
    }

    // Dual 3D cursor lights for dramatic grazing speculars
    if (cursorLightRef.current && !reducedMotion) {
      cursorLightRef.current.position.x = THREE.MathUtils.lerp(
        cursorLightRef.current.position.x,
        p.x * 6.0,
        0.16
      );
      cursorLightRef.current.position.y = THREE.MathUtils.lerp(
        cursorLightRef.current.position.y,
        p.y * 4.2,
        0.16
      );
    }
    if (trailLightRef.current && !reducedMotion) {
      trailLightRef.current.position.x = THREE.MathUtils.lerp(
        trailLightRef.current.position.x,
        p.x * 4.5,
        0.05
      );
      trailLightRef.current.position.y = THREE.MathUtils.lerp(
        trailLightRef.current.position.y,
        p.y * 3.2,
        0.05
      );
    }

    if (reducedMotion) return;

    // 1. Heavy Beveled-style Slab + Emerald Edge
    if (slabRef.current) {
      slabRef.current.position.x = THREE.MathUtils.lerp(
        slabRef.current.position.x,
        -3.5 + p.x * 0.65,
        0.07
      );
      slabRef.current.position.y = THREE.MathUtils.lerp(
        slabRef.current.position.y,
        1.65 + p.y * 0.45 + Math.sin(t * 0.6) * 0.16,
        0.07
      );
      slabRef.current.rotation.x += dt * 0.16 + p.vy * 0.55;
      slabRef.current.rotation.y += dt * 0.2 + p.vx * 0.55;
    }

    // 2. Extruded Array Bars
    if (barsGroupRef.current) {
      barsGroupRef.current.position.x = THREE.MathUtils.lerp(
        barsGroupRef.current.position.x,
        -3.0 + p.x * 0.7,
        0.06
      );
      barsGroupRef.current.position.y = THREE.MathUtils.lerp(
        barsGroupRef.current.position.y,
        -1.75 + p.y * 0.5 + Math.cos(t * 0.55) * 0.15,
        0.06
      );
      barsGroupRef.current.rotation.y = THREE.MathUtils.lerp(
        barsGroupRef.current.rotation.y,
        0.45 + p.x * 0.45,
        0.07
      );
      barsGroupRef.current.rotation.x = THREE.MathUtils.lerp(
        barsGroupRef.current.rotation.x,
        0.22 - p.y * 0.35,
        0.07
      );
    }

    // 3. Heavy Sculptural Torus
    if (torusRef.current) {
      torusRef.current.position.x = THREE.MathUtils.lerp(
        torusRef.current.position.x,
        3.4 + p.x * 0.75,
        0.06
      );
      torusRef.current.position.y = THREE.MathUtils.lerp(
        torusRef.current.position.y,
        0.8 + p.y * 0.55 + Math.sin(t * 0.5 + 1.2) * 0.18,
        0.06
      );
      torusRef.current.rotation.x += dt * 0.14 + p.vy * 0.6;
      torusRef.current.rotation.y += dt * 0.18 + p.vx * 0.6;
    }

    // 4. Faceted Polyhedron + Wireframe Cage
    if (polyRef.current) {
      polyRef.current.position.x = THREE.MathUtils.lerp(
        polyRef.current.position.x,
        2.8 + p.x * 0.65,
        0.07
      );
      polyRef.current.position.y = THREE.MathUtils.lerp(
        polyRef.current.position.y,
        -1.85 + p.y * 0.45 + Math.cos(t * 0.65) * 0.16,
        0.07
      );
      polyRef.current.rotation.y -= dt * 0.22 + p.vx * 0.65;
      polyRef.current.rotation.z += dt * 0.12 + p.vy * 0.45;
    }

    // 5. Heavy Center-Depth Torus Knot
    if (knotRef.current) {
      knotRef.current.position.x = THREE.MathUtils.lerp(
        knotRef.current.position.x,
        p.x * 0.45,
        0.05
      );
      knotRef.current.position.y = THREE.MathUtils.lerp(
        knotRef.current.position.y,
        p.y * 0.35 + Math.sin(t * 0.4) * 0.12,
        0.05
      );
      knotRef.current.rotation.x += dt * 0.08 + p.vy * 0.35;
      knotRef.current.rotation.y += dt * 0.12 + p.vx * 0.35;
    }

    // 6. Architectural Ring Frame
    if (ringFrameRef.current) {
      ringFrameRef.current.rotation.z += dt * 0.06;
      ringFrameRef.current.rotation.x = THREE.MathUtils.lerp(
        ringFrameRef.current.rotation.x,
        0.35 + p.y * 0.25,
        0.05
      );
      ringFrameRef.current.rotation.y = THREE.MathUtils.lerp(
        ringFrameRef.current.rotation.y,
        p.x * 0.25,
        0.05
      );
    }
  });

  return (
    <group>
      <ambientLight intensity={0.3} />
      <directionalLight position={[6, 6, 5]} intensity={1.1} color="#22c55e" />
      <directionalLight position={[-6, -4, 3]} intensity={0.7} color="#10b981" />

      {/* Primary Cursor-Following Emerald-White PointLight */}
      <pointLight
        ref={cursorLightRef}
        position={[0, 0, 4.0]}
        intensity={12}
        distance={22}
        decay={1.2}
        color="#bbf7d0"
      />

      {/* Secondary Trailing Rim Light */}
      <pointLight
        ref={trailLightRef}
        position={[0, 0, 2.5]}
        intensity={6}
        distance={16}
        decay={1.4}
        color="#22c55e"
      />

      {/* 1. Heavy Slab + Emerald Wireframe Edge */}
      <group ref={slabRef} position={[-3.5, 1.65, -1.4]}>
        <mesh material={obsidianMat}>
          <boxGeometry args={[1.65, 1.65, 1.65]} />
        </mesh>
        <mesh material={wireEdgeMat} scale={1.03}>
          <boxGeometry args={[1.65, 1.65, 1.65]} />
        </mesh>
      </group>

      {/* 2. Extruded Array Bars */}
      <group ref={barsGroupRef} position={[-3.0, -1.75, -1.2]}>
        {[-0.6, -0.2, 0.2, 0.6].map((xPos, i) => (
          <mesh
            key={xPos}
            position={[xPos, i % 2 === 0 ? 0.22 : -0.1, 0]}
            material={i === 2 ? emeraldRimMat : obsidianMat}
          >
            <boxGeometry args={[0.28, 0.9 + i * 0.32, 0.32]} />
          </mesh>
        ))}
      </group>

      {/* 3. Heavy Sculptural Torus */}
      <mesh ref={torusRef} position={[3.4, 0.8, -1.2]} material={emeraldRimMat}>
        <torusGeometry args={[1.2, 0.42, 28, 56]} />
      </mesh>

      {/* 4. Faceted Polyhedron + Wireframe */}
      <group ref={polyRef} position={[2.8, -1.85, -1.3]}>
        <mesh material={obsidianMat}>
          <icosahedronGeometry args={[1.2, 0]} />
        </mesh>
        <mesh material={wireEdgeMat} scale={1.04}>
          <icosahedronGeometry args={[1.2, 0]} />
        </mesh>
      </group>

      {/* 5. Deep Sculptural Torus Knot */}
      <mesh ref={knotRef} position={[0, 0, -3.4]} material={obsidianMat}>
        <torusKnotGeometry args={[1.65, 0.38, 128, 20]} />
      </mesh>

      {/* 6. Large Architectural Ring Frame */}
      <mesh ref={ringFrameRef} position={[0, 0, -4.0]} material={emeraldRimMat}>
        <torusGeometry args={[4.1, 0.06, 12, 84]} />
      </mesh>
    </group>
  );
}

export default function SculpturalScene3D({
  transitionPulse,
  reducedMotion,
}: SculpturalSceneProps) {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 opacity-95">
      <Canvas
        dpr={[1, 1.5]}
        camera={{ position: [0, 0, 6.8], fov: 46 }}
        gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      >
        <HeavySculptures transitionPulse={transitionPulse} reducedMotion={reducedMotion} />
      </Canvas>
    </div>
  );
}
