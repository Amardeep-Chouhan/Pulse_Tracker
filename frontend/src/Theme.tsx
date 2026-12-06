import { useState } from "react";
import { Moon, Sun } from "lucide-react";
export default function Theme() {
  const [dark, setDark] = useState(
    document.documentElement.dataset.theme === "dark",
  );
  function toggle() {
    const next = dark ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("pt-theme", next);
    } catch {
      /* Session-only theme. */
    }
    setDark(!dark);
  }
  return (
    <button
      className="themeToggle"
      onClick={toggle}
      aria-label={"Use " + (dark ? "light" : "dark") + " mode"}
      title={"Use " + (dark ? "light" : "dark") + " mode"}
    >
      {dark ? <Sun size={17} /> : <Moon size={17} />}
    </button>
  );
}
