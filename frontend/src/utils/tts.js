/**
 * Browser TTS via the Web Speech API (SpeechSynthesis).
 * Works in all modern browsers without any backend or API key.
 */

export function speak(text, lang = 'en-US') {
  if (!window.speechSynthesis) return
  window.speechSynthesis.cancel() // stop anything already playing

  const utter = new SpeechSynthesisUtterance(text)
  utter.lang = lang
  utter.rate = 0.95
  utter.pitch = 1.0

  // Voices may not be loaded yet on first call (browser quirk)
  const doSpeak = () => window.speechSynthesis.speak(utter)
  if (window.speechSynthesis.getVoices().length > 0) {
    doSpeak()
  } else {
    window.speechSynthesis.onvoiceschanged = () => {
      window.speechSynthesis.onvoiceschanged = null
      doSpeak()
    }
  }
}

export function stopSpeaking() {
  window.speechSynthesis?.cancel()
}
