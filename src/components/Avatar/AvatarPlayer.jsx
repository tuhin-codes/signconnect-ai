import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'

function disposeModel(model) {
  const resources = new Set()
  model.traverse(object => {
    if (object.geometry) resources.add(object.geometry)
    for (const material of [object.material].flat().filter(Boolean)) {
      resources.add(material)
      for (const value of Object.values(material)) if (value?.isTexture) resources.add(value)
    }
    if (object.skeleton) resources.add(object.skeleton)
  })
  for (const resource of resources) resource.dispose()
}

export default function AvatarPlayer({ clip, onEnd, speed, paused }) {
  const container = useRef(null)
  const playback = useRef({ paused, speed })
  const end = useRef(onEnd)
  const [error, setError] = useState('')
  useEffect(() => { playback.current = { paused, speed }; end.current = onEnd }, [paused, speed, onEnd])

  useEffect(() => {
    const host = container.current
    let renderer
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
    } catch {
      const callback = setTimeout(() => setError('3D playback requires WebGL 2.'), 0)
      return () => clearTimeout(callback)
    }
    const scene = new THREE.Scene()
    scene.background = new THREE.Color('#121b2a')
    scene.add(new THREE.HemisphereLight(0xffffff, 0x838fb4, 2))
    const light = new THREE.DirectionalLight(0xffffff, 2)
    light.position.set(2, 4, 4)
    scene.add(light)
    const camera = new THREE.PerspectiveCamera(34, 1, .01, 100)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    host.append(renderer.domElement)
    renderer.domElement.setAttribute('aria-hidden', 'true')

    let model, mixer, disposed, action
    let height = 1.8
    let previousTime
    const frame = () => {
      const width = Math.max(host.clientWidth, 1)
      const availableHeight = Math.max(host.clientHeight, 1)
      camera.aspect = width / availableHeight
      camera.position.set(0, height * .63, height * Math.max(1.5, 1.15 / camera.aspect))
      camera.lookAt(0, height * .58, 0)
      camera.updateProjectionMatrix()
      renderer.setSize(width, availableHeight)
    }
    const observer = new ResizeObserver(frame)
    observer.observe(host)
    const missing = () => {
      if (!disposed) setError('The avatar clip could not be played.')
    }
    new GLTFLoader().load(`${import.meta.env.BASE_URL}avatar-previews/${clip}.glb`, ({ scene: asset, animations }) => {
      if (disposed) {
        disposeModel(asset)
        return
      }
      const clip = animations[0]
      model = asset
      const bounds = new THREE.Box3().setFromObject(model)
      const center = bounds.getCenter(new THREE.Vector3())
      const size = bounds.getSize(new THREE.Vector3())
      height = size.y || 1.8
      model.position.sub(new THREE.Vector3(center.x, bounds.min.y, center.z))
      scene.add(model)
      frame()
      if (!clip) {
        missing()
        return
      }
      mixer = new THREE.AnimationMixer(model)
      mixer.addEventListener('finished', () => end.current())
      action = mixer.clipAction(clip)
      action.setLoop(THREE.LoopOnce, 1)
      action.clampWhenFinished = true
      action.play()
    }, undefined, missing)

    renderer.setAnimationLoop(time => {
      if (action && !playback.current.paused && previousTime !== undefined) {
        mixer.update(Math.min((time - previousTime) / 1000, .05) * playback.current.speed)
      }
      previousTime = time
      renderer.render(scene, camera)
    })
    const handleLoss = event => { event.preventDefault(); missing() }
    renderer.domElement.addEventListener('webglcontextlost', handleLoss)
    return () => {
      disposed = true
      observer.disconnect()
      renderer.setAnimationLoop(null)
      renderer.domElement.removeEventListener('webglcontextlost', handleLoss)
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
      if (model) {
        mixer?.stopAllAction()
        mixer?.uncacheRoot(model)
        disposeModel(model)
      }
    }
  }, [clip])

  return <><div className="avatar" ref={container} />{error && <p role="alert">{error}</p>}</>
}
