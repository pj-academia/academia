import styles from "./ChatWelcome.module.css";

export const SUGGESTIONS = [
  "Quiero practicar el present perfect",
  "Hazme 5 preguntas de vocabulario",
  "Corrige este texto: I have went to London",
  "Simulemos una entrevista de trabajo en inglés",
];

interface ChatWelcomeProps {
  onPick: (suggestion: string) => void;
  disabled?: boolean;
}

export function ChatWelcome({ onPick, disabled = false }: ChatWelcomeProps) {
  return (
    <div className={styles.welcome}>
      <h1 className={styles.title}>¿Qué quieres practicar hoy?</h1>
      <p className={styles.subtitle}>
        Escribe lo que necesites o empieza con una de estas propuestas.
      </p>
      <ul className={styles.suggestions}>
        {SUGGESTIONS.map((suggestion) => (
          <li key={suggestion}>
            <button
              type="button"
              className={styles.suggestion}
              onClick={() => onPick(suggestion)}
              disabled={disabled}
            >
              {suggestion}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
