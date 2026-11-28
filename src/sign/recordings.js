import expanded from './expanded-recordings.json' with { type: 'json' }

export const recordedSigns = new Set(['HELLO', 'THANKS', 'SORRY', 'STOP', 'STUDY', 'TODAY', 'WELCOME', 'NIGHT', ...Object.keys(expanded)])
export const recordingUrl = sign => `${import.meta.env.BASE_URL}signs/${sign}.mp4`
