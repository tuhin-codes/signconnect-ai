import { createTracker } from './tracker.js'
import { sampleInterval } from './temporal.js'

function videoEvent(video, event, signal, change) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason)
      return
    }
    const timeout = setTimeout(() => finish(new Error('Video frame timed out.')), 6000)
    const success = () => finish()
    const failure = () => finish(new Error('The browser could not read the video.'))
    const abort = () => finish(signal.reason)
    function finish(error) {
      clearTimeout(timeout)
      signal.removeEventListener('abort', abort)
      video.removeEventListener(event, success)
      video.removeEventListener('error', failure)
      if (error) reject(error)
      else resolve()
    }
    video.addEventListener(event, success, { once: true })
    video.addEventListener('error', failure, { once: true })
    signal.addEventListener('abort', abort, { once: true })
    change()
  })
}

export async function trackRecording(file, signal) {
  const url = URL.createObjectURL(file)
  const video = document.createElement('video')
  video.muted = true
  video.preload = 'auto'
  let tracker
  try {
    await videoEvent(video, 'loadeddata', signal, () => { video.src = url })
    if (!Number.isFinite(video.duration) || video.duration < .5 || video.duration > 8 || !video.videoWidth) {
      throw new Error('Choose a video of one sign, between 0.5 and 8 seconds.')
    }
    tracker = await createTracker()
    const frames = []
    // Use presentation timestamps and the same video-mode tracker as the camera.
    for (let milliseconds = 0; milliseconds < video.duration * 1000; milliseconds += sampleInterval) {
      signal.throwIfAborted()
      const time = milliseconds / 1000
      if (Math.abs(time - video.currentTime) > .001) {
        await videoEvent(video, 'seeked', signal, () => { video.currentTime = time })
      }
      frames.push(tracker.observe(video, Math.round(milliseconds)))
    }
    return frames
  } finally {
    video.removeAttribute('src')
    video.load()
    URL.revokeObjectURL(url)
    tracker?.close()
  }
}
