/**
 * Dashboard — landing page with quick-nav cards and profile summary.
 */

const CARDS = [
  {
    id: 'onboarding',
    icon: '🎯',
    title: 'Onboarding',
    desc: 'Set up your driving profile with a short voice questionnaire.',
    border: 'border-blue-500/40 hover:border-blue-400',
    glow: 'hover:shadow-blue-900/30',
  },
  {
    id: 'proactive',
    icon: '💡',
    title: 'Proactive L3 Suggestion',
    desc: 'Get a personalised popup recommending autonomous mode.',
    border: 'border-purple-500/40 hover:border-purple-400',
    glow: 'hover:shadow-purple-900/30',
  },
  {
    id: 'voice',
    icon: '🎙',
    title: 'Voice Commands',
    desc: 'Control music, climate and navigation with your voice.',
    border: 'border-emerald-500/40 hover:border-emerald-400',
    glow: 'hover:shadow-emerald-900/30',
  },
  {
    id: 'feedback',
    icon: '📊',
    title: 'Post-Drive Feedback',
    desc: 'Rate your autonomous driving session and adapt your profile.',
    border: 'border-orange-500/40 hover:border-orange-400',
    glow: 'hover:shadow-orange-900/30',
  },
]

const DIMS = [
  { id: 'speed_preference', name: 'Driving Speed',   low: 'calm',     high: 'brisk'    },
  { id: 'eco_vs_flow',      name: 'Driving Style',   low: 'smooth',   high: 'decisive' },
  { id: 'anticipation',     name: 'Heads-up Timing', low: 'last-min', high: 'early'    },
  { id: 'tor_firmness',     name: 'Takeover Pacing', low: 'gentle',   high: 'urgent'   },
  { id: 'hmi_verbosity',    name: 'Info Detail',     low: 'minimal',  high: 'rich'     },
]

export default function DashboardPage({ profile, profileExists, onNavigate }) {
  const dims = profile?.dimensions ?? {}

  return (
    <div>
      <h2 className="text-xl font-bold text-white mb-1">Dashboard</h2>
      <p className="text-slate-400 text-sm mb-6">
        TrustDrive learns your driving preferences through conversation and adapts the L3 experience over time.
      </p>

      {/* No-profile warning */}
      {!profileExists && (
        <div className="mb-5 bg-amber-900/20 border border-amber-500/30 rounded-xl p-4 flex gap-3 items-start">
          <span className="text-amber-400 text-xl mt-0.5">⚠</span>
          <div>
            <p className="text-amber-300 font-medium text-sm">No profile found</p>
            <p className="text-amber-400/70 text-xs mt-0.5">
              Start with <strong>Onboarding</strong> to create your driving preferences profile.
            </p>
          </div>
        </div>
      )}

      {/* Navigation cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">
        {CARDS.map((c) => (
          <button
            key={c.id}
            onClick={() => onNavigate(c.id)}
            className={`text-left p-5 rounded-xl bg-slate-800/80 border ${c.border}
                        transition-all shadow-lg ${c.glow} hover:shadow-xl`}
          >
            <div className="text-3xl mb-2">{c.icon}</div>
            <h3 className="text-white font-semibold mb-1">{c.title}</h3>
            <p className="text-slate-400 text-sm leading-snug">{c.desc}</p>
          </button>
        ))}
      </div>

      {/* Profile snapshot (visible on small screens where sidebar is hidden) */}
      {profileExists && (
        <div className="lg:hidden bg-slate-800 border border-slate-700/50 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-slate-300 mb-3">Current Profile Snapshot</h3>
          <div className="space-y-2.5">
            {DIMS.map((d) => {
              const v = dims[d.id] ?? 5
              return (
                <div key={d.id}>
                  <div className="flex justify-between text-xs text-slate-400 mb-1">
                    <span>{d.name}</span>
                    <span className="font-mono">{v.toFixed(1)}/10</span>
                  </div>
                  <div className="relative h-1.5 bg-slate-700 rounded-full overflow-hidden">
                    <div className="absolute top-0 bottom-0 left-1/2 w-px bg-slate-500 z-10 -translate-x-px" />
                    <div
                      className="h-full bg-blue-500 rounded-full"
                      style={{ width: `${(v / 10) * 100}%` }}
                    />
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
