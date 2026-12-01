import { Loader2 } from "lucide-react";

/** Fallback de <Suspense> para as rotas com lazy loading. */
export function PageLoader() {
  return (
    <div className="flex flex-1 items-center justify-center py-24">
      <Loader2 className="h-8 w-8 animate-spin text-primary" />
    </div>
  );
}
