import { useEffect, useState } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";
import { AlertCircle, Ban, BookOpen, Pencil, RotateCw, Send, Undo2, User, X } from "lucide-react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Checkbox } from "@/components/ui/checkbox";
import { shouldWarnOnEdit, skipEditWarning } from "@/lib/editWarning";
import { splitSources, type AnswerSource } from "@/lib/answerSources";

interface ChatMessageProps {
  message: string;
  isUser: boolean;
  timestamp?: Date;
  /** Junimo desta conversa (mesma cor do item no sidebar). */
  assistantAvatar: string;
  /** Mensagem do usuário que não foi entregue: mostra o motivo e as ações. */
  /** `nextRetryAt`: está na fila, o app tenta de novo sozinho nesse horário. */
  failed?: { error: string; retryable: boolean; nextRetryAt?: number };
  /** Aguardando resposta (fica levemente apagada). */
  sending?: boolean;
  onRetry?: () => void;
  onDiscard?: () => void;
  /** Bloqueia "Tentar de novo" enquanto outra mensagem está sendo enviada. */
  retryDisabled?: boolean;
  /** Pergunta que a pessoa parou antes da resposta: Reenviar / Editar / Descartar. */
  cancelled?: boolean;
  /** Reenvia; com `text`, reenvia a versão editada. */
  onResend?: (text?: string) => void;
  /** Pergunta já respondida: lápis pra editar (apaga o que vem depois). */
  onEdit?: (text: string) => void;
  /** Quantas mensagens a edição apaga (pro aviso). */
  editRemoves?: number;
  /** Lápis desligado (uma resposta está sendo gerada). */
  editDisabled?: boolean;
  /** "Edição não aplicada" — a edição falhou e a conversa voltou ao original. */
  editNotice?: string;
  onDismissEditNotice?: () => void;
}

// Tabela larga rola de lado dentro da bolha em vez de empurrar a bolha pra
// fora da tela (no celular uma tabela de 4 colunas já não cabe).
const markdownComponents: Components = {
  // links (ex.: "Fonte: [Vincent](wiki)") abrem em outra aba, sem tirar a pessoa do chat
  a: ({ node: _node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer" />,
  table: ({ node: _node, ...props }) => (
    <div className="-mx-1 my-2 overflow-x-auto px-1">
      <table {...props} className="my-0 min-w-full" />
    </div>
  ),
};

const actionBtn =
  "inline-flex items-center gap-1 rounded-lg px-3 py-1.5 sm:px-2.5 sm:py-1 text-xs font-medium transition-smooth disabled:opacity-50";
const primaryBtn = cn(actionBtn, "bg-primary text-primary-foreground hover:brightness-110");
const ghostBtn = cn(actionBtn, "font-normal text-muted-foreground hover:bg-muted hover:text-foreground");

// Classes do @tailwindcss/typography ajustadas pro tamanho de uma bolha de
// chat: espaçamento mais compacto e cor sempre herdada da bolha (light/dark),
// em vez da paleta cinza padrão do plugin.
const markdownClasses = cn(
  "prose prose-sm max-w-none [&_*]:text-inherit",
  "prose-p:my-2 prose-headings:my-2 prose-headings:font-semibold",
  "prose-ul:my-2 prose-ol:my-2 prose-li:my-0.5",
  "prose-strong:font-semibold prose-a:text-primary prose-a:underline",
  "prose-blockquote:border-l-2 prose-blockquote:border-current/30 prose-blockquote:pl-3 prose-blockquote:italic",
  "prose-code:rounded prose-code:bg-foreground/10 prose-code:px-1 prose-code:py-0.5 prose-code:before:content-none prose-code:after:content-none",
  "prose-pre:my-2 prose-pre:rounded-md prose-pre:bg-black/80 prose-pre:text-white",
  "first:[&>*]:mt-0 last:[&>*]:mb-0",
);

/** Rodapé da bolha com as páginas da wiki usadas na resposta — discreto,
 * separado do texto, links abrem em outra aba. */
function SourcesFooter({ sources }: { sources: AnswerSource[] }) {
  return (
    <p className="mt-2.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 border-t border-current/10 pt-2 text-[11px] leading-snug opacity-60">
      <BookOpen className="h-3 w-3 shrink-0" aria-hidden />
      <span className="sr-only">Fonte:</span>
      {sources.map((s, i) => (
        <span key={`${s.label}-${i}`} className="inline-flex items-center gap-1.5">
          {i > 0 && <span aria-hidden>·</span>}
          {s.url ? (
            <a
              href={s.url}
              target="_blank"
              rel="noopener noreferrer"
              className="underline decoration-current/30 underline-offset-2 transition-smooth hover:decoration-current"
            >
              {s.label}
            </a>
          ) : (
            <span>{s.label}</span>
          )}
        </span>
      ))}
    </p>
  );
}

/** " Tentando de novo sozinho em 18s." — atualiza a cada segundo. */
function RetryCountdown({ at }: { at: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const s = Math.max(0, Math.ceil((at - now) / 1000));
  const when = s >= 60 ? `${Math.floor(s / 60)}min${s % 60 ? ` ${s % 60}s` : ""}` : `${s}s`;
  return <> Tentando de novo sozinho em {when}.</>;
}

export function ChatMessage({
  message,
  isUser,
  timestamp,
  assistantAvatar,
  failed,
  sending,
  onRetry,
  onDiscard,
  retryDisabled,
  cancelled,
  onResend,
  onEdit,
  editRemoves = 0,
  editDisabled,
  editNotice,
  onDismissEditNotice,
}: ChatMessageProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(message);
  const [confirming, setConfirming] = useState(false);
  const answer = isUser ? null : splitSources(message);
  const [dontAskAgain, setDontAskAgain] = useState(false);

  const startEdit = () => {
    setDraft(message);
    setEditing(true);
  };
  // pergunta parada: reenvia editada; pergunta respondida: edição de verdade
  const editingAnswered = !cancelled && !!onEdit;
  const busy = editingAnswered ? editDisabled : retryDisabled;
  const applyEdit = () => {
    const text = draft.trim();
    if (!text) return;
    setEditing(false);
    setConfirming(false);
    if (dontAskAgain) skipEditWarning();
    onEdit?.(text);
  };
  const submitEdit = () => {
    const text = draft.trim();
    if (!text || busy) return;
    if (!editingAnswered) {
      setEditing(false);
      onResend?.(text);
      return;
    }
    // o aviso só aparece na hora de enviar (dá pra escrever com calma antes)
    if (editRemoves > 0 && shouldWarnOnEdit()) {
      setDontAskAgain(false);
      setConfirming(true);
      return;
    }
    applyEdit();
  };

  return (
    <div
      className={cn(
        "group flex gap-3 mb-6 animate-in fade-in slide-in-from-bottom-2 duration-300",
        isUser ? "flex-row-reverse" : "flex-row",
      )}
    >
      <div
        className={cn(
          "flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center shadow-soft",
          isUser ? "bg-chat-user text-chat-user-foreground" : "bg-card",
        )}
      >
        {isUser ? (
          <User className="h-4 w-4" />
        ) : (
          <img src={assistantAvatar} alt="" className="h-6 w-6 object-contain" />
        )}
      </div>

      <div
        className={cn(
          "flex flex-col min-w-0",
          // editando: ocupa a largura toda (no celular 80% fica apertado pra digitar)
          editing ? "flex-1" : "max-w-[85%] sm:max-w-[80%]",
          isUser ? "items-end" : "items-start",
        )}
      >
        {editing ? (
          <div className="w-full rounded-2xl border-2 border-primary/40 bg-card p-2 shadow-soft">
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  submitEdit();
                } else if (e.key === "Escape") {
                  setEditing(false);
                }
              }}
              autoFocus
              rows={Math.min(6, Math.max(2, draft.split("\n").length))}
              maxLength={2000}
              aria-label="Editar pergunta"
              className="w-full resize-none rounded-xl bg-transparent px-2 py-1.5 text-base sm:text-sm leading-relaxed outline-none"
            />
            <div className="mt-1 flex flex-wrap justify-end gap-2">
              <button type="button" onClick={() => setEditing(false)} className={ghostBtn}>
                Cancelar
              </button>
              <button
                type="button"
                onClick={submitEdit}
                disabled={!draft.trim() || busy}
                className={primaryBtn}
              >
                <Send className="h-3 w-3" />
                Enviar
              </button>
            </div>
          </div>
        ) : (
        <div
          className={cn(
            "max-w-full min-w-0 rounded-2xl px-4 py-3 shadow-soft transition-smooth",
            isUser
              ? "bg-chat-user text-chat-user-foreground rounded-br-md"
              : "bg-chat-bot text-chat-bot-foreground rounded-bl-md border-wood-bevel",
            sending && "opacity-70",
            failed && "opacity-60 ring-2 ring-destructive/50",
            cancelled && "opacity-60",
          )}
        >
          {isUser ? (
            <p className="text-sm leading-relaxed whitespace-pre-wrap">{message}</p>
          ) : (
            <>
              <div className={markdownClasses}>
                <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                  {answer!.body}
                </ReactMarkdown>
              </div>
              {answer!.sources.length > 0 && <SourcesFooter sources={answer!.sources} />}
            </>
          )}
        </div>
        )}

        {cancelled && !editing && (
          <div className="mt-2 flex max-w-full flex-col items-end gap-2 rounded-xl border border-border bg-muted/40 px-3 py-2 text-right">
            <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
              <Ban className="mt-px h-3.5 w-3.5 shrink-0" />
              <span>Você parou esta resposta.</span>
            </p>
            <div className="flex flex-wrap justify-end gap-2">
              {onResend && (
                <button type="button" onClick={() => onResend()} disabled={retryDisabled} className={primaryBtn}>
                  <RotateCw className="h-3 w-3" />
                  Reenviar
                </button>
              )}
              {onResend && (
                <button type="button" onClick={startEdit} className={ghostBtn}>
                  <Pencil className="h-3 w-3" />
                  Editar
                </button>
              )}
              {onDiscard && (
                <button type="button" onClick={onDiscard} className={ghostBtn}>
                  <X className="h-3 w-3" />
                  Descartar
                </button>
              )}
            </div>
          </div>
        )}

        {failed && (
          <div
            role="alert"
            className="mt-2 flex max-w-full flex-col items-end gap-2 rounded-xl border border-destructive/30 bg-destructive/5 px-3 py-2 text-right"
          >
            <p className="flex items-start gap-1.5 text-xs text-destructive">
              <AlertCircle className="mt-px h-3.5 w-3.5 shrink-0" />
              <span>
                Não enviada.{" "}
                {failed.nextRetryAt
                  ? // a contagem já diz quando tenta de novo; tira o "tente de novo" do back
                    failed.error.replace(/\s*Tente de novo[^.]*\.\s*$/, "")
                  : failed.error}
                {failed.nextRetryAt && <RetryCountdown at={failed.nextRetryAt} />}
              </span>
            </p>
            <div className="flex flex-wrap justify-end gap-2">
              {failed.retryable && onRetry && (
                <button
                  type="button"
                  onClick={onRetry}
                  disabled={retryDisabled}
                  className={primaryBtn}
                >
                  <RotateCw className="h-3 w-3" />
                  {failed.nextRetryAt ? "Tentar agora" : "Tentar de novo"}
                </button>
              )}
              {onDiscard && (
                <button type="button" onClick={onDiscard} className={ghostBtn}>
                  <X className="h-3 w-3" />
                  Descartar
                </button>
              )}
            </div>
          </div>
        )}

        {editNotice && !editing && (
          <div
            role="status"
            className="mt-2 flex max-w-full items-start gap-1.5 rounded-xl border border-border bg-muted/40 px-3 py-2 text-xs text-muted-foreground"
          >
            <Undo2 className="mt-px h-3.5 w-3.5 shrink-0" />
            <span>
              Edição não aplicada — a conversa voltou ao que era. {editNotice}
            </span>
            {onDismissEditNotice && (
              <button
                type="button"
                onClick={onDismissEditNotice}
                aria-label="Fechar aviso"
                className="-m-1 ml-1 shrink-0 rounded p-1 hover:bg-muted hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        )}

        {timestamp && !failed && !cancelled && !editing && (
          <div className="mt-1 flex items-center gap-1 px-1">
            {onEdit && (
              <button
                type="button"
                onClick={startEdit}
                disabled={editDisabled}
                title={editDisabled ? "Espere a resposta terminar pra editar" : "Editar pergunta"}
                aria-label="Editar pergunta"
                className={cn(
                  "-my-1 rounded-md p-1.5 text-muted-foreground transition-smooth hover:bg-muted hover:text-foreground disabled:opacity-40 disabled:hover:bg-transparent",
                  // com mouse: só aparece passando por cima da mensagem;
                  // no celular (sem hover) fica sempre visível
                  "[@media(hover:hover)]:opacity-0 [@media(hover:hover)]:group-hover:opacity-100 focus-visible:opacity-100",
                )}
              >
                <Pencil className="h-3.5 w-3.5" />
              </button>
            )}
            <span className="text-xs text-muted-foreground">
              {timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
            </span>
          </div>
        )}

        {onEdit && (
          <AlertDialog open={confirming} onOpenChange={setConfirming}>
            <AlertDialogContent className="w-[calc(100%-1.5rem)] max-w-md rounded-xl">
              <AlertDialogHeader>
                <AlertDialogTitle>Editar esta pergunta?</AlertDialogTitle>
                <AlertDialogDescription>
                  {editRemoves === 1
                    ? "A resposta que vem depois dela vai ser apagada"
                    : `As ${editRemoves} mensagens que vêm depois dela vão ser apagadas`}{" "}
                  e não dá pra recuperar. Se a nova resposta falhar, a conversa fica como está.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <label className="flex cursor-pointer items-center gap-2 text-sm text-muted-foreground">
                <Checkbox
                  checked={dontAskAgain}
                  onCheckedChange={(v) => setDontAskAgain(v === true)}
                />
                Não mostrar de novo
              </label>
              <AlertDialogFooter className="gap-2">
                <AlertDialogCancel className="mt-0">Voltar</AlertDialogCancel>
                <AlertDialogAction
                  onClick={applyEdit}
                  className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                >
                  Apagar e enviar
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        )}
      </div>
    </div>
  );
}
