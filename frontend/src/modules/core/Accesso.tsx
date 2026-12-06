import { useState } from "react";
import { Alert, Button, Center, Image, Paper, PasswordInput, Stack, TextInput, Title } from "@mantine/core";
import { useAccesso } from "../../core/autenticazione";

export function Accesso() {
  const { accedi, avviso } = useAccesso();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errore, setErrore] = useState<string | null>(null);
  const [invio, setInvio] = useState(false);

  async function invia(e: React.FormEvent) {
    e.preventDefault();
    setErrore(null);
    setInvio(true);
    try {
      await accedi(email.trim(), password);
    } catch (err) {
      setErrore(err instanceof Error ? err.message : String(err));
    } finally {
      setInvio(false);
    }
  }

  return (
    <Center mih="100vh" bg="gray.0">
      <Paper withBorder shadow="sm" p="xl" w={380}>
        <form onSubmit={invia}>
          <Stack>
            <Image src="/logo-tomellini.png" alt="Tomellini" h={48} w="auto" mx="auto" />
            <Title order={3} ta="center">
              Accedi al gestionale
            </Title>
            {avviso && !errore && <Alert color="yellow">{avviso}</Alert>}
            {errore && <Alert color="red">{errore}</Alert>}
            <TextInput
              label="Email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.currentTarget.value)}
            />
            <PasswordInput
              label="Password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.currentTarget.value)}
            />
            <Button type="submit" loading={invio} fullWidth>
              Accedi
            </Button>
          </Stack>
        </form>
      </Paper>
    </Center>
  );
}
