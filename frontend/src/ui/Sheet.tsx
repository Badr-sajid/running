import { useEffect, useId, useRef, type ReactNode } from 'react'

type Props = {
  title: string
  subtitle?: string
  children: ReactNode
  // Absent: the sheet cannot be closed without an answer (Ressenti, Rattachement),
  // so it has no handle (DESIGN.md § Sheets).
  onClose?: () => void
  // « ‹ Retour » at the second step (sheet Empêchement)
  onBack?: () => void
}

// A sheet from the bottom (DESIGN.md § Sheets): handle, title, subtitle, white surface
// on the scrim; showModal makes the background inert and gives the focus back after.
export default function Sheet({ title, subtitle, children, onClose, onBack }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const titleId = useId()
  useEffect(() => {
    const node = dialog.current
    if (node && !node.open) {
      if (typeof node.showModal === 'function') node.showModal()
      else node.setAttribute('open', '')
    }
    return () => node?.close?.()
  }, [])
  useEffect(() => {
    heading.current?.focus()
  }, [title])
  return (
    <dialog
      ref={dialog}
      className="sheet"
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose?.()
      }}
      onClick={(event) => {
        if (onClose && event.target === dialog.current) onClose()
      }}
    >
      {onClose && <span className="sheet__handle" aria-hidden="true" />}
      {onBack && (
        <button type="button" className="back-link" onClick={onBack}>
          ‹ Retour
        </button>
      )}
      <div className="sheet__head">
        <h2 id={titleId} ref={heading} tabIndex={-1} className="title-md">
          {title}
        </h2>
        {subtitle && <p className="sheet__subtitle">{subtitle}</p>}
      </div>
      {children}
    </dialog>
  )
}
