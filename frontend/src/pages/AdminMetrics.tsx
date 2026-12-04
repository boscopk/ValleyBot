import { useState } from "react";
import { useIsFetching, useQueryClient } from "@tanstack/react-query";
import { format, parseISO } from "date-fns";
import { ptBR } from "date-fns/locale";
import {
  Activity,
  AlertTriangle,
  Coins,
  Clock,
  HeartHandshake,
  MessagesSquare,
  Receipt,
  RefreshCw,
  SearchX,
  ShieldAlert,
  UserPlus,
  Users,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";

import { AdminNav } from "@/components/AdminNav";
import { BarList, StatTile } from "@/components/admin/AdminWidgets";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { Button } from "@/components/ui/button";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import {
  useAdminAIMetrics,
  useAdminDonationMetrics,
  useAdminKnowledgeGaps,
  useAdminUsageMetrics,
} from "@/hooks/useAdmin";
import farmBackground from "@/assets/farm-background.jpg";
import type { GapKind } from "@/services/api";

const GAP_FILTERS: { value: GapKind; label: string }[] = [
  { value: "gap", label: "Lacunas" },
  { value: "conversa", label: "Sobre o bot" },
  { value: "fora", label: "Fora do tema" },
];
const GAP_EMPTY: Record<GapKind, string> = {
  gap: "Nenhuma lacuna registrada no período.",
  conversa: "Nenhuma pergunta sobre o bot ou a conversa no período.",
  fora: "Nenhuma pergunta fora do tema no período.",
};

const currency = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const percent = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 1 });

const PERIODS = [7, 30, 90] as const;

// Visitante (verde) x logado (azul): par validado pra daltonismo nos dois temas
// (scripts do dataviz). Verde x âmbar reprovava pra protanopia.
const questionsConfig = {
  guest_questions: { label: "Visitantes", theme: { light: "#3d7a2a", dark: "#6fa84d" } },
  user_questions: { label: "Logados", theme: { light: "#2f6fd0", dark: "#5b8ff0" } },
} satisfies ChartConfig;

const newUsersConfig = {
  new_users: { label: "Novos usuários", theme: { light: "#3d7a2a", dark: "#6fa84d" } },
} satisfies ChartConfig;

const SCOPE_LABELS: Record<string, string> = {
  guest_chat: "Chat de visitante",
  guest_global: "Teto geral de visitantes",
  auth_chat: "Chat de usuário logado",
  donation: "Geração de Pix",
  feedback: "Envio de feedback",
};

const STATUS_LABELS: Record<string, string> = {
  completed: "Pagas",
  pending: "Pendentes",
  failed: "Expiradas/falharam",
  refunded: "Estornadas",
};

const dayLabel = (iso: string) => format(parseISO(iso), "dd/MM", { locale: ptBR });
const monthLabel = (ym: string) =>
  format(parseISO(`${ym}-01`), "MMM yyyy", { locale: ptBR });

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="space-y-3">
      <div>
        <h2 className="font-display text-lg font-semibold text-foreground">{title}</h2>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>
      {children}
    </section>
  );
}

function ChartCard({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
      <CardHeader className="pb-2">
        <CardTitle className="text-base">{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

const AdminMetrics = () => {
  const [days, setDays] = useState<number>(30);
  const queryClient = useQueryClient();
  const fetching = useIsFetching({ queryKey: ["admin", "metrics"] }) > 0;
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["admin", "metrics"] });
  const usage = useAdminUsageMetrics(days);
  const ai = useAdminAIMetrics(days);
  const donations = useAdminDonationMetrics();
  const [gapKind, setGapKind] = useState<GapKind>("gap");
  const gaps = useAdminKnowledgeGaps(days, gapKind);

  const series = usage.data?.series ?? [];
  const totals = usage.data?.totals;
  const hasQuestions = series.some((d) => d.guest_questions + d.user_questions > 0);
  const hasNewUsers = series.some((d) => d.new_users > 0);

  return (
    <div className="min-h-screen bg-gradient-sky relative">
      <div
        className="absolute inset-0 opacity-5 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      <div className="absolute inset-0 bg-paper-grain" />

      <div className="relative z-10 mx-auto max-w-4xl space-y-8 p-4 sm:p-6">
        <AdminNav />

        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="space-y-1">
            <h1 className="scroll-title mx-3 inline-block px-6 py-2 font-display text-xl font-semibold">
              Métricas
            </h1>
            <p className="text-sm text-muted-foreground">
              Uso, saúde da IA, doações e lacunas da base. Dias no horário de Brasília.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={refresh}
              disabled={fetching}
              className="gap-2 rounded-xl"
              aria-label="Atualizar métricas"
            >
              <RefreshCw className={fetching ? "h-4 w-4 animate-spin" : "h-4 w-4"} />
              Atualizar
            </Button>
            <ToggleGroup
              type="single"
              value={String(days)}
              onValueChange={(v) => v && setDays(Number(v))}
              className="rounded-xl bg-muted p-1"
              aria-label="Período"
            >
              {PERIODS.map((p) => (
                <ToggleGroupItem
                  key={p}
                  value={String(p)}
                  className="rounded-lg px-3 text-sm text-muted-foreground hover:bg-transparent hover:text-foreground data-[state=on]:bg-card data-[state=on]:text-foreground data-[state=on]:shadow-soft"
                >
                  {p} dias
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </div>
        </div>

        {/* ------------------------------------------------------------ Uso */}
        <Section title="Uso" description={`Últimos ${days} dias.`}>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile
              icon={MessagesSquare}
              label="Perguntas de visitantes"
              value={totals?.guest_questions ?? 0}
              isLoading={usage.isLoading}
            />
            <StatTile
              icon={Users}
              label="Perguntas de logados"
              value={totals?.user_questions ?? 0}
              isLoading={usage.isLoading}
            />
            <StatTile
              icon={UserPlus}
              label="Novos usuários"
              value={totals?.new_users ?? 0}
              isLoading={usage.isLoading}
            />
            <StatTile
              icon={HeartHandshake}
              label="Doações pagas"
              value={totals ? currency.format(totals.donations_amount) : "—"}
              isLoading={usage.isLoading}
            />
          </div>

          <ChartCard title="Perguntas por dia" description="Visitantes e usuários logados, empilhados.">
            {hasQuestions ? (
              <>
                <ChartContainer config={questionsConfig} className="h-64 w-full">
                  <BarChart data={series} margin={{ left: -16, right: 4, top: 8 }}>
                    <CartesianGrid vertical={false} strokeOpacity={0.4} />
                    <XAxis
                      dataKey="date"
                      tickFormatter={dayLabel}
                      tickLine={false}
                      axisLine={false}
                      minTickGap={16}
                    />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} width={40} />
                    <ChartTooltip
                      cursor={{ fillOpacity: 0.15 }}
                      content={<ChartTooltipContent labelFormatter={(v) => dayLabel(String(v))} />}
                    />
                    <ChartLegend content={<ChartLegendContent />} />
                    <Bar
                      dataKey="guest_questions"
                      stackId="q"
                      fill="var(--color-guest_questions)"
                      stroke="hsl(var(--card))"
                      strokeWidth={2}
                    />
                    <Bar
                      dataKey="user_questions"
                      stackId="q"
                      fill="var(--color-user_questions)"
                      stroke="hsl(var(--card))"
                      strokeWidth={2}
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ChartContainer>
                <details className="mt-3 text-sm">
                  <summary className="cursor-pointer text-muted-foreground">Ver como tabela</summary>
                  <div className="mt-2 max-h-64 overflow-auto">
                    <table className="w-full text-left tabular-nums">
                      <thead className="text-muted-foreground">
                        <tr>
                          <th className="py-1 font-medium">Dia</th>
                          <th className="py-1 font-medium">Visitantes</th>
                          <th className="py-1 font-medium">Logados</th>
                        </tr>
                      </thead>
                      <tbody>
                        {[...series].reverse().map((d) => (
                          <tr key={d.date} className="border-t border-border/50">
                            <td className="py-1">{dayLabel(d.date)}</td>
                            <td className="py-1">{d.guest_questions}</td>
                            <td className="py-1">{d.user_questions}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </details>
              </>
            ) : (
              <p className="py-8 text-center text-sm text-muted-foreground">
                {usage.isLoading
                  ? "Carregando…"
                  : "Nenhuma pergunta registrada no período. O registro começou com esta versão do painel."}
              </p>
            )}
          </ChartCard>

          <ChartCard title="Novos usuários por dia">
            {hasNewUsers ? (
              <ChartContainer config={newUsersConfig} className="h-40 w-full">
                <BarChart data={series} margin={{ left: -16, right: 4, top: 8 }}>
                  <CartesianGrid vertical={false} strokeOpacity={0.4} />
                  <XAxis
                    dataKey="date"
                    tickFormatter={dayLabel}
                    tickLine={false}
                    axisLine={false}
                    minTickGap={16}
                  />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} width={40} />
                  <ChartTooltip
                    cursor={{ fillOpacity: 0.15 }}
                    content={<ChartTooltipContent labelFormatter={(v) => dayLabel(String(v))} />}
                  />
                  <Bar dataKey="new_users" fill="var(--color-new_users)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ChartContainer>
            ) : (
              <p className="py-6 text-center text-sm text-muted-foreground">
                {usage.isLoading ? "Carregando…" : "Nenhum cadastro novo no período."}
              </p>
            )}
          </ChartCard>
        </Section>

        {/* ------------------------------------------------------- Saúde da IA */}
        <Section
          title="Saúde da IA"
          description="Quem respondeu, quantas vezes o provedor principal falhou e quanto demorou."
        >
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile
              icon={Clock}
              label="Tempo médio (p95)"
              value={
                ai.data?.latency_avg_ms != null
                  ? `${(ai.data.latency_avg_ms / 1000).toFixed(1)}s (${((ai.data.latency_p95_ms ?? 0) / 1000).toFixed(1)}s)`
                  : "—"
              }
              isLoading={ai.isLoading}
            />
            <StatTile
              icon={Activity}
              label="Caiu no fallback"
              value={ai.data ? `${percent.format(ai.data.fallback_rate)} · ${ai.data.fallback_count}` : "—"}
              isLoading={ai.isLoading}
            />
            <StatTile
              icon={AlertTriangle}
              label="Erros"
              value={ai.data ? `${percent.format(ai.data.error_rate)} · ${ai.data.error_count}` : "—"}
              isLoading={ai.isLoading}
            />
            <StatTile
              icon={SearchX}
              label="Sem contexto na base"
              value={ai.data ? `${percent.format(ai.data.low_context_rate)} · ${ai.data.low_context_count}` : "—"}
              isLoading={ai.isLoading}
            />
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <ChartCard title="Quem respondeu" description="Provedor de LLM que gerou a resposta.">
              <BarList
                items={Object.entries(ai.data?.by_provider ?? {}).map(([label, value]) => ({
                  label,
                  value,
                }))}
              />
            </ChartCard>
            <ChartCard title="Bloqueios de rate limit" description="Requisições barradas por excesso.">
              <BarList
                barClassName="bg-muted-foreground"
                items={Object.entries(ai.data?.rate_limited ?? {}).map(([scope, value]) => ({
                  label: SCOPE_LABELS[scope] ?? scope,
                  value,
                }))}
              />
            </ChartCard>
          </div>
        </Section>

        {/* ----------------------------------------------------------- Doações */}
        <Section title="Doações" description="Desde o início, via Pix.">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile
              icon={HeartHandshake}
              label="Arrecadado"
              value={donations.data ? currency.format(donations.data.paid_amount) : "—"}
              isLoading={donations.isLoading}
            />
            <StatTile
              icon={Receipt}
              label="Pix pagos / gerados"
              value={
                donations.data
                  ? `${donations.data.paid}/${donations.data.generated} · ${percent.format(donations.data.conversion_rate)}`
                  : "—"
              }
              isLoading={donations.isLoading}
            />
            <StatTile
              icon={Coins}
              label="Ticket médio"
              value={donations.data ? currency.format(donations.data.avg_ticket) : "—"}
              isLoading={donations.isLoading}
            />
            <StatTile
              icon={Users}
              label="Visitante / logado"
              value={donations.data ? `${donations.data.guest_paid} / ${donations.data.user_paid}` : "—"}
              isLoading={donations.isLoading}
            />
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <ChartCard title="Arrecadado por mês">
              <BarList
                items={(donations.data?.by_month ?? []).map((m) => ({
                  label: monthLabel(m.month),
                  value: m.amount,
                  hint: `${m.paid} ${m.paid === 1 ? "doação" : "doações"}`,
                }))}
              />
            </ChartCard>
            <ChartCard title="Pix por situação">
              <BarList
                barClassName="bg-muted-foreground"
                items={Object.entries(donations.data?.by_status ?? {}).map(([status, value]) => ({
                  label: STATUS_LABELS[status] ?? status,
                  value,
                }))}
              />
            </ChartCard>
          </div>
        </Section>

        {/* ---------------------------------------------------------- Lacunas */}
        <Section
          title="Lacunas da base"
          description="Perguntas sobre o jogo em que a busca não achou nada relevante na wiki — bom guia pro que ingerir em seguida (ex.: fórum). Continuações de conversa são buscadas já reescritas; perguntas sobre o bot e fora do tema ficam nos outros filtros."
        >
          <ToggleGroup
            type="single"
            value={gapKind}
            onValueChange={(v) => v && setGapKind(v as GapKind)}
            className="mb-3 w-fit flex-wrap justify-start rounded-xl bg-muted p-1"
            aria-label="Tipo de pergunta"
          >
            {GAP_FILTERS.map((f) => (
              <ToggleGroupItem
                key={f.value}
                value={f.value}
                className="rounded-lg px-3 text-sm text-muted-foreground hover:bg-transparent hover:text-foreground data-[state=on]:bg-card data-[state=on]:text-foreground data-[state=on]:shadow-soft"
              >
                {f.label}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
          <Card className="border-wood-bevel bg-card/90 backdrop-blur-sm">
            <CardContent className="p-0">
              {gaps.data && gaps.data.length > 0 ? (
                <ul className="divide-y divide-border/60">
                  {gaps.data.map((g, i) => (
                    <li key={`${g.created_at}-${i}`} className="space-y-1 p-4">
                      <p className="text-sm text-foreground">{g.question}</p>
                      {g.search_query && g.search_query.trim() !== g.question.trim() && (
                        <p className="text-xs text-muted-foreground">
                          buscado como: <span className="italic">{g.search_query}</span>
                        </p>
                      )}
                      <p className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
                        <span>
                          {g.created_at
                            ? format(parseISO(g.created_at), "dd/MM HH:mm", { locale: ptBR })
                            : "—"}
                        </span>
                        <span>{g.is_guest ? "visitante" : "logado"}</span>
                        {g.kind === "gap" && (
                          <span>
                            melhor trecho: {g.rag_top_title ?? "nenhum"}
                            {g.rag_top_score != null ? ` (${g.rag_top_score.toFixed(2)})` : ""}
                          </span>
                        )}
                        {!g.classified && (
                          <span title="Registrada antes da classificação: pode ser só uma continuação de conversa">
                            antiga, sem classificação
                          </span>
                        )}
                      </p>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="flex items-center justify-center gap-2 p-8 text-sm text-muted-foreground">
                  <ShieldAlert className="h-4 w-4" />
                  {gaps.isLoading ? "Carregando…" : GAP_EMPTY[gapKind]}
                </p>
              )}
            </CardContent>
          </Card>
        </Section>
      </div>
    </div>
  );
};

export default AdminMetrics;
