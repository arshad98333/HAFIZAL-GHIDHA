import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { RuntimeAuthProvider } from "./auth/AuthProvider";
import "@fontsource-variable/source-sans-3/wght.css";
import "@fontsource-variable/noto-sans-arabic/wght.css";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <RuntimeAuthProvider><App /></RuntimeAuthProvider>
  </StrictMode>,
);
