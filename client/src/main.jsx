import React from "react";
import { createRoot } from "react-dom/client";
import "./hoard-theme.css";
import "./index.css";
import App from "./App.jsx";

// the light on the edge of a button follows the pointer
addEventListener("pointermove", (event) => {
  const button = event.target.closest?.(".h-btn, .btn");
  if (button) button.style.setProperty("--x", `${event.clientX - button.getBoundingClientRect().x}px`);
}, { passive: true });

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

// PWA: register the service worker so the app can be installed on the phone
// home screen. Only over HTTPS (or localhost) and never breaks the app.
if (
  "serviceWorker" in navigator &&
  (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")
) {
  try {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    });
  } catch {
    // PWA install is optional; never block the app on it.
  }
}
