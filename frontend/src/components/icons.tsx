import type { IconName } from "../api/client";

const PATHS = {
  folder: "M3.5 7.500a2 2 0 0 1 2-2h4l2 2.500h7a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z",
  mail: "M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Zm-1 2.500 8 6 8-6",
  search: "M17.500 11a6.500 6.500 0 1 1-13 0 6.500 6.500 0 0 1 13 0ZM16 16l4.500 4.500",
  weather: "M7 18.500h10a4 4 0 0 0 .6-7.950A6 6 0 0 0 6.100 10.100 4.250 4.250 0 0 0 7 18.500Z",
  map: "M12 21s7-6.200 7-11.500a7 7 0 0 0-14 0C5 14.800 12 21 12 21Zm2.500-11.500a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0Z",
  chat: "M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-6l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z",
  payment: "M5 5.500h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2ZM3 10h18M7 15h4",
  image:
    "M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm5 5.500a1.500 1.500 0 1 1-3 0 1.500 1.500 0 0 1 3 0ZM21 16l-5-5L6 20",
  audio: "M4 10v4M8 6.500v11M12 3.500v17M16 7.500v9M20 10.500v3",
  code: "m8 7-5 5 5 5m8-10 5 5-5 5M13.500 5l-3 14",
  data: "M20 6c0 1.700-3.600 3-8 3S4 7.700 4 6s3.600-3 8-3 8 1.300 8 3Zm0 0v12c0 1.700-3.600 3-8 3s-8-1.300-8-3V6m16 6c0 1.700-3.600 3-8 3s-8-1.300-8-3",
  ai: "M11 4l1.800 5.200L18 11l-5.200 1.800L11 18l-1.800-5.200L4 11l5.200-1.800zM18.500 15.500v5M16 18h5",
  lock: "M7.500 11h9a2.500 2.500 0 0 1 2.500 2.500v4a2.500 2.500 0 0 1-2.500 2.500h-9A2.500 2.500 0 0 1 5 17.500v-4A2.500 2.500 0 0 1 7.500 11ZM8 11V8a4 4 0 0 1 8 0v3",
  eye: "M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  alert: "M12 4 2.800 19.500h18.400zM12 10v4.500M12 17v.200",
  download: "M12 4v11m-4.500-4 4.500 4.500L16.500 11M5 20h14",
  upload: "M12 16V5M7.500 9 12 4.500 16.500 9M5 20h14",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  menu: "M4 7h16M4 12h16M4 17h16",
  close: "M6 6l12 12M18 6 6 18",
  sun: "M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM12 2.500V5m0 14v2.500M2.500 12H5m14 0h2.500M5.300 5.300 7 7m10 10 1.700 1.700M5.300 18.700 7 17M17 7l1.700-1.700",
  moon: "M20 14.500A8.500 8.500 0 0 1 9.500 4a8.500 8.500 0 1 0 10.500 10.500Z",
  plus: "M12 5v14M5 12h14",
  trash: "M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13",
  check: "m5 12.500 4.500 4.500L19 7.500",
} as const;

export type AnyIcon = keyof typeof PATHS;

export function Icon({ name, size = 20 }: { name: AnyIcon; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="flex-none"
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}

const TONES = {
  mint: "bg-pale text-mint",
  blue: "bg-[light-dark(#dff3ff,#12303f)] text-[light-dark(#0b5fa8,#8fd0ff)]",
  violet: "bg-[light-dark(#ece5ff,#2b2348)] text-[light-dark(#5a35c4,#c5b2ff)]",
  teal: "bg-[light-dark(#d6f5f6,#103438)] text-[light-dark(#0a6d78,#84e3ec)]",
  orange: "bg-[light-dark(#ffe8d9,#40271a)] text-[light-dark(#a8470c,#ffba91)]",
  pink: "bg-[light-dark(#ffe3ee,#421f30)] text-[light-dark(#a82358,#ffadcb)]",
};
type Tone = keyof typeof TONES;
const TONE_OF: Record<IconName, Tone> = {
  folder: "mint",
  mail: "blue",
  search: "violet",
  weather: "teal",
  map: "orange",
  chat: "mint",
  payment: "orange",
  image: "pink",
  audio: "violet",
  code: "teal",
  data: "blue",
  ai: "pink",
};
export const ICONS = Object.keys(TONE_OF) as IconName[];

/** The coloured square of a Datasheet, a collection or a user. Without an icon it has the first letter. */
export function Tile({ icon, name, big }: { icon?: IconName | null; name: string; big?: boolean }) {
  const tones = Object.keys(TONES) as Tone[];
  const sum = [...name].reduce((n, c) => n + c.charCodeAt(0), 0);
  const tone = icon ? TONE_OF[icon] : tones[sum % tones.length]!;
  return (
    <span
      className={`grid flex-none place-items-center ${TONES[tone]} ${big ? "size-15 rounded-[18px]" : "size-11.5 rounded-[14px]"}`}
      aria-hidden="true"
    >
      {icon ? (
        <Icon name={icon} size={big ? 30 : 22} />
      ) : (
        <span className={`font-serif leading-none ${big ? "text-4xl" : "text-2xl"}`}>
          {name.charAt(0).toUpperCase()}
        </span>
      )}
    </span>
  );
}
