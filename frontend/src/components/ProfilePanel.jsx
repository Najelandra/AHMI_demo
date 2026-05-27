/**
 * ProfilePanel — always-visible sidebar showing the 5 driver dimensions.
 */

const DIMENSIONS = [
  { id: 'speed_preference', name: 'Driving Speed',   low: 'calm',     high: 'brisk'    },
  { id: 'eco_vs_flow',      name: 'Driving Style',   low: 'smooth',   high: 'decisive' },
  { id: 'anticipation',     name: 'Heads-up Timing', low: 'last-min', high: 'early'    },
  { id: 'tor_firmness',     name: 'Takeover Pacing', low: 'gentle',   high: 'urgent'   },
  { id: 'hmi_verbosity',    name: 'Info Detail',     low: 'minimal',  high: 'rich'     },
]

function barColor(value) {
  if (value < 3.5) return 'bg-blue-500'
  if (value > 6.5) return 'bg-orange-500'
  return 'bg-emerald-500'
}

function DimBar({ dim, value }) {
  const pct = (value / 10) * 100
  return (
    <div className="mb-3 last:mb-0">
      <div className="flex justify-between items-baseline mb-1">
        <span className="text-xs text-slate-300 font-medium">{dim.name}</span>
        <span className="text-xs font-mono text-slate-400">{value.toFixed(1)}</span>
      </div>
      <div className="relative h-2 bg-slate-700 rounded-full overflow-hidden">
        {/* Center tick */}
        <div className="absolute top-0 bottom-0 left-1/2 w-px bg-slate-500 z-10 -translate-x-px" />
        {/* Value fill */}
        <div
          className={`h-full rounded-full transition-all duration-700 ${barColor(value)}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <div className="flex justify-between mt-0.5">
        <span className="text-[9px] text-slate-600">{dim.low}</span>
        <span className="text-[9px] text-slate-600">{dim.high}</span>
      </div>
    </div>
  )
}

export default function ProfilePanel({ profile, exists, onReset }) {
  const dims = profile?.dimensions ?? {}

  return (
    <div className="bg-slate-800/80 border border-slate-700/50 rounded-xl p-4 sticky top-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-1.5">
          <span>👤</span> Driver Profile
        </h3>
        {exists && onReset && (
          <button
            onClick={onReset}
            className="text-[10px] text-slate-500 hover:text-red-400 transition-colors"
            title="Reset profile"
          >
            reset
          </button>
        )}
      </div>

      {!exists ? (
        <div className="text-center py-8 text-slate-600">
          <div className="text-3xl mb-2">🔲</div>
          <p className="text-sm">No profile yet.</p>
          <p className="text-xs mt-1">Run Onboarding first.</p>
        </div>
      ) : (
        <>
          {DIMENSIONS.map((d) => (
            <DimBar key={d.id} dim={d} value={dims[d.id] ?? 5} />
          ))}
          <div className="mt-3 pt-3 border-t border-slate-700/50">
            <div className="text-[9px] text-slate-600">
              {profile?.history?.length ?? 0} events · last updated{' '}
              {profile?.updated_at?.slice(0, 10) ?? '?'}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
