/**
 * Mods "Meu jogo": quais mods a pessoa joga. O back busca também na wiki de
 * cada mod marcado (`mods` no /chat/send e /chat/edit) e, se a pergunta for
 * claramente de um mod desligado, devolve `suggest_mods` — o front só SUGERE
 * ligar, nunca liga sozinho.
 *
 * - Logado: o back salva os mods na conversa (`ChatHistory.mods`); ao abrir
 *   uma conversa, a seleção dela volta.
 * - A última escolha fica no navegador e vale pra conversa nova e pro visitante.
 */
export type ModKey = 'sve' | 'rsv';

export interface ModInfo {
  key: ModKey;
  /** Rótulo curto do chip ("+ SVE"). */
  label: string;
  name: string;
  /** Uma linha pro "?" explicar o que é. */
  blurb: string;
}

export const MODS: ModInfo[] = [
  {
    key: 'sve',
    label: 'SVE',
    name: 'Stardew Valley Expanded',
    blurb: 'Novos personagens (Sophia, Olivia, Victor...), áreas e itens, e muda vários do jogo base.',
  },
  {
    key: 'rsv',
    label: 'Ridgeside',
    name: 'Ridgeside Village',
    blurb: 'Uma vila nova na montanha, com dezenas de moradores, festivais e missões.',
  },
];

export const MOD_BY_KEY: Record<ModKey, ModInfo> = Object.fromEntries(
  MODS.map((m) => [m.key, m]),
) as Record<ModKey, ModInfo>;

/** Lista sem repetição, só mods conhecidos, na ordem de MODS. */
export function normalizeMods(mods: readonly unknown[] | null | undefined): ModKey[] {
  const got = new Set((mods ?? []).map((m) => String(m).toLowerCase()));
  return MODS.filter((m) => got.has(m.key)).map((m) => m.key);
}

export const sameMods = (a: readonly ModKey[], b: readonly ModKey[]) =>
  a.length === b.length && a.every((m, i) => m === b[i]);

const KEY = 'valleybot:mods';

export function loadDefaultMods(): ModKey[] {
  try {
    return normalizeMods(JSON.parse(localStorage.getItem(KEY) ?? '[]'));
  } catch {
    return [];
  }
}

export function saveDefaultMods(mods: readonly ModKey[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(mods));
  } catch {
    // navegador sem storage (modo privado antigo): só não lembra a escolha
  }
}

/** Sugestões da tela inicial quando há mod ligado (o pool do back é do jogo base). */
export const MOD_SUGGESTIONS: Record<ModKey, string[]> = {
  sve: [
    'Quem é a Sophia e o que ela gosta de ganhar?',
    'Como libero a Grandpa\'s Farm no SVE?',
    'O que tem de novo na Highlands do SVE?',
    'Quais monstros aparecem na Crimson Badlands?',
  ],
  rsv: [
    'Como chegar em Ridgeside Village?',
    'Quais os presentes favoritos da Alissa?',
    'Quais peixes novos tem no Ridgeside?',
    'Quais moradores do Ridgeside dá pra casar?',
  ],
};
