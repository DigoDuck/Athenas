import { useEffect, useState } from "react";

import { api } from "../api.js";
import { Brand, Button, Panel, Stack, StateMessage, Switch, TextField } from "../ui/index.js";
import "./login.css";

// First access and recovery (D-057): "#/acesso/<uid>/<token>", a one-time link Diogo makes in the
// admin. The person picks their own password here; saving signs them in.
export default function Access({ uid, token, onSignedIn }) {
  const [username, setUsername] = useState(undefined);
  const [linkError, setLinkError] = useState(null);
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api.post("/api/auth/access/", { uid, token }).then(
      (data) => setUsername(data.username),
      setLinkError,
    );
  }, [uid, token]);

  async function submit(event) {
    event.preventDefault();
    if (password !== repeat) {
      setError("As duas senhas não são iguais.");
      return;
    }
    setSending(true);
    setError(null);
    try {
      onSignedIn(await api.post("/api/auth/access/", { uid, token, password }));
    } catch (err) {
      setError(err.message);
      setSending(false);
    }
  }

  // The link is the only address a person was sent, so a used one must lead to the sign-in.
  if (linkError) {
    return (
      <main className="login">
        {linkError.status === 400 ? (
          <StateMessage
            kind="error"
            title="Link de acesso inválido"
            action={<Button href="/">Entrar no Athenas</Button>}
          >
            {linkError.message} Se você já criou sua senha, é só entrar.
          </StateMessage>
        ) : (
          <StateMessage
            kind="error"
            title="Não foi possível abrir o link."
            action={<Button onClick={() => window.location.reload()}>Tentar de novo</Button>}
          >
            Confira a conexão e tente de novo.
          </StateMessage>
        )}
      </main>
    );
  }
  if (username === undefined) return null;

  const type = showPassword ? "text" : "password";
  return (
    <main className="login">
      <Panel className="login__panel" raised>
        <Brand />
        <form onSubmit={submit}>
          <Stack>
            <h1 className="t-section-title">Criar sua senha</h1>
            <p>
              Seu usuário é <strong>{username}</strong>. Use-o para entrar daqui em diante.
            </p>
            <TextField
              label="Nova senha"
              name="new-password"
              type={type}
              autoComplete="new-password"
              help="Pelo menos 12 caracteres, que não sejam só números."
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <TextField
              label="Repita a senha"
              name="repeat-password"
              type={type}
              autoComplete="new-password"
              required
              value={repeat}
              error={error}
              onChange={(e) => setRepeat(e.target.value)}
            />
            <Switch label="Mostrar senha" checked={showPassword} onChange={setShowPassword} />
            <div className="login__note">
              <h2 className="t-subsection-title">Seus dados</h2>
              <p className="t-meta">
                O Athenas guarda seu usuário, os dias e horários em que você usa o app, o que você
                estuda, suas respostas, revisões e o conteúdo gerado para você, num servidor do
                Railway nos Estados Unidos. No app, só você vê esses dados; o Diogo, como
                administrador, consegue ler o banco. Para apagar tudo, peça ao Diogo: a conta e os
                dados saem na hora, e as cópias de segurança diárias que ainda os tiverem são
                apagadas em até 30 dias.
              </p>
              <p className="t-meta">
                Quando você pede questões ou um tema à IA, o pedido, com os assuntos e textos de
                estudo que ele usa, vai para a Anthropic, que faz o Claude. Não escreva dados
                pessoais em nenhum deles.
              </p>
            </div>
            <Button type="submit" loading={sending} loadingLabel="Salvando…">
              Criar senha e entrar
            </Button>
            {error && (
              <p className="t-meta">
                Já criou sua senha? <a href="/">Entre com ela</a>.
              </p>
            )}
          </Stack>
        </form>
      </Panel>
    </main>
  );
}
