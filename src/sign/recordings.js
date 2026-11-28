import expansion from './library-v30.json' with { type: 'json' }
import expanded from './expanded-recordings.json' with { type: 'json' }

export const recordedSigns = new Set(['HELLO', 'THANKS', 'SORRY', 'STOP', 'STUDY', 'TODAY', 'WELCOME', 'NIGHT', ...Object.keys(expanded), ...Object.keys(expansion)])
export const recordingUrl = sign => `${import.meta.env.BASE_URL}signs/${sign}.mp4`
