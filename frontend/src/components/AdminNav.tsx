import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";

const LINKS = [
  { to: "/admin", label: "Visão geral", end: true },
  { to: "/admin/metricas", label: "Métricas", end: false },
  { to: "/admin/feedback", label: "Feedbacks", end: false },
];

export function AdminNav() {
  return (
    <nav className="flex gap-1 rounded-xl bg-muted p-1 w-fit">
      {LINKS.map(({ to, label, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            cn(
              "rounded-lg px-3 py-1.5 text-sm font-medium transition-smooth",
              isActive
                ? "bg-card text-foreground shadow-soft"
                : "text-muted-foreground hover:text-foreground",
            )
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
