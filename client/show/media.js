// Playing a video or a sound when the presenter says so. A browser may refuse the first time (nobody has clicked on that
// window yet): the refusal is shown with a button, and a refusal that arrives late, after the talk moved on, is not.
export function mediaPlayer({ isCurrent, refuse, clear }) {
  let attempt = 0, waiting = null;
  const forget = () => { attempt += 1; waiting = null; clear(); };
  const play = media => {
    if (!isCurrent(media)) return;
    const mine = ++attempt;
    Promise.resolve(media.play()).then(() => { if (mine === attempt) forget(); }).catch(error => {
      if (mine !== attempt || !isCurrent(media) || error.name === 'AbortError') return;
      waiting = media; refuse(error.name === 'NotAllowedError');
    });
  };
  return { play, forget, retry: () => { if (waiting && isCurrent(waiting)) play(waiting); },
    started: media => { if (waiting === media) forget(); } };
}
