import { cp, mkdir, readdir, rm } from 'node:fs/promises'
import { join } from 'node:path'

const source = 'node_modules/@mediapipe/hands'
const target = 'public/mediapipe'
await mkdir(target, { recursive: true })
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
