/** The extraction that is being written. It is kept until it is sent, also through the login. */
export type Draft = { name: string; url: string; domains: string; datasheetId?: string };

const KEY = "extraction-draft";
const EMPTY: Draft = { name: "", url: "", domains: "" };

export function draft(): Draft {
  try {
    return { ...EMPTY, ...JSON.parse(sessionStorage.getItem(KEY) ?? "{}") };
  } catch {
    return EMPTY;
  }
}

export function keep(input: Draft | null) {
  try {
    if (input) sessionStorage.setItem(KEY, JSON.stringify(input));
    else sessionStorage.removeItem(KEY);
  } catch {
    // Without storage it only lasts while the page is open.
  }
}

/** From what somebody pastes, also without https. The name is a guess that can be changed. */
export function fromAddress(text: string): Draft | null {
  const written = text.trim();
  try {
    const url = new URL(/^https?:\/\//i.test(written) ? written : `https://${written}`);
    const parts = url.hostname.split(".");
    if (parts.length < 2 || !/^[a-z]/i.test(parts.at(-1)!)) return null;
    // In example.co.uk the name is one place before.
    const place = parts.length > 2 && /^(co|com|org|net|ac)$/.test(parts.at(-2)!) ? -3 : -2;
    const name = parts.at(place)!;
    return { ...EMPTY, name: name[0]!.toUpperCase() + name.slice(1), url: url.href };
  } catch {
    return null;
  }
}
