"use client"

import { LogOut } from "lucide-react"
import { signOut } from "next-auth/react"

import { DropdownMenuItem } from "@/components/ui/dropdown-menu"

export function SignOutButton({ className }: { className?: string }) {
  return (
    <DropdownMenuItem
      className={className}
      onSelect={() => void signOut({ redirectTo: "/" })}
    >
      <LogOut className="size-4" />
      Sign out
    </DropdownMenuItem>
  )
}
