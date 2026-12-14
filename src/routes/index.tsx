import { useEffect, useRef, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import { Eye, PanelBottomClose, PanelBottomOpen, PenLine, Send } from 'lucide-react'
import { toast } from 'sonner'

import { Customize } from '@/components/portfolio/Customize'
import { Elements } from '@/components/portfolio/Elements'
import { ShareDialog } from '@/components/portfolio/ShareDialog'
import { Walkthrough } from '@/components/portfolio/Walkthrough'
import { Portfolio } from '@/components/portfolio/Portfolio'
import { CvView } from '@/components/portfolio/CvView'
import { Backdrop, ScrollProgress } from '@/components/portfolio/effects'
import {
  blankPortfolio,
  normalizePortfolio,
  themeProps,
  type Portfolio as PortfolioData,
} from '@/lib/portfolio'
import { publishPortfolio } from '@/server/portfolio.functions'
import { cn } from '@/lib/utils'
import { normalizeCustomSlug, portfolioPublicPath } from '@/lib/portfolio-slug'

export const Route = createFileRoute('/')({
  component: Editor,
})

// Keys kept from the original "blank." name so existing drafts and edit tokens survive the rename
const DRAFT_KEY = 'blank:draft'
const PUBLISHED_KEY = 'blank:published'
const CUSTOM_SLUG_KEY = 'fleedfolio:custom-slug'
const TOUR_SEEN_KEY = 'fleedfolio:tour:v1'

type Published = { id: string; token: string; slug?: string }

function Editor() {
  const [data, setData] = useState<PortfolioData>(blankPortfolio)
  const [editing, setEditing] = useState(true)
  const [cvOpen, setCvOpen] = useState(false)
  const [published, setPublished] = useState<Published | null>(null)
  const [customSlug, setCustomSlug] = useState('')
  const [publishing, setPublishing] = useState(false)
  const [shareOpen, setShareOpen] = useState(false)
  const [tourOpen, setTourOpen] = useState(false)
  const [hydrated, setHydrated] = useState(false)
  const [dockHidden, setDockHidden] = useState(false)
  const [dockPreferenceReady, setDockPreferenceReady] = useState(false)
  const storageWarningShown = useRef(false)

  // The first page is the editor. The walkthrough is discoverable through
  // Customise, but never interrupts someone who is ready to start typing.

  const closeTour = () => {
    setTourOpen(false)
    try {
      localStorage.setItem(TOUR_SEEN_KEY, '1')
    } catch {
      // Still allow the guide to close if local storage is blocked.
    }
  }

  // Restore the dock preference without overwriting it during the initial read.
  useEffect(() => {
    try {
      setDockHidden(localStorage.getItem('fleedfolio:dock-hidden') === '1')
    } catch {
      // The dock remains visible when browser storage is unavailable.
    }
    setDockPreferenceReady(true)
  }, [])

  useEffect(() => {
    if (!dockPreferenceReady) return
    try {
      localStorage.setItem('fleedfolio:dock-hidden', dockHidden ? '1' : '0')
    } catch {
      // Hiding still works for this session when storage is unavailable.
    }
  }, [dockHidden, dockPreferenceReady])

  // Restore the in-progress draft from this browser
  useEffect(() => {
    try {
      const draft = localStorage.getItem(DRAFT_KEY)
      if (draft) setData(normalizePortfolio(JSON.parse(draft)))
      const pub = localStorage.getItem(PUBLISHED_KEY)
      if (pub) {
        const restored: Published = JSON.parse(pub)
        setPublished(restored)
        setCustomSlug(restored.slug ?? '')
      }
      const pendingSlug = localStorage.getItem(CUSTOM_SLUG_KEY)
      if (pendingSlug !== null) setCustomSlug(pendingSlug)
    } catch {
      // ignore malformed local data
    }
    setHydrated(true)
  }, [])

  useEffect(() => {
    if (!hydrated) return
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(data))
      storageWarningShown.current = false
    } catch {
      if (!storageWarningShown.current) {
        toast.error('Draft could not be saved locally. Export a backup from Customise.')
        storageWarningShown.current = true
      }
    }
  }, [data, hydrated])

  useEffect(() => {
    if (!hydrated) return
    try {
      localStorage.setItem(CUSTOM_SLUG_KEY, customSlug)
    } catch {
      // Draft contents can still be exported if browser storage is unavailable.
    }
  }, [customSlug, hydrated])

  const switchMode = (next: boolean) => {
    setCvOpen(false)
    setEditing(next)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const publish = async (nextSlug = customSlug): Promise<boolean> => {
    if (publishing) return false
    if (!data.name.trim()) {
      toast.error('Add your name before publishing.')
      switchMode(true)
      return false
    }
    if (nextSlug.trim() && !normalizeCustomSlug(nextSlug)) {
      toast.error('Choose 3–30 letters, numbers or single hyphens for your custom link.')
      return false
    }
    setPublishing(true)
    try {
      const result = await publishPortfolio({
        data: { id: published?.id, token: published?.token, slug: nextSlug.trim().toLowerCase(), portfolio: data },
      })
      setPublished(result)
      setCustomSlug(result.slug ?? '')
      try {
        localStorage.setItem(PUBLISHED_KEY, JSON.stringify(result))
      } catch {
        toast.error('Published, but the editing key could not be saved. Keep this browser open.')
      }
      setShareOpen(true)
      return true
    } catch (error) {
      const message = error instanceof Error ? error.message : ''
      toast.error(message.includes('taken') || message.includes('claimed') ? 'That custom link may already be taken. Choose another.' : (message ? `Publishing failed: ${message.slice(0, 150)}` : 'Publishing failed. Check your connection and try again.'))
      return false
    } finally {
      setPublishing(false)
    }
  }

  const importDraft = (draft: PortfolioData): boolean => {
    if (!window.confirm('Replace this draft with the imported backup? Unsaved changes will be lost.')) {
      return false
    }
    setData(draft)
    setPublished(null)
    setCustomSlug('')
    try {
      localStorage.removeItem(PUBLISHED_KEY)
      localStorage.removeItem(CUSTOM_SLUG_KEY)
    } catch {
      // Import still works if browser storage is unavailable.
    }
    setCvOpen(false)
    setEditing(true)
    return true
  }

  const reset = () => {
    if (!confirm('Clear every line and begin again from a blank page?')) return
    setData(blankPortfolio())
    setPublished(null)
    setCustomSlug('')
    try {
      localStorage.removeItem(PUBLISHED_KEY)
      localStorage.removeItem(CUSTOM_SLUG_KEY)
    } catch {
      // Continue resetting the draft if storage is unavailable.
    }
    switchMode(true)
  }

  const publicUrl = published && typeof window !== 'undefined'
    ? window.location.origin + portfolioPublicPath(published.id, published.slug)
    : undefined

  return (
    <div className={cn('app', cvOpen ? 'mode-cv' : editing ? 'mode-edit' : 'mode-view')} {...themeProps(data)}>
      {!cvOpen && !editing && data.theme.backdrop && <Backdrop />}
      <ScrollProgress />

      {cvOpen ? (
        <CvView data={data} publicUrl={publicUrl} onBack={() => setCvOpen(false)} />
      ) : (
        <div key={editing ? 'edit' : 'view'} className="mode-swap">
          <Portfolio data={data} editing={editing} onChange={setData} chrome />
        </div>
      )}

      {/* One persistent dock surface: hide/show is a reversible glass transition. */}
      <div
        className={cn('dock chrome', dockHidden && 'dock-hidden')}
        data-mode={editing && !cvOpen ? 'edit' : 'preview'}
        data-cv-open={cvOpen ? 'true' : 'false'}
        aria-hidden={dockHidden}
        inert={dockHidden}
      >
        <div className="dock-mode-group">
          <div className="dock-toggle" role="group" aria-label="Editor mode">
            <span className={cn('dock-toggle-pill', (!editing || cvOpen) && 'is-right')} />
            <button type="button" aria-label="Edit portfolio" title="Edit" aria-pressed={editing && !cvOpen} onClick={() => switchMode(true)}>
              <PenLine className="size-4" aria-hidden="true" /><span className="dock-action-label">Edit</span>
            </button>
            <button type="button" aria-label="Preview portfolio" title="Preview" aria-pressed={!editing && !cvOpen} onClick={() => switchMode(false)}>
              <Eye className="size-4" aria-hidden="true" /><span className="dock-action-label">Preview</span>
            </button>
          </div>
        </div>

        <span className="dock-sep" aria-hidden="true" />

        <div className="dock-tools">
          {!cvOpen && editing && <Elements data={data} onChange={setData} />}
          {!cvOpen && (
            <Customize data={data} onChange={setData} onImport={importDraft} customSlug={customSlug} onSlugChange={setCustomSlug}
              onPreviewCv={() => setCvOpen(true)} onHelp={() => setTourOpen(true)} onResetDraft={reset} />
          )}
        </div>

        <div className="dock-actions">
          <button type="button" className="dock-hide" aria-label="Hide editor dock" title="Hide dock" onClick={() => setDockHidden(true)}>
            <PanelBottomClose className="size-4" aria-hidden="true" />
          </button>
          <span className="dock-sep" aria-hidden="true" />
          <button className="dock-publish" aria-label={publishing ? 'Publishing portfolio' : published ? 'Update portfolio' : 'Publish portfolio'} title={published ? 'Update portfolio' : 'Publish portfolio'} onClick={() => { void publish() }} disabled={publishing}>
            <Send className="size-4" aria-hidden="true" />
            <span className="dock-action-label">{publishing ? 'Publishing…' : published ? 'Update' : 'Publish'}</span>
          </button>
        </div>
      </div>
      <button
        type="button"
        className={cn('dock-reopen chrome', dockHidden && 'is-visible')}
        aria-label="Show editor dock"
        title="Show dock"
        aria-hidden={!dockHidden}
        tabIndex={dockHidden ? 0 : -1}
        onClick={() => setDockHidden(false)}
      >
        <PanelBottomOpen className="size-4" aria-hidden="true" />
        <span>Show tools</span>
      </button>

      {/* Separate layer: floating sheets do not inherit the dock backdrop root. */}
      <div id="fleed-overlay-root" />

      <ShareDialog
        open={shareOpen}
        onOpenChange={setShareOpen}
        published={published}
        saving={publishing}
        onSaveAddress={publish}
      />
      <Walkthrough open={tourOpen} onClose={closeTour} />
    </div>
  )
}
