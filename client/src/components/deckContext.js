import { createContext, useContext, useEffect } from "react";

export const DeckContext = createContext(null);
export const useDeck = () => useContext(DeckContext);

// Editors call this with "has unsaved changes", and with how to save them when they can do it without asking: leaving the
// slide or the tab saves first, and only an editor without `save` asks what to do.
export function useDirty(dirty, save = null) {
  const { dirtyRef, saveRef } = useDeck();
  useEffect(() => {
    dirtyRef.current = !!dirty;
    if (saveRef) saveRef.current = save;
    return () => { dirtyRef.current = false; if (saveRef) saveRef.current = null; };
  }, [dirty, dirtyRef, save, saveRef]);
}
