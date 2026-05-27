/**
 * TrustDrive API client.
 * All calls go to /api/* which Vite proxies to http://localhost:8000/api/*
 */

const BASE = '/api'

async function req(method, path, body = null, isFormData = false) {
  const opts = { method }
  if (body && isFormData) {
    opts.body = body // FormData — browser sets Content-Type automatically
  } else if (body) {
    opts.headers = { 'Content-Type': 'application/json' }
    opts.body = JSON.stringify(body)
  }
  const res = await fetch(BASE + path, opts)
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status} ${res.statusText}` }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  // Health
  health: () => req('GET', '/health'),

  // Profile
  getProfile: () => req('GET', '/profile'),
  deleteProfile: () => req('DELETE', '/profile'),
  saveProfile: (profile) => req('POST', '/profile/save', { profile }),

  // Transcription (audio blob → text)
  transcribe: (audioBlob, language = 'en', whisperModel = 'base') => {
    const fd = new FormData()
    fd.append('audio', audioBlob, 'recording.webm')
    fd.append('language', language)
    fd.append('whisper_model', whisperModel)
    return req('POST', '/transcribe', fd, true)
  },

  // Onboarding
  getOnboardingQuestions: () => req('GET', '/onboarding/questions'),
  scoreOnboarding: (data) => req('POST', '/onboarding/score', data),

  // Proactive suggestion
  getProactiveSuggestion: () => req('GET', '/proactive/suggest'),
  classifyYesNo: (transcript) => req('POST', '/proactive/classify', { transcript }),

  // Post-drive feedback
  getFeedbackQuestions: () => req('GET', '/feedback/questions'),
  scoreFeedback: (data) => req('POST', '/feedback/score', data),

  // Voice commands
  getVoiceIntents: () => req('GET', '/voice/intents'),
  classifyIntent: (transcript) => req('POST', '/voice/classify', { transcript }),
}
