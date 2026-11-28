import { FilesetResolver, HandLandmarker } from '@mediapipe/tasks-vision'
import { encodeHands } from './temporal.js'

const root = `${import.meta.env.BASE_URL}mediapipe`
let assets
const maximumSize = 384

export async function createTracker() {
  assets ??= FilesetResolver.forVisionTasks(root).catch(error => {
    assets = undefined
    throw error
  })
  const tracker = await HandLandmarker.createFromOptions(await assets, {
    baseOptions: { modelAssetPath: `${root}/hand_landmarker.task`, delegate: 'CPU' },
    runningMode: 'VIDEO',
    numHands: 2,
    minHandDetectionConfidence: .45,
    minHandPresenceConfidence: .45,
    minTrackingConfidence: .5,
  })
  const canvas = document.createElement('canvas')
  const context = canvas.getContext('2d', { alpha: false })
  return {
    observe(video, time) {
      const { videoWidth: width, videoHeight: height } = video
      const ratio = Math.min(1, maximumSize / Math.max(width, height))
      const scaledWidth = Math.round(ratio * width)
      const scaledHeight = Math.round(ratio * height)
      if (canvas.width !== scaledWidth) canvas.width = scaledWidth
      if (canvas.height !== scaledHeight) canvas.height = scaledHeight
      context.drawImage(video, 0, 0, scaledWidth, scaledHeight)
      const start = performance.now()
      const result = tracker.detectForVideo(canvas, time)
      const frame = encodeHands(result, width / height)
      performance.measure('SignConnect tracker', { start, end: performance.now() })
      performance.clearMeasures('SignConnect tracker')
      return { time, frame }
    },
    close() {
      tracker.close()
      canvas.width = canvas.height = 1
    },
  }
}
