
import React, { useState, useEffect } from "react";

export default function ThemeSwitcher() {
  const [theme, setTheme] = useState(() => {
    const saved = localStorage.getItem("analyst-theme");

    return ["light", "dark", "system"].includes(saved)
      ? saved
      : "system";
  });

  useEffect(() => {
    const systemTheme = window.matchMedia(
      "(prefers-color-scheme: dark)"
    );

    const applyTheme = () => {
      const resolvedTheme =
        theme === "system"
          ? systemTheme.matches
            ? "dark"
            : "light"
          : theme;

      document.documentElement.setAttribute(
        "data-theme",
        resolvedTheme
      );

      localStorage.setItem("analyst-theme", theme);
    };

    applyTheme();

    systemTheme.addEventListener("change", applyTheme);

    return () => {
      systemTheme.removeEventListener(
        "change",
        applyTheme
      );
    };
  }, [theme]);

  return (
    <div
      className="theme-switcher"
      role="group"
      aria-label="Website appearance"
    >
      <button
        type="button"
        title="Light mode"
        aria-pressed={theme === "light"}
        className={theme === "light" ? "selected" : ""}
        onClick={() => setTheme("light")}
      >
        ☀ Light
      </button>

      <button
        type="button"
        title="Dark mode"
        aria-pressed={theme === "dark"}
        className={theme === "dark" ? "selected" : ""}
        onClick={() => setTheme("dark")}
      >
        ☾ Dark
      </button>

      <button
        type="button"
        title="Follow system settings"
        aria-pressed={theme === "system"}
        className={theme === "system" ? "selected" : ""}
        onClick={() => setTheme("system")}
      >
        ▣ System
      </button>
    </div>
  );
}
