import { useEffect, useState } from "react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useIdentity, type CurrentUser } from "./IdentityContext";

interface UserListEntry extends CurrentUser {}

export function ActingAs(): JSX.Element {
  const { user, actAs } = useIdentity();
  const [users, setUsers] = useState<UserListEntry[]>([]);

  useEffect(() => {
    void (async () => {
      const res = await fetch("/api/identity/users", { credentials: "include" });
      if (res.ok) setUsers((await res.json()) as UserListEntry[]);
    })();
  }, []);

  const initials = (name: string): string =>
    name
      .split(" ")
      .map((p) => p[0])
      .join("")
      .slice(0, 2)
      .toUpperCase();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" className="gap-2">
          <Avatar className="h-6 w-6">
            <AvatarFallback>{user ? initials(user.display_name) : "?"}</AvatarFallback>
          </Avatar>
          {user ? `Acting as ${user.display_name}` : "Choose a user"}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel>Operators</DropdownMenuLabel>
        {users
          .filter((u) => u.role === "operator")
          .map((u) => (
            <DropdownMenuItem key={u.id} onSelect={() => void actAs(u.username)}>
              {u.display_name}
            </DropdownMenuItem>
          ))}
        <DropdownMenuSeparator />
        <DropdownMenuLabel>Reviewers</DropdownMenuLabel>
        {users
          .filter((u) => u.role === "reviewer")
          .map((u) => (
            <DropdownMenuItem key={u.id} onSelect={() => void actAs(u.username)}>
              {u.display_name}
            </DropdownMenuItem>
          ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
