import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { useDeleteSku } from "@/hooks/use-api";

/**
 * Trash-icon button that deletes a SKU after a confirmation dialog.
 * On success the SKU list is refreshed (the useDeleteSku hook invalidates the
 * "skus" query) and a toast is shown.
 */
export function DeleteSkuButton({ skuId, skuTitle }: { skuId: string; skuTitle: string }) {
  const deleteSku = useDeleteSku();

  function handleConfirm(e: React.MouseEvent) {
    // Keep the dialog open until the request resolves so the user sees the
    // pending/error state instead of it closing immediately.
    e.preventDefault();
    deleteSku.mutate(skuId, {
      onSuccess: () => toast.success(`Deleted "${skuTitle}"`),
      onError: (err: Error) => toast.error(`Delete failed: ${err.message}`),
    });
  }

  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="h-7 w-7 shrink-0 text-muted-foreground hover:text-destructive"
          aria-label={`Delete ${skuTitle}`}
        >
          <Trash2 className="h-4 w-4" />
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete this SKU?</AlertDialogTitle>
          <AlertDialogDescription>
            This permanently deletes <span className="font-medium text-foreground">{skuTitle}</span>{" "}
            and all of its competitor URLs, price history, and alerts. This cannot be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={deleteSku.isPending}>Cancel</AlertDialogCancel>
          <AlertDialogAction
            onClick={handleConfirm}
            disabled={deleteSku.isPending}
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
          >
            {deleteSku.isPending ? "Deleting…" : "Delete"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
