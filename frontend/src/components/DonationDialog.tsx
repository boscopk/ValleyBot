import { useState } from "react";
import { useForm, Controller } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { HeartHandshake } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { useSendDonation } from "@/hooks/useProfile";

const schema = z.object({
  amount: z.coerce.number().positive("O valor precisa ser maior que zero"),
  payment_method: z.enum(["pix", "cartao", "boleto"]),
});

type Values = z.infer<typeof schema>;

const METHOD_LABELS: Record<Values["payment_method"], string> = {
  pix: "Pix",
  cartao: "Cartão de crédito",
  boleto: "Boleto",
};

export function DonationDialog() {
  const [open, setOpen] = useState(false);
  const sendDonation = useSendDonation();

  const { register, control, handleSubmit, reset, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { amount: 10, payment_method: "pix" },
  });

  const onSubmit = handleSubmit((data) => {
    sendDonation.mutate(data, {
      onSuccess: () => {
        setOpen(false);
        reset();
      },
    });
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) reset();
      }}
    >
      <DialogTrigger asChild>
        <Button className="gap-2 rounded-xl bg-gradient-harvest text-foreground hover:brightness-105">
          <HeartHandshake className="h-4 w-4" />
          Apoiar o projeto
        </Button>
      </DialogTrigger>
      <DialogContent className="border-wood-bevel">
        <DialogHeader>
          <DialogTitle className="font-display">Apoiar o ValleyBot</DialogTitle>
          <DialogDescription>
            Uma pequena ajuda pra manter o assistente no ar. Escolha o valor e a forma de
            pagamento.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <div className="space-y-2">
            <Label htmlFor="donation-amount">Valor (R$)</Label>
            <Input
              id="donation-amount"
              type="number"
              step="0.01"
              min="0.01"
              {...register("amount")}
            />
            {formState.errors.amount && (
              <p className="text-sm text-destructive">{formState.errors.amount.message}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="donation-method">Forma de pagamento</Label>
            <Controller
              control={control}
              name="payment_method"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="donation-method">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {(Object.keys(METHOD_LABELS) as Values["payment_method"][]).map((value) => (
                      <SelectItem key={value} value={value}>
                        {METHOD_LABELS[value]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
          </div>

          <DialogFooter>
            <Button
              type="submit"
              className="rounded-xl bg-gradient-harvest text-foreground"
              disabled={sendDonation.isPending}
            >
              {sendDonation.isPending ? "Enviando..." : "Confirmar"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
