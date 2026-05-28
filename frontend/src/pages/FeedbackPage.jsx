/**
 * FeedbackPage — post-drive feedback session.
 *
 * Similar to OnboardingPage but also shows satisfaction scores and
 * uses smaller profile adjustments (nudges instead of initial setup).
 */
import { useState, useEffect } from 'react'
import { api } from '../api.js'
import { speak, stopSpeaking } from '../utils/tts.js'
import AudioRecorder from '../components/AudioRecorder.jsx'

const P = { INTRO: 'intro', QUESTION: 'q', TX: 'tx', SCORING: 'sc', RESULT: 'res', SAVING: 'save', DONE: 'done', ERR: 'err' }

function SatisfactionBadge({ score }) {
  if (score == null) return <span className="text-slate-500 text-xs">N/A</span>
  const color = score >= 7 ? 'text-green-400' : score >= 4 ? 'text-yellow-400' : 'text-red-400'
  const bars = Math.round(score / 2)
  return (
    <div className="flex items-center gap-2">
      <span className={`font-bold text-lg ${color}`}>{score}/10</span>
      <div className="flex gap-0.5">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className={`w-2.5 h-4 rounded-sm ${i < bars ? (score >= 7 ? 'bg-green-500' : score >= 4 ? 'bg-yellow-500' : 'bg-red-500') : 'bg-slate-700'}`} />
        ))}
      </div>
    </div>
  )
}

function ChangeRow({ dim, c }) {
  const moved = c.after - c.before
  return (
    <div className="flex items-center gap-2 text-sm">
      <span className="w-36 text-slate-400 text-xs capitalize">{dim.replace(/_/g, ' ')}</span>
      <span className="font-mono text-slate-500 text-xs w-8 text-right">{c.before.toFixed(1)}</span>
      <div className="flex-1 relative h-1.5 bg-slate-700 rounded-full overflow-hidden">
        <div className="absolute h-full bg-slate-600 rounded-full" style={{ width: `${(c.before / 10) * 100}%` }} />
        <div
          className={`absolute h-full rounded-full ${moved >= 0 ? 'bg-green-500' : 'bg-red-500'}`}
          style={{
            left: `${(Math.min(c.before, c.after) / 10) * 100}%`,
            width: `${(Math.abs(moved) / 10) * 100}%`,
          }}
        />
      </div>
      <span className="font-mono text-xs w-8 text-white">{c.after.toFixed(1)}</span>
      <span className={`font-mono text-xs w-12 text-right ${moved >= 0 ? 'text-green-400' : 'text-red-400'}`}>
        {moved >= 0 ? '+' : ''}{moved.toFixed(2)}
      </span>
    </div>
  )
}

export default function FeedbackPage({ profile, profileExists, onProfileUpdated, ttsEnabled }) {
  const [bank, setBank] = useState(null)
  const [phase, setPhase] = useState(P.INTRO)
  const [idx, setIdx] = useState(0)
  const [sessionProfile, setSessionProfile] = useState(null)
  const [sessionId] = useState(`feedback_${Date.now()}`)
  const [transcript, setTranscript] = useState('')
  const [scoring, setScoring] = useState(null)
  const [changes, setChanges] = useState({})
  const [allResults, setAllResults] = useState([])
  const [error, setError] = useState(null)

  useEffect(() => {
    api.getFeedbackQuestions()
      .then(setBank)
      .catch((e) => { setError(e.message); setPhase(P.ERR) })
  }, [])

  // Speak the question whenever a new one appears
  useEffect(() => {
    if (phase === P.QUESTION && q && ttsEnabled) {
      speak(q.question)
    }
    return () => { if (phase === P.QUESTION) stopSpeaking() }
  }, [phase, idx, ttsEnabled]) // eslint-disable-line react-hooks/exhaustive-deps

  const questions = bank?.questions ?? []
  const q = questions[idx]

  const startSession = () => {
    // Start from the current saved profile (nudging, not rebuilding)
    setSessionProfile(JSON.parse(JSON.stringify(profile)))
    setIdx(0)
    setAllResults([])
    setTranscript('')
    setScoring(null)
    setChanges({})
    setPhase(P.QUESTION)
  }

  const handleAudio = async (blob) => {
    setPhase(P.TX)
    try {
      const { transcript: t } = await api.transcribe(blob, bank?.language ?? 'en')
      setTranscript(t)
      setPhase(P.SCORING)

      const res = await api.scoreFeedback({
        question: q.question,
        question_id: q.id,
        satisfaction_rubric: q.satisfaction_rubric,
        dimension_mappings: q.dimension_mappings ?? null,
        transcript: t,
        profile: sessionProfile,
        session_id: sessionId,
        max_adjustment: bank?.max_adjustment ?? 0.4,
      })
      setScoring(res.scoring)
      setChanges(res.changes)
      setSessionProfile(res.profile)
      setAllResults((prev) => [
        ...prev,
        { question: q, transcript: t, scoring: res.scoring, changes: res.changes },
      ])
      setPhase(P.RESULT)
    } catch (e) {
      setError(e.message)
      setPhase(P.ERR)
    }
  }

  const next = async () => {
    const nextIdx = idx + 1
    if (nextIdx >= questions.length) {
      setPhase(P.SAVING)
      try {
        await api.saveProfile(sessionProfile)
        await onProfileUpdated()
        setPhase(P.DONE)
      } catch (e) {
        setError(e.message)
        setPhase(P.ERR)
      }
    } else {
      setIdx(nextIdx)
      setTranscript('')
      setScoring(null)
      setChanges({})
      setPhase(P.QUESTION)
    }
  }

  const avgSat = allResults.length
    ? (allResults.map((r) => r.scoring?.satisfaction).filter((s) => s != null).reduce((a, b) => a + b, 0) /
        allResults.filter((r) => r.scoring?.satisfaction != null).length || null)
    : null

  const pct = questions.length ? ((idx + (phase === P.DONE ? 1 : 0)) / questions.length) * 100 : 0

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <h2 className="text-xl font-bold text-white">📊 Post-Drive Feedback</h2>
        {phase !== P.INTRO && phase !== P.DONE && (
          <span className="text-sm text-slate-500">Q{idx + 1} / {questions.length}</span>
        )}
      </div>

      {phase !== P.INTRO && (
        <div className="h-1 bg-slate-800 rounded-full mb-6 overflow-hidden">
          <div className="h-full bg-orange-500 rounded-full transition-all duration-500" style={{ width: `${pct}%` }} />
        </div>
      )}

      {/* ── INTRO ────────────────────────────────────────────────────────── */}
      {phase === P.INTRO && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6">
          {!bank ? (
            <div className="flex items-center gap-2 text-slate-400"><span className="animate-spin">⟳</span> Loading…</div>
          ) : !profileExists ? (
            <div className="text-amber-400 text-sm">
              ⚠ Run <strong>Onboarding</strong> first to create a profile.
            </div>
          ) : (
            <>
              <p className="text-slate-300 mb-2">
                Answer <strong>{questions.length} questions</strong> about your recent autonomous driving experience.
                Your responses will nudge your profile based on satisfaction and preferences.
              </p>
              <p className="text-slate-500 text-sm mb-5">
                This session uses smaller adjustments (±{bank.max_adjustment}) than onboarding.
              </p>
              <button
                onClick={startSession}
                className="px-6 py-2.5 bg-orange-600 hover:bg-orange-500 text-white rounded-lg font-semibold transition-colors"
              >
                Start Feedback Session →
              </button>
            </>
          )}
        </div>
      )}

      {/* ── QUESTION ─────────────────────────────────────────────────────── */}
      {phase === P.QUESTION && q && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6">
          <p className="text-[10px] uppercase tracking-widest text-orange-400 mb-2">Question {idx + 1}</p>
          <p className="text-white text-lg leading-snug mb-6">{q.question}</p>
          <AudioRecorder onRecordingComplete={handleAudio} label="Record your answer, then press Stop." />
        </div>
      )}

      {/* ── TRANSCRIBING ─────────────────────────────────────────────────── */}
      {phase === P.TX && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6 flex items-center gap-4">
          <span className="text-2xl animate-spin inline-block">⟳</span>
          <div>
            <p className="text-white font-medium">Transcribing…</p>
            <p className="text-slate-400 text-sm">Running Whisper locally</p>
          </div>
        </div>
      )}

      {/* ── SCORING ──────────────────────────────────────────────────────── */}
      {phase === P.SCORING && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6 space-y-3">
          <div className="flex items-center gap-4">
            <span className="text-2xl animate-spin inline-block">⟳</span>
            <p className="text-white font-medium">Scoring satisfaction and adjustments…</p>
          </div>
          <div className="bg-slate-700/40 rounded-lg px-4 py-2 text-sm text-slate-300 italic">"{transcript}"</div>
        </div>
      )}

      {/* ── RESULT ───────────────────────────────────────────────────────── */}
      {phase === P.RESULT && scoring && (
        <div className="space-y-4">
          <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-5">
            <p className="text-slate-500 text-xs mb-1">Your answer</p>
            <p className="text-slate-200 italic">"{transcript}"</p>
          </div>

          <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-5 space-y-4">
            {/* Satisfaction */}
            <div className="flex items-center justify-between">
              <p className="text-[10px] uppercase tracking-widest text-slate-500">Satisfaction</p>
              <SatisfactionBadge score={scoring.satisfaction} />
            </div>

            {/* Reasoning */}
            <div>
              <p className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Reasoning</p>
              <p className="text-slate-300 text-sm">💭 {scoring.reasoning}</p>
            </div>

            {/* Key phrases */}
            {scoring.key_phrases?.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {scoring.key_phrases.map((kp, i) => (
                  <span key={i} className="bg-slate-700 text-slate-300 text-xs px-2 py-0.5 rounded-full">"{kp}"</span>
                ))}
              </div>
            )}

            {/* Profile changes */}
            {Object.keys(changes).length > 0 ? (
              <div>
                <p className="text-[10px] uppercase tracking-widest text-slate-500 mb-2">Profile Adjustments</p>
                <div className="space-y-2">
                  {Object.entries(changes).map(([dim, c]) => <ChangeRow key={dim} dim={dim} c={c} />)}
                </div>
              </div>
            ) : (
              <p className="text-slate-600 text-sm">No profile changes.</p>
            )}
          </div>

          <button
            onClick={next}
            className="w-full py-3 bg-orange-600 hover:bg-orange-500 text-white rounded-xl font-semibold transition-colors"
          >
            {idx + 1 >= questions.length ? '✓ Save Updated Profile' : 'Next Question →'}
          </button>
        </div>
      )}

      {/* ── SAVING ───────────────────────────────────────────────────────── */}
      {phase === P.SAVING && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6 flex items-center gap-3 text-slate-400">
          <span className="animate-spin">⟳</span> Saving updated profile…
        </div>
      )}

      {/* ── DONE ─────────────────────────────────────────────────────────── */}
      {phase === P.DONE && (
        <div className="space-y-4">
          <div className="bg-slate-800 border border-green-500/30 rounded-xl p-8 text-center">
            <div className="text-5xl mb-3">✅</div>
            <h3 className="text-white text-lg font-bold mb-2">Profile Updated!</h3>
            {avgSat != null && (
              <div className="flex justify-center mb-3">
                <SatisfactionBadge score={Math.round(avgSat)} />
              </div>
            )}
            <p className="text-slate-400 text-sm mb-5">
              Average satisfaction: {avgSat != null ? avgSat.toFixed(1) : 'N/A'} — profile has been nudged accordingly.
            </p>
            <button
              onClick={() => setPhase(P.INTRO)}
              className="px-5 py-2 bg-slate-700 hover:bg-slate-600 text-white rounded-lg text-sm transition-colors"
            >
              Run Again
            </button>
          </div>

          {/* Results summary */}
          <div className="bg-slate-800 border border-slate-700/50 rounded-xl divide-y divide-slate-700/50">
            {allResults.map((r, i) => (
              <div key={i} className="p-4">
                <p className="text-slate-400 text-xs mb-1">Q{i + 1}: {r.question.question}</p>
                <p className="text-slate-300 text-sm italic mb-1">"{r.transcript}"</p>
                <div className="flex items-center gap-3">
                  <SatisfactionBadge score={r.scoring?.satisfaction} />
                  {Object.keys(r.changes).length > 0 && (
                    <span className="text-xs text-slate-500">{Object.keys(r.changes).length} dim(s) changed</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ── ERROR ────────────────────────────────────────────────────────── */}
      {phase === P.ERR && (
        <div className="bg-red-900/20 border border-red-500/30 rounded-xl p-6">
          <p className="text-red-400 font-semibold mb-1">Error</p>
          <p className="text-red-300/80 text-sm">{error}</p>
          <button
            onClick={() => { setPhase(P.INTRO); setError(null) }}
            className="mt-4 px-4 py-2 bg-slate-700 hover:bg-slate-600 text-white rounded-lg text-sm transition-colors"
          >
            Back to Start
          </button>
        </div>
      )}
    </div>
  )
}
