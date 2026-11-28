export const recordedSigns = new Set(['HELLO', 'THANKS', 'SORRY', 'STOP', 'STUDY', 'TODAY', 'WELCOME', 'NIGHT'])
export const recordingUrl = sign => `${import.meta.env.BASE_URL}signs/${sign}.mp4`
