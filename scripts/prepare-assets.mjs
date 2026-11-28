import { cp, mkdir, readdir, rm } from 'node:fs/promises'
import { join } from 'node:path'
import { ensureHandModel, handModel } from './ensure-hand-model.mjs'

const source = 'node_modules/@mediapipe/tasks-vision/wasm'
const target = 'public/mediapipe'
await rm(target, { recursive: true, force: true })
await mkdir(target, { recursive: true })
await ensureHandModel()
await cp(handModel, join(target, 'hand_landmarker.task'))
for (const file of await readdir(source)) {
  if (/\.(js|wasm|data|tflite|binarypb)$/.test(file)) {
    await cp(join(source, file), join(target, file))
  }
}

const previews = 'public/avatar-previews'
await rm(previews, { recursive: true, force: true })
if (process.env.VITE_ENABLE_AVATAR_PREVIEW === '1') {
  await cp('src/assets/avatars', previews, { recursive: true })
}
