import { createContext, useContext, useEffect, useRef } from "react";

export const DeckContext = createContext(null);
export const useDeck = () => useContext(DeckContext);

// Editors call this with "has unsaved changes" so tab switches and page unloads can ask first. One that also gives
// how to save is saved instead of asking.
export function useDirty(dirty, save) {
  const { dirtyRef, saveRef } = useDeck();
  const latest = useRef(save);
  latest.current = save;
  const saves = !!save;
  useEffect(() => {
    dirtyRef.current = !!dirty;
    saveRef.current = dirty && saves ? () => latest.current() : null;
    return () => { dirtyRef.current = false; saveRef.current = null; };
  }, [dirty, saves, dirtyRef, saveRef]);
}
