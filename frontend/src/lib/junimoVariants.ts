import junimoGreen from "@/assets/junimo.png";
import junimoPurple from "@/assets/junimo-purple.png";
import junimoRed from "@/assets/junimo-red.png";
import junimoBlue from "@/assets/junimo-blue.png";

// Pool de cores pra identificar cada conversa na lista do sidebar com um
// Junimo diferente. Pra adicionar uma cor nova: solta o PNG em src/assets/
// (mesmo recorte quadrado, fundo transparente) e inclui aqui.
// junimo-violet.png saiu do pool — fora do padrão visual dos outros.
const VARIANTS = [junimoGreen, junimoPurple, junimoRed, junimoBlue];

/** Mesma conversa sempre cai na mesma cor (hash estável do id). */
export function junimoForChat(id: string): string {
  let hash = 0;
  for (let i = 0; i < id.length; i++) {
    hash = (hash * 31 + id.charCodeAt(i)) >>> 0;
  }
  return VARIANTS[hash % VARIANTS.length];
}
