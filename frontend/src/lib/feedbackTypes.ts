import { Bug, Lightbulb, MessageCircle, type LucideIcon } from "lucide-react";

export const TYPE_META: Record<string, { label: string; icon: LucideIcon; className: string }> = {
  bug: { label: "Bug", icon: Bug, className: "bg-destructive/10 text-destructive" },
  feature: { label: "Sugestão", icon: Lightbulb, className: "bg-primary/10 text-primary" },
  general: { label: "Geral", icon: MessageCircle, className: "bg-harvest/10 text-harvest" },
};
