import { expect, test } from "vitest";
import { fromAddress } from "./draft";

test.each([
  ["https://geocodify.com/pricing", "Geocodify", "https://geocodify.com/pricing"],
  [" www.weatherbit.io/pricing ", "Weatherbit", "https://www.weatherbit.io/pricing"],
  ["docs.example.co.uk", "Example", "https://docs.example.co.uk/"],
])("%s", (text, name, url) => {
  expect(fromAddress(text)).toMatchObject({ name, url });
});

test.each(["", "geocodify", "two words.com", "javascript:alert(1)", "127.0.0.1"])(
  "%s is not an address",
  (text) => {
    expect(fromAddress(text)).toBeNull();
  },
);
