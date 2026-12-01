import { useState } from "react";
import { formatDistanceToNow } from "date-fns";
import { ptBR } from "date-fns/locale";
import { Bug, Lightbulb, MessageCircle, Loader2, CheckCircle2, RotateCcw } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAdminFeedback, useUpdateFeedbackStatus } from "@/hooks/useAdmin";
import type { Feedback } from "@/services/api";
import { cn } from "@/lib/utils";
import farmBackground from "@/assets/farm-background.jpg";

const TYPE_META: Record<string, { label: string; icon: typeof Bug; className: string }> = {
  bug: { label: "Bug", icon: Bug, className: "bg-destructive/10 text-destructive" },
  feature: { label: "Sugestão", icon: Lightbulb, className: "bg-primary/10 text-primary" },
  general: { label: "Geral", icon: MessageCircle, className: "bg-harvest/10 text-harvest" },
};

const FILTERS = [
  { value: "all", label: "Todos" },
  { value: "pending", label: "Pendentes" },
  { value: "resolved", label: "Resolvidos" },
] as const;

function FeedbackRow({ feedback }: { feedback: Feedback }) {
  const updateStatus = useUpdateFeedbackStatus();
  const meta = TYPE_META[feedback.type] ?? TYPE_META.general;
  const Icon = meta.icon;
  const isResolved = feedback.status === "resolved";

  return (
    <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
      <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={cn(
                "flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium",
                meta.className,
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              {meta.label}
            </span>
            <Badge
              variant={isResolved ? "secondary" : "outline"}
              className={isResolved ? "bg-primary/10 text-primary" : "text-muted-foreground"}
            >
              {feedback.status}
            </Badge>
            {feedback.created_at && (
              <span className="text-xs text-muted-foreground">
                {formatDistanceToNow(new Date(feedback.created_at), {
                  addSuffix: true,
                  locale: ptBR,
                })}
              </span>
            )}
          </div>
          {feedback.title && <p className="font-medium text-foreground">{feedback.title}</p>}
          <p className="whitespace-pre-wrap text-sm text-muted-foreground">{feedback.content}</p>
        </div>

        <Button
          variant="outline"
          size="sm"
          className="shrink-0 gap-2 rounded-xl border-wood-dark/40"
          disabled={updateStatus.isPending}
          onClick={() =>
            updateStatus.mutate({ id: feedback.id, status: isResolved ? "pending" : "resolved" })
          }
        >
          {isResolved ? <RotateCcw className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
          {isResolved ? "Reabrir" : "Marcar resolvido"}
        </Button>
      </CardContent>
    </Card>
  );
}

const AdminFeedback = () => {
  const [filter, setFilter] = useState<(typeof FILTERS)[number]["value"]>("all");
  const status = filter === "all" ? undefined : filter;
  const { data: feedbacks, isLoading, isError } = useAdminFeedback(status);

  return (
    <div className="min-h-screen bg-gradient-sky relative overflow-hidden">
      <div
        className="absolute inset-0 opacity-5 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      <div className="absolute inset-0 bg-paper-grain" />

      <div className="relative z-10 mx-auto max-w-3xl space-y-6 p-6">
        <div className="space-y-1">
          <h1 className="scroll-title mx-3 inline-block px-6 py-2 font-display text-xl font-semibold">
            Feedbacks
          </h1>
          <p className="text-sm text-muted-foreground">
            O que os fazendeiros andam reportando sobre o ValleyBot.
          </p>
        </div>

        <Tabs value={filter} onValueChange={(v) => setFilter(v as typeof filter)}>
          <TabsList>
            {FILTERS.map((f) => (
              <TabsTrigger key={f.value} value={f.value}>
                {f.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>

        {isLoading ? (
          <div className="flex justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-primary" />
          </div>
        ) : isError ? (
          <p className="py-12 text-center text-sm text-destructive">
            Erro ao carregar os feedbacks.
          </p>
        ) : !feedbacks?.length ? (
          <p className="py-12 text-center text-sm text-muted-foreground">
            Nenhum feedback por aqui ainda.
          </p>
        ) : (
          <div className="space-y-3">
            {feedbacks.map((f) => (
              <FeedbackRow key={f.id} feedback={f} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default AdminFeedback;
