import { describe, expect, it } from "vitest";

import { richTextToPlainText, truncatePlainText } from "./richtext";

const document = {
  type: "doc",
  content: [
    {
      type: "paragraph",
      content: [
        { type: "text", text: "Erro " },
        { type: "text", text: "na emissão", marks: [{ type: "bold" }] },
      ],
    },
    {
      type: "paragraph",
      content: [{ type: "text", text: "de NFe." }],
    },
  ],
};

describe("rich text", () => {
  it("extrai o texto puro de todas as folhas", () => {
    expect(richTextToPlainText(document)).toBe("Erro na emissão de NFe.");
  });

  it("ignora documento nulo", () => {
    expect(richTextToPlainText(null)).toBe("");
  });

  it("trunca preservando o limite e sinalizando", () => {
    expect(truncatePlainText("abcdefghij", 5)).toBe("abcde…");
    expect(truncatePlainText("abc", 5)).toBe("abc");
  });
});
