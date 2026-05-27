/**
 * AudioRecorder — browser microphone recorder.
 *
 * Props:
 *   onRecordingComplete(blob)  called with the audio Blob when the user stops
 *   disabled                   greys out the record button
 *   label                      optional hint text shown above the button
 */
import { useRef, useState, useEffect } from 'react'

const fmt = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

export default function AudioRecorder({ onRecordingComplete, disabled = false, label }) {
  const [status, setStatus] = useState('idle') // idle | requesting | recording | done | error
  const [seconds, setSeconds] = useState(0)
  const [audioUrl, setAudioUrl] = useState(null)
  const [errorMsg, setErrorMsg] = useState(null)

  const mediaRecorderRef = useRef(null)
  const chunksRef = useRef([])
  const timerRef = useRef(null)
  const streamRef = useRef(null)

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      clearInterval(timerRef.current)
      streamRef.current?.getTracks().forEach((t) => t.stop())
      if (audioUrl) URL.revokeObjectURL(audioUrl)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const startRecording = async () => {
    setErrorMsg(null)
    setStatus('requesting')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false })
      streamRef.current = stream
      chunksRef.current = []

      // Pick best supported MIME type
      const mimeType = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']
        .find((t) => MediaRecorder.isTypeSupported(t)) ?? ''

      const mr = new MediaRecorder(stream, mimeType ? { mimeType } : {})
      mediaRecorderRef.current = mr

      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }

      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(chunksRef.current, { type: mimeType || 'audio/webm' })
        const url = URL.createObjectURL(blob)
        setAudioUrl(url)
        setStatus('done')
        onRecordingComplete?.(blob)
      }

      mr.start(100) // chunk every 100 ms
      setSeconds(0)
      setStatus('recording')
      timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000)
    } catch (err) {
      setErrorMsg(err.message ?? 'Could not access microphone.')
      setStatus('error')
    }
  }

  const stopRecording = () => {
    clearInterval(timerRef.current)
    mediaRecorderRef.current?.stop()
  }

  const reset = () => {
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    setStatus('idle')
    setSeconds(0)
    setAudioUrl(null)
    setErrorMsg(null)
    chunksRef.current = []
  }

  return (
    <div className="flex flex-col items-center gap-3 py-2">
      {label && <p className="text-slate-400 text-sm">{label}</p>}

      {/* IDLE */}
      {status === 'idle' && (
        <button
          onClick={startRecording}
          disabled={disabled}
          className="flex items-center gap-2 px-8 py-3 rounded-full bg-blue-600 hover:bg-blue-500
                     disabled:opacity-40 disabled:cursor-not-allowed text-white font-semibold
                     transition-colors shadow-lg shadow-blue-900/40"
        >
          <span className="text-xl">🎤</span>
          Start Recording
        </button>
      )}

      {/* REQUESTING MIC */}
      {status === 'requesting' && (
        <div className="flex items-center gap-2 text-slate-400 text-sm">
          <span className="inline-block animate-spin">⟳</span>
          Requesting microphone access…
        </div>
      )}

      {/* RECORDING */}
      {status === 'recording' && (
        <div className="flex flex-col items-center gap-3">
          {/* Pulsing indicator */}
          <div className="flex items-center gap-2 text-red-400 font-mono text-sm">
            <span className="relative flex h-3 w-3">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-3 w-3 bg-red-500" />
            </span>
            REC {fmt(seconds)}
          </div>
          <button
            onClick={stopRecording}
            className="flex items-center gap-2 px-8 py-3 rounded-full bg-red-600 hover:bg-red-500
                       text-white font-semibold transition-colors shadow-lg shadow-red-900/40"
          >
            <span>⏹</span>
            Stop Recording
          </button>
        </div>
      )}

      {/* DONE */}
      {status === 'done' && (
        <div className="flex flex-col items-center gap-2 w-full max-w-sm">
          <div className="flex items-center gap-1.5 text-green-400 text-sm font-medium">
            <span>✓</span> Recorded ({fmt(seconds)})
          </div>
          {audioUrl && (
            <audio controls src={audioUrl} className="w-full rounded-lg" />
          )}
          <button
            onClick={reset}
            className="text-xs text-slate-500 hover:text-slate-300 underline"
          >
            Re-record
          </button>
        </div>
      )}

      {/* ERROR */}
      {status === 'error' && (
        <div className="flex flex-col items-center gap-2">
          <div className="text-sm text-red-400 bg-red-900/20 border border-red-500/30 rounded-lg px-4 py-2">
            ⚠ {errorMsg}
          </div>
          <button
            onClick={reset}
            className="text-xs text-slate-400 hover:text-slate-200 underline"
          >
            Try again
          </button>
        </div>
      )}
    </div>
  )
}
