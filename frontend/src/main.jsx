import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
// Imported here, not from index.css: Tailwind inlines CSS @imports without
// rebasing their url(./files/...), so the font files never reached the build.
import "@fontsource-variable/schibsted-grotesk";
import "./styles/index.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>
);