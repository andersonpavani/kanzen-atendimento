import { describe, expect, it } from "vitest";

import { fold, highlightParts } from "./search";

describe("pesquisa (destaque)", () => {
  it("dobra acentos e caixa", () => {
    expect(fold("João da Silva")).toBe("joao da silva");
    expect(fold("Comércio AÇÃO")).toBe("comercio acao");
  });

  it("destaca o termo mesmo com diferenças de acento e caixa", () => {
    const parts = highlightParts("Falha na emissão de DANFE.", "emissao");
    expect(parts.filter((part) => part.match).map((part) => part.text)).toEqual([
      "emissão",
    ]);
    expect(parts.map((part) => part.text).join("")).toBe("Falha na emissão de DANFE.");
  });

  it("destaca múltiplos termos e preserva o texto original", () => {
    const parts = highlightParts("Cliente João relata falha no DANFE", "joao danfe");
    expect(parts.filter((part) => part.match).map((part) => part.text)).toEqual([
      "João",
      "DANFE",
    ]);
    expect(parts.map((part) => part.text).join("")).toBe("Cliente João relata falha no DANFE");
  });

  it("devolve o texto inteiro quando não há correspondência", () => {
    expect(highlightParts("abc", "xyz")).toEqual([{ text: "abc", match: false }]);
  });
});
