export interface PublicationReviewBadge {
  label: string;
  date: string;
}

export function getPublicationReviewBadge(
  value: unknown,
  label: string,
  locale: string,
): PublicationReviewBadge | null {
  if (typeof value !== "string") return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;

  return {
    label,
    date: new Intl.DateTimeFormat(locale, {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: "Europe/Warsaw",
    }).format(date),
  };
}
