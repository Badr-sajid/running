import { useEffect, useRef } from 'react'

type Props = { children: string; className?: string; focusOnShow?: boolean }

// The screen title takes the focus when the screen opens, so VoiceOver reads it first.
export default function ScreenTitle({ children, className = 'title-md', focusOnShow = true }: Props) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (focusOnShow) ref.current?.focus()
  }, [focusOnShow])
  return (
    <h1 ref={ref} tabIndex={-1} className={className}>
      {children}
    </h1>
  )
}
