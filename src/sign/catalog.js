import expansion from './library-v30.json' with { type: 'json' }
import recordedEntries from './expanded-recordings.json' with { type: 'json' }

export const languages = {
  'en-IN': { name: 'English', sample: 'Hello, thank you', play: 'Play signs', input: 'Text to sign', speak: 'Speak result' },
  'hi-IN': { name: 'हिन्दी', sample: 'नमस्ते, धन्यवाद', play: 'संकेत चलाएँ', input: 'संकेत के लिए लिखें', speak: 'परिणाम सुनें' },
  'te-IN': { name: 'తెలుగు', sample: 'నమస్తే, ధన్యవాదాలు', play: 'సంకేతాలను చూపించు', input: 'సంకేతాల కోసం టైప్ చేయండి', speak: 'ఫలితాన్ని వినండి' },
}

// The inherited avatar files are demonstrators. Their ISL fidelity is unverified.
export const catalog = {
  ...Object.fromEntries(Object.entries(expansion).map(([id, entry]) => [id, entry.labels])),
  ...Object.fromEntries(Object.entries(recordedEntries).map(([key, entry]) =>
    [key, [...entry.slice(0, 3), key === 'ANGRY' ? 'ANGRY' : undefined]])),
  HELLO: ['Hello|Hi', 'नमस्ते|नमस्कार', 'నమస్తే|నమస్కారం', 'HELLO'],
  THANKS: ['Thank you|Thanks', 'धन्यवाद|शुक्रिया', 'ధన్యవాదాలు|కృతజ్ఞతలు', 'THANKS'],
  YES: ['Yes', 'हाँ|हां', 'అవును', 'YES'],
  NO: ['No', 'नहीं|नही', 'కాదు', 'NO'],
  OKAY: ['Okay|OK', 'ठीक है|ठीक', 'సరే', 'OKAY'],
  PLEASE: ['Please', 'कृपया', 'దయచేసి', 'PLEASE'],
  WHAT: ['What', 'क्या', 'ఏమిటి|ఏంటి', 'WHAT'],
  WHERE: ['Where', 'कहाँ|कहां', 'ఎక్కడ', 'WHERE'],
  YOU: ['You', 'आप|तुम', 'మీరు|నువ్వు', 'YOU'],

  SURPRISED: ['Surprised', 'हैरान', 'ఆశ్చర్యం', 'SURPRISED'],
  THINKING: ['Thinking', 'सोच रहा हूँ|सोच रही हूँ', 'ఆలోచిస్తున్నాను', 'THINKING'],
  SORRY: ['Sorry', 'माफ़ कीजिए|माफ कीजिए', 'క్షమించండి'],
  STOP: ['Stop', 'रुकिए|रुको', 'ఆగండి'],
  STUDY: ['Study', 'पढ़ाई|अध्ययन', 'చదువు'],
  TODAY: ['Today', 'आज', 'ఈరోజు|ఈ రోజు'],
  WELCOME: ['Welcome', 'स्वागत है|स्वागत', 'స్వాగతం'],
  NIGHT: ['Night', 'रात', 'రాత్రి'],
}

export function labelFor(sign, language) {
  return catalog[sign]?.[Object.keys(languages).indexOf(language)]?.split('|')[0] ?? sign
}

const tokensOf = (text) =>
  [...text.normalize('NFC').matchAll(/[\p{L}\p{M}\p{N}]+/gu)]
    .map(match => ({ original: match[0], key: match[0].toLowerCase() }))

export function planSigns(text, language, available) {
  const languageIndex = Object.keys(languages).indexOf(language)
  const aliases = Object.keys(catalog).filter(sign => available.has(sign)).flatMap(sign =>
    (catalog[sign][languageIndex] ?? '').split('|').filter(Boolean).map(alias => ({
      sign, words: tokensOf(alias).map(word => word.key),
    })))
    .sort((a, b) => b.words.length - a.words.length)

  const tokens = tokensOf(text)
  const signs = []
  const unknown = []
  for (let index = 0; index < tokens.length;) {
    const match = aliases.find(alias => alias.words.every((word, offset) => tokens[index + offset]?.key === word))
    if (match) {
      signs.push(match.sign)
      index += match.words.length
    } else {
      unknown.push(tokens[index].original)
      index += 1
    }
  }
  return { signs, unknown }
}
