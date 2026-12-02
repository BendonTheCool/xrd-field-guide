// A rock-salt crystal lattice with two highlighted atomic planes and an X-ray beam reflecting off them:
// Bragg reflection, the physics the site is built on, drawn with React Three Fiber.
import React, { useLayoutEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import * as THREE from 'three'

const PAPER = '#F3EEE4'
const MALACHITE = '#1F6B52'
const N = 4            // atoms per edge
const A = 1.0          // spacing

function useLatticePositions() {
  return useMemo(() => {
    const big = [], small = []
    const c = (N - 1) / 2
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) for (let k = 0; k < N; k++) {
      const p = [(i - c) * A, (j - c) * A, (k - c) * A];
      ((i + j + k) % 2 ? small : big).push(p)
    }
    return { big, small }
  }, [])
}

function Atoms({ positions, radius, color, roughness }) {
  const ref = useRef()
  useLayoutEffect(() => {
    const m = new THREE.Matrix4()
    positions.forEach((p, i) => ref.current.setMatrixAt(i, m.makeTranslation(p[0], p[1], p[2])))
    ref.current.instanceMatrix.needsUpdate = true
  }, [positions])
  return (
    <instancedMesh ref={ref} args={[null, null, positions.length]}>
      <sphereGeometry args={[radius, 24, 24]} />
      <meshStandardMaterial color={color} roughness={roughness} metalness={0.05} />
    </instancedMesh>
  )
}

function Planes() {
  const size = (N - 1) * A + 0.9
  const ys = [-A, 0]   // two neighbouring atomic planes, a distance d = A apart
  return ys.map(y => (
    <mesh key={y} position={[0, y, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[size, size]} />
      <meshBasicMaterial color={MALACHITE} transparent opacity={0.16} side={THREE.DoubleSide} depthWrite={false} />
    </mesh>
  ))
}

function Crystal({ spin }) {
  const group = useRef()
  const { big, small } = useLatticePositions()
  useFrame((_, dt) => { if (spin && group.current) group.current.rotation.y += dt * 0.16 })
  return (
    <group ref={group} rotation={[0, 0.55, 0]}>
      <Atoms positions={big} radius={0.22} color={PAPER} roughness={0.35} />
      <Atoms positions={small} radius={0.13} color={MALACHITE} roughness={0.5} />
      <Planes />
    </group>
  )
}

function Beam() {
  // incoming and scattered rays meet the top plane at the same angle θ (mirror geometry)
  const line = useMemo(() => {
    const g = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-3.6, 2.5, 0), new THREE.Vector3(0, 0, 0), new THREE.Vector3(3.6, 2.5, 0)])
    return new THREE.Line(g, new THREE.LineBasicMaterial({ color: '#1F6B52', transparent: true, opacity: 0.9 }))
  }, [])
  return (
    <group>
      <primitive object={line} />
      <mesh>
        <sphereGeometry args={[0.1, 20, 20]} />
        <meshBasicMaterial color="#1F6B52" />
      </mesh>
    </group>
  )
}

export function Lattice({ spin, onReady }) {
  return (
    <Canvas
      dpr={[1, 2]}
      camera={{ position: [0, 1.0, 13.5], fov: 34 }}
      gl={{ alpha: true, antialias: true, preserveDrawingBuffer: true }}
      frameloop={spin ? 'always' : 'demand'}
      onCreated={() => onReady && onReady()}
      aria-hidden="true"
    >
      <ambientLight intensity={0.75} />
      <directionalLight position={[5, 8, 6]} intensity={1.5} />
      <directionalLight position={[-6, -2, 4]} intensity={0.35} color="#CFE3D8" />
      <group rotation={[0.28, 0, 0]}>
        <Crystal spin={spin} />
        <Beam />
      </group>
    </Canvas>
  )
}
