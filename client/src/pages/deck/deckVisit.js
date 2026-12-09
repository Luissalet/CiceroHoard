export function lastSlide(deckId) {
  try {
    return window.localStorage.getItem(`cicero-last-slide:${deckId}`);
  } catch {
    return null;
  }
}

export function rememberSlide(deckId, slideId) {
  try {
    window.localStorage.setItem(`cicero-last-slide:${deckId}`, slideId);
  } catch {
    // The editor remains usable when browser storage is unavailable.
  }
}
