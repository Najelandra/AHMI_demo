/**
 * VoiceCommandsPage — multi-turn in-drive voice command loop.
 *
 * Each turn: record → transcribe → classify intent → show confirmation.
 * Loop ends when intent == stop_session.
 */
import { useState, useEffect, useRef } from 'react'
import { api } from '../api.js'
import AudioRecorder from '../components/AudioRecorder.jsx'

const INTENT_ICONS = {
  music_play:        '▶',
  music_pause:       '⏸',
  music_next:        '⏭',
  music_previous:    '⏮',
  volume_up:         '🔊',
  volume_down:       '🔉',
  climate_temp_up:   '🌡↑',
  climate_temp_down: '🌡↓',
  climate_set:       '🌡',
  navigation_home:   '🏠',
  navigation_query:  '🗺',
  system_query:      '🤖',
  stop_session:      '🛑',
  unknown:           '❓',
}

const CONFIDENCE_COLOR = { high: 'text-green-400', medium: 'text-yellow-400', low: 'text-red-400' }

function TurnCard({ turn }) {
  return (
    <div className="bg-slate-800/60 border border-slate-700/40 rounded-xl p-4 space-y-2">
      <div className="flex items-start justify-between gap-2">
        <span className="text-slate-500 text-xs font-mono">Turn {turn.turn}</span>
        <div className="flex items-center gap-1.5">
          <span className="text-lg">{INTENT_ICONS[turn.intent_id] ?? '❓'}</span>
          <span className="text-slate-300 text-xs font-medium">{turn.intent_id}</span>
          <span className={`text-[10px] font-mono ${CONFIDENCE_COLOR[turn.confidence] ?? 'text-slate-400'}`}>
            ({turn.confidence})
          </span>
        </div>
      </div>
      <p className="text-slate-400 text-sm italic">"{turn.transcript}"</p>
      <div className="bg-blue-900/20 border border-blue-700/30 rounded-lg px-3 py-2">
        <p className="text-blue-300 text-sm">🚗 {turn.confirmation}</p>
      </div>
      {turn.reasoning && (
        <p className="text-slate-600 text-xs">💭 {turn.reasoning}</p>
      )}
    </div>
  )
}

export default function VoiceCommandsPage() {
  const [intents, setIntents] = useState([])
  const [sessionActive, setSessionActive] = useState(false)
  const [phase, setPhase] = useState('idle') // idle | tx | classifying | result | stopped
  const [turns, setTurns] = useState([])
  const [currentTranscript, setCurrentTranscript] = useState('')
  const [currentResult, setCurrentResult] = useState(null)
  const [error, setError] = useState(null)
  const [showIntents, setShowIntents] = useState(false)
  const turnCounter = useRef(0)
  const logRef = useRef(null)

  useEffect(() => {
    api.getVoiceIntents()
      .then((d) => setIntents(d.intents ?? []))
      .catch((e) => setError(e.message))
  }, [])

  // Auto-scroll to bottom of log
  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: 'smooth' })
  }, [turns])

  const startSession = () => {
    setTurns([])
    turnCounter.current = 0
    setSessionActive(true)
    setPhase('idle')
    setError(null)
  }

  const stopSession = () => {
    setSessionActive(false)
    setPhase('stopped')
  }

  const handleAudio = async (blob) => {
    setPhase('tx')
    setCurrentTranscript('')
    setCurrentResult(null)
    try {
      const { transcript } = await api.transcribe(blob)
      setCurrentTranscript(transcript)
      setPhase('classifying')

      const res = await api.classifyIntent(transcript)
      setCurrentResult(res)

      const turn = {
        turn: ++turnCounter.current,
        transcript,
        intent_id: res.intent_result?.intent_id ?? 'unknown',
        confidence: res.intent_result?.confidence ?? '?',
        reasoning: res.intent_result?.reasoning ?? '',
        confirmation: res.confirmation ?? '',
        parameters: res.intent_result?.parameters ?? {},
      }
      setTurns((prev) => [...prev, turn])
      setPhase('result')

      if (turn.intent_id === 'stop_session') {
        setTimeout(stopSession, 1200)
      }
    } catch (e) {
      setError(e.message)
      setPhase('idle')
    }
  }

  const readyForNext = phase === 'idle' || phase === 'result'

  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <h2 className="text-xl font-bold text-white">🎙 Voice Commands</h2>
        {sessionActive && (
          <button
            onClick={stopSession}
            className="text-xs text-red-400 hover:text-red-300 border border-red-500/30 px-3 py-1 rounded-full transition-colors"
          >
            End Session
          </button>
        )}
      </div>
      <p className="text-slate-400 text-sm mb-4">
        Speak natural commands during autonomous driving — music, climate, navigation, or ask the car a question.
      </p>

      {/* Intent catalog (collapsible) */}
      <div className="mb-4">
        <button
          onClick={() => setShowIntents((v) => !v)}
          className="text-xs text-slate-500 hover:text-slate-300 flex items-center gap-1 transition-colors"
        >
          <span>{showIntents ? '▼' : '▶'}</span>
          {intents.length - 1} available intents
        </button>
        {showIntents && (
          <div className="mt-2 bg-slate-800/60 border border-slate-700/40 rounded-xl p-3 grid grid-cols-2 gap-1">
            {intents.filter((i) => i.id !== 'unknown').map((i) => (
              <div key={i.id} className="flex items-center gap-1.5 text-xs text-slate-400">
                <span>{INTENT_ICONS[i.id] ?? '·'}</span>
                <span>{i.description}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ── NOT STARTED ──────────────────────────────────────────────────── */}
      {!sessionActive && phase !== 'stopped' && (
        <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-6 text-center">
          <div className="text-4xl mb-3">🎙</div>
          <p className="text-slate-400 text-sm mb-5">
            Start a session and issue voice commands one at a time.
            Say "stop" or "that's all" to end.
          </p>
          <button
            onClick={startSession}
            className="px-8 py-3 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl font-semibold transition-colors shadow-lg shadow-emerald-900/30"
          >
            Start Voice Session
          </button>
        </div>
      )}

      {/* ── ACTIVE SESSION ───────────────────────────────────────────────── */}
      {sessionActive && (
        <div className="space-y-4">
          {/* Turn log */}
          {turns.length > 0 && (
            <div ref={logRef} className="space-y-3 max-h-72 overflow-y-auto pr-1 scrollbar-hide">
              {turns.map((t) => <TurnCard key={t.turn} turn={t} />)}
            </div>
          )}

          {/* Current phase feedback */}
          {phase === 'tx' && (
            <div className="bg-slate-800 border border-slate-700/40 rounded-xl p-4 flex items-center gap-3 text-slate-400">
              <span className="animate-spin">⟳</span> Transcribing…
            </div>
          )}
          {phase === 'classifying' && (
            <div className="bg-slate-800 border border-slate-700/40 rounded-xl p-4 space-y-2">
              <div className="flex items-center gap-2 text-slate-400">
                <span className="animate-spin">⟳</span> Classifying intent…
              </div>
              {currentTranscript && (
                <p className="text-slate-400 text-sm italic">"{currentTranscript}"</p>
              )}
            </div>
          )}

          {/* Record next command */}
          {readyForNext && (
            <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-5">
              <p className="text-slate-400 text-sm mb-3 text-center">
                {turns.length === 0 ? 'Issue your first command.' : 'Issue your next command.'}
              </p>
              <AudioRecorder
                key={turns.length} // remount after each turn to reset state
                onRecordingComplete={handleAudio}
              />
            </div>
          )}
        </div>
      )}

      {/* ── SESSION ENDED ────────────────────────────────────────────────── */}
      {phase === 'stopped' && (
        <div className="space-y-4">
          {turns.length > 0 && (
            <div className="space-y-3 max-h-80 overflow-y-auto pr-1 scrollbar-hide">
              {turns.map((t) => <TurnCard key={t.turn} turn={t} />)}
            </div>
          )}
          <div className="bg-slate-800 border border-slate-700/50 rounded-xl p-5 text-center">
            <p className="text-white font-semibold mb-1">Session complete</p>
            <p className="text-slate-400 text-sm mb-4">{turns.length} command{turns.length !== 1 ? 's' : ''} processed.</p>
            <button
              onClick={startSession}
              className="px-6 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-sm font-semibold transition-colors"
            >
              Start New Session
            </button>
          </div>
        </div>
      )}

      {/* Error banner */}
      {error && (
        <div className="mt-3 bg-red-900/20 border border-red-500/30 rounded-lg px-4 py-3 text-sm text-red-400">
          ⚠ {error}
        </div>
      )}
    </div>
  )
}
