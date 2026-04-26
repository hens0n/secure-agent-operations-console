import { ActingAs } from "@/identity/ActingAs";
import { IdentityProvider, useIdentity } from "@/identity/IdentityContext";

function Header(): JSX.Element {
  return (
    <header className="border-b">
      <div className="container mx-auto flex items-center justify-between p-4">
        <h1 className="text-lg font-semibold">Secure Agent Operations Console</h1>
        <ActingAs />
      </div>
    </header>
  );
}

function Body(): JSX.Element {
  const { user, loading } = useIdentity();
  if (loading) return <p className="container mx-auto p-8">Loading…</p>;
  return (
    <main className="container mx-auto p-8">
      {user ? (
        <p>
          You are <strong>{user.display_name}</strong> ({user.role}).
        </p>
      ) : (
        <p className="text-muted-foreground">Choose a user from the menu in the upper right.</p>
      )}
    </main>
  );
}

export function App(): JSX.Element {
  return (
    <IdentityProvider>
      <Header />
      <Body />
    </IdentityProvider>
  );
}
