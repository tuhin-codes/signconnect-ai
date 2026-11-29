import { useState } from 'react'
import SignPlayback from './SignPlayback'

export default function TextToSign() {
  const [text, setText] = useState('')
  return (
    <>
      <h2>Text to sign</h2>
      <SignPlayback source="Text" text={text} setText={setText} />
    </>
  )
}
