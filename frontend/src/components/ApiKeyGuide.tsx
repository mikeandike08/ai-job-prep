import { useState } from 'react'
import { Link } from 'react-router'

// Official Claude Console pages (see platform.claude.com/docs/en/get-api-key).
export const CONSOLE_URL = 'https://platform.claude.com/'
export const KEYS_URL = 'https://platform.claude.com/settings/keys'
export const BILLING_URL = 'https://platform.claude.com/settings/billing'

function External({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noreferrer">
      {children}
      <span className="visually-hidden"> (opens in a new tab)</span>
    </a>
  )
}

/** Step-by-step: Claude Console account → prepaid credits → API key → paste it here. */
export function ApiKeySteps({ inSettings = false }: { inSettings?: boolean }) {
  return (
    <ol className="key-steps small">
      <li>
        <strong>Create a Claude Console account</strong> at{' '}
        <External href={CONSOLE_URL}>platform.claude.com</External>. It’s separate from a Claude
        chat subscription (Pro or Max doesn’t include API access).
      </li>
      <li>
        <strong>Add pay-as-you-go credits</strong> on the{' '}
        <External href={BILLING_URL}>Billing page</External>: click <em>Buy credits</em> and add a
        card. A mock interview usually costs $0.02–$0.50, so $5–$10 goes a long way. You only pay
        for what you use; nothing renews unless you turn on auto-reload.
      </li>
      <li>
        <strong>Create a key</strong> on the <External href={KEYS_URL}>API keys page</External>:{' '}
        <em>Create key</em>, give it a name, then copy it. It starts with <code>sk-ant-</code> and
        is shown only once.
      </li>
      <li>
        <strong>Paste it {inSettings ? 'below' : <>in <Link to="/settings">Settings</Link></>}</strong>.
        Tip: set a monthly budget in <Link to="/costs">Costs</Link> so you’re never surprised.
      </li>
    </ol>
  )
}

/** A "Get a key" button plus an expandable how-to, for people new to the Claude API. */
export function ApiKeyHelp({ inSettings = false }: { inSettings?: boolean }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="key-help">
      <div className="row center">
        <a className="button secondary" href={KEYS_URL} target="_blank" rel="noreferrer">
          Get a Claude API key <span aria-hidden>↗</span>
          <span className="visually-hidden"> (opens in a new tab)</span>
        </a>
        <button
          type="button"
          className="link small"
          aria-expanded={open}
          aria-controls="key-steps"
          onClick={() => setOpen((o) => !o)}
        >
          {open ? 'Hide the steps' : 'New to this? How to set up pay-as-you-go'}
        </button>
      </div>
      {open && (
        <div id="key-steps" className="key-steps-box">
          <ApiKeySteps inSettings={inSettings} />
        </div>
      )}
    </div>
  )
}
