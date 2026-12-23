import "@react-three/fiber";
import { ThreeCanvas } from "@remotion/three";
import React, { useMemo } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";

interface NeuralGraph3DProps {
  primaryColor: string;
  secondaryColor: string;
}

interface NodeDef {
  pos: THREE.Vector3;
  radius: number;
  isPrimary: boolean;
  phase: number;
}

interface EdgeDef {
  mid: THREE.Vector3;
  quat: THREE.Quaternion;
  len: number;
  a: THREE.Vector3;
  b: THREE.Vector3;
  speed: number;
  offset: number;
  isPrimary: boolean;
}

/**
 * Deterministic Three.js 3D neural-node graph animated strictly via `useCurrentFrame()`
 * (zero `useFrame()` per Remotion 3D rules so renders are flicker-free in headless Chrome).
 */
export const NeuralGraph3D: React.FC<NeuralGraph3DProps> = ({
  primaryColor,
  secondaryColor,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const time = frame / Math.max(1, fps);

  const { nodes, edges } = useMemo(() => {
    const outNodes: NodeDef[] = [];
    const count = 26;
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < count; i += 1) {
      const yNorm = 1 - (i / (count - 1)) * 2;
      const rRing = Math.sqrt(Math.max(0.08, 1 - yNorm * yNorm));
      const theta = goldenAngle * i;
      const scaleX = 3.2;
      const scaleY = 5.4;
      const scaleZ = 2.6;
      const x = Math.cos(theta) * rRing * scaleX + Math.sin(i * 1.7) * 0.45;
      const y = yNorm * scaleY + Math.cos(i * 2.1) * 0.35;
      const z = Math.sin(theta) * rRing * scaleZ - 1.2;
      outNodes.push({
        pos: new THREE.Vector3(x, y, z),
        radius: 0.085 + (i % 4) * 0.024,
        isPrimary: i % 3 !== 0,
        phase: i * 0.72,
      });
    }

    const outEdges: EdgeDef[] = [];
    const up = new THREE.Vector3(0, 1, 0);
    for (let i = 0; i < outNodes.length; i += 1) {
      // Connect each neuron to up to 2 nearest subsequent neighbors within threshold
      const cands: Array<{ j: number; dist: number }> = [];
      for (let j = i + 1; j < outNodes.length; j += 1) {
        const dist = outNodes[i].pos.distanceTo(outNodes[j].pos);
        if (dist < 4.1) {
          cands.push({ j, dist });
        }
      }
      cands.sort((a, b) => a.dist - b.dist);
      for (const c of cands.slice(0, 2)) {
        const a = outNodes[i].pos;
        const b = outNodes[c.j].pos;
        const dir = new THREE.Vector3().subVectors(b, a);
        const len = dir.length();
        const mid = new THREE.Vector3().addVectors(a, b).multiplyScalar(0.5);
        const quat = new THREE.Quaternion().setFromUnitVectors(up, dir.clone().normalize());
        outEdges.push({
          mid,
          quat,
          len,
          a,
          b,
          speed: 0.32 + ((i + c.j) % 4) * 0.11,
          offset: ((i * 0.37 + c.j * 0.19) % 1),
          isPrimary: (i + c.j) % 2 === 0,
        });
      }
    }
    return { nodes: outNodes, edges: outEdges };
  }, []);

  const groupRotY = time * 0.14;
  const groupRotX = Math.sin(time * 0.25) * 0.12;
  const floatY = Math.sin(time * 0.38) * 0.22;

  return (
    <div
      aria-hidden="true"
      style={{
        position: "absolute",
        inset: 0,
        opacity: 0.68,
        filter: "blur(2.2px)",
        pointerEvents: "none",
      }}
    >
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ position: [0, 0, 9.6], fov: 50 }}
        gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
        style={{ width: "100%", height: "100%" }}
      >
        <ambientLight intensity={0.45} />
        <pointLight position={[4, 6, 7]} intensity={2.2} color={primaryColor} />
        <pointLight position={[-5, -4, 6]} intensity={1.8} color={secondaryColor} />

        <group position={[0, floatY, 0]} rotation={[groupRotX, groupRotY, 0]}>
          {edges.map((e, idx) => {
            const u = (time * e.speed + e.offset) % 1;
            const px = e.a.x + (e.b.x - e.a.x) * u;
            const py = e.a.y + (e.b.y - e.a.y) * u;
            const pz = e.a.z + (e.b.z - e.a.z) * u;
            const edgeColor = e.isPrimary ? primaryColor : secondaryColor;

            return (
              <React.Fragment key={`e_${idx}`}>
                <mesh position={[e.mid.x, e.mid.y, e.mid.z]} quaternion={e.quat}>
                  <cylinderGeometry args={[0.011, 0.011, e.len, 6]} />
                  <meshBasicMaterial color={edgeColor} transparent opacity={0.28} />
                </mesh>
                <mesh position={[px, py, pz]}>
                  <sphereGeometry args={[0.055, 10, 10]} />
                  <meshBasicMaterial color="#ffffff" transparent opacity={0.85} />
                </mesh>
              </React.Fragment>
            );
          })}

          {nodes.map((n, idx) => {
            const pulseScale = 1 + 0.22 * Math.sin(time * 2.4 + n.phase);
            const c = n.isPrimary ? primaryColor : secondaryColor;
            return (
              <mesh
                key={`n_${idx}`}
                position={[n.pos.x, n.pos.y, n.pos.z]}
                scale={[pulseScale, pulseScale, pulseScale]}
              >
                <icosahedronGeometry args={[n.radius, 1]} />
                <meshStandardMaterial
                  color={c}
                  emissive={c}
                  emissiveIntensity={0.85}
                  roughness={0.3}
                  metalness={0.2}
                  transparent
                  opacity={0.78}
                />
              </mesh>
            );
          })}
        </group>
      </ThreeCanvas>
    </div>
  );
};
