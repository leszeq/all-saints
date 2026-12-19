"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { formatAdminApiError } from "@/lib/i18n/api-errors";
import type { AdminApiErrorsDictionary, AdminPersonEditorDictionary } from "@/lib/i18n/types";
import { publicationRevisionsApi, type PublicationRevision } from "@/lib/api";

function localDateTimeValue(value: Date): string {
  const local = new Date(value.getTime() - value.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

function defaultExceptionExpiry(): string {
  const expiry = new Date();
  expiry.setDate(expiry.getDate() + 7);
  return localDateTimeValue(expiry);
}

export function PersonRevisionReviewPanel({
  personId,
  revision,
  copy,
  apiErrors,
}: {
  personId: string;
  revision: PublicationRevision;
  copy: AdminPersonEditorDictionary["workflow"];
  apiErrors: AdminApiErrorsDictionary;
}) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const [expiresAt, setExpiresAt] = useState(defaultExceptionExpiry);

  const onPublished = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["person", personId] }),
      queryClient.invalidateQueries({ queryKey: ["person-revision", personId] }),
      queryClient.invalidateQueries({ queryKey: ["editorial"] }),
    ]);
    router.push(`/dashboard/persons/${personId}`);
    router.refresh();
  };

  const publishMutation = useMutation({
    mutationFn: () => publicationRevisionsApi.publish(revision.id, { expected_version: revision.version }),
    onSuccess: onPublished,
  });

  const exceptionPublishMutation = useMutation({
    mutationFn: async () => {
      await publicationRevisionsApi.createPublicationException(revision.id, {
        expected_version: revision.version,
        reason: reason.trim(),
        expires_at: new Date(expiresAt).toISOString(),
      });
      return publicationRevisionsApi.publish(revision.id, { expected_version: revision.version });
    },
    onSuccess: onPublished,
  });

  const error = publishMutation.error ?? exceptionPublishMutation.error;
  const validReason = reason.trim().length >= 20;
  const validExpiry = Boolean(expiresAt);
  const previewSummary = typeof revision.payload.summary_pl === "string"
    ? revision.payload.summary_pl
    : "—";
  const previewBiography = typeof revision.payload.biography_pl === "string"
    ? revision.payload.biography_pl
    : "—";

  return (
    <section className="rounded-xl border border-border bg-card p-6" aria-labelledby="revision-review-title">
      <h2 id="revision-review-title" className="text-lg font-semibold text-foreground">
        {copy.reviewPublishTitle}
      </h2>
      <p className="mt-2 text-sm leading-6 text-muted-foreground">
        {copy.reviewPublishDescription}
      </p>
      <section className="mt-4 rounded-lg border border-border bg-muted/20 p-4" aria-labelledby="revision-review-preview-title">
        <h3 id="revision-review-preview-title" className="text-sm font-semibold text-foreground">
          {copy.reviewPreviewTitle}
        </h3>
        <p className="mt-3 text-xs font-semibold text-muted-foreground">{copy.reviewPreviewChangeSummary}</p>
        <p className="mt-1 whitespace-pre-wrap text-sm leading-6 text-foreground">
          {revision.change_summary || copy.reviewNoChangeSummary}
        </p>
        <div className="mt-4 space-y-3">
          <div>
            <p className="text-xs font-semibold text-muted-foreground">{copy.reviewPreviewSummary}</p>
            <p className="mt-1 whitespace-pre-wrap text-sm leading-6 text-foreground">{previewSummary}</p>
          </div>
          <details>
            <summary className="cursor-pointer text-xs font-semibold text-primary">
              {copy.reviewPreviewBiography}
            </summary>
            <p className="mt-2 max-h-80 overflow-y-auto whitespace-pre-wrap text-sm leading-6 text-foreground">
              {previewBiography}
            </p>
          </details>
        </div>
      </section>
      <button
        type="button"
        onClick={() => publishMutation.mutate()}
        disabled={publishMutation.isPending || exceptionPublishMutation.isPending}
        className="mt-4 inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {publishMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
        {copy.publishRevisionAction}
      </button>

      <details className="mt-5 rounded-lg border border-amber-300/70 bg-amber-50/60 p-4 dark:border-amber-900/60 dark:bg-amber-950/20">
        <summary className="cursor-pointer text-sm font-semibold text-amber-950 dark:text-amber-100">
          {copy.sourceExceptionTitle}
        </summary>
        <p className="mt-3 text-xs leading-5 text-amber-950/80 dark:text-amber-100/80">
          {copy.sourceExceptionDescription}
        </p>
        <form
          className="mt-4 space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (validReason && validExpiry) exceptionPublishMutation.mutate();
          }}
        >
          <label className="block text-sm font-medium text-foreground" htmlFor="publication-exception-reason">
            {copy.exceptionReasonLabel}
            <textarea
              id="publication-exception-reason"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              minLength={20}
              maxLength={1000}
              required
              rows={3}
              className="mt-1 block w-full rounded-lg border border-input bg-background px-3 py-2 text-sm font-normal outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
            />
            <span className="mt-1 block text-xs text-muted-foreground">{copy.exceptionReasonHint}</span>
          </label>
          <label className="block text-sm font-medium text-foreground" htmlFor="publication-exception-expiry">
            {copy.exceptionExpiresAtLabel}
            <input
              id="publication-exception-expiry"
              type="datetime-local"
              value={expiresAt}
              onChange={(event) => setExpiresAt(event.target.value)}
              required
              className="mt-1 block w-full rounded-lg border border-input bg-background px-3 py-2 text-sm font-normal outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 sm:max-w-sm"
            />
          </label>
          <button
            type="submit"
            disabled={!validReason || !validExpiry || publishMutation.isPending || exceptionPublishMutation.isPending}
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-amber-700/40 px-4 text-sm font-semibold text-amber-950 hover:bg-amber-100 disabled:cursor-not-allowed disabled:opacity-50 dark:text-amber-100 dark:hover:bg-amber-900/40"
          >
            {exceptionPublishMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
            {copy.exceptionSubmitAction}
          </button>
        </form>
      </details>

      {error && (
        <p className="mt-4 rounded-lg border border-destructive/25 bg-destructive/5 px-4 py-3 text-sm text-destructive" role="alert">
          {formatAdminApiError(error, apiErrors)}
        </p>
      )}
    </section>
  );
}
