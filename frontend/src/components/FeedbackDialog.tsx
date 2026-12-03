import { useState, type ReactNode } from "react";
import { useForm, Controller } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { MessageSquareHeart } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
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
import { useSendFeedback } from "@/hooks/useProfile";

const schema = z.object({
  type: z.enum(["bug", "feature", "general"]),
  title: z.string().max(80, "Máximo de 80 caracteres").optional(),
  content: z
    .string()
    .min(10, "Conte com um pouco mais de detalhe (mínimo 10 caracteres)")
    .max(1000, "Máximo de 1000 caracteres"),
});

type Values = z.infer<typeof schema>;

const TYPE_LABELS: Record<Values["type"], string> = {
  bug: "Encontrei um bug",
  feature: "Sugestão de melhoria",
  general: "Comentário geral",
};

interface FeedbackDialogProps {
  /** Botão que abre o diálogo. Padrão: botão "Enviar feedback". */
  trigger?: ReactNode;
}

export function FeedbackDialog({ trigger }: FeedbackDialogProps) {
  const [open, setOpen] = useState(false);
  const sendFeedback = useSendFeedback();

  const { register, control, handleSubmit, reset, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { type: "general", title: "", content: "" },
  });

  const onSubmit = handleSubmit((data) => {
    sendFeedback.mutate(
      { type: data.type, content: data.content, title: data.title || null },
      {
        onSuccess: () => {
          setOpen(false);
          reset();
        },
      },
    );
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
        {trigger ?? (
          <Button variant="outline" className="gap-2 rounded-xl border-wood-dark/40">
            <MessageSquareHeart className="h-4 w-4" />
            Enviar feedback
          </Button>
        )}
      </DialogTrigger>
      <DialogContent className="border-wood-bevel">
        <DialogHeader>
          <DialogTitle className="font-display">Enviar feedback</DialogTitle>
          <DialogDescription>
            Bug, ideia de melhoria ou só um comentário — toda mensagem ajuda a deixar o
            ValleyBot melhor.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <div className="space-y-2">
            <Label htmlFor="feedback-type">Tipo</Label>
            <Controller
              control={control}
              name="type"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="feedback-type">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {(Object.keys(TYPE_LABELS) as Values["type"][]).map((value) => (
                      <SelectItem key={value} value={value}>
                        {TYPE_LABELS[value]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="feedback-title">Título (opcional)</Label>
            <Input id="feedback-title" {...register("title")} />
            {formState.errors.title && (
              <p className="text-sm text-destructive">{formState.errors.title.message}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="feedback-content">Mensagem</Label>
            <Textarea
              id="feedback-content"
              rows={4}
              placeholder="Descreva o que aconteceu ou o que você gostaria de ver..."
              {...register("content")}
            />
            {formState.errors.content && (
              <p className="text-sm text-destructive">{formState.errors.content.message}</p>
            )}
          </div>

          <DialogFooter>
            <Button
              type="submit"
              className="rounded-xl bg-gradient-farm"
              disabled={sendFeedback.isPending}
            >
              {sendFeedback.isPending ? "Enviando..." : "Enviar"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
