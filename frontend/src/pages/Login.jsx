import { useState } from "react";

import { api } from "../api.js";
import { Brand, Button, Panel, Stack, Switch, TextField } from "../ui/index.js";
import "./login.css";

// Sign-in (DECISIONS.md D-044, D-057). Accounts are created by Diogo in the admin; there is no
// sign-up, and a forgotten password is a new access link from him (#/acesso, Access.jsx).
// `returning` is the account whose session ended with a screen open (D-060).
export default function Login({ returning, onSignedIn }) {
  const [username, setUsername] = useState(returning ?? "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [sending, setSending] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setSending(true);
    setError(null);
    try {
      onSignedIn(await api.post("/api/auth/login/", { username, password }));
    } catch (err) {
      setError(err.message);
      setSending(false);
    }
  }

  return (
    <main className={returning ? "login login--over" : "login"}>
      <Panel className="login__panel" raised>
        <Brand />
        <form onSubmit={submit}>
          <Stack>
            <h1 className="t-section-title">Entrar</h1>
            {returning && (
              <p role="alert">Sua sessão terminou. Entre de novo e a tela volta como estava.</p>
            )}
            <TextField
              label="Usuário"
              name="username"
              autoComplete="username"
              autoCapitalize="none"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
            <TextField
              label="Senha"
              name="password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              // Without it the first keys would reach the shortcuts of the screen below.
              autoFocus={Boolean(returning)}
              required
              value={password}
              error={error}
              onChange={(e) => setPassword(e.target.value)}
            />
            <Switch label="Mostrar senha" checked={showPassword} onChange={setShowPassword} />
            <Button type="submit" loading={sending} loadingLabel="Entrando…">
              Entrar
            </Button>
            <p className="t-meta">Esqueceu a senha? Peça um novo link de acesso ao Diogo.</p>
          </Stack>
        </form>
      </Panel>
    </main>
  );
}
