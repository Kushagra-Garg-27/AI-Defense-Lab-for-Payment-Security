/**
 * AEGIS LOOP — Three.js Background Component
 *
 * Reusable wrapper providing a subtle 3D particle network as environmental depth.
 * Uses @react-three/fiber Canvas with fixed positioning, pointer-events: none.
 * Respects prefers-reduced-motion and Page Visibility API.
 */

import { useRef, useMemo, useEffect, useState } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';

interface ParticleNetworkProps {
  count?: number;
  color?: string;
  lineColor?: string;
  speed?: number;
  spread?: number;
  connectionDistance?: number;
}

function ParticleNetwork({
  count = 80,
  color = '#6366f1',
  lineColor = '#6366f1',
  speed = 0.15,
  spread = 8,
  connectionDistance = 2.5,
}: ParticleNetworkProps) {
  const pointsRef = useRef<THREE.Points>(null);
  const linesRef = useRef<THREE.LineSegments>(null);
  const velocitiesRef = useRef<Float32Array | null>(null);
  const [paused, setPaused] = useState(false);

  // Page visibility — pause when hidden
  useEffect(() => {
    const handleVisibility = () => setPaused(document.hidden);
    document.addEventListener('visibilitychange', handleVisibility);
    return () => document.removeEventListener('visibilitychange', handleVisibility);
  }, []);

  // Generate initial positions and velocities
  const positions = useMemo(() => {
    const pos = new Float32Array(count * 3);
    const vel = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      pos[i * 3] = (Math.random() - 0.5) * spread;
      pos[i * 3 + 1] = (Math.random() - 0.5) * spread;
      pos[i * 3 + 2] = (Math.random() - 0.5) * spread * 0.5;
      vel[i * 3] = (Math.random() - 0.5) * speed * 0.1;
      vel[i * 3 + 1] = (Math.random() - 0.5) * speed * 0.1;
      vel[i * 3 + 2] = (Math.random() - 0.5) * speed * 0.05;
    }
    velocitiesRef.current = vel;
    return pos;
  }, [count, spread, speed]);

  // Line geometry buffer (pre-allocate max possible connections)
  const maxLines = count * 3;
  const linePositions = useMemo(() => new Float32Array(maxLines * 6), [maxLines]);

  useFrame(() => {
    if (paused || !pointsRef.current || !velocitiesRef.current) return;

    const posAttr = pointsRef.current.geometry.attributes.position as THREE.BufferAttribute;
    const pos = posAttr.array as Float32Array;
    const vel = velocitiesRef.current;
    const halfSpread = spread * 0.5;

    // Update positions
    for (let i = 0; i < count; i++) {
      pos[i * 3] += vel[i * 3];
      pos[i * 3 + 1] += vel[i * 3 + 1];
      pos[i * 3 + 2] += vel[i * 3 + 2];

      // Bounce at boundaries
      for (let d = 0; d < 3; d++) {
        const bound = d === 2 ? halfSpread * 0.5 : halfSpread;
        if (Math.abs(pos[i * 3 + d]) > bound) {
          vel[i * 3 + d] *= -1;
          pos[i * 3 + d] = Math.sign(pos[i * 3 + d]) * bound;
        }
      }
    }
    posAttr.needsUpdate = true;

    // Update connection lines
    if (linesRef.current) {
      let lineIdx = 0;
      const dist2 = connectionDistance * connectionDistance;

      for (let i = 0; i < count && lineIdx < maxLines; i++) {
        for (let j = i + 1; j < count && lineIdx < maxLines; j++) {
          const dx = pos[i * 3] - pos[j * 3];
          const dy = pos[i * 3 + 1] - pos[j * 3 + 1];
          const dz = pos[i * 3 + 2] - pos[j * 3 + 2];
          const d2 = dx * dx + dy * dy + dz * dz;

          if (d2 < dist2) {
            const offset = lineIdx * 6;
            linePositions[offset] = pos[i * 3];
            linePositions[offset + 1] = pos[i * 3 + 1];
            linePositions[offset + 2] = pos[i * 3 + 2];
            linePositions[offset + 3] = pos[j * 3];
            linePositions[offset + 4] = pos[j * 3 + 1];
            linePositions[offset + 5] = pos[j * 3 + 2];
            lineIdx++;
          }
        }
      }

      // Zero out remaining
      for (let i = lineIdx * 6; i < linePositions.length; i++) {
        linePositions[i] = 0;
      }

      const lineAttr = linesRef.current.geometry.attributes.position as THREE.BufferAttribute;
      (lineAttr.array as Float32Array).set(linePositions);
      lineAttr.needsUpdate = true;
      linesRef.current.geometry.setDrawRange(0, lineIdx * 2);
    }
  });

  return (
    <>
      <points ref={pointsRef}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            args={[positions, 3]}
            count={count}
          />
        </bufferGeometry>
        <pointsMaterial
          color={color}
          size={0.05}
          transparent
          opacity={0.3}
          sizeAttenuation
        />
      </points>

      <lineSegments ref={linesRef}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            args={[linePositions, 3]}
            count={maxLines * 2}
          />
        </bufferGeometry>
        <lineBasicMaterial
          color={lineColor}
          transparent
          opacity={0.05}
        />
      </lineSegments>
    </>
  );
}

export interface ThreeBackgroundProps {
  variant?: 'default' | 'attack' | 'defense' | 'subtle';
}

const VARIANTS: Record<string, ParticleNetworkProps> = {
  default: {
    count: 55,
    color: '#4f46e5',
    lineColor: '#6366f1',
    speed: 0.1,
    spread: 10,
    connectionDistance: 2.8,
  },
  attack: {
    count: 65,
    color: '#dc2626',
    lineColor: '#ef4444',
    speed: 0.15,
    spread: 10,
    connectionDistance: 2.5,
  },
  defense: {
    count: 45,
    color: '#059669',
    lineColor: '#10b981',
    speed: 0.08,
    spread: 8,
    connectionDistance: 3,
  },
  subtle: {
    count: 30,
    color: '#6366f1',
    lineColor: '#818cf8',
    speed: 0.06,
    spread: 12,
    connectionDistance: 3.5,
  },
};

export function ThreeBackground({ variant = 'default' }: ThreeBackgroundProps) {
  const [shouldRender, setShouldRender] = useState(true);

  // Check reduced motion preference
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (mq.matches) {
      setShouldRender(false);
      return;
    }
    const handler = (e: MediaQueryListEvent) => setShouldRender(!e.matches);
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, []);

  if (!shouldRender) return null;

  const config = VARIANTS[variant] || VARIANTS.default;

  return (
    <div className="three-bg-container" aria-hidden="true">
      <Canvas
        camera={{ position: [0, 0, 6], fov: 50 }}
        dpr={[1, 1.5]}
        gl={{ antialias: false, alpha: true, powerPreference: 'low-power' }}
        style={{ background: 'transparent' }}
      >
        <ParticleNetwork {...config} />
      </Canvas>
    </div>
  );
}
