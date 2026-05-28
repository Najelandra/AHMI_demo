/**
 * ProactivePage — simulates an in-car L3 autonomous mode suggestion popup.
 *
 * Flow: idle → loading suggestion → popup shown → record response → transcribing → classifying → result
 */
import { useState, useEffect } from 'react'
import { api } from '../api.js'
import { speak, stopSpeaking } from '../utils/tts.js'
import AudioRecorder from '../components/AudioRecorder.jsx'

const P = { IDLE: 'idle', LOADING: 'load', POPUP: 'popup', RECORDING: 'rec', TX: 'tx', CLASSIFYING: 'cl', RESULT: 'res', ERR: 'err' }

const DECISION_STYLE = {
  yes:     { bg: 'bg-green-900/30',  border: 'border-green-500/40',  text: 'text-green-400',  icon: '✅', label: 'ACTIVATED — Autonomous Mode On' },
  no:      { bg: 'bg-slate-800',      border: 'border-slate-600/40',  text: 'text-slate-300',  icon: '🤚', label: 'Declined — staying in manual mode' },
  unclear: { bg: 'bg-amber-900/20',  border: 'border-amber-500/30',  text: 'text-amber-400',  icon: '❓', label: 'Unclear — staying in manual mode' },
}

export default function ProactivePage({ profileExists, ttsEnabled }) {
  const [phase, setPhase] = useState(P.IDLE)
  const [suggestion, setSuggestion] = useState(null)

  // Speak the popup text when it appears
  useEffect(() => {
    if (phase === P.POPUP && suggestion?.spoken_text && ttsEnabled) {
      speak(suggestion.spoken_text)
    }
    return () => { if (phase === P.POPUP) stopSpeaking() }
  }, [phase, suggestion, ttsEnabled]) // eslint-disable-line react-hooks/exhaustive-deps
  const [transcript, setTranscript] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const loadSuggestion = async () => {
    setPhase(P.LOADING)
    setError(null)
    try {
      const data = await api.getProactiveSuggestion()
      setSuggestion(data)
      setPhase(P.POPUP)
    } catch (e) {
      setError(e.message)
      setPhase(P.ERR)
    }
  }

  const handleAudio = async (blob) => {
    setPhase(P.TX)
    try {
      const { transcript: t } = await api.transcribe(blob)
      setTranscript(t)
      setPhase(P.CLASSIFYING)
      const res = await api.classifyYesNo(t)
      setResult(res)
      setPhase(P.RESULT)
    } catch (e) {
      setError(e.message)
      setPhase(P.ERR)
    }
  }

  const reset = () => {
    setPhase(P.IDLE)
    setSuggestion(null)
    setTranscript('')
    setResult(null)
    setError(null)
  }

  const ds = result ? (DECISION_STYLE[result.decision] ?? DECISION_STYLE.unclear) : null

  return (
    <div>
      <h2 className="text-xl font-bold text-white mb-1">💡 Proactive L3 Suggestion</h2>
      <p className="text-slate-400 text-sm mb-6">
        Simulates the in-car popup that suggests activating autonomous mode, personalised from your driver profile.
      </p>

      {/* ── IDLE ─────────────────────────────────────────────────────────── */}
      {phase === P.IDLE && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6 text-center">
          {!profileExists ? (
            <div className="text-amber-400 text-sm">
              ⚠ Run <strong>Onboarding</strong> first to create a profile.
            </div>
          ) : (
            <>
              <p className="text-slate-400 text-sm mb-5">
                Click below to simulate the popup you would see on the highway.
              </p>
              <button
                onClick={loadSuggestion}
                className="px-8 py-3 bg-purple-600 hover:bg-purple-500 text-white rounded-xl font-semibold transition-colors shadow-lg shadow-purple-900/40"
              >
                Show L3 Suggestion Popup
              </button>
            </>
          )}
        </div>
      )}

      {/* ── LOADING ──────────────────────────────────────────────────────── */}
      {phase === P.LOADING && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6 flex items-center gap-3 text-slate-400">
          <span className="animate-spin text-xl">⟳</span>
          Computing personalised benefits from your profile…
        </div>
      )}

      {/* ── POPUP ────────────────────────────────────────────────────────── */}
      {phase === P.POPUP && suggestion && (
        <div className="space-y-4">
          {/* Simulated car dashboard tint */}
          <div className="relative bg-gradient-to-b from-slate-900 to-slate-800 border border-blue-500/30 rounded-2xl p-6 shadow-xl shadow-blue-900/20">
            {/* HUD badge */}
            <div className="flex items-center gap-2 mb-4">
              <span className="w-2.5 h-2.5 rounded-full bg-blue-400 animate-pulse" />
              <span className="text-blue-400 text-xs font-semibold uppercase tracking-widest">L3 Autonomous Mode Available</span>
            </div>

            {/* Popup text */}
            <div className="bg-slate-900/60 border border-blue-500/20 rounded-xl p-4 mb-5">
              <p className="text-white text-sm leading-relaxed whitespace-pre-line">{suggestion.popup_text}</p>
            </div>

            {/* Benefits badges */}
            {suggestion.all_benefits && (
              <div className="flex flex-wrap gap-2 mb-5">
                {Object.entries(suggestion.all_benefits).map(([id, b]) => (
                  <span key={id} className="bg-blue-900/40 border border-blue-700/40 text-blue-300 text-[11px] px-2.5 py-1 rounded-full">
                    {id === 'time_saved'   && `⏱ ${b.value} min/month`}
                    {id === 'free_time'    && `🕐 ${(b.value / 60).toFixed(1)} h/month`}
                    {id === 'money_saved'  && `💰 €${b.value}/month`}
                    {id === 'fatigue'      && `🧠 −${b.value}% fatigue`}
                    {id === 'safety'       && `🛡 −${b.value}% accident risk`}
                  </span>
                ))}
              </div>
            )}

            <p className="text-slate-400 text-sm mb-2">
              Respond verbally: <em>"Yes, activate it"</em> or <em>"No, not now"</em>
            </p>
            <AudioRecorder onRecordingComplete={handleAudio} />
          </div>
        </div>
      )}

      {/* ── TRANSCRIBING / CLASSIFYING ──────────────────────────────────── */}
      {(phase === P.TX || phase === P.CLASSIFYING) && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6 space-y-3">
          <div className="flex items-center gap-3 text-slate-400">
            <span className="animate-spin text-xl">⟳</span>
            <p className="text-white">
              {phase === P.TX ? 'Transcribing your response…' : 'Classifying yes / no…'}
            </p>
          </div>
          {transcript && (
            <div className="bg-slate-700/40 rounded-lg px-4 py-2 text-sm text-slate-300 italic">
              "{transcript}"
            </div>
          )}
        </div>
      )}

      {/* ── RESULT ───────────────────────────────────────────────────────── */}
      {phase === P.RESULT && result && ds && (
        <div className="space-y-4">
          <div className={`${ds.bg} border ${ds.border} rounded-xl p-6 text-center`}>
            <div className="text-4xl mb-2">{ds.icon}</div>
            <p className={`font-bold text-lg ${ds.text}`}>{ds.label}</p>
            {result.reason && (
              <p className="text-slate-400 text-sm mt-2">Reason: {result.reason}</p>
            )}
          </div>
          <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-4 text-sm">
            <p className="text-slate-500 mb-1">Driver said:</p>
            <p className="text-slate-300 italic">"{transcript}"</p>
          </div>
          <div className="flex gap-3">
            <button
              onClick={loadSuggestion}
              className="flex-1 py-2.5 bg-purple-700 hover:bg-purple-600 text-white rounded-xl text-sm font-medium transition-colors"
            >
              Show Another Suggestion
            </button>
            <button
              onClick={reset}
              className="px-5 py-2.5 bg-slate-700 hover:bg-slate-600 text-white rounded-xl text-sm font-medium transition-colors"
            >
              Reset
            </button>
          </div>
        </div>
      )}

      {/* ── ERROR ────────────────────────────────────────────────────────── */}
      {phase === P.ERR && (
        <div className="bg-red-900/20 border border-red-500/30 rounded-xl p-6">
          <p className="text-red-400 font-semibold mb-1">Error</p>
          <p className="text-red-300/80 text-sm">{error}</p>
          <button
            onClick={reset}
            className="mt-4 px-4 py-2 bg-slate-700 hover:bg-slate-600 text-white rounded-lg text-sm transition-colors"
          >
            Try Again
          </button>
        </div>
      )}
    </div>
  )
}
