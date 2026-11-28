import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'

export const handModel = 'ml/assets/hand_landmarker.task'
const source = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'
const expected = 'fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1'

export async function ensureHandModel() {
  let bytes
  let downloaded = false
  try {
    bytes = await readFile(handModel)
  } catch (error) {
    if (error.code !== 'ENOENT') throw error
    const response = await fetch(source, { signal: AbortSignal.timeout(45000) })
    if (!response.ok) throw new Error(`Hand Landmarker download failed with status ${response.status}`)
    bytes = Buffer.from(await response.arrayBuffer())
    downloaded = true
  }
  if (createHash('sha256').update(bytes).digest('hex') !== expected) {
    throw new Error('Hand Landmarker checksum mismatch')
  }
  if (downloaded) {
    await mkdir('ml/assets', { recursive: true })
    await writeFile(handModel, bytes)
  }
}
