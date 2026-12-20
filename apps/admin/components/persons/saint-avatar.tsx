"use client";

import { useEffect, useState } from "react";
import * as Avatar from "@radix-ui/react-avatar";
import { sourcesApi } from "@/lib/api";
import { cn } from "@/lib/utils";

export interface SaintAvatarData {
  url: string;
  thumbnail_url?: string | null;
  title?: string | null;
}

interface SaintAvatarProps {
  name: string;
  avatar?: SaintAvatarData | null;
  className?: string;
  privatePreview?: boolean;
}

function getInitials(name: string) {
  const words = name
    .replace(/^(św\.|bł\.|czcigodny|sługa boży)\s+/i, "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!words.length) return "†";
  return `${words[0]?.[0] ?? ""}${words.length > 1 ? words.at(-1)?.[0] ?? "" : ""}`.toUpperCase();
}

export function SaintAvatar({ name, avatar, className, privatePreview = false }: SaintAvatarProps) {
  const source = avatar?.thumbnail_url || avatar?.url;
  const storageKey = privatePreview ? uploadedObjectKey(source) : null;
  const [privateAvatar, setPrivateAvatar] = useState<{
    storageKey: string;
    url: string;
  } | null>(null);

  useEffect(() => {
    if (!storageKey) return;
    let cancelled = false;
    let previewUrl: string | null = null;

    void sourcesApi.previewAvatar(storageKey).then(({ data }) => {
      previewUrl = URL.createObjectURL(data);
      if (cancelled) {
        URL.revokeObjectURL(previewUrl);
      } else {
        setPrivateAvatar({ storageKey, url: previewUrl });
      }
    }).catch(() => undefined);

    return () => {
      cancelled = true;
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [storageKey]);

  const avatarSource = storageKey
    ? privateAvatar?.storageKey === storageKey
      ? privateAvatar.url
      : undefined
    : source;

  return (
    <Avatar.Root
      className={cn(
        "relative flex shrink-0 items-center justify-center overflow-hidden rounded-full border border-primary/15 bg-gradient-to-br from-primary/15 via-primary/5 to-background shadow-sm",
        className,
      )}
    >
      {avatarSource && (
        <Avatar.Image
          src={avatarSource}
          alt={avatar?.title || `Portret: ${name}`}
          className="h-full w-full object-cover"
        />
      )}
      <Avatar.Fallback
        delayMs={avatarSource ? 250 : 0}
        className="flex h-full w-full items-center justify-center font-serif font-semibold tracking-wide text-primary"
      >
        {getInitials(name)}
      </Avatar.Fallback>
    </Avatar.Root>
  );
}

function uploadedObjectKey(source: string | null | undefined): string | null {
  if (!source) return null;
  try {
    const url = new URL(source, "http://localhost");
    const marker = "/images/files/";
    const markerIndex = url.pathname.indexOf(marker);
    return markerIndex >= 0
      ? decodeURIComponent(url.pathname.slice(markerIndex + marker.length))
      : null;
  } catch {
    return null;
  }
}
