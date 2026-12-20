"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, RotateCcw } from "lucide-react";
import { useRouter } from "next/navigation";
import { formatAdminApiError } from "@/lib/i18n/api-errors";
import type { AdminApiErrorsDictionary, AdminPersonEditorDictionary } from "@/lib/i18n/types";
import {
  publicationRevisionsApi,
  type PersonRevisionHistoryItem,
} from "@/lib/api";

export function PersonRevisionHistoryPanel({
  personId,
  personVersion,
  revisions,
  hasActiveRevision,
  isLoading,
  isError,
  copy,
  apiErrors,
}: {
  personId: string;
  personVersion: number;
  revisions: PersonRevisionHistoryItem[];
  hasActiveRevision: boolean;
  isLoading: boolean;
  isError: boolean;
  copy: AdminPersonEditorDictionary["workflow"];
  apiErrors: AdminApiErrorsDictionary;
}) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const rollbackMutation = useMutation({
    mutationFn: (revisionId: string) =>
      publicationRevisionsApi.rollback(revisionId, { expected_version: personVersion }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["person", personId] }),
        queryClient.invalidateQueries({ queryKey: ["person-revision", personId] }),
        queryClient.invalidateQueries({ queryKey: ["person-revision-history", personId] }),
        queryClient.invalidateQueries({ queryKey: ["editorial"] }),
      ]);
      router.refresh();
    },
  });

  return (
    <section className="rounded-xl border border-border bg-card p-6" aria-labelledby="revision-history-title">
      <h2 id="revision-history-title" className="text-lg font-semibold text-foreground">
        {copy.historyTitle}
      </h2>
      <p className="mt-2 text-sm leading-6 text-muted-foreground">
        {hasActiveRevision ? copy.rollbackBlockedActiveDraft : copy.historyDescription}
      </p>

      {rollbackMutation.error && (
        <p className="mt-3 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive" role="alert">
          {formatAdminApiError(rollbackMutation.error, apiErrors)}
        </p>
      )}

      {isLoading ? (
        <p className="mt-4 text-sm text-muted-foreground">{copy.historyLoading}</p>
      ) : isError ? (
        <p className="mt-4 text-sm text-destructive" role="alert">{copy.historyLoadFailed}</p>
      ) : revisions.length === 0 ? (
        <p className="mt-4 text-sm text-muted-foreground">{copy.historyEmpty}</p>
      ) : (
        <ol className="mt-4 divide-y divide-border">
          {revisions.map((revision) => (
            <li key={revision.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-sm font-semibold text-foreground">
                {copy.historyRevisionPrefix} {revision.revision_number}
                {revision.is_current && (
                  <span className="ml-2 rounded-full bg-primary/10 px-2 py-0.5 text-xs text-primary">
                    {copy.historyCurrentVersion}
                  </span>
                )}
                  <span className="ml-2 font-normal text-muted-foreground">
                    {new Intl.DateTimeFormat("pl-PL", { dateStyle: "medium" }).format(
                      new Date(revision.created_at),
                    )}
                  </span>
                </p>
                {revision.change_summary && (
                  <p className="mt-1 text-sm text-muted-foreground">{revision.change_summary}</p>
                )}
              </div>
              <button
                type="button"
                onClick={() => rollbackMutation.mutate(revision.id)}
                disabled={hasActiveRevision || revision.is_current || rollbackMutation.isPending}
                className="inline-flex min-h-9 shrink-0 items-center justify-center gap-2 rounded-lg border border-border px-3 py-2 text-sm font-medium text-foreground transition-colors hover:bg-muted disabled:cursor-not-allowed disabled:opacity-50"
              >
                {rollbackMutation.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <RotateCcw className="h-4 w-4" aria-hidden="true" />
                )}
                {revision.is_current
                  ? copy.historyCurrentVersion
                  : rollbackMutation.isPending
                    ? copy.rollbackPending
                    : copy.rollbackAction}
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
