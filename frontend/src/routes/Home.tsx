import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useIdentity } from "@/identity/IdentityContext";

export function Home(): JSX.Element {
  const { user } = useIdentity();
  if (!user) {
    return <p>Choose a user from the menu in the upper right to begin.</p>;
  }
  return (
    <div className="grid md:grid-cols-3 gap-4">
      <Card>
        <CardHeader>
          <CardTitle>Operator</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p>Submit a new control-mapping task and watch its progress.</p>
          <Button asChild disabled={user.role !== "operator"}>
            <Link to="/operator">Go to operator console</Link>
          </Button>
          {user.role !== "operator" && (
            <p className="text-xs text-muted-foreground">
              You are signed in as a {user.role}. Switch to an operator to submit tasks.
            </p>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Reviewer</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p>Inspect drafts in the queue and approve, edit-and-approve, or reject with a comment.</p>
          <Button asChild>
            <Link to="/reviewer">Go to review queue</Link>
          </Button>
          {user.role !== "reviewer" && (
            <p className="text-xs text-muted-foreground">
              You are signed in as a {user.role}; reviewer-only actions will be blocked by the
              server.
            </p>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Audit</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p>Inspect every task, decision, and policy event in the system.</p>
          <Button asChild>
            <Link to="/audit">Go to audit log</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
