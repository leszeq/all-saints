import { useEffect, useState } from "react";
import { useWatch, type Control, type FieldErrors, type UseFormRegister } from "react-hook-form";
import { FileImage, ImagePlus, Info, Upload, X } from "lucide-react";
import type {
  AdminAvatarLicenseKey,
  AdminDomainDictionary,
  AdminPersonEditorDictionary,
} from "@/lib/i18n/types";
import { cn } from "@/lib/utils";
import { sourcesApi } from "@/lib/api";
import { SaintAvatar } from "./saint-avatar";
import type { PersonFormData } from "./person-form-model";
import {
  PERSON_FORM_ERROR_CLASS,
  PERSON_FORM_INPUT_CLASS,
  PERSON_FORM_LABEL_CLASS,
  personErrorId,
  personFieldId,
} from "./person-form-styles";

interface PersonAvatarSectionProps {
  copy: AdminPersonEditorDictionary["avatar"];
  domainCopy: AdminDomainDictionary;
  locale: string;
  control: Control<PersonFormData>;
  register: UseFormRegister<PersonFormData>;
  errors: FieldErrors<PersonFormData>;
  avatarFile: File | null;
  avatarPreview: string | null;
  avatarFileError: string | null;
  selectAvatarFile: (file?: File) => void;
  clearAvatarFile: () => void;
}

function uploadedObjectKey(value: string | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value, "http://localhost");
    const marker = "/images/files/";
    const markerIndex = url.pathname.indexOf(marker);
    return markerIndex >= 0
      ? decodeURIComponent(url.pathname.slice(markerIndex + marker.length))
      : null;
  } catch {
    return null;
  }
}

export function PersonAvatarSection({
  copy,
  domainCopy,
  locale,
  control,
  register,
  errors,
  avatarFile,
  avatarPreview,
  avatarFileError,
  selectAvatarFile,
  clearAvatarFile,
}: PersonAvatarSectionProps) {
  const avatarUrl = useWatch({ control, name: "avatar_url" });
  const canonicalName = useWatch({ control, name: "canonical_name" }) || copy.newPersonFallback;
  const [privateAvatarPreview, setPrivateAvatarPreview] = useState<{
    storageKey: string;
    url: string;
  } | null>(null);
  const avatarStorageKey = uploadedObjectKey(avatarUrl);
  useEffect(() => {
    let cancelled = false;
    let previewUrl: string | null = null;
    if (!avatarStorageKey) return;

    void sourcesApi.previewAvatar(avatarStorageKey).then(({ data }) => {
      previewUrl = URL.createObjectURL(data);
      if (cancelled) {
        URL.revokeObjectURL(previewUrl);
      } else {
        setPrivateAvatarPreview({ storageKey: avatarStorageKey, url: previewUrl });
      }
    }).catch(() => undefined);

    return () => {
      cancelled = true;
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [avatarStorageKey]);
  const privateAvatarPreviewUrl =
    privateAvatarPreview?.storageKey === avatarStorageKey ? privateAvatarPreview.url : null;
  const avatarDisplayUrl = avatarPreview || privateAvatarPreviewUrl || avatarUrl || null;
  const fileSizeFormatter = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 });

  return (
    <div className="grid gap-6 lg:grid-cols-[13rem_1fr]">
      <div className="rounded-xl border border-border bg-muted/25 p-5 text-center">
        <SaintAvatar
          name={canonicalName}
          avatar={avatarDisplayUrl ? { url: avatarDisplayUrl } : null}
          className="mx-auto h-32 w-32 text-3xl"
        />
        <p className="mt-4 text-sm font-semibold text-foreground">{copy.previewTitle}</p>
        <p className="mt-1 text-xs leading-5 text-muted-foreground">
          {copy.previewDescription}
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <span className={PERSON_FORM_LABEL_CLASS}>{copy.diskFile}</span>
          <label
            htmlFor="avatar-file"
            className="flex cursor-pointer items-center justify-center gap-3 rounded-xl border border-dashed border-primary/35 bg-primary/5 px-5 py-6 text-sm text-foreground transition-colors hover:border-primary/60 hover:bg-primary/10"
          >
            <span className="flex h-10 w-10 items-center justify-center rounded-full bg-primary/10 text-primary">
              <Upload className="h-5 w-5" />
            </span>
            <span>
              <strong className="block font-semibold">{copy.chooseFile}</strong>
              <span className="mt-0.5 block text-xs text-muted-foreground">{copy.fileHint}</span>
            </span>
            <input
              key={avatarFile?.name ?? "empty-avatar-file"}
              id="avatar-file"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="sr-only"
              aria-describedby={avatarFileError ? "avatar-file-error" : undefined}
              aria-invalid={avatarFileError ? true : undefined}
              onChange={(event) => selectAvatarFile(event.target.files?.[0])}
            />
          </label>
          {avatarFileError && <p id="avatar-file-error" role="alert" className={PERSON_FORM_ERROR_CLASS}>{avatarFileError}</p>}
          {avatarFile && (
            <div className="mt-2 flex items-center justify-between gap-3 rounded-lg border border-border bg-background px-3 py-2">
              <div className="flex min-w-0 items-center gap-2">
                <FileImage className="h-4 w-4 shrink-0 text-primary" />
                <span className="truncate text-xs font-medium text-foreground">{avatarFile.name}</span>
                <span className="shrink-0 text-xs text-muted-foreground">
                  {fileSizeFormatter.format(avatarFile.size / 1024 / 1024)} MB
                </span>
              </div>
              <button
                type="button"
                onClick={clearAvatarFile}
                className="rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                aria-label={copy.removeFileAriaLabel}
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>

        <div className="sm:col-span-2 flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
          <span className="h-px flex-1 bg-border" />
          {copy.orUseAddress}
          <span className="h-px flex-1 bg-border" />
        </div>

        <div className="sm:col-span-2">
          <label htmlFor={personFieldId("avatar_url")} className={PERSON_FORM_LABEL_CLASS}>{copy.imageUrl}</label>
          <div className="relative">
            <ImagePlus className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              id={personFieldId("avatar_url")}
              {...register("avatar_url")}
              aria-describedby={errors.avatar_url ? personErrorId("avatar_url") : undefined}
              aria-invalid={errors.avatar_url ? true : undefined}
              className={cn(PERSON_FORM_INPUT_CLASS, "pl-9")}
              placeholder={copy.imageUrlPlaceholder}
            />
          </div>
          {errors.avatar_url && <p id={personErrorId("avatar_url")} role="alert" className={PERSON_FORM_ERROR_CLASS}>{errors.avatar_url.message}</p>}
          {avatarFile && (
            <p className="mt-1 text-xs text-muted-foreground">{copy.fileOverridesUrl}</p>
          )}
        </div>

        <div>
          <label htmlFor={personFieldId("avatar_thumbnail_url")} className={PERSON_FORM_LABEL_CLASS}>{copy.thumbnailUrl}</label>
          <input
            id={personFieldId("avatar_thumbnail_url")}
            {...register("avatar_thumbnail_url")}
            aria-describedby={errors.avatar_thumbnail_url ? personErrorId("avatar_thumbnail_url") : undefined}
            aria-invalid={errors.avatar_thumbnail_url ? true : undefined}
            className={PERSON_FORM_INPUT_CLASS}
            placeholder={copy.thumbnailUrlPlaceholder}
          />
          {errors.avatar_thumbnail_url && <p id={personErrorId("avatar_thumbnail_url")} role="alert" className={PERSON_FORM_ERROR_CLASS}>{errors.avatar_thumbnail_url.message}</p>}
        </div>

        <div>
          <label htmlFor={personFieldId("avatar_title")} className={PERSON_FORM_LABEL_CLASS}>{copy.altText}</label>
          <input id={personFieldId("avatar_title")} {...register("avatar_title")} className={PERSON_FORM_INPUT_CLASS} placeholder={`${copy.altTextPrefix} ${canonicalName}`} />
        </div>

        <div>
          <label htmlFor={personFieldId("avatar_license")} className={PERSON_FORM_LABEL_CLASS}>{copy.license}</label>
          <select id={personFieldId("avatar_license")} {...register("avatar_license")} className={PERSON_FORM_INPUT_CLASS}>
            {Object.entries(domainCopy.avatarLicenseLabels).map(([value, label]) => (
              <option key={value} value={value as AdminAvatarLicenseKey}>{label}</option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor={personFieldId("avatar_photographer")} className={PERSON_FORM_LABEL_CLASS}>{copy.photographer}</label>
          <input id={personFieldId("avatar_photographer")} {...register("avatar_photographer")} className={PERSON_FORM_INPUT_CLASS} placeholder={copy.photographerPlaceholder} />
        </div>

        <div className="sm:col-span-2">
          <label htmlFor={personFieldId("avatar_source_url")} className={PERSON_FORM_LABEL_CLASS}>{copy.sourceUrl}</label>
          <input
            id={personFieldId("avatar_source_url")}
            {...register("avatar_source_url")}
            aria-describedby={errors.avatar_source_url ? personErrorId("avatar_source_url") : undefined}
            aria-invalid={errors.avatar_source_url ? true : undefined}
            className={PERSON_FORM_INPUT_CLASS}
            placeholder={copy.sourceUrlPlaceholder}
          />
          {errors.avatar_source_url && <p id={personErrorId("avatar_source_url")} role="alert" className={PERSON_FORM_ERROR_CLASS}>{errors.avatar_source_url.message}</p>}
        </div>

        <div className="sm:col-span-2 flex gap-2 rounded-lg border border-primary/15 bg-primary/5 p-3 text-xs leading-5 text-muted-foreground">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
          {copy.processingHint}
        </div>
      </div>
    </div>
  );
}
