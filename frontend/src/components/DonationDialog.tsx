import { useEffect, useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Check, Copy, HeartHandshake, Loader2, PartyPopper, TimerOff } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { useAuth } from "@/contexts/AuthContext";
import { donationErrorMessage, useCreatePixDonation, useDonationStatus } from "@/hooks/useDonation";
import type { PixDonation } from "@/services/api";
import { cn } from "@/lib/utils";

const MIN_AMOUNT = 1;
const MAX_AMOUNT = 1000;
const PRESETS = [1, 5, 10, 20];

const currency = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

function buildSchema(requireEmail: boolean) {
  return z.object({
    amount: z.coerce
      .number({ invalid_type_error: "Informe um valor" })
      .min(MIN_AMOUNT, `O mínimo é ${currency.format(MIN_AMOUNT)}`)
      .max(MAX_AMOUNT, `O máximo é ${currency.format(MAX_AMOUNT)}`),
    email: requireEmail
      ? z.string().trim().email("Informe um e-mail válido")
      : z.string().optional(),
  });
}

type Values = { amount: number; email?: string };

interface DonationDialogProps {
  /** Botão que abre o diálogo. Padrão: botão "Apoiar o projeto". */
  trigger?: ReactNode;
}

export function DonationDialog({ trigger }: DonationDialogProps) {
  const { isAuthenticated } = useAuth();
  const [open, setOpen] = useState(false);
  const [pix, setPix] = useState<PixDonation | null>(null);
  const createPix = useCreatePixDonation();

  const { register, handleSubmit, reset, setValue, watch, formState } = useForm<Values>({
    resolver: zodResolver(buildSchema(!isAuthenticated)),
    defaultValues: { amount: 1, email: "" },
  });
  const amount = watch("amount");

  const close = (next: boolean) => {
    setOpen(next);
    if (!next) {
      // Fechar com o Pix pendente não cancela nada: o QR vence sozinho.
      setPix(null);
      createPix.reset();
      reset();
    }
  };

  const onSubmit = handleSubmit((data) => {
    createPix.mutate(
      { amount: Number(data.amount), email: isAuthenticated ? undefined : data.email?.trim() },
      { onSuccess: setPix },
    );
  });

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogTrigger asChild>
        {trigger ?? (
          <Button className="gap-2 rounded-xl bg-gradient-harvest text-foreground hover:brightness-105">
            <HeartHandshake className="h-4 w-4" />
            Apoiar o projeto
          </Button>
        )}
      </DialogTrigger>
      <DialogContent className="border-wood-bevel max-h-[90vh] overflow-y-auto">
        {pix ? (
          <PixStep pix={pix} onDone={() => close(false)} onRetry={() => setPix(null)} />
        ) : (
          <>
            <DialogHeader>
              <DialogTitle className="font-display">Apoiar o ValleyBot</DialogTitle>
              <DialogDescription>
                O ValleyBot é gratuito e mantido por doações. Qualquer valor ajuda a pagar
                servidor e IA. O pagamento é por Pix, processado pelo Mercado Pago.
              </DialogDescription>
            </DialogHeader>

            <form onSubmit={onSubmit} className="space-y-4" noValidate>
              <div className="space-y-2">
                <Label htmlFor="donation-amount">Valor (R$)</Label>
                <div className="flex flex-wrap gap-2">
                  {PRESETS.map((v) => (
                    <Button
                      key={v}
                      type="button"
                      variant="outline"
                      size="sm"
                      className={cn("rounded-lg", Number(amount) === v && "border-primary bg-primary/10")}
                      onClick={() => setValue("amount", v, { shouldValidate: true })}
                    >
                      {currency.format(v)}
                    </Button>
                  ))}
                </div>
                <Input
                  id="donation-amount"
                  type="number"
                  inputMode="decimal"
                  step="0.01"
                  min={MIN_AMOUNT}
                  max={MAX_AMOUNT}
                  {...register("amount")}
                />
                {formState.errors.amount && (
                  <p className="text-sm text-destructive">{formState.errors.amount.message}</p>
                )}
              </div>

              {!isAuthenticated && (
                <div className="space-y-2">
                  <Label htmlFor="donation-email">Seu e-mail</Label>
                  <Input
                    id="donation-email"
                    type="email"
                    autoComplete="email"
                    placeholder="voce@exemplo.com"
                    {...register("email")}
                  />
                  <p className="text-xs text-muted-foreground">
                    O Mercado Pago pede um e-mail pra gerar o Pix. A gente não guarda.
                  </p>
                  {formState.errors.email && (
                    <p className="text-sm text-destructive">{formState.errors.email.message}</p>
                  )}
                </div>
              )}

              {createPix.isError && (
                <p className="text-sm text-destructive">{donationErrorMessage(createPix.error)}</p>
              )}

              <DialogFooter>
                <Button
                  type="submit"
                  className="gap-2 rounded-xl bg-gradient-harvest text-foreground"
                  disabled={createPix.isPending}
                >
                  {createPix.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                  {createPix.isPending ? "Gerando Pix..." : "Gerar Pix"}
                </Button>
              </DialogFooter>
            </form>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

function PixStep({
  pix,
  onDone,
  onRetry,
}: {
  pix: PixDonation;
  onDone: () => void;
  onRetry: () => void;
}) {
  const status = useDonationStatus(pix.donation_id);
  const current = status.data?.status ?? "pending";
  const [copied, setCopied] = useState(false);
  const expired = useExpired(pix.expires_at);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(pix.qr_code);
      setCopied(true);
      toast.success("Código Pix copiado!");
      setTimeout(() => setCopied(false), 2500);
    } catch {
      toast.error("Não deu pra copiar. Selecione o código e copie manualmente.");
    }
  };

  if (current === "completed") {
    return (
      <div className="flex flex-col items-center gap-3 py-6 text-center">
        <PartyPopper className="h-10 w-10 text-primary" />
        <DialogTitle className="font-display">Obrigado pelo apoio!</DialogTitle>
        <DialogDescription>
          Recebemos sua doação de {currency.format(pix.amount)}. Isso ajuda a manter o
          ValleyBot no ar pra toda a comunidade.
        </DialogDescription>
        <Button className="mt-2 rounded-xl" onClick={onDone}>
          Fechar
        </Button>
      </div>
    );
  }

  if (current === "failed" || current === "refunded" || expired) {
    return (
      <div className="flex flex-col items-center gap-3 py-6 text-center">
        <TimerOff className="h-10 w-10 text-muted-foreground" />
        <DialogTitle className="font-display">Esse Pix não vale mais</DialogTitle>
        <DialogDescription>
          O código expirou ou o pagamento não foi concluído. Nada foi cobrado. Se quiser,
          gere um novo.
        </DialogDescription>
        <Button className="mt-2 rounded-xl" onClick={onRetry}>
          Gerar outro Pix
        </Button>
      </div>
    );
  }

  return (
    <>
      <DialogHeader>
        <DialogTitle className="font-display">Pague {currency.format(pix.amount)} com Pix</DialogTitle>
        <DialogDescription>
          Abra o app do seu banco, escolha Pix e leia o QR code ou use o copia-e-cola.
        </DialogDescription>
      </DialogHeader>

      <div className="flex flex-col items-center gap-4">
        {pix.qr_code_base64 && (
          <img
            src={`data:image/png;base64,${pix.qr_code_base64}`}
            alt="QR code do Pix"
            className="h-52 w-52 rounded-lg border bg-white p-2"
          />
        )}

        <div className="w-full space-y-2">
          <Label htmlFor="pix-code">Pix copia-e-cola</Label>
          <div className="flex gap-2">
            <Input
              id="pix-code"
              readOnly
              value={pix.qr_code}
              className="font-mono text-xs"
              onFocus={(e) => e.currentTarget.select()}
            />
            <Button type="button" variant="outline" size="icon" onClick={copy} aria-label="Copiar código Pix">
              {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
            </Button>
          </div>
        </div>

        <p className="flex items-center gap-2 text-sm text-muted-foreground" aria-live="polite">
          <Loader2 className="h-4 w-4 animate-spin" />
          Aguardando o pagamento…
          {pix.expires_at && (
            <span>
              (vale até{" "}
              {new Date(pix.expires_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })})
            </span>
          )}
        </p>
      </div>
    </>
  );
}

/** true quando o QR já venceu (checa a cada 15s). */
function useExpired(expiresAt: string | null): boolean {
  const [expired, setExpired] = useState(false);
  useEffect(() => {
    if (!expiresAt) return;
    const deadline = new Date(expiresAt).getTime();
    const check = () => setExpired(Date.now() > deadline);
    check();
    const id = setInterval(check, 15_000);
    return () => clearInterval(id);
  }, [expiresAt]);
  return expired;
}
