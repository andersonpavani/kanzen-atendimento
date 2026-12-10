import { describe, expect, it } from "vitest";

import { formatCnpj, isValidCnpj } from "./utils";

describe("CNPJ", () => {
  it("normaliza e formata um CNPJ válido", () => {
    expect(formatCnpj("11222333000181")).toBe("11.222.333/0001-81");
    expect(formatCnpj("11.222.333/0001-81")).toBe("11.222.333/0001-81");
  });

  it("aceita CNPJ com dígitos verificadores corretos", () => {
    expect(isValidCnpj("11222333000181")).toBe(true);
    expect(isValidCnpj("11.222.333/0001-81")).toBe(true);
    expect(isValidCnpj("04252011000110")).toBe(true);
  });

  it("rejeita CNPJ inválido, repetido ou com tamanho errado", () => {
    expect(isValidCnpj("11222333000182")).toBe(false);
    expect(isValidCnpj("11111111111111")).toBe(false);
    expect(isValidCnpj("123")).toBe(false);
  });
});
