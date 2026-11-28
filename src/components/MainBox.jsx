import { lazy, Suspense } from 'react'
import { useApp } from '../context/useApp'
import WorkspaceError from './WorkspaceError'

const SignCamera = lazy(() => import('./RecognitionWorkspace'))
const TextToSign = lazy(() => import('./TextToSign'))
const SignLibrary = lazy(() => import('./SignLibrary'))
const VoiceToSign = lazy(() => import('./VoiceToSign'))

export default function MainBox({ mode }) {
  const { language } = useApp()
  return (
    <section className="panel workspace" aria-label="Communication workspace">
      <WorkspaceError key={mode}>
        <Suspense fallback={<p role="status">Loading workspace…</p>}>
          {mode === 'sign' && <SignCamera />}
          {mode === 'text' && <TextToSign key={language} />}
          {mode === 'voice' && <VoiceToSign key={language} />}
          {mode === 'library' && <SignLibrary />}
        </Suspense>
      </WorkspaceError>
    </section>
  )
}
