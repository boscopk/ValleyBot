import type { ReactNode } from "react";
import { Users, MessagesSquare, MessageCircle, HeartHandshake, Loader2 } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { AdminNav } from "@/components/AdminNav";
import { useAdminStats, useAdminUsers, useAdminDonations, useAdminFeedback } from "@/hooks/useAdmin";
import { TYPE_META } from "@/lib/feedbackTypes";
import { cn } from "@/lib/utils";
import farmBackground from "@/assets/farm-background.jpg";

const currency = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

function StatTile({
  icon: Icon,
  label,
  value,
  isLoading,
}: {
  icon: typeof Users;
  label: string;
  value: ReactNode;
  isLoading?: boolean;
}) {
  return (
    <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
      <CardContent className="flex items-center gap-4 p-5">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
          <Icon className="h-5 w-5" />
        </span>
        <div className="min-w-0">
          <p className="text-sm text-muted-foreground">{label}</p>
          {isLoading ? (
            <Loader2 className="mt-1 h-5 w-5 animate-spin text-muted-foreground" />
          ) : (
            <p className="font-display text-2xl font-semibold text-foreground">{value}</p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

/** Lista "barra de magnitude" — identidade vem do rótulo em texto, não da cor,
    então um único tom de destaque por lista já é suficiente (sem precisar de
    legenda categórica). */
function BarList({
  items,
  barClassName = "bg-primary",
}: {
  items: Array<{ label: string; value: number; hint?: string }>;
  barClassName?: string;
}) {
  if (!items.length) {
    return <p className="text-sm text-muted-foreground">Sem dados ainda.</p>;
  }
  const max = Math.max(...items.map((i) => i.value), 1);
  return (
    <div className="space-y-3">
      {items.map((item) => (
        <div key={item.label}>
          <div className="mb-1 flex items-baseline justify-between gap-2 text-sm">
            <span className="truncate text-foreground">{item.label}</span>
            <span className="shrink-0 tabular-nums text-muted-foreground">
              {item.value}
              {item.hint ? ` · ${item.hint}` : ""}
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
            <div
              className={cn("h-full rounded-full", barClassName)}
              style={{ width: `${(item.value / max) * 100}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

function groupCount<T>(items: T[], keyFn: (item: T) => string): Record<string, number> {
  const out: Record<string, number> = {};
  for (const item of items) {
    const key = keyFn(item);
    out[key] = (out[key] ?? 0) + 1;
  }
  return out;
}

const AdminDashboard = () => {
  const stats = useAdminStats();
  const users = useAdminUsers();
  const donations = useAdminDonations();
  const feedback = useAdminFeedback();

  // Só pagamento confirmado conta como arrecadado; Pix gerado e não pago fica 'pending'.
  const paidDonations = donations.data?.filter((d) => d.status === "completed") ?? [];
  const donationTotal = paidDonations.reduce((sum, d) => sum + d.amount, 0);
  const donationByMethod = donations.data
    ? Object.entries(groupCount(donations.data, (d) => d.payment_method)).map(
        ([label, value]) => ({ label, value }),
      )
    : [];
  const donationByStatus = donations.data
    ? Object.entries(groupCount(donations.data, (d) => d.status)).map(([label, value]) => ({
        label,
        value,
      }))
    : [];

  const feedbackByType = feedback.data
    ? Object.entries(groupCount(feedback.data, (f) => f.type)).map(([type, value]) => ({
        label: TYPE_META[type]?.label ?? type,
        value,
      }))
    : [];
  const feedbackByStatus = feedback.data
    ? Object.entries(groupCount(feedback.data, (f) => f.status)).map(([label, value]) => ({
        label,
        value,
      }))
    : [];
  const pendingFeedback = feedback.data?.filter((f) => f.status === "pending").length ?? 0;

  const topUsers = [...(users.data ?? [])]
    .sort((a, b) => b.total_messages - a.total_messages)
    .slice(0, 5);

  return (
    <div className="min-h-screen bg-gradient-sky relative">
      <div
        className="absolute inset-0 opacity-5 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      <div className="absolute inset-0 bg-paper-grain" />

      <div className="relative z-10 mx-auto max-w-3xl space-y-6 p-6">
        <AdminNav />

        <div className="space-y-1">
          <h1 className="scroll-title mx-3 inline-block px-6 py-2 font-display text-xl font-semibold">
            Visão geral
          </h1>
          <p className="text-sm text-muted-foreground">
            Números atuais do ValleyBot — sem histórico por período ainda (o back só
            expõe o total de agora).
          </p>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <StatTile
            icon={Users}
            label="Usuários"
            value={stats.data?.total_users ?? 0}
            isLoading={stats.isLoading}
          />
          <StatTile
            icon={MessagesSquare}
            label="Conversas"
            value={stats.data?.total_chats ?? 0}
            isLoading={stats.isLoading}
          />
          <StatTile
            icon={MessageCircle}
            label="Mensagens"
            value={stats.data?.total_messages ?? 0}
            isLoading={stats.isLoading}
          />
        </div>

        <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <HeartHandshake className="h-4 w-4 text-harvest" />
              Doações
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="flex flex-wrap gap-6">
              <div>
                <p className="text-sm text-muted-foreground">Arrecadado</p>
                <p className="font-display text-xl font-semibold text-foreground">
                  {donations.isLoading ? "…" : currency.format(donationTotal)}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Doações pagas</p>
                <p className="font-display text-xl font-semibold text-foreground">
                  {donations.isLoading ? "…" : paidDonations.length}
                </p>
              </div>
            </div>
            {!donations.isLoading && (
              <div className="grid gap-5 sm:grid-cols-2">
                <div>
                  <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    Por forma de pagamento
                  </p>
                  <BarList items={donationByMethod} barClassName="bg-harvest" />
                </div>
                <div>
                  <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    Por status
                  </p>
                  <BarList items={donationByStatus} barClassName="bg-harvest" />
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
          <CardHeader>
            <CardTitle className="text-lg">Feedback</CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="flex flex-wrap gap-6">
              <div>
                <p className="text-sm text-muted-foreground">Total</p>
                <p className="font-display text-xl font-semibold text-foreground">
                  {feedback.isLoading ? "…" : feedback.data?.length ?? 0}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Pendentes</p>
                <p className="font-display text-xl font-semibold text-foreground">
                  {feedback.isLoading ? "…" : pendingFeedback}
                </p>
              </div>
            </div>
            {!feedback.isLoading && (
              <div className="grid gap-5 sm:grid-cols-2">
                <div>
                  <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    Por tipo
                  </p>
                  <BarList items={feedbackByType} />
                </div>
                <div>
                  <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    Por status
                  </p>
                  <BarList items={feedbackByStatus} />
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
          <CardHeader>
            <CardTitle className="text-lg">Usuários mais ativos</CardTitle>
          </CardHeader>
          <CardContent>
            {users.isLoading ? (
              <div className="flex justify-center py-6">
                <Loader2 className="h-5 w-5 animate-spin text-primary" />
              </div>
            ) : !topUsers.length ? (
              <p className="text-sm text-muted-foreground">Sem dados ainda.</p>
            ) : (
              <BarList
                items={topUsers.map((u) => ({
                  label: u.username,
                  value: u.total_messages,
                  hint: `${u.total_sessions} sessões`,
                }))}
              />
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default AdminDashboard;
