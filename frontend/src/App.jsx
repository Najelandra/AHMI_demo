import { useState, useEffect, useCallback } from 'react'
import { api } from './api.js'
import { stopSpeaking } from './utils/tts.js'
import ProfilePanel from './components/ProfilePanel.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import OnboardingPage from './pages/OnboardingPage.jsx'
import ProactivePage from './pages/ProactivePage.jsx'
import VoiceCommandsPage from './pages/VoiceCommandsPage.jsx'
import FeedbackPage from './pages/FeedbackPage.jsx'

const TABS = [
  { id: 'dashboard', label: '🏠 Dashboard' },
  { id: 'onboarding', label: '🎯 Onboarding' },
  { id: 'proactive', label: '💡 Proactive L3' },
  { id: 'voice', label: '🎙 Voice Commands' },
  { id: 'feedback', label: '📊 Feedback' },
]

export default function App() {
  const [page, setPage] = useState('dashboard')
  const [profile, setProfile] = useState(null)
  const [profileExists, setProfileExists] = useState(false)
  const [health, setHealth] = useState(null)
  const [ttsEnabled, setTtsEnabled] = useState(true)

  // Stop any speech when the user switches tabs
  const handleTabChange = (id) => { stopSpeaking(); setPage(id) }
  const toggleTts = () => { stopSpeaking(); setTtsEnabled((v) => !v) }

  const reloadProfile = useCallback(async () => {
    try {
      const data = await api.getProfile()
      setProfile(data.profile)
      setProfileExists(data.exists)
    } catch (e) {
      console.error('Profile load error', e)
    }
  }, [])

  const handleReset = async () => {
    if (!confirm('Delete the current driver profile?')) return
    await api.deleteProfile()
    await reloadProfile()
  }

  useEffect(() => {
    reloadProfile()
    api.health().then(setHealth).catch(() => setHealth({ status: 'error', groq_key_set: false }))
  }, [reloadProfile])

  const pageProps = { profile, profileExists, onProfileUpdated: reloadProfile, ttsEnabled }

  return (
    <div className="min-h-screen flex flex-col">
      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="bg-slate-900 border-b border-slate-800 px-5 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-3xl">🚗</span>
          <div>
            <h1 className="text-base font-bold text-white leading-tight">TrustDrive HMI</h1>
            <p className="text-[10px] text-slate-500 leading-tight">L3 Autonomous Driving Interface</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {/* TTS toggle */}
          <button
            onClick={toggleTts}
            title={ttsEnabled ? 'Mute voice' : 'Enable voice'}
            className={`text-lg transition-opacity ${ttsEnabled ? 'opacity-100' : 'opacity-30'}`}
          >
            🔊
          </button>
          {health && (
            <div
              className={`text-xs px-2.5 py-1 rounded-full border ${
                health.groq_key_set
                  ? 'bg-green-900/30 border-green-700/50 text-green-400'
                  : 'bg-red-900/30 border-red-700/50 text-red-400'
              }`}
            >
              {health.groq_key_set ? '● Groq connected' : '● Groq key missing'}
            </div>
          )}
        </div>
      </header>

      {/* ── Tab bar ────────────────────────────────────────────────────── */}
      <nav className="bg-slate-900 border-b border-slate-800 px-4 flex gap-0 overflow-x-auto scrollbar-hide">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => handleTabChange(t.id)}
            className={`px-4 py-3 text-sm font-medium whitespace-nowrap border-b-2 transition-colors ${
              page === t.id
                ? 'border-blue-500 text-blue-400'
                : 'border-transparent text-slate-500 hover:text-slate-200 hover:border-slate-600'
            }`}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {/* ── Body ───────────────────────────────────────────────────────── */}
      <div className="flex-1 flex gap-5 p-5 max-w-7xl mx-auto w-full">
        {/* Main content */}
        <main className="flex-1 min-w-0">
          {page === 'dashboard'  && <DashboardPage    {...pageProps} onNavigate={setPage} />}
          {page === 'onboarding' && <OnboardingPage   {...pageProps} />}
          {page === 'proactive'  && <ProactivePage    {...pageProps} />}
          {page === 'voice'      && <VoiceCommandsPage {...pageProps} />}
          {page === 'feedback'   && <FeedbackPage     {...pageProps} />}
        </main>

        {/* Profile sidebar (hidden on small screens) */}
        <aside className="w-60 flex-shrink-0 hidden lg:block">
          <ProfilePanel profile={profile} exists={profileExists} onReset={handleReset} />
        </aside>
      </div>
    </div>
  )
}
