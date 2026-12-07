/**
 * Novidades do ValleyBot, da mais nova pra mais antiga.
 *
 * Pra anunciar algo: acrescente uma entrada NO TOPO com um `id` novo. Quem
 * ainda não viu esse id ganha o pop-up uma vez (ao entrar no chat) e a
 * bolinha em "Novidades" no menu lateral; depois de fechar, não aparece mais.
 */
export interface ReleaseSection {
  title?: string;
  items: string[];
}

export interface Release {
  /** Chave do "já vi" no navegador — nunca reaproveite. */
  id: string;
  /** Data exibida (dd/mm/aaaa). */
  date: string;
  title: string;
  intro?: string;
  sections: ReleaseSection[];
  /** Linha final miúda (créditos, etc.). */
  footer?: string;
}

export const RELEASES: Release[] = [
  {
    id: '2026-12-calculadora',
    date: '08/12/2026',
    title: 'Nova: calculadora de lucro!',
    intro:
      'Quer saber o que plantar pra ganhar mais? Agora o ValleyBot faz a conta de verdade, em vez de só dar dica.',
    sections: [
      {
        title: 'Como usar',
        items: [
          'Pergunte do seu jeito: **"o que plantar no verão pra ganhar mais dinheiro?"** ou **"quanto lucro dá o morango?"**.',
          'Vem uma tabela com as plantações mais lucrativas da estação: quantas colheitas dá, e o lucro **vendendo cru**, no **barril** e na **conserva**, já descontando semente e fertilizante.',
          'Depois é só contar como está seu jogo: **"faltam 10 dias, sou nível 6 e tenho barril"**. Ele refaz a conta com isso.',
          'Dá pra informar: estação (ou Estufa), dias que faltam, nível de cultivo, fertilizante, profissões (Cultivador, Agricultor, Artesão) e quantas plantas ou quanto ouro quer gastar.',
        ],
      },
      {
        title: 'Também melhoramos',
        items: [
          '**Dicas mais confiáveis:** as listas de dicas agora só trazem o que está na wiki. Nada de dica genérica ou inventada.',
          '**Mais estável:** se a IA principal estiver sobrecarregada, outra responde no lugar.',
        ],
      },
    ],
    footer: 'Cálculo baseado no Stardew Profits (código aberto, licença MIT). Por enquanto só para o jogo base.',
  },
  {
    id: '2026-12-mods',
    date: '07/12/2026',
    title: 'Agora o ValleyBot conhece mods!',
    intro:
      'Joga com Stardew Valley Expanded ou Ridgeside Village? Agora dá pra perguntar sobre eles também.',
    sections: [
      {
        title: 'Como funciona',
        items: [
          'Acima da caixa de mensagem tem o **Meu jogo**: marque **+ SVE**, **+ Ridgeside** ou os dois.',
          'Com o mod marcado, o ValleyBot consulta a wiki do mod junto com a do jogo base. A resposta continua em português; nomes de itens e personagens do mod ficam em inglês, como no jogo.',
          'A escolha fica salva **na conversa**: dá pra ter uma conversa só do jogo base e outra com mods.',
          'Perguntou de algo que só existe num mod (tipo "quem é a Sophia?")? O ValleyBot avisa de que mod é e oferece ligar — **nunca liga sozinho**.',
          'A fonte aparece no fim da resposta (ex.: *SVE · Sophia*).',
        ],
      },
      {
        title: 'Também melhoramos',
        items: [
          '**Perguntas amplas** ("como ganhar dinheiro rápido?", "vinho ou geleia?") agora juntam vários assuntos numa estratégia.',
          '**Mais cuidado com números e nomes:** se não achar na wiki, ele avisa em vez de chutar.',
          '**Parar e editar:** pare uma resposta no meio, edite uma pergunta já enviada e escreva a próxima enquanto ele responde.',
          '**Entrar com o Google** direto pelo site, e a conversa de visitante vai pro seu histórico ao criar conta.',
        ],
      },
    ],
    footer:
      'Conteúdo dos mods: wikis da comunidade no Fandom (CC BY-SA). Quer outro mod? Manda em "Enviar feedback".',
  },
];

export const LATEST_RELEASE_ID = RELEASES[0]?.id ?? null;

const KEY = 'valleybot:news-seen';

export function loadSeenRelease(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function markReleaseSeen(id: string | null = LATEST_RELEASE_ID): void {
  if (!id) return;
  try {
    localStorage.setItem(KEY, id);
  } catch {
    // sem storage: o pop-up pode voltar numa próxima visita, nada quebra
  }
}
