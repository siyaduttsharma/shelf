import { useState } from "react";
import type { MediaType } from "../types";

/** The physical shape of each medium carries the hierarchy:
 *  movies 2:3 posters, podcasts 1:1 cover art, articles landscape thumbnails. */
export const ASPECT: Record<MediaType, string> = {
  movie: "aspect-[2/3]",
  podcast: "aspect-square",
  article: "aspect-[16/10]",
};

const FALLBACK: Record<MediaType, string> = {
  movie: "bg-plum text-linen",
  podcast: "bg-hairline text-plum",
  article: "bg-linen text-plum",
};

interface Props {
  src?: string;
  title: string;
  creator: string;
  type: MediaType;
  className?: string;
  size?: "sm" | "lg";
}

export default function CoverArt({ src, title, creator, type, className = "", size = "sm" }: Props) {
  const [failed, setFailed] = useState(false);
  const showImg = src && !failed;
  return (
    <div className={`${ASPECT[type]} ${className} relative overflow-hidden border border-hairline shrink-0`}>
      {showImg ? (
        <img
          src={src}
          alt={`${title} cover`}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
          className="h-full w-full object-cover"
        />
      ) : (
        // Typeset cover when no artwork is available: a printed-matter look, not a grey box.
        <div className={`h-full w-full flex flex-col justify-between ${FALLBACK[type]} ${size === "lg" ? "p-4" : "p-1.5"}`}>
          {type === "article" && <div className="h-[3px] w-1/3 bg-rust" />}
          <div
            className={`font-serif leading-[1.05] ${size === "lg" ? "text-xl" : "text-[9px]"} line-clamp-4`}
          >
            {title}
          </div>
          <div className={`font-mono opacity-70 truncate ${size === "lg" ? "text-[10px]" : "text-[6.5px]"}`}>
            {creator}
          </div>
        </div>
      )}
    </div>
  );
}
