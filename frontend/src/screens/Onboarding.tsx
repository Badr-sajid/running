import { useState } from 'react'
import Import from './Import'
import RunnerProfileForm from './RunnerProfileForm'

// After the first name: the import, then the profile to validate (Flux 1, steps 2–3).
// No tab bar until the profile is validated.
export default function Onboarding({ onDone }: { onDone: () => void }) {
  const [step, setStep] = useState<'import' | 'profile'>('import')
  return step === 'import' ? (
    <Import onContinue={() => setStep('profile')} />
  ) : (
    <RunnerProfileForm onValidated={onDone} onBack={() => setStep('import')} />
  )
}
